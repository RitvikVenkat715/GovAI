"""
SQLAlchemy models for the NYC Misalignment MVP database.
"""
from sqlalchemy import Column, String, Text, Date, Numeric, Integer, TIMESTAMP, ForeignKey, CheckConstraint, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

Base = declarative_base()


class Project(Base):
    """Projects table model."""
    __tablename__ = "projects"
    
    project_id = Column(String(255), primary_key=True)
    source_project_id = Column(String(255), nullable=False)
    source = Column(String(100), nullable=False)
    agency = Column(String(255))
    project_name = Column(String(500), nullable=False)
    description = Column(Text)
    category = Column(String(100))
    borough = Column(String(50))
    community_district = Column(String(20))
    lat = Column(Numeric(10, 8))
    lon = Column(Numeric(11, 8))
    start_date_planned = Column(Date)
    end_date_planned = Column(Date)
    start_date_actual = Column(Date)
    end_date_actual = Column(Date)
    status = Column(String(100))
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    financials = relationship("ProjectFinancial", back_populates="project", cascade="all, delete-orphan")
    milestones = relationship("ProjectMilestone", back_populates="project", cascade="all, delete-orphan")
    scores = relationship("MisalignmentScore", back_populates="project", cascade="all, delete-orphan")


class ProjectFinancial(Base):
    """Project financials table model."""
    __tablename__ = "project_financials"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(String(255), ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False)
    fiscal_year = Column(Integer, nullable=False)
    budget_planned = Column(Numeric(15, 2))
    budget_current = Column(Numeric(15, 2))
    commitments_planned = Column(Numeric(15, 2))
    commitments_actual = Column(Numeric(15, 2))
    expenditures_cumulative = Column(Numeric(15, 2))
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    __table_args__ = (
        UniqueConstraint('project_id', 'fiscal_year', name='uq_project_financials'),
    )
    
    # Relationships
    project = relationship("Project", back_populates="financials")


class ProjectMilestone(Base):
    """Project milestones table model."""
    __tablename__ = "project_milestones"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(String(255), ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False)
    milestone_type = Column(String(100), nullable=False)
    planned_date = Column(Date)
    actual_date = Column(Date)
    phase = Column(String(100))
    created_at = Column(TIMESTAMP, server_default=func.now())
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    project = relationship("Project", back_populates="milestones")


class TransitSignalDaily(Base):
    """Transit signals daily table model."""
    __tablename__ = "transit_signals_daily"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    date = Column(Date, nullable=False)
    route_or_line = Column(String(50), nullable=False)
    metric_name = Column(String(100), nullable=False)
    metric_value = Column(Numeric(10, 4))
    source = Column(String(100))
    created_at = Column(TIMESTAMP, server_default=func.now())
    
    __table_args__ = (
        UniqueConstraint('date', 'route_or_line', 'metric_name', 'source', name='uq_transit_signals'),
    )


class MisalignmentScore(Base):
    """Misalignment scores table model."""
    __tablename__ = "misalignment_scores"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(String(255), ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=False)
    score = Column(Numeric(5, 2), nullable=False)
    score_components = Column(JSONB)
    computed_at = Column(TIMESTAMP, server_default=func.now())
    model_version = Column(String(50), default='v0')
    
    __table_args__ = (
        CheckConstraint('score >= 0 AND score <= 100', name='check_score_range'),
        UniqueConstraint('project_id', 'computed_at', 'model_version', name='uq_misalignment_scores'),
    )
    
    # Relationships
    project = relationship("Project", back_populates="scores")

