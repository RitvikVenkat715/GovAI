"""
Pipeline to load capital projects from NYC Open Data.

Maps raw data from Socrata to the canonical projects schema.
"""
import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import pandas as pd
from datetime import datetime
from ingest.sources.socrata import socrata_get, CAPITAL_SCHEDULES_BUDGETS_ID

# DOT Street & Highway Capital Projects Dataset
DOT_STREET_HIGHWAY_ID = 'jvk9-k4re'

# Capital Projects Database (CPDB) - comprehensive multi-agency dataset from OMB
CPDB_PROJECTS_ID = 'fi59-268w'

# Active Projects Under Construction (SCA) - has lat/lon
ACTIVE_CONSTRUCTION_ID = '8586-3zfm'
from app.models import Project
from app.database import SessionLocal
from sqlalchemy.orm import Session


def normalize_project_id(source: str, source_id: str) -> str:
    """Create canonical project_id from source and source_id."""
    return f"{source}::{source_id}"


def load_capital_projects_from_socrata() -> pd.DataFrame:
    """
    Load capital projects from NYC Open Data (Socrata).
    Currently loads DOE school projects.

    Returns:
        DataFrame with capital project data
    """
    print(f"Loading capital projects from Socrata dataset {CAPITAL_SCHEDULES_BUDGETS_ID}...")
    df = socrata_get(CAPITAL_SCHEDULES_BUDGETS_ID, limit=10000)
    print(f"Loaded {len(df)} records")
    return df


def load_dot_projects_from_socrata() -> pd.DataFrame:
    """
    Load DOT/street capital projects from NYC Open Data (Socrata).
    Includes DOT, DEP, DPR, DDC, HPD, EDC projects.

    Returns:
        DataFrame with capital project data
    """
    print(f"Loading DOT/street capital projects from Socrata dataset {DOT_STREET_HIGHWAY_ID}...")
    df = socrata_get(DOT_STREET_HIGHWAY_ID, limit=20000)
    print(f"Loaded {len(df)} records")
    return df


def map_socrata_to_schema(df: pd.DataFrame) -> pd.DataFrame:
    """
    Map Socrata columns to canonical project schema.
    
    This dataset (2xh6-psuq) appears to be school capital projects.
    Maps school-specific columns to our general schema.
    """
    mapped_df = pd.DataFrame()
    
    # Map based on actual column names from the dataset
    # Project identification
    # Handle cases where dsf_number_s_ might have multiple IDs separated by commas
    if 'dsf_number_s_' in df.columns:
        # Take first ID if multiple are present
        mapped_df['source_project_id'] = df['dsf_number_s_'].astype(str).str.split(',').str[0].str.strip()
    else:
        mapped_df['source_project_id'] = df.index.astype(str)
    
    # Project name - use school name or description
    if 'project_school_name' in df.columns:
        mapped_df['project_name'] = df['project_school_name'].fillna('Unknown School Project')
    elif 'project_description' in df.columns:
        mapped_df['project_name'] = df['project_description'].fillna('Unknown Project')
    else:
        mapped_df['project_name'] = 'Unknown Project'
    
    # Agency - this is school projects, so likely DOE
    mapped_df['agency'] = 'DOE'  # Department of Education
    
    # Category - use project_type_
    if 'project_type_' in df.columns:
        mapped_df['category'] = df['project_type_']
    else:
        mapped_df['category'] = 'School Capital Project'
    
    # Description
    if 'project_description' in df.columns:
        mapped_df['description'] = df['project_description']
    
    # Borough - derive from geographic district or school name
    if 'project_geographic_district_' in df.columns:
        # Geographic districts: 1-12 = Manhattan, 13-18 = Bronx, 19-32 = Brooklyn, 33-36 = Queens, 37 = Staten Island
        def get_borough_from_district(district):
            if pd.isna(district):
                return None
            try:
                dist = int(float(district))
                if 1 <= dist <= 12:
                    return 'Manhattan'
                elif 13 <= dist <= 18:
                    return 'Bronx'
                elif 19 <= dist <= 32:
                    return 'Brooklyn'
                elif 33 <= dist <= 36:
                    return 'Queens'
                elif dist == 37:
                    return 'Staten Island'
            except:
                pass
            return None
        
        mapped_df['borough'] = df['project_geographic_district_'].apply(get_borough_from_district)
    elif 'project_school_name' in df.columns:
        # Try to extract borough from school name
        def extract_borough(name):
            if pd.isna(name):
                return None
            name_str = str(name).upper()
            if 'BROOKLYN' in name_str or 'BK' in name_str:
                return 'Brooklyn'
            elif 'MANHATTAN' in name_str or 'NYC' in name_str:
                return 'Manhattan'
            elif 'QUEENS' in name_str:
                return 'Queens'
            elif 'BRONX' in name_str:
                return 'Bronx'
            elif 'STATEN' in name_str or 'SI' in name_str:
                return 'Staten Island'
            return None
        mapped_df['borough'] = df['project_school_name'].apply(extract_borough)
    
    # Community district
    if 'project_geographic_district_' in df.columns:
        mapped_df['community_district'] = df['project_geographic_district_'].astype(str)
    
    # Dates
    # For school projects, we use phase dates as project dates
    if 'project_phase_actual_start_date' in df.columns:
        mapped_df['start_date_actual'] = pd.to_datetime(df['project_phase_actual_start_date'], errors='coerce')
        # Use actual start as planned start if no planned date exists
        mapped_df['start_date_planned'] = pd.to_datetime(df['project_phase_actual_start_date'], errors='coerce')
    if 'project_phase_planned_end_date' in df.columns:
        mapped_df['end_date_planned'] = pd.to_datetime(df['project_phase_planned_end_date'], errors='coerce')
    if 'project_phase_actual_end_date' in df.columns:
        mapped_df['end_date_actual'] = pd.to_datetime(df['project_phase_actual_end_date'], errors='coerce')
    
    # Status
    if 'project_status_name' in df.columns:
        mapped_df['status'] = df['project_status_name']
    elif 'project_phase_name' in df.columns:
        mapped_df['status'] = df['project_phase_name']
    
    # Set source
    mapped_df['source'] = 'nyc_open_data'
    
    # Create canonical project_id
    mapped_df['project_id'] = mapped_df.apply(
        lambda row: normalize_project_id(row['source'], str(row['source_project_id'])),
        axis=1
    )
    
    return mapped_df


def truncate_field(value, max_length=450):
    """Truncate a string field to max_length."""
    if pd.isna(value):
        return None
    s = str(value)
    if len(s) > max_length:
        return s[:max_length-3] + '...'
    return s


def map_cpdb_to_schema(df: pd.DataFrame) -> pd.DataFrame:
    """
    Map Capital Projects Database (CPDB) to canonical project schema.
    
    Dataset: fi59-268w - Comprehensive multi-agency capital projects from OMB.
    Contains projects from DDC, DPR, HPD, DOT, DEP, DCAS, CUNY, FDNY, NYPD, etc.
    """
    mapped_df = pd.DataFrame()
    
    # Project identification
    if 'maprojid' in df.columns:
        mapped_df['source_project_id'] = df['maprojid'].astype(str)
    elif 'projectid' in df.columns:
        mapped_df['source_project_id'] = df['projectid'].astype(str)
    else:
        mapped_df['source_project_id'] = df.index.astype(str)
    
    # Project name from description (truncate to fit DB)
    if 'description' in df.columns:
        mapped_df['project_name'] = df['description'].apply(lambda x: truncate_field(x, 250)).fillna('Unknown Project')
    else:
        mapped_df['project_name'] = 'Unknown Project'
    
    # Agency - use acronym
    if 'magencyacro' in df.columns:
        mapped_df['agency'] = df['magencyacro'].fillna('Unknown')
    elif 'magencyname' in df.columns:
        # Extract acronym from name
        mapped_df['agency'] = df['magencyname'].str.extract(r'^(\w+)')[0].fillna('Unknown')
    else:
        mapped_df['agency'] = 'Unknown'
    
    # Full agency name as category (truncate)
    if 'magencyname' in df.columns:
        mapped_df['category'] = df['magencyname'].apply(lambda x: truncate_field(x, 100))
    else:
        mapped_df['category'] = 'Capital Project'
    
    # Description (truncate to fit DB)
    mapped_df['description'] = mapped_df['project_name'].apply(lambda x: truncate_field(x, 450))
    
    # Dates
    if 'mindate' in df.columns:
        mapped_df['start_date_planned'] = pd.to_datetime(df['mindate'], errors='coerce')
    if 'maxdate' in df.columns:
        mapped_df['end_date_planned'] = pd.to_datetime(df['maxdate'], errors='coerce')
    
    # Budget info for description enrichment
    budget_cols = []
    if 'totalplannedcommit' in df.columns:
        budget_cols.append(('Planned', df['totalplannedcommit']))
    if 'commit_total' in df.columns:
        budget_cols.append(('Committed', df['commit_total']))
    if 'spent_total' in df.columns:
        budget_cols.append(('Spent', df['spent_total']))
    
    # Status based on spending vs commitment
    def infer_status(row):
        spent = float(row.get('spent_total', 0) or 0)
        commit = float(row.get('commit_total', 0) or 0)
        planned = float(row.get('totalplannedcommit', 0) or 0)
        
        if spent > 0 and commit > 0:
            if spent >= commit * 0.95:
                return 'Complete'
            return 'In-Progress'
        elif commit > 0:
            return 'In-Progress'
        elif planned > 0:
            return 'PNS'  # Planned Not Started
        return 'Unknown'
    
    mapped_df['status'] = df.apply(infer_status, axis=1)
    
    # Set source
    mapped_df['source'] = 'cpdb'
    
    # Create canonical project_id
    mapped_df['project_id'] = mapped_df.apply(
        lambda row: normalize_project_id(row['source'], str(row['source_project_id'])),
        axis=1
    )
    
    return mapped_df


def map_active_construction_to_schema(df: pd.DataFrame) -> pd.DataFrame:
    """
    Map Active Projects Under Construction to canonical project schema.
    
    Dataset: 8586-3zfm - SCA projects with lat/lon coordinates.
    """
    mapped_df = pd.DataFrame()
    
    # Project identification
    if 'buildingid' in df.columns:
        mapped_df['source_project_id'] = df['buildingid'].astype(str)
    else:
        mapped_df['source_project_id'] = df.index.astype(str)
    
    # Project name
    if 'name' in df.columns:
        mapped_df['project_name'] = df['name'].fillna('Unknown Project')
    else:
        mapped_df['project_name'] = 'Unknown Project'
    
    # Agency - these are SCA projects
    mapped_df['agency'] = 'SCA'
    
    # Category from construction type
    if 'consttype' in df.columns:
        mapped_df['category'] = 'SCA ' + df['consttype'].fillna('Construction')
    else:
        mapped_df['category'] = 'SCA Construction'
    
    # Description
    if 'projdesc' in df.columns:
        mapped_df['description'] = df['projdesc']
    else:
        mapped_df['description'] = mapped_df['project_name']
    
    # Borough
    if 'borough' in df.columns:
        mapped_df['borough'] = df['borough'].str.title()
    elif 'boro' in df.columns:
        boro_map = {'M': 'Manhattan', 'K': 'Brooklyn', 'Q': 'Queens', 'X': 'Bronx', 'R': 'Staten Island'}
        mapped_df['borough'] = df['boro'].map(boro_map)
    
    # Community district
    if 'geo_dist' in df.columns:
        mapped_df['community_district'] = df['geo_dist'].astype(str)
    
    # Lat/Lon - THIS IS THE KEY DATA!
    if 'latitude' in df.columns:
        mapped_df['lat'] = pd.to_numeric(df['latitude'], errors='coerce')
    if 'longitude' in df.columns:
        mapped_df['lon'] = pd.to_numeric(df['longitude'], errors='coerce')
    
    # Status - all are under construction
    mapped_df['status'] = 'In-Progress'
    
    # Set source
    mapped_df['source'] = 'sca_active'
    
    # Create canonical project_id
    mapped_df['project_id'] = mapped_df.apply(
        lambda row: normalize_project_id(row['source'], str(row['source_project_id'])),
        axis=1
    )
    
    return mapped_df


def map_dot_to_schema(df: pd.DataFrame) -> pd.DataFrame:
    """
    Map DOT/street capital projects dataset columns to canonical project schema.
    
    Dataset: Street and Highway Capital Reconstruction Projects (jvk9-k4re)
    Contains projects from DOT, DEP, DPR, DDC, HPD, EDC.
    """
    mapped_df = pd.DataFrame()
    
    # Project identification
    if 'fmsid' in df.columns:
        mapped_df['source_project_id'] = df['fmsid'].astype(str)
    elif 'projectid' in df.columns:
        mapped_df['source_project_id'] = df['projectid'].astype(str)
    else:
        mapped_df['source_project_id'] = df.index.astype(str)
    
    # Project name
    if 'projtitle' in df.columns:
        mapped_df['project_name'] = df['projtitle'].fillna('Unknown Project')
    else:
        mapped_df['project_name'] = 'Unknown Project'
    
    # Agency - use leadagency
    if 'leadagency' in df.columns:
        mapped_df['agency'] = df['leadagency'].fillna('Unknown')
    else:
        mapped_df['agency'] = 'Unknown'
    
    # Category - use project type
    if 'projectt_1' in df.columns:
        mapped_df['category'] = df['projectt_1']
    elif 'projecttyp' in df.columns:
        mapped_df['category'] = df['projecttyp']
    else:
        mapped_df['category'] = 'Capital Project'
    
    # Description - combine project description fields
    desc_parts = []
    if 'projectdes' in df.columns:
        desc_parts.append(df['projectdes'].fillna(''))
    if 'safetyscop' in df.columns:
        desc_parts.append(df['safetyscop'].fillna(''))
    if 'otherscope' in df.columns:
        desc_parts.append(df['otherscope'].fillna(''))
    
    if desc_parts:
        mapped_df['description'] = desc_parts[0]
        for part in desc_parts[1:]:
            mapped_df['description'] = mapped_df['description'] + ' / ' + part
        mapped_df['description'] = mapped_df['description'].str.strip(' / ')
    else:
        mapped_df['description'] = mapped_df['project_name']
    
    # Borough
    if 'boroughnam' in df.columns:
        mapped_df['borough'] = df['boroughnam'].str.title()
    
    # Community district - extract from oftcode if available
    # oftcode format: borough(1) + community_district(2) + ...
    if 'oftcode' in df.columns:
        def extract_district(code):
            if pd.isna(code):
                return None
            try:
                code_str = str(int(float(code)))
                if len(code_str) >= 3:
                    return code_str[1:3]  # Extract community district
            except:
                pass
            return None
        mapped_df['community_district'] = df['oftcode'].apply(extract_district)
    
    # Dates - DOT dataset has limited date info
    # designfy appears to be fiscal year (0 means not set)
    if 'designfy' in df.columns:
        def parse_design_fy(fy):
            if pd.isna(fy) or fy == 0:
                return None
            try:
                # Assume fiscal year, convert to calendar year start date
                return pd.to_datetime(f'{int(fy)}-07-01', errors='coerce')
            except:
                return None
        mapped_df['start_date_planned'] = df['designfy'].apply(parse_design_fy)
    
    if 'designstar' in df.columns:
        mapped_df['start_date_actual'] = pd.to_datetime(df['designstar'], errors='coerce')
    
    if 'construc_2' in df.columns:
        mapped_df['end_date_actual'] = pd.to_datetime(df['construc_2'], errors='coerce')
    
    # Status
    if 'projectsta' in df.columns:
        # Normalize status values
        status_map = {
            'Completed Project': 'Complete',
            'Final Completion': 'Complete',
            'Substantial Completion': 'Complete',
            'In Progress': 'In-Progress',
            'Active': 'In-Progress',
        }
        mapped_df['status'] = df['projectsta'].replace(status_map).fillna(df['projectsta'])
    else:
        mapped_df['status'] = 'Unknown'
    
    # Set source
    mapped_df['source'] = 'nyc_open_data_dot'
    
    # Create canonical project_id
    mapped_df['project_id'] = mapped_df.apply(
        lambda row: normalize_project_id(row['source'], str(row['source_project_id'])),
        axis=1
    )
    
    return mapped_df


def save_projects_to_db(df: pd.DataFrame, session: Session):
    """
    Save projects to database, handling duplicates.

    Args:
        df: DataFrame with normalized project data
        session: SQLAlchemy session
    """
    print(f"Saving {len(df)} projects to database...")
    
    saved = 0
    updated = 0
    errors = 0
    skipped = 0
    
    # Remove duplicates by project_id, keeping the first occurrence
    df_unique = df.drop_duplicates(subset=['project_id'], keep='first')
    if len(df_unique) < len(df):
        print(f"Removed {len(df) - len(df_unique)} duplicate project_ids")
    
    for _, row in df_unique.iterrows():
        try:
            project_id = row['project_id']
            
            # Check if project exists
            existing = session.query(Project).filter_by(project_id=project_id).first()
            
            if existing:
                # Update existing project
                for col in ['project_name', 'agency', 'description', 'category', 'borough',
                           'community_district', 'lat', 'lon', 'start_date_planned',
                           'end_date_planned', 'start_date_actual', 'end_date_actual', 'status']:
                    if col in row and pd.notna(row[col]):
                        setattr(existing, col, row[col])
                existing.updated_at = datetime.utcnow()
                updated += 1
            else:
                # Create new project
                try:
                    project = Project(
                        project_id=project_id,
                        source_project_id=str(row.get('source_project_id', '')),
                        source=row.get('source', 'nyc_open_data'),
                        agency=row.get('agency'),
                        project_name=row.get('project_name', 'Unknown Project'),
                        description=row.get('description'),
                        category=row.get('category'),
                        borough=row.get('borough'),
                        community_district=str(row.get('community_district', '')) if pd.notna(row.get('community_district')) else None,
                        lat=float(row['lat']) if pd.notna(row.get('lat')) else None,
                        lon=float(row['lon']) if pd.notna(row.get('lon')) else None,
                        start_date_planned=pd.to_datetime(row['start_date_planned']).date() if pd.notna(row.get('start_date_planned')) else None,
                        end_date_planned=pd.to_datetime(row['end_date_planned']).date() if pd.notna(row.get('end_date_planned')) else None,
                        start_date_actual=pd.to_datetime(row['start_date_actual']).date() if pd.notna(row.get('start_date_actual')) else None,
                        end_date_actual=pd.to_datetime(row['end_date_actual']).date() if pd.notna(row.get('end_date_actual')) else None,
                        status=row.get('status'),
                    )
                    session.add(project)
                    saved += 1
                except Exception as e:
                    # If it's a duplicate key error, skip it
                    if 'duplicate' in str(e).lower() or 'unique' in str(e).lower():
                        skipped += 1
                    else:
                        raise
                
        except Exception as e:
            print(f"Error processing project {row.get('project_id', 'unknown')}: {e}")
            errors += 1
            # Commit periodically to avoid transaction issues
            if errors % 100 == 0:
                session.rollback()
    
    try:
        session.commit()
        print(f"Saved: {saved}, Updated: {updated}, Skipped: {skipped}, Errors: {errors}")
    except Exception as e:
        session.rollback()
        print(f"Error committing: {e}")
        raise


def load_capital_projects():
    """
    Main function to load and save capital projects from multiple sources.
    Loads from: DOE, DOT/Street, CPDB (multi-agency), and Active Construction.
    """
    session = SessionLocal()
    try:
        # Load DOE school projects
        print("\n=== Loading DOE School Projects ===")
        df_doe = load_capital_projects_from_socrata()
        if not df_doe.empty:
            mapped_doe = map_socrata_to_schema(df_doe)
            save_projects_to_db(mapped_doe, session)
            print(f"✅ Loaded {len(mapped_doe)} DOE projects")
        else:
            print("⚠️  No DOE data retrieved")
        
        # Load DOT/street projects (includes DOT, DEP, DPR, DDC, HPD, EDC)
        print("\n=== Loading DOT/Street Capital Projects ===")
        df_dot = load_dot_projects_from_socrata()
        if not df_dot.empty:
            mapped_dot = map_dot_to_schema(df_dot)
            save_projects_to_db(mapped_dot, session)
            print(f"✅ Loaded {len(mapped_dot)} DOT/street projects")
        else:
            print("⚠️  No DOT/street data retrieved")
        
        # Load CPDB - Capital Projects Database (multi-agency)
        print("\n=== Loading Capital Projects Database (CPDB) ===")
        print("This includes: DDC, DPR, HPD, DOT, DEP, DCAS, CUNY, FDNY, NYPD, etc.")
        df_cpdb = socrata_get(CPDB_PROJECTS_ID, limit=50000)
        if not df_cpdb.empty:
            mapped_cpdb = map_cpdb_to_schema(df_cpdb)
            save_projects_to_db(mapped_cpdb, session)
            print(f"✅ Loaded {len(mapped_cpdb)} CPDB multi-agency projects")
        else:
            print("⚠️  No CPDB data retrieved")
        
        # Load Active Construction projects (has lat/lon!)
        print("\n=== Loading Active Construction Projects (with coordinates) ===")
        df_active = socrata_get(ACTIVE_CONSTRUCTION_ID, limit=5000)
        if not df_active.empty:
            mapped_active = map_active_construction_to_schema(df_active)
            save_projects_to_db(mapped_active, session)
            print(f"✅ Loaded {len(mapped_active)} active construction projects with coordinates")
        else:
            print("⚠️  No active construction data retrieved")
        
        print("\n" + "="*50)
        print("✅ All capital projects loaded successfully!")
        print("="*50)
        
    except Exception as e:
        print(f"Error loading capital projects: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    load_capital_projects()

