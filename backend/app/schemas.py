"""
Pydantic schemas for API request/response validation.
"""
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import date, datetime
from decimal import Decimal


# Project Schemas
class ProjectBase(BaseModel):
    """Base project schema."""
    project_id: str
    source_project_id: str
    source: str
    agency: Optional[str] = None
    project_name: str
    description: Optional[str] = None
    category: Optional[str] = None
    borough: Optional[str] = None
    community_district: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    start_date_planned: Optional[date] = None
    end_date_planned: Optional[date] = None
    start_date_actual: Optional[date] = None
    end_date_actual: Optional[date] = None
    status: Optional[str] = None


class Project(ProjectBase):
    """Project response schema."""
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    misalignment_score: Optional[float] = Field(None, ge=0, le=100, description="Latest misalignment score")
    score_components: Optional[Dict[str, Any]] = Field(None, description="Score component breakdown")

    model_config = ConfigDict(from_attributes=True)


# Financial Schemas
class ProjectFinancialBase(BaseModel):
    """Base financial schema."""
    project_id: str
    fiscal_year: int
    budget_planned: Optional[Decimal] = None
    budget_current: Optional[Decimal] = None
    commitments_planned: Optional[Decimal] = None
    commitments_actual: Optional[Decimal] = None
    expenditures_cumulative: Optional[Decimal] = None


class ProjectFinancial(ProjectFinancialBase):
    """Financial response schema."""
    id: str
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# Milestone Schemas
class ProjectMilestoneBase(BaseModel):
    """Base milestone schema."""
    project_id: str
    milestone_type: str
    planned_date: Optional[date] = None
    actual_date: Optional[date] = None
    phase: Optional[str] = None


class ProjectMilestone(ProjectMilestoneBase):
    """Milestone response schema."""
    id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# Misalignment Score Schemas
class MisalignmentScoreComponents(BaseModel):
    """Score components breakdown."""
    delay_percent: Optional[float] = None
    cost_growth_percent: Optional[float] = None
    spend_velocity_anomaly: Optional[float] = None
    stall_days: Optional[int] = None
    total_score: float


class MisalignmentScore(BaseModel):
    """Misalignment score response schema."""
    id: str
    project_id: str
    score: float = Field(..., ge=0, le=100)
    score_components: Dict[str, Any]
    computed_at: datetime
    model_version: str

    model_config = ConfigDict(from_attributes=True)
    
    @classmethod
    def from_orm_with_uuid(cls, obj):
        """Convert ORM object with UUID id to schema."""
        data = {
            'id': str(obj.id),
            'project_id': obj.project_id,
            'score': float(obj.score),
            'score_components': obj.score_components,
            'computed_at': obj.computed_at,
            'model_version': obj.model_version
        }
        return cls.model_validate(data)


# Transit Signal Schemas
class TransitSignal(BaseModel):
    """Transit signal response schema."""
    id: str
    date: date
    route_or_line: str
    metric_name: str
    metric_value: Optional[float] = None
    source: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# API Request/Response Schemas
class ProjectListResponse(BaseModel):
    """Response for project list endpoint."""
    projects: List[Project]
    total: int
    page: int = 1
    page_size: int = 50


class ProjectDetailResponse(BaseModel):
    """Response for project detail endpoint."""
    project: Project
    financials: List[ProjectFinancial]
    milestones: List[ProjectMilestone]
    latest_score: Optional[MisalignmentScore] = None


class ProjectTimeseriesResponse(BaseModel):
    """Response for project timeseries endpoint."""
    project_id: str
    financials: List[ProjectFinancial]
    milestones: List[ProjectMilestone]


class LeaderboardResponse(BaseModel):
    """Response for leaderboard endpoint."""
    projects: List[Dict[str, Any]]
    group_by: Optional[str] = None
    total: int


class TransitMetricsResponse(BaseModel):
    """Response for transit metrics endpoint."""
    metrics: List[TransitSignal]
    route_or_line: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


# Query Parameters
class ProjectQueryParams(BaseModel):
    """Query parameters for project list endpoint."""
    agency: Optional[str] = None
    category: Optional[str] = None
    borough: Optional[str] = None
    min_score: Optional[float] = Field(None, ge=0, le=100)
    q: Optional[str] = None  # Search query
    page: int = Field(1, ge=1)
    page_size: int = Field(50, ge=1, le=100)


class LeaderboardQueryParams(BaseModel):
    """Query parameters for leaderboard endpoint."""
    group_by: Optional[str] = Field(None, pattern="^(agency|category|borough)$")
    limit: int = Field(100, ge=1, le=1000)


class TransitMetricsQueryParams(BaseModel):
    """Query parameters for transit metrics endpoint."""
    line: Optional[str] = None
    start: Optional[date] = None
    end: Optional[date] = None

