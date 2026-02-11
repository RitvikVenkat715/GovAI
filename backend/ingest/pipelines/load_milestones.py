"""
Pipeline to load project milestones from NYC Open Data.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import pandas as pd
from datetime import datetime
from ingest.sources.socrata import socrata_get, CAPITAL_SCHEDULES_BUDGETS_ID
from app.models import ProjectMilestone, Project
from app.database import SessionLocal
from sqlalchemy.orm import Session


def load_milestones_from_socrata() -> pd.DataFrame:
    """Load milestone data from Socrata."""
    print(f"Loading milestones from Socrata dataset {CAPITAL_SCHEDULES_BUDGETS_ID}...")
    df = socrata_get(CAPITAL_SCHEDULES_BUDGETS_ID, limit=10000)
    print(f"Loaded {len(df)} records")
    return df


def map_milestones_to_schema(df: pd.DataFrame, session: Session) -> pd.DataFrame:
    """Map Socrata milestone columns to canonical schema."""
    milestone_records = []
    
    # This is a placeholder - adjust based on actual Socrata schema
    for _, row in df.iterrows():
        source_id = str(row.get('project_id', row.get('id', '')))
        project = session.query(Project).filter_by(source_project_id=source_id).first()
        
        if not project:
            continue
        
        # Extract milestone information
        # Adjust based on actual data structure
        milestone_types = ['design', 'bid', 'construct', 'complete']
        
        for milestone_type in milestone_types:
            planned_col = f'{milestone_type}_planned_date'
            actual_col = f'{milestone_type}_actual_date'
            
            planned_date = row.get(planned_col, row.get(f'{milestone_type}_date_planned', None))
            actual_date = row.get(actual_col, row.get(f'{milestone_type}_date_actual', None))
            
            if planned_date or actual_date:
                milestone_records.append({
                    'project_id': project.project_id,
                    'milestone_type': milestone_type,
                    'planned_date': planned_date,
                    'actual_date': actual_date,
                    'phase': milestone_type,
                })
    
    return pd.DataFrame(milestone_records)


def save_milestones_to_db(df: pd.DataFrame, session: Session):
    """Save milestones to database."""
    print(f"Saving {len(df)} milestone records to database...")
    
    saved = 0
    errors = 0
    
    for _, row in df.iterrows():
        try:
            milestone = ProjectMilestone(
                project_id=row['project_id'],
                milestone_type=row['milestone_type'],
                planned_date=pd.to_datetime(row['planned_date']).date() if pd.notna(row.get('planned_date')) else None,
                actual_date=pd.to_datetime(row['actual_date']).date() if pd.notna(row.get('actual_date')) else None,
                phase=row.get('phase'),
            )
            session.add(milestone)
            saved += 1
                
        except Exception as e:
            print(f"Error processing milestone: {e}")
            errors += 1
    
    session.commit()
    print(f"Saved: {saved}, Errors: {errors}")


def load_milestones():
    """Main function to load and save milestones."""
    try:
        df = load_milestones_from_socrata()
        
        if df.empty:
            print("No data retrieved from Socrata")
            return
        
        session = SessionLocal()
        try:
            mapped_df = map_milestones_to_schema(df, session)
            if not mapped_df.empty:
                save_milestones_to_db(mapped_df, session)
        finally:
            session.close()
            
        print("Milestones loaded successfully!")
        
    except Exception as e:
        print(f"Error loading milestones: {e}")
        raise


if __name__ == "__main__":
    load_milestones()

