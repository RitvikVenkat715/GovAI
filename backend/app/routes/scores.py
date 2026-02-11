"""
API routes for misalignment scores.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import Optional, List, Dict, Any
from app.database import get_db_session
from app.models import Project, MisalignmentScore
from app.schemas import (
    MisalignmentScore as MisalignmentScoreSchema,
    LeaderboardResponse,
    LeaderboardQueryParams,
)

router = APIRouter()


@router.get("/scores/leaderboard", response_model=LeaderboardResponse)
async def get_leaderboard(
    group_by: Optional[str] = Query(None, pattern="^(agency|category|borough)$"),
    limit: int = Query(100, ge=1, le=1000),
    min_score: Optional[float] = Query(None, ge=0, le=100),
    db: Session = Depends(get_db_session)
):
    """
    Get ranked list of projects by misalignment score.
    
    Can optionally group by agency, category, or borough.
    """
    # Get latest scores for each project
    subquery = db.query(
        MisalignmentScore.project_id,
        func.max(MisalignmentScore.computed_at).label('max_computed_at')
    ).group_by(MisalignmentScore.project_id).subquery()
    
    query = db.query(
        MisalignmentScore,
        Project
    ).join(
        Project, MisalignmentScore.project_id == Project.project_id
    ).join(
        subquery,
        and_(
            MisalignmentScore.project_id == subquery.c.project_id,
            MisalignmentScore.computed_at == subquery.c.max_computed_at
        )
    )
    
    if min_score is not None:
        query = query.filter(MisalignmentScore.score >= min_score)
    
    # Apply grouping if requested
    if group_by:
        if group_by == "agency":
            query = query.filter(Project.agency.isnot(None))
            query = query.order_by(Project.agency, desc(MisalignmentScore.score))
        elif group_by == "category":
            query = query.filter(Project.category.isnot(None))
            query = query.order_by(Project.category, desc(MisalignmentScore.score))
        elif group_by == "borough":
            query = query.filter(Project.borough.isnot(None))
            query = query.order_by(Project.borough, desc(MisalignmentScore.score))
    else:
        query = query.order_by(desc(MisalignmentScore.score))
    
    # Apply limit
    results = query.limit(limit).all()
    
    # Format response
    projects_data = []
    for score, project in results:
        projects_data.append({
            "project_id": project.project_id,
            "project_name": project.project_name,
            "agency": project.agency,
            "category": project.category,
            "borough": project.borough,
            "score": float(score.score),
            "score_components": score.score_components,
            "computed_at": score.computed_at,
            "model_version": score.model_version
        })
    
    return LeaderboardResponse(
        projects=projects_data,
        group_by=group_by,
        total=len(projects_data)
    )


@router.get("/scores/{project_id}", response_model=List[MisalignmentScoreSchema])
async def get_project_scores(
    project_id: str,
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db_session)
):
    """
    Get misalignment score history for a project.
    """
    project = db.query(Project).filter_by(project_id=project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    scores = db.query(MisalignmentScore).filter_by(
        project_id=project_id
    ).order_by(desc(MisalignmentScore.computed_at)).limit(limit).all()
    
    return [MisalignmentScoreSchema.model_validate(s) for s in scores]

