"""
Request models for Tech Stack Scanner API
"""
from pydantic import BaseModel, Field, validator
from typing import Optional, List
from enum import Enum


class IndustryEnum(str, Enum):
    """Supported industries for automation recommendations"""
    ECOMMERCE = "ecommerce"
    SAAS = "saas"
    AGENCY = "agency"
    PROFESSIONAL_SERVICES = "professional_services"
    HEALTHCARE = "healthcare"
    FINANCE = "finance"
    REAL_ESTATE = "real_estate"
    MANUFACTURING = "manufacturing"
    EDUCATION = "education"
    OTHER = "other"


class ScanTypeEnum(str, Enum):
    """Scan types with different speeds and accuracies"""
    FAST = "fast"  # HTTP only, single request
    BALANCED = "balanced"  # HTTP + DNS + multiple requests
    FULL = "full"  # Browser-based (not implemented in v1)


class ScanRequest(BaseModel):
    """Request model for /scan endpoint"""
    domain: str = Field(
        ...,
        description="Target domain to scan (without protocol)",
        min_length=3,
        max_length=255,
        examples=["example.com", "app.example.com"]
    )
    company_name: Optional[str] = Field(
        None,
        description="Company name for labeling in response",
        max_length=255
    )
    industry: Optional[IndustryEnum] = Field(
        None,
        description="Industry helps prioritize relevant automations"
    )
    additional_context: Optional[str] = Field(
        None,
        description="Additional tools or context about the company. AI will parse this for tool names.",
        max_length=1000
    )
    scan_type: ScanTypeEnum = Field(
        default=ScanTypeEnum.BALANCED,
        description="Scan thoroughness: fast, balanced, or full"
    )

    @validator('domain')
    def clean_domain(cls, v):
        """Remove protocol and trailing slashes"""
        v = v.lower().strip()
        v = v.replace('http://', '').replace('https://', '')
        v = v.rstrip('/')
        return v

    @validator('domain')
    def validate_domain(cls, v):
        """Basic domain validation"""
        if ' ' in v:
            raise ValueError("Domain cannot contain spaces")
        if not '.' in v:
            raise ValueError("Invalid domain format")
        # Check for blocked domains (prevent SSRF)
        blocked = ['localhost', '127.0.0.1', '0.0.0.0', '169.254.169.254']
        for blocked_domain in blocked:
            if blocked_domain in v:
                raise ValueError(f"Cannot scan internal/blocked domain: {blocked_domain}")
        return v


class ManualScanRequest(BaseModel):
    """Request model for /scan/manual endpoint"""
    technologies: List[str] = Field(
        ...,
        description="List of technology names manually provided",
        min_items=1,
        max_items=100
    )
    company_name: Optional[str] = Field(
        None,
        description="Company name for labeling",
        max_length=255
    )
    industry: Optional[IndustryEnum] = Field(
        None,
        description="Industry for filtering relevant automations"
    )

    @validator('technologies')
    def clean_technologies(cls, v):
        """Clean and deduplicate technology list"""
        # Remove duplicates and empty strings
        cleaned = list(set([tech.strip() for tech in v if tech.strip()]))
        if not cleaned:
            raise ValueError("At least one valid technology name required")
        return cleaned


class BatchScanRequest(BaseModel):
    """Request model for /batch endpoint metadata (file uploaded separately)"""
    scan_type: ScanTypeEnum = Field(
        default=ScanTypeEnum.BALANCED,
        description="Scan type to apply to all domains"
    )
    industry: Optional[IndustryEnum] = Field(
        None,
        description="Default industry if not specified per-domain in CSV"
    )
