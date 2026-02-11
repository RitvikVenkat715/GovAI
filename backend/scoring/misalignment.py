"""
Misalignment scoring module v3.

Computes misalignment scores (0-100) using MULTIPLE factors:
- Schedule delays (when dates available)
- Project age / duration anomalies
- Data completeness (missing info = risk)
- Status anomalies (PNS for years, etc.)
- Budget utilization patterns
- Stall detection

NO project should score 0 unless it's clearly on-track with complete data.
"""
import sys
from pathlib import Path
import math

sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import date, datetime, timedelta
from typing import Dict, Optional, List
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from app.models import Project, ProjectFinancial, ProjectMilestone, MisalignmentScore
from app.database import SessionLocal


# Expected duration by category (in days)
EXPECTED_DURATIONS = {
    "SCA CIP": 730,
    "Fast Track Projects": 365,
    "DOE - RESOA": 365,
    "DOE - Skilled Trades": 180,
    "DIIT - RESOA": 180,
    "SCA Emergency Response": 90,
    "SCA Emergency Lighting": 180,
    "SCA IEH": 180,
    "SCA Capacity": 1095,
    "CAPITAL RECONSTRUCTION": 730,
    "CONTRACT RESURFACING": 365,
    "BUS ROUTE": 365,
    "DEP SEWER PROJECTS": 1095,
    "default": 730,
}


def get_expected_duration(project: Project) -> int:
    """Get expected duration for a project based on category."""
    category = project.category or ""
    
    if category in EXPECTED_DURATIONS:
        return EXPECTED_DURATIONS[category]
    
    for key, duration in EXPECTED_DURATIONS.items():
        if key.lower() in category.lower():
            return duration
    
    # Agency-based defaults
    if project.agency == "DOE":
        return 730
    elif project.agency == "DOT":
        return 730
    elif project.agency == "DEP":
        return 1095
    elif project.agency == "DPR":
        return 1095
    elif project.agency == "DDC":
        return 1460  # 4 years
    
    return EXPECTED_DURATIONS["default"]


def log_scale(value: float, midpoint: float = 100) -> float:
    """
    Logarithmic scaling that maps:
    - 0 -> 0
    - midpoint -> ~50
    - 2*midpoint -> ~70
    - 10*midpoint -> ~90
    """
    if value <= 0:
        return 0
    return min(100, 50 * math.log(1 + value / midpoint) / math.log(2))


def compute_delay_score(project: Project) -> tuple[float, Optional[float]]:
    """
    Compute delay-based score (0-35 points max).
    Returns (score, delay_percent or None).
    """
    today = date.today()
    delay_percent = None
    
    # Strategy 1: Both planned and actual end dates exist
    if project.end_date_planned and project.end_date_actual:
        if project.end_date_actual > project.end_date_planned:
            delay_days = (project.end_date_actual - project.end_date_planned).days
            if project.start_date_planned:
                planned_duration = max((project.end_date_planned - project.start_date_planned).days, 30)
            else:
                planned_duration = get_expected_duration(project)
            delay_percent = (delay_days / planned_duration) * 100
    
    # Strategy 2: Project is past planned end date but not complete
    elif project.end_date_planned and project.status in ["In-Progress", None, ""]:
        if today > project.end_date_planned:
            delay_days = (today - project.end_date_planned).days
            if project.start_date_planned:
                planned_duration = max((project.end_date_planned - project.start_date_planned).days, 30)
            else:
                planned_duration = get_expected_duration(project)
            delay_percent = (delay_days / planned_duration) * 100
    
    # Strategy 3: In-Progress with actual start but running too long
    elif project.status == "In-Progress" and project.start_date_actual and not project.end_date_planned:
        actual_duration = (today - project.start_date_actual).days
        expected = get_expected_duration(project)
        if actual_duration > expected:
            delay_percent = ((actual_duration - expected) / expected) * 100
    
    # Calculate score from delay percent
    if delay_percent is not None and delay_percent > 0:
        # Max 35 points for delay
        # 50% delay -> ~12, 100% -> ~17, 200% -> ~23, 500% -> ~30, 1000% -> ~35
        score = min(35, log_scale(delay_percent, 100) * 0.35)
        return score, delay_percent
    
    return 0, delay_percent


def compute_age_risk_score(project: Project) -> tuple[float, Optional[int]]:
    """
    Compute age-based risk (0-20 points max).
    
    Flags projects that:
    - Have been running much longer than typical for their category
    - Are PNS (Planned Not Started) for years
    - Have no clear timeline
    """
    today = date.today()
    project_age_days = None
    score = 0
    
    # Calculate project age
    if project.start_date_actual:
        project_age_days = (today - project.start_date_actual).days
    elif project.start_date_planned:
        project_age_days = (today - project.start_date_planned).days
    elif project.created_at:
        if isinstance(project.created_at, datetime):
            project_age_days = (today - project.created_at.date()).days
        else:
            project_age_days = (today - project.created_at).days
    
    if project_age_days is None:
        return 0, None
    
    expected_duration = get_expected_duration(project)
    
    # PNS projects that should have started by now
    if project.status == "PNS" and project_age_days > 365:
        # PNS for over a year is concerning
        years_waiting = project_age_days / 365
        score = min(15, years_waiting * 3)  # 3 points per year, max 15
    
    # In-Progress projects running too long (even without end dates)
    elif project.status == "In-Progress":
        if project_age_days > expected_duration * 2:
            # Running 2x longer than expected
            overage_ratio = project_age_days / expected_duration
            score = min(20, (overage_ratio - 1) * 5)  # 5 points per multiple over expected
    
    # Any project that's been around forever
    elif project_age_days > 365 * 5:  # 5+ years old
        score = min(10, (project_age_days / 365 - 4) * 2)
    
    return round(score, 2), project_age_days


def compute_data_completeness_score(project: Project) -> tuple[float, Dict]:
    """
    Compute data completeness risk (0-15 points max).
    
    Missing data = less transparency = higher risk.
    """
    missing = []
    score = 0
    
    # Critical fields
    if not project.start_date_planned and not project.start_date_actual:
        missing.append("start_date")
        score += 4
    
    if not project.end_date_planned:
        missing.append("end_date_planned")
        score += 4
    
    # Important fields
    if not project.description or len(project.description) < 10:
        missing.append("description")
        score += 2
    
    if not project.borough or project.borough in ["Unknown", ""]:
        missing.append("borough")
        score += 1
    
    if not project.category or project.category in ["Unknown", ""]:
        missing.append("category")
        score += 1
    
    if not project.lat or not project.lon:
        missing.append("location")
        score += 1
    
    # Status should be meaningful
    if not project.status or project.status in ["Unknown", ""]:
        missing.append("status")
        score += 2
    
    return min(15, score), {"missing_fields": missing, "missing_count": len(missing)}


def compute_status_anomaly_score(project: Project) -> tuple[float, Optional[str]]:
    """
    Compute status anomaly score (0-15 points max).
    
    Flags suspicious patterns:
    - In-Progress for 10+ years
    - Complete but missing end date
    - Status doesn't match dates
    """
    today = date.today()
    anomaly = None
    score = 0
    
    # In-Progress for extremely long time
    if project.status == "In-Progress" and project.start_date_actual:
        years_in_progress = (today - project.start_date_actual).days / 365
        if years_in_progress > 10:
            anomaly = f"in_progress_{int(years_in_progress)}_years"
            score = min(15, years_in_progress - 5)  # 1 point per year over 5
        elif years_in_progress > 5:
            anomaly = f"in_progress_{int(years_in_progress)}_years"
            score = min(10, (years_in_progress - 3) * 2)
    
    # Complete but no actual end date
    elif project.status == "Complete" and not project.end_date_actual:
        anomaly = "complete_no_end_date"
        score = 5
    
    # Planned start is in the distant past but still PNS
    elif project.status == "PNS" and project.start_date_planned:
        if project.start_date_planned < today - timedelta(days=365*2):
            years_overdue = (today - project.start_date_planned).days / 365
            anomaly = f"pns_overdue_{int(years_overdue)}_years"
            score = min(12, years_overdue * 3)
    
    return round(score, 2), anomaly


def compute_budget_score(project: Project, session: Session) -> tuple[float, Optional[float], Optional[float]]:
    """
    Compute budget-based score (0-15 points max).
    
    Analyzes:
    - Cost growth (current vs planned budget)
    - Spending anomalies (too fast or too slow)
    """
    latest_financial = session.query(ProjectFinancial).filter_by(
        project_id=project.project_id
    ).order_by(desc(ProjectFinancial.fiscal_year)).first()
    
    if not latest_financial:
        return 0, None, None
    
    cost_growth = None
    spend_ratio = None
    score = 0
    
    # Cost growth
    if latest_financial.budget_planned and float(latest_financial.budget_planned) > 0:
        planned = float(latest_financial.budget_planned)
        current = float(latest_financial.budget_current or planned)
        
        if current > planned:
            cost_growth = ((current - planned) / planned) * 100
            # Max 10 points for cost growth
            # 25% -> 3, 50% -> 5, 100% -> 7, 200% -> 9
            score += min(10, log_scale(cost_growth, 50) * 0.1)
    
    # Spending velocity analysis
    if latest_financial.budget_current and latest_financial.expenditures_cumulative:
        budget = float(latest_financial.budget_current)
        spent = float(latest_financial.expenditures_cumulative)
        
        if budget > 0:
            spend_ratio = (spent / budget) * 100
            
            # Underspending on old projects = potential stall
            if project.status == "In-Progress" and spend_ratio < 20:
                if project.start_date_actual:
                    age_years = (date.today() - project.start_date_actual).days / 365
                    if age_years > 2:
                        score += min(5, age_years - 1)  # Underspending on old projects
    
    return round(score, 2), cost_growth, spend_ratio


def compute_misalignment_score(project: Project, session: Session, model_version: str = "v3") -> Dict:
    """
    Compute comprehensive misalignment score (0-100).
    
    Components (max 100 total):
    - Delay Score: 0-35 points (schedule delays)
    - Age Risk: 0-20 points (running too long)
    - Data Completeness: 0-15 points (missing transparency)
    - Status Anomaly: 0-15 points (suspicious patterns)
    - Budget Issues: 0-15 points (cost growth, spend anomalies)
    
    A project scores > 0 unless it has complete data AND is on-track.
    """
    # Compute all components
    delay_score, delay_percent = compute_delay_score(project)
    age_score, project_age = compute_age_risk_score(project)
    completeness_score, completeness_info = compute_data_completeness_score(project)
    anomaly_score, anomaly_type = compute_status_anomaly_score(project)
    budget_score, cost_growth, spend_ratio = compute_budget_score(project, session)
    
    # Total score
    total = delay_score + age_score + completeness_score + anomaly_score + budget_score
    total = round(max(0, min(100, total)), 1)
    
    # Build components dict
    components = {
        # Raw metrics
        "delay_percent": round(delay_percent, 1) if delay_percent else None,
        "cost_growth_percent": round(cost_growth, 1) if cost_growth else None,
        "project_age_days": project_age,
        "spend_ratio": round(spend_ratio, 1) if spend_ratio else None,
        "status_anomaly": anomaly_type,
        "missing_fields": completeness_info.get("missing_count", 0),
        
        # Component scores
        "delay_score": round(delay_score, 2),
        "age_risk_score": round(age_score, 2),
        "completeness_score": round(completeness_score, 2),
        "anomaly_score": round(anomaly_score, 2),
        "budget_score": round(budget_score, 2),
    }
    
    return {
        "score": total,
        "score_components": components,
        "model_version": model_version,
    }


def compute_and_save_score(project_id: str, session: Session, model_version: str = "v3") -> MisalignmentScore:
    """Compute and save misalignment score."""
    project = session.query(Project).filter_by(project_id=project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found")
    
    score_data = compute_misalignment_score(project, session, model_version)
    
    # Update or create score
    existing = session.query(MisalignmentScore).filter_by(
        project_id=project_id,
        model_version=model_version
    ).first()
    
    if existing:
        existing.score = score_data["score"]
        existing.score_components = score_data["score_components"]
        existing.computed_at = datetime.utcnow()
        session.commit()
        session.refresh(existing)
        return existing
    
    new_score = MisalignmentScore(
        project_id=project_id,
        score=score_data["score"],
        score_components=score_data["score_components"],
        model_version=model_version,
        computed_at=datetime.utcnow()
    )
    session.add(new_score)
    session.commit()
    session.refresh(new_score)
    return new_score


def compute_all_scores(session: Session, model_version: str = "v3", limit: Optional[int] = None):
    """Compute scores for all projects."""
    query = session.query(Project)
    if limit:
        query = query.limit(limit)
    
    projects = query.all()
    total = len(projects)
    print(f"Computing scores for {total} projects with model {model_version}...")
    
    computed = 0
    score_buckets = {
        "0": 0,
        "1-10": 0,
        "10-20": 0,
        "20-35": 0,
        "35-50": 0,
        "50+": 0
    }
    
    component_stats = {
        "delay": 0,
        "age_risk": 0,
        "completeness": 0,
        "anomaly": 0,
        "budget": 0
    }
    
    for i, project in enumerate(projects, 1):
        try:
            score = compute_and_save_score(project.project_id, session, model_version)
            computed += 1
            
            s = float(score.score)
            if s == 0:
                score_buckets["0"] += 1
            elif s < 10:
                score_buckets["1-10"] += 1
            elif s < 20:
                score_buckets["10-20"] += 1
            elif s < 35:
                score_buckets["20-35"] += 1
            elif s < 50:
                score_buckets["35-50"] += 1
            else:
                score_buckets["50+"] += 1
            
            # Track which components contributed
            comp = score.score_components
            if comp.get("delay_score", 0) > 0:
                component_stats["delay"] += 1
            if comp.get("age_risk_score", 0) > 0:
                component_stats["age_risk"] += 1
            if comp.get("completeness_score", 0) > 0:
                component_stats["completeness"] += 1
            if comp.get("anomaly_score", 0) > 0:
                component_stats["anomaly"] += 1
            if comp.get("budget_score", 0) > 0:
                component_stats["budget"] += 1
                
            if i % 1000 == 0:
                print(f"Processed {i}/{total}...")
                session.commit()
        except Exception as e:
            print(f"Error: {project.project_id}: {e}")
    
    session.commit()
    
    print(f"\n✅ Completed: {computed} scores computed")
    print("\n📊 Score Distribution:")
    for bucket, count in score_buckets.items():
        pct = (count / computed * 100) if computed > 0 else 0
        bar = "█" * int(pct / 2)
        print(f"  {bucket:>8}: {count:>5} ({pct:>5.1f}%) {bar}")
    
    print("\n🔍 Component Contributions:")
    for comp, count in component_stats.items():
        pct = (count / computed * 100) if computed > 0 else 0
        print(f"  {comp:>15}: {count:>5} ({pct:>5.1f}%)")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true", help="Compute all scores")
    parser.add_argument("--limit", type=int, help="Limit number of projects")
    parser.add_argument("--model-version", default="v3", help="Model version")
    parser.add_argument("--test", action="store_true", help="Test on a few projects")
    
    args = parser.parse_args()
    
    session = SessionLocal()
    try:
        if args.test:
            # Test on 5 random projects
            projects = session.query(Project).limit(5).all()
            for p in projects:
                result = compute_misalignment_score(p, session, args.model_version)
                print(f"\n{p.project_name[:50]}")
                print(f"  Agency: {p.agency}, Status: {p.status}")
                print(f"  Score: {result['score']}")
                for k, v in result['score_components'].items():
                    if v:
                        print(f"    {k}: {v}")
        elif args.all:
            compute_all_scores(session, args.model_version, args.limit)
    finally:
        session.close()
