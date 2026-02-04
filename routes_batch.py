"""
Batch processing API routes
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, Header, status
from typing import Optional
import csv
import io
import uuid
from datetime import datetime

from models.requests import BatchScanRequest
from models.responses import BatchCreateResponse, BatchStatusResponse, BatchResultsResponse, ScanResponse
from models.database import Batch, ScanResult, get_session_maker
from queue.tasks import scan_domain_task
from scanners.cache import get_cache_manager
from config import get_settings

import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/batch", tags=["Batch Processing"])

# Authentication dependency
async def verify_api_key(x_api_key: Optional[str] = Header(None)):
    """Verify API key from header"""
    settings = get_settings()
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing API key. Include X-API-Key header."
        )
    if x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )
    return x_api_key

settings = get_settings()
cache_manager = get_cache_manager(settings.redis_url, settings.cache_ttl_days)


# Database dependency
def get_db():
    from models.database import get_db_engine
    engine = get_db_engine(settings.database_url)
    SessionLocal = get_session_maker(engine)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("", response_model=BatchCreateResponse)
async def create_batch(
    file: UploadFile = File(..., description="CSV file with columns: domain, company_name, industry"),
    scan_type: str = Query(default="balanced", description="Scan type for all domains"),
    industry: Optional[str] = Query(None, description="Default industry if not in CSV"),
    api_key: str = Depends(verify_api_key),
    db = Depends(get_db)
):
    """
    Upload a CSV file with domains to scan in batch

    CSV Format:
    ```
    domain,company_name,industry
    example.com,Example Corp,saas
    test.com,Test Inc,ecommerce
    ```

    Returns batch_id for tracking progress.
    """
    try:
        # Read and parse CSV
        content = await file.read()
        csv_text = content.decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(csv_text))

        domains = []
        for row in csv_reader:
            if not row.get('domain'):
                continue

            domains.append({
                'domain': row.get('domain', '').strip(),
                'company_name': row.get('company_name', '').strip(),
                'industry': row.get('industry', industry)
            })

        if not domains:
            raise HTTPException(status_code=400, detail="No valid domains found in CSV")

        # Deduplicate by domain + industry
        unique_domains = {}
        for d in domains:
            cache_key = f"{d['domain']}:{d.get('industry', 'none')}"
            if cache_key not in unique_domains:
                unique_domains[cache_key] = d

        duplicates_removed = len(domains) - len(unique_domains)

        # Check cache for existing results
        domains_to_check = [d['domain'] for d in unique_domains.values()]
        cached_results = cache_manager.bulk_check(domains_to_check, industry)
        cached_count = sum(1 for v in cached_results.values() if v is not None)
        to_scan_count = len(unique_domains) - cached_count

        # Create batch record
        batch = Batch(
            id=str(uuid.uuid4()),
            total_count=len(unique_domains),
            completed_count=cached_count,  # Cached results count as completed
            failed_count=0,
            status="processing" if to_scan_count > 0 else "completed",
            progress_percent=(cached_count / len(unique_domains)) * 100 if cached_count > 0 else 0,
            scan_type=scan_type,
            industry_filter=industry
        )
        db.add(batch)
        db.commit()

        # Save cached results to database immediately
        for domain_data in unique_domains.values():
            domain = domain_data['domain']
            if cached_results.get(domain):
                cached_result = cached_results[domain]

                scan_result = ScanResult(
                    batch_id=batch.id,
                    domain=domain,
                    company_name=domain_data.get('company_name'),
                    industry=domain_data.get('industry'),
                    success=True,
                    scan_duration_ms=0,
                    detected_technologies=cached_result.get('detected_technologies'),
                    automation_report=cached_result.get('automation_report'),
                    scan_summary=cached_result.get('scan_summary'),
                    cache_key=cache_manager.get_cache_key(domain, domain_data.get('industry'))
                )
                db.add(scan_result)

        db.commit()

        # Enqueue scans for non-cached domains
        for domain_data in unique_domains.values():
            domain = domain_data['domain']
            if not cached_results.get(domain):
                scan_domain_task.delay(
                    batch_id=batch.id,
                    domain=domain,
                    company_name=domain_data.get('company_name'),
                    industry=domain_data.get('industry'),
                    scan_type=scan_type
                )

        # Estimate completion time (assuming 10s per scan, with concurrency)
        num_workers = settings.celery_worker_concurrency * 3  # Assuming 3 worker containers
        estimated_minutes = (to_scan_count * 10) / 60 / num_workers if to_scan_count > 0 else 0

        logger.info(f"Created batch {batch.id} with {len(unique_domains)} domains "
                   f"({cached_count} cached, {to_scan_count} to scan)")

        return BatchCreateResponse(
            batch_id=batch.id,
            total_domains=len(unique_domains),
            duplicates_removed=duplicates_removed,
            cached_results=cached_count,
            to_scan=to_scan_count,
            status=batch.status,
            estimated_completion_minutes=estimated_minutes
        )

    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Invalid CSV file encoding. Use UTF-8.")
    except Exception as e:
        logger.error(f"Error creating batch: {e}")
        raise HTTPException(status_code=500, detail=f"Batch creation failed: {str(e)}")


@router.get("/{batch_id}/status", response_model=BatchStatusResponse)
async def get_batch_status(
    batch_id: str,
    api_key: str = Depends(verify_api_key),
    db = Depends(get_db)
):
    """Get real-time status of a batch scan"""
    batch = db.query(Batch).filter(Batch.id == batch_id).first()

    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    # Estimate time remaining
    remaining = batch.total_count - (batch.completed_count + batch.failed_count)
    estimated_minutes = None
    if remaining > 0 and batch.completed_count > 0:
        # Calculate average time per scan from completed ones
        elapsed = (datetime.utcnow() - batch.created_at).total_seconds() / 60
        avg_per_scan = elapsed / batch.completed_count
        estimated_minutes = remaining * avg_per_scan

    return BatchStatusResponse(
        batch_id=batch.id,
        status=batch.status,
        progress={
            'total': batch.total_count,
            'completed': batch.completed_count,
            'failed': batch.failed_count,
            'percent': batch.progress_percent
        },
        created_at=batch.created_at,
        updated_at=batch.updated_at,
        estimated_time_remaining_minutes=estimated_minutes
    )


@router.get("/{batch_id}/results", response_model=BatchResultsResponse)
async def get_batch_results(
    batch_id: str,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=100, ge=1, le=1000),
    api_key: str = Depends(verify_api_key),
    db = Depends(get_db)
):
    """Get paginated scan results from a batch"""
    # Check batch exists
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    # Get total count
    total = db.query(ScanResult).filter(ScanResult.batch_id == batch_id).count()

    # Get paginated results
    results = db.query(ScanResult)\
        .filter(ScanResult.batch_id == batch_id)\
        .filter(ScanResult.success == True)\
        .order_by(ScanResult.scanned_at.desc())\
        .offset((page - 1) * per_page)\
        .limit(per_page)\
        .all()

    # Format results
    formatted_results = []
    for result in results:
        formatted_results.append(ScanResponse(
            success=result.success,
            domain=result.domain,
            company_name=result.company_name,
            scan_summary=result.scan_summary,
            detected_technologies=result.detected_technologies,
            automation_report=result.automation_report
        ))

    return BatchResultsResponse(
        batch_id=batch_id,
        page=page,
        per_page=per_page,
        total=total,
        results=formatted_results
    )


@router.get("/{batch_id}/download")
async def download_batch_csv(
    batch_id: str,
    api_key: str = Depends(verify_api_key),
    db = Depends(get_db)
):
    """Download all batch results as CSV"""
    from fastapi.responses import StreamingResponse

    # Check batch exists
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    # Get all successful results
    results = db.query(ScanResult)\
        .filter(ScanResult.batch_id == batch_id)\
        .filter(ScanResult.success == True)\
        .all()

    # Generate CSV
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=[
        'domain', 'company_name', 'industry',
        'technologies_detected', 'automations_found',
        'estimated_monthly_hours_saved',
        'top_quick_win', 'technologies_list'
    ])
    writer.writeheader()

    for result in results:
        # Extract data
        summary = result.scan_summary or {}
        automation_report = result.automation_report or {}
        detected_tech = result.detected_technologies or []

        # Get top quick win
        quick_wins = automation_report.get('quick_wins', [])
        top_quick_win = quick_wins[0]['title'] if quick_wins else ''

        # Tech list
        tech_names = ', '.join([t['name'] for t in detected_tech])

        writer.writerow({
            'domain': result.domain,
            'company_name': result.company_name or '',
            'industry': result.industry or '',
            'technologies_detected': summary.get('technologies_detected', 0),
            'automations_found': summary.get('automations_found', 0),
            'estimated_monthly_hours_saved': summary.get('estimated_monthly_hours_saved', 0),
            'top_quick_win': top_quick_win,
            'technologies_list': tech_names
        })

    # Return as downloadable CSV
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=batch_{batch_id}_{datetime.utcnow().strftime('%Y%m%d')}.csv"
        }
    )
