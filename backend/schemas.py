"""Request and response data models for the analyzer API."""

from typing import Literal, Optional
from pydantic import BaseModel, Field, HttpUrl


class AdInput(BaseModel):
    """A single ad submitted for analysis. At least one of text/image must be present."""

    text: str = Field(default="", description="Pasted ad headline/body/CTA copy")
    image_base64: Optional[str] = Field(
        default=None,
        description="Base64-encoded screenshot of the ad (data URL or raw base64)",
    )
    image_media_type: Optional[str] = Field(
        default=None, description="e.g. image/png, image/jpeg"
    )


class AnalyzeRequest(BaseModel):
    landing_page_url: HttpUrl
    ads: list[AdInput] = Field(min_length=1, max_length=5)


class DimensionResult(BaseModel):
    name: str
    score: int = Field(ge=0, le=100)
    status: Literal["pass", "warn", "fail"]
    finding: str
    recommendation: str


class AdCluster(BaseModel):
    angle: str
    ad_indices: list[int]
    tailored_sections: list[str]


class AnalyzeResponse(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    overall_verdict: str
    landing_page_url: str
    landing_page_title: Optional[str] = None
    dimensions: list[DimensionResult]
    clusters: list[AdCluster]
