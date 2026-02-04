"""
Celery tasks for background scanning
"""
from queue.celery_app import celery_app
from scanners.wap_scanner import scan_wap
from scanners.dns_scanner import scan_dns
from scanners.custom_scanner import scan_custom
from scanners.cache import get_cache_manager
from engine.matcher import AutomationMatcher
from models.database import get_db_engine, get_session_maker, Batch, ScanResult, FailedScan
from config import get_settings
import time
import logging
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)
settings = get_settings()

# Initialize database
engine = get_db_engine(settings.database_url)
SessionLocal = get_session_maker(engine)

# Initialize cache and matcher
cache_manager = get_cache_manager(settings.redis_url, settings.cache_ttl_days)
automation_matcher = AutomationMatcher(settings.playbook_path)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def scan_domain_task(
    self,
    batch_id: str,
    domain: str,
    company_name: str = None,
    industry: str = None,
    additional_context: str = None,
    scan_type: str = "balanced",
    retry_count: int = 0
):
    """
    Background task to scan a single domain

    Args:
        self: Celery task instance
        batch_id: Batch ID this scan belongs to
        domain: Domain to scan
        company_name: Company name
        industry: Industry for automation filtering
        additional_context: Additional context text
        scan_type: Type of scan (fast, balanced, full)
        retry_count: Current retry attempt

    Returns:
        Dict with success status and basic info
    """
    start_time = time.time()
    db: Session = SessionLocal()

    try:
        logger.info(f"Starting scan for {domain} (batch: {batch_id})")

        # Check cache first
        cached = cache_manager.get(domain, industry)
        if cached:
            logger.info(f"Using cached result for {domain}")
            result = cached
            result['cached'] = True
        else:
            # Run actual scan
            result = _perform_scan(
                domain=domain,
                company_name=company_name,
                industry=industry,
                additional_context=additional_context,
                scan_type=scan_type
            )

            # Cache the result
            cache_manager.set(domain, result, industry)

        # Calculate duration
        duration_ms = int((time.time() - start_time) * 1000)

        # Save to database
        scan_result = ScanResult(
            batch_id=batch_id,
            domain=domain,
            company_name=company_name,
            industry=industry,
            success=result.get('success', True),
            scan_duration_ms=duration_ms,
            detected_technologies=result.get('detected_technologies'),
            automation_report=result.get('automation_report'),
            scan_summary=result.get('scan_summary'),
            cache_key=cache_manager.get_cache_key(domain, industry),
            cached_until=datetime.utcnow() + timedelta(days=settings.cache_ttl_days)
        )
        db.add(scan_result)

        # Update batch progress
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if batch:
            batch.completed_count += 1
            batch.progress_percent = (batch.completed_count / batch.total_count) * 100
            batch.updated_at = datetime.utcnow()

            # Mark batch as completed if all done
            if batch.completed_count + batch.failed_count >= batch.total_count:
                batch.status = "completed"

        db.commit()

        logger.info(f"Completed scan for {domain} in {duration_ms}ms")

        return {
            'success': True,
            'domain': domain,
            'batch_id': batch_id,
            'duration_ms': duration_ms
        }

    except Exception as e:
        logger.error(f"Error scanning {domain}: {e}")

        # Log failure
        failed_scan = FailedScan(
            batch_id=batch_id,
            domain=domain,
            error_message=str(e),
            retry_count=retry_count
        )
        db.add(failed_scan)

        # Update batch
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if batch:
            batch.failed_count += 1
            batch.progress_percent = (
                (batch.completed_count + batch.failed_count) / batch.total_count
            ) * 100
            batch.updated_at = datetime.utcnow()

        db.commit()

        # Retry logic
        if retry_count < 3:
            logger.info(f"Retrying scan for {domain} (attempt {retry_count + 1})")
            raise self.retry(exc=e, countdown=60 * (retry_count + 1))

        return {
            'success': False,
            'domain': domain,
            'batch_id': batch_id,
            'error': str(e)
        }

    finally:
        db.close()


def _perform_scan(
    domain: str,
    company_name: str = None,
    industry: str = None,
    additional_context: str = None,
    scan_type: str = "balanced"
) -> dict:
    """
    Perform the actual scan using all detection layers

    Returns:
        Complete scan result dict
    """
    detected_technologies = []
    detected_names = {}  # Track by name to avoid duplicates

    # Parse additional context for tech names
    if additional_context:
        context_tech = automation_matcher.parse_additional_context(additional_context)
        for tech in context_tech:
            if tech['name'] not in detected_names:
                detected_names[tech['name']] = tech

    # Layer 2: DNS Scan (always run, fast)
    try:
        dns_results = scan_dns(domain, timeout=5)
        for tech in dns_results:
            if tech['name'] not in detected_names:
                detected_names[tech['name']] = tech
            else:
                # Increase confidence if detected multiple ways
                detected_names[tech['name']]['confidence'] = min(100, detected_names[tech['name']]['confidence'] + 10)
    except Exception as e:
        logger.error(f"DNS scan failed for {domain}: {e}")

    # Layer 1: Wap Scan (HTTP-based detection)
    if scan_type in ['balanced', 'full']:
        try:
            wap_results = scan_wap(domain, timeout=15)
            for tech in wap_results:
                if tech['name'] not in detected_names:
                    detected_names[tech['name']] = tech
                else:
                    # Merge results, keep higher confidence
                    existing = detected_names[tech['name']]
                    existing['confidence'] = max(existing['confidence'], tech['confidence'])
                    if tech.get('version') and not existing.get('version'):
                        existing['version'] = tech['version']
        except Exception as e:
            logger.error(f"Wap scan failed for {domain}: {e}")

    # Layer 3: Custom Fingerprints
    if scan_type in ['balanced', 'full']:
        try:
            custom_results = scan_custom(domain, settings.custom_fingerprints_path, timeout=15)
            for tech in custom_results:
                if tech['name'] not in detected_names:
                    detected_names[tech['name']] = tech
                else:
                    detected_names[tech['name']]['confidence'] = min(100, detected_names[tech['name']]['confidence'] + 10)
        except Exception as e:
            logger.error(f"Custom scan failed for {domain}: {e}")

    # Convert to list
    detected_technologies = list(detected_names.values())

    # Match automations
    automation_report = automation_matcher.match(detected_technologies, industry)

    # Calculate total hours saved
    total_hours = automation_matcher.calculate_total_hours_saved(automation_report)

    # Build summary
    scan_summary = {
        'technologies_detected': len(detected_technologies),
        'automations_found': sum(len(v) for v in automation_report.values() if isinstance(v, list)),
        'estimated_monthly_hours_saved': total_hours,
        'scan_timestamp': datetime.utcnow().isoformat(),
        'cached': False
    }

    return {
        'success': True,
        'domain': domain,
        'company_name': company_name,
        'detected_technologies': detected_technologies,
        'automation_report': automation_report,
        'scan_summary': scan_summary
    }
