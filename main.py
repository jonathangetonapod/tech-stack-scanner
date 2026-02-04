"""
Tech Stack Scanner API - Main FastAPI Application
"""
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from typing import Optional
import logging
import io
import csv
from datetime import datetime

# Models
from models.requests import ScanRequest, ManualScanRequest, BatchScanRequest
from models.responses import (
    ScanResponse, HealthResponse, BatchCreateResponse, BatchStatusResponse,
    BatchResultsResponse, ErrorResponse, ScanSummary, AutomationReport
)
from models.database import init_database, get_session_maker, Batch, ScanResult

# Scanners and engine
from scanners.wap_scanner import scan_wap
from scanners.dns_scanner import scan_dns
from scanners.custom_scanner import scan_custom
from scanners.cache import get_cache_manager
from engine.matcher import AutomationMatcher

# Celery tasks
from queue.tasks import scan_domain_task

# Batch routes
from routes_batch import router as batch_router

# Config
from config import get_settings

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize settings
settings = get_settings()

# Initialize FastAPI app
app = FastAPI(
    title="Tech Stack Scanner API",
    description="Detect tech stacks and match automation opportunities",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database
engine = init_database(settings.database_url)
SessionLocal = get_session_maker(engine)

# Initialize global instances
cache_manager = get_cache_manager(settings.redis_url, settings.cache_ttl_days)
automation_matcher = AutomationMatcher(settings.playbook_path)

# Include batch processing routes
app.include_router(batch_router)


# Authentication dependency
async def verify_api_key(x_api_key: Optional[str] = Header(None)):
    """Verify API key from header"""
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


# Health check endpoint (no auth required)
@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """Health check endpoint"""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        playbook_version=automation_matcher.playbook_version,
        technologies_in_playbook=len(automation_matcher.automations)
    )


# Scan endpoint (synchronous, single domain)
@app.post("/scan", response_model=ScanResponse, tags=["Scanning"])
async def scan_domain(
    request: ScanRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    Scan a single domain and return tech stack + automation recommendations

    This is a synchronous endpoint that returns results immediately.
    For bulk scanning, use the /batch endpoint instead.
    """
    try:
        # Check cache first
        cached = cache_manager.get(request.domain, request.industry)
        if cached:
            logger.info(f"Returning cached result for {request.domain}")
            cached['scan_summary']['cached'] = True
            return ScanResponse(**cached)

        # Perform scan
        detected_technologies = []
        detected_names = {}

        # Parse additional context
        if request.additional_context:
            context_tech = automation_matcher.parse_additional_context(request.additional_context)
            for tech in context_tech:
                detected_names[tech['name']] = tech

        # DNS scan
        try:
            dns_results = scan_dns(request.domain, timeout=5)
            for tech in dns_results:
                if tech['name'] not in detected_names:
                    detected_names[tech['name']] = tech
        except Exception as e:
            logger.error(f"DNS scan failed: {e}")

        # Wap scan (if not fast mode)
        if request.scan_type != "fast":
            try:
                wap_results = scan_wap(request.domain, timeout=settings.request_timeout)
                for tech in wap_results:
                    if tech['name'] not in detected_names:
                        detected_names[tech['name']] = tech
            except Exception as e:
                logger.error(f"Wap scan failed: {e}")

        # Custom scan (if not fast mode)
        if request.scan_type != "fast":
            try:
                custom_results = scan_custom(
                    request.domain,
                    settings.custom_fingerprints_path,
                    timeout=settings.request_timeout
                )
                for tech in custom_results:
                    if tech['name'] not in detected_names:
                        detected_names[tech['name']] = tech
            except Exception as e:
                logger.error(f"Custom scan failed: {e}")

        detected_technologies = list(detected_names.values())

        if not detected_technologies:
            return ScanResponse(
                success=False,
                domain=request.domain,
                company_name=request.company_name,
                scan_summary=ScanSummary(
                    technologies_detected=0,
                    automations_found=0,
                    estimated_monthly_hours_saved=0,
                    scan_timestamp=datetime.utcnow(),
                    cached=False
                ),
                detected_technologies=[],
                automation_report=AutomationReport(),
                error_message="No technologies detected. Try the manual input endpoint."
            )

        # Match automations
        automation_report = automation_matcher.match(
            detected_technologies,
            request.industry
        )

        # Calculate summary
        total_hours = automation_matcher.calculate_total_hours_saved(automation_report)

        scan_summary = ScanSummary(
            technologies_detected=len(detected_technologies),
            automations_found=sum(len(v) for v in automation_report.values() if isinstance(v, list)),
            estimated_monthly_hours_saved=total_hours,
            scan_timestamp=datetime.utcnow(),
            cached=False
        )

        # Build response
        response_data = {
            'success': True,
            'domain': request.domain,
            'company_name': request.company_name,
            'scan_summary': scan_summary.dict(),
            'detected_technologies': detected_technologies,
            'automation_report': automation_report
        }

        # Cache the result
        cache_manager.set(request.domain, response_data, request.industry)

        return ScanResponse(**response_data)

    except Exception as e:
        logger.error(f"Error scanning {request.domain}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Scan failed: {str(e)}"
        )


# Manual scan endpoint
@app.post("/scan/manual", response_model=ScanResponse, tags=["Scanning"])
async def scan_manual(
    request: ManualScanRequest,
    api_key: str = Depends(verify_api_key)
):
    """
    Provide tech stack manually and get automation recommendations

    Use this when the lead provides their tech stack manually instead of scanning their domain.
    """
    try:
        # Build detected_technologies list
        detected_technologies = [
            {
                'name': tech,
                'category': 'Unknown',
                'confidence': 100,
                'version': None,
                'detected_via': 'manual_input'
            }
            for tech in request.technologies
        ]

        # Match automations
        automation_report = automation_matcher.match(
            detected_technologies,
            request.industry
        )

        # Calculate summary
        total_hours = automation_matcher.calculate_total_hours_saved(automation_report)

        scan_summary = ScanSummary(
            technologies_detected=len(detected_technologies),
            automations_found=sum(len(v) for v in automation_report.values() if isinstance(v, list)),
            estimated_monthly_hours_saved=total_hours,
            scan_timestamp=datetime.utcnow(),
            cached=False
        )

        return ScanResponse(
            success=True,
            domain=None,
            company_name=request.company_name,
            scan_summary=scan_summary,
            detected_technologies=detected_technologies,
            automation_report=AutomationReport(**automation_report)
        )

    except Exception as e:
        logger.error(f"Error in manual scan: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Manual scan failed: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=settings.port)
