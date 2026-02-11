"""
API routes for transit metrics.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Optional, List
from datetime import date
from app.database import get_db_session
from app.models import TransitSignalDaily
from app.schemas import (
    TransitSignal as TransitSignalSchema,
    TransitMetricsResponse,
    TransitMetricsQueryParams,
)

router = APIRouter()


@router.get("/transit/metrics", response_model=TransitMetricsResponse)
async def get_transit_metrics(
    line: Optional[str] = Query(None, description="Route or line identifier"),
    start: Optional[date] = Query(None, description="Start date"),
    end: Optional[date] = Query(None, description="End date"),
    db: Session = Depends(get_db_session)
):
    """
    Get transit performance metrics.
    
    Returns metrics from GTFS-RT feeds and other transit data sources.
    """
    query = db.query(TransitSignalDaily)
    
    # Apply filters
    if line:
        query = query.filter(TransitSignalDaily.route_or_line == line)
    if start:
        query = query.filter(TransitSignalDaily.date >= start)
    if end:
        query = query.filter(TransitSignalDaily.date <= end)
    
    # Order by date descending
    metrics = query.order_by(TransitSignalDaily.date.desc()).all()
    
    return TransitMetricsResponse(
        metrics=[TransitSignalSchema.model_validate(m) for m in metrics],
        route_or_line=line,
        start_date=start,
        end_date=end
    )


@router.get("/transit/metrics/routes")
async def get_available_routes(
    db: Session = Depends(get_db_session)
):
    """
    Get list of available routes/lines with metrics.
    """
    routes = db.query(TransitSignalDaily.route_or_line).distinct().all()
    return {
        "routes": [r[0] for r in routes]
    }

