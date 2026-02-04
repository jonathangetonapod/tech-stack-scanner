"""
Response models for Tech Stack Scanner API
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


class DetectedViaEnum(str, Enum):
    """How a technology was detected"""
    HTML_FINGERPRINT = "html_fingerprint"
    MX_RECORDS = "mx_records"
    TXT_RECORDS = "txt_records"
    CUSTOM_FINGERPRINT = "custom_fingerprint"
    ADDITIONAL_CONTEXT = "additional_context"
    MANUAL_INPUT = "manual_input"
    WAP_LIBRARY = "wap_library"


class DetectedTechnology(BaseModel):
    """A single detected technology"""
    name: str = Field(..., description="Technology name")
    category: str = Field(..., description="Technology category (e.g., CRM, Ecommerce)")
    confidence: int = Field(..., ge=0, le=100, description="Confidence score 0-100")
    version: Optional[str] = Field(None, description="Detected version if available")
    detected_via: DetectedViaEnum = Field(..., description="Detection method")


class AutomationRecommendation(BaseModel):
    """A single automation recommendation"""
    id: str = Field(..., description="Unique automation ID")
    title: str = Field(..., description="Automation title")
    description: str = Field(..., description="Detailed description")
    tools_involved: List[str] = Field(..., description="Technologies used in this automation")
    setup_time: str = Field(..., description="Estimated setup time")
    monthly_hours_saved: int = Field(..., description="Estimated monthly hours saved")
    complexity: int = Field(..., ge=1, le=5, description="Complexity rating 1-5")
    ai_enhancement: str = Field(..., description="How AI enhances this automation")


class AutomationReport(BaseModel):
    """Categorized automation recommendations"""
    quick_wins: List[AutomationRecommendation] = Field(
        default_factory=list,
        description="Quick wins (1-2 hours setup, low complexity)"
    )
    medium_lifts: List[AutomationRecommendation] = Field(
        default_factory=list,
        description="Medium lifts (1-5 days setup, moderate complexity)"
    )
    strategic_automations: List[AutomationRecommendation] = Field(
        default_factory=list,
        description="Strategic automations (1-3 weeks, high impact)"
    )
    ai_workflow_opportunities: List[AutomationRecommendation] = Field(
        default_factory=list,
        description="AI-powered workflows requiring Claude/GPT integration"
    )


class ScanSummary(BaseModel):
    """Summary statistics of the scan"""
    technologies_detected: int = Field(..., description="Total technologies found")
    automations_found: int = Field(..., description="Total automation recommendations")
    estimated_monthly_hours_saved: int = Field(..., description="Sum of all monthly hours saved")
    scan_timestamp: datetime = Field(..., description="When the scan was performed")
    cached: bool = Field(default=False, description="Whether result was from cache")


class ScanResponse(BaseModel):
    """Main response for /scan and /scan/manual endpoints"""
    success: bool = Field(..., description="Whether scan succeeded")
    domain: Optional[str] = Field(None, description="Domain scanned")
    company_name: Optional[str] = Field(None, description="Company name if provided")
    scan_summary: ScanSummary
    detected_technologies: List[DetectedTechnology]
    automation_report: AutomationReport
    error_message: Optional[str] = Field(None, description="Error message if success=false")


class HealthResponse(BaseModel):
    """Response for /health endpoint"""
    status: str = Field(..., description="Health status")
    version: str = Field(..., description="API version")
    playbook_version: str = Field(..., description="Automation playbook version")
    technologies_in_playbook: int = Field(..., description="Number of automations in playbook")


class BatchProgress(BaseModel):
    """Progress information for batch scan"""
    total: int = Field(..., description="Total domains in batch")
    completed: int = Field(..., description="Completed scans")
    failed: int = Field(..., description="Failed scans")
    percent: float = Field(..., ge=0, le=100, description="Completion percentage")


class BatchStatusResponse(BaseModel):
    """Response for /batch/{id}/status endpoint"""
    batch_id: str
    status: str = Field(..., description="queued, processing, completed, or failed")
    progress: BatchProgress
    created_at: datetime
    updated_at: datetime
    estimated_time_remaining_minutes: Optional[float] = Field(
        None,
        description="Estimated minutes until completion"
    )


class BatchCreateResponse(BaseModel):
    """Response for /batch POST endpoint"""
    batch_id: str = Field(..., description="Unique batch identifier for tracking")
    total_domains: int = Field(..., description="Number of domains to scan")
    duplicates_removed: int = Field(..., description="Number of duplicate domains filtered")
    cached_results: int = Field(default=0, description="Domains found in cache")
    to_scan: int = Field(..., description="Domains that need scanning")
    status: str = Field(default="queued")
    estimated_completion_minutes: float = Field(
        ...,
        description="Estimated time to complete all scans"
    )


class BatchResultsResponse(BaseModel):
    """Paginated response for /batch/{id}/results endpoint"""
    batch_id: str
    page: int
    per_page: int
    total: int
    results: List[ScanResponse]


class ErrorResponse(BaseModel):
    """Standard error response"""
    success: bool = Field(default=False)
    error: str = Field(..., description="Error message")
    error_code: Optional[str] = Field(None, description="Machine-readable error code")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")
