from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class ResearchRequest(BaseModel):
    company_name: Optional[str] = None
    website_url: Optional[str] = None
    model: Optional[str] = "meta-llama/llama-3.1-70b-instruct"

class Competitor(BaseModel):
    name: str = Field(..., description="Name of the competitor")
    website: str = Field(..., description="Website of the competitor")
    reason: str = Field(..., description="Reason it is considered a competitor")
    industry: str = Field(..., description="Industry segment")
    products: str = Field(..., description="Key products/services offered")
    country: str = Field(..., description="Country of origin")

class CompanyOverview(BaseModel):
    name: str
    website: str
    hq: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    founders: Optional[str] = None
    linkedin: Optional[str] = None
    technologies: Optional[str] = None
    funding: Optional[str] = None
    recent_news: List[str] = []

class ResearchReport(BaseModel):
    company_info: CompanyOverview
    markdown_report: str  # Contains the streamed content (SWOT, Digital Presence, etc.)
    competitors: List[Competitor]
    timestamp: str

class SettingsUpdate(BaseModel):
    discord_bot_token: Optional[str] = None
    discord_channel_id: Optional[str] = None
    applicant_name: Optional[str] = None
    applicant_email: Optional[str] = None

class SettingsResponse(BaseModel):
    discord_bot_token: Optional[str] = None
    discord_channel_id: Optional[str] = None
    applicant_name: Optional[str] = None
    applicant_email: Optional[str] = None
