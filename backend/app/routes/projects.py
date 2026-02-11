"""
API routes for projects.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from typing import Optional, List
from app.database import get_db_session
from app.models import Project, ProjectFinancial, ProjectMilestone, MisalignmentScore
from app.schemas import (
    Project as ProjectSchema,
    ProjectDetailResponse,
    ProjectFinancial as ProjectFinancialSchema,
    ProjectMilestone as ProjectMilestoneSchema,
    ProjectTimeseriesResponse,
    ProjectListResponse,
    ProjectQueryParams,
    MisalignmentScore as MisalignmentScoreSchema,
)
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from scoring.misalignment import compute_and_save_score

router = APIRouter()


@router.get("/projects", response_model=ProjectListResponse)
async def list_projects(
    agency: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    borough: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    min_score: Optional[float] = Query(None, ge=0, le=100),
    q: Optional[str] = Query(None, description="Search query for project names"),
    sort_by: Optional[str] = Query("score", description="Sort by: score, name, agency, date"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db_session)
):
    """
    List projects with optional filtering and sorting.
    
    Supports filtering by agency, category, borough, status, minimum misalignment score,
    and text search on project names.
    
    Sort options: score (default), name, agency, date
    """
    from sqlalchemy import func, desc, asc
    from sqlalchemy.orm import aliased
    
    # For sorting by score, we need to join with misalignment_scores
    if sort_by == "score":
        # Subquery to get latest score per project
        latest_score_sq = db.query(
            MisalignmentScore.project_id,
            func.max(MisalignmentScore.computed_at).label('max_computed_at')
        ).group_by(MisalignmentScore.project_id).subquery()
        
        # Join projects with their latest scores
        query = db.query(Project).outerjoin(
            MisalignmentScore,
            and_(
                Project.project_id == MisalignmentScore.project_id,
                MisalignmentScore.computed_at == db.query(latest_score_sq.c.max_computed_at).filter(
                    latest_score_sq.c.project_id == Project.project_id
                ).correlate(Project).scalar_subquery()
            )
        )
    else:
        query = db.query(Project)
    
    # Apply filters
    if agency:
        query = query.filter(Project.agency.ilike(f"%{agency}%"))
    if category:
        query = query.filter(Project.category.ilike(f"%{category}%"))
    if borough:
        query = query.filter(Project.borough.ilike(f"%{borough}%"))
    if status:
        query = query.filter(Project.status.ilike(f"%{status}%"))
    if q:
        query = query.filter(Project.project_name.ilike(f"%{q}%"))
    
    # Filter by minimum score (requires join with misalignment_scores)
    if min_score is not None:
        # Get project IDs with scores >= min_score
        score_subquery = db.query(MisalignmentScore.project_id).filter(
            MisalignmentScore.score >= min_score
        ).subquery()
        query = query.filter(Project.project_id.in_(
            db.query(score_subquery.c.project_id)
        ))
    
    # Get total count (before pagination)
    total = query.with_entities(func.count(func.distinct(Project.project_id))).scalar()
    
    # Apply sorting
    if sort_by == "score":
        query = query.order_by(desc(func.coalesce(MisalignmentScore.score, 0)), Project.project_name)
    elif sort_by == "name":
        query = query.order_by(asc(Project.project_name))
    elif sort_by == "agency":
        query = query.order_by(asc(Project.agency), desc(Project.updated_at))
    elif sort_by == "date":
        query = query.order_by(desc(Project.updated_at))
    else:
        query = query.order_by(desc(func.coalesce(MisalignmentScore.score, 0)))
    
    # Apply pagination
    offset = (page - 1) * page_size
    projects = query.offset(offset).limit(page_size).all()
    
    # Get latest scores for each project
    project_ids = [p.project_id for p in projects]
    
    # Get latest score for each project (using subquery to get most recent)
    from sqlalchemy import func
    latest_score_subquery = db.query(
        MisalignmentScore.project_id,
        func.max(MisalignmentScore.computed_at).label('max_computed_at')
    ).filter(
        MisalignmentScore.project_id.in_(project_ids)
    ).group_by(MisalignmentScore.project_id).subquery()
    
    latest_scores = db.query(MisalignmentScore).join(
        latest_score_subquery,
        and_(
            MisalignmentScore.project_id == latest_score_subquery.c.project_id,
            MisalignmentScore.computed_at == latest_score_subquery.c.max_computed_at
        )
    ).all()
    
    # Create score lookup
    score_map = {s.project_id: {'score': float(s.score), 'components': s.score_components} for s in latest_scores}
    
    # Convert projects to schema and add scores
    projects_list = []
    for p in projects:
        project_data = ProjectSchema.model_validate(p)
        # Add scores if available, otherwise set to 0 with empty components
        if p.project_id in score_map:
            project_data.misalignment_score = score_map[p.project_id]['score']
            project_data.score_components = score_map[p.project_id]['components']
        else:
            # Ensure score fields are always present, even if 0
            project_data.misalignment_score = 0.0
            project_data.score_components = {
                'delay_percent': None,
                'duration_anomaly': None,
                'cost_growth_percent': None,
                'spend_velocity_anomaly': None,
                'stall_days': None,
                'age_risk': None,
                'delay_score': 0.0,
                'cost_growth_score': 0.0,
                'velocity_score': 0.0,
                'stall_score': 0.0,
                'age_score': 0.0,
            }
        projects_list.append(project_data)
    
    return ProjectListResponse(
        projects=projects_list,
        total=total,
        page=page,
        page_size=page_size
    )


@router.get("/projects/{project_id}", response_model=ProjectDetailResponse)
async def get_project(
    project_id: str,
    db: Session = Depends(get_db_session)
):
    """
    Get detailed information about a specific project.
    
    Includes project details, financials, milestones, and latest misalignment score.
    """
    project = db.query(Project).filter_by(project_id=project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Get financials
    financials = db.query(ProjectFinancial).filter_by(
        project_id=project_id
    ).order_by(ProjectFinancial.fiscal_year).all()
    
    # Get milestones
    milestones = db.query(ProjectMilestone).filter_by(
        project_id=project_id
    ).order_by(ProjectMilestone.planned_date).all()
    
    # Get latest score
    latest_score = db.query(MisalignmentScore).filter_by(
        project_id=project_id
    ).order_by(MisalignmentScore.computed_at.desc()).first()
    
    # Convert score with UUID handling
    score_schema = None
    if latest_score:
        score_schema = MisalignmentScoreSchema(
            id=str(latest_score.id),
            project_id=latest_score.project_id,
            score=float(latest_score.score),
            score_components=latest_score.score_components,
            computed_at=latest_score.computed_at,
            model_version=latest_score.model_version
        )
    
    return ProjectDetailResponse(
        project=ProjectSchema.model_validate(project),
        financials=[ProjectFinancialSchema.model_validate(f) for f in financials],
        milestones=[ProjectMilestoneSchema.model_validate(m) for m in milestones],
        latest_score=score_schema
    )


@router.get("/projects/{project_id}/timeseries", response_model=ProjectTimeseriesResponse)
async def get_project_timeseries(
    project_id: str,
    db: Session = Depends(get_db_session)
):
    """
    Get timeseries data for a project (financials and milestones over time).
    """
    project = db.query(Project).filter_by(project_id=project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Get financials
    financials = db.query(ProjectFinancial).filter_by(
        project_id=project_id
    ).order_by(ProjectFinancial.fiscal_year).all()
    
    # Get milestones
    milestones = db.query(ProjectMilestone).filter_by(
        project_id=project_id
    ).order_by(ProjectMilestone.planned_date).all()
    
    return ProjectTimeseriesResponse(
        project_id=project_id,
        financials=[ProjectFinancialSchema.model_validate(f) for f in financials],
        milestones=[ProjectMilestoneSchema.model_validate(m) for m in milestones]
    )


@router.post("/projects/{project_id}/compute-score")
async def compute_project_score(
    project_id: str,
    model_version: str = Query("v0", description="Model version to use"),
    db: Session = Depends(get_db_session)
):
    """
    Compute and save misalignment score for a project.
    """
    project = db.query(Project).filter_by(project_id=project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    try:
        score = compute_and_save_score(project_id, db, model_version)
        return {
            "project_id": project_id,
            "score": float(score.score),
            "score_components": score.score_components,
            "computed_at": score.computed_at,
            "model_version": score.model_version
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error computing score: {str(e)}")

