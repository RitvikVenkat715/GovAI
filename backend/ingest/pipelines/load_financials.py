"""
Pipeline to load project financials from NYC Open Data.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import pandas as pd
from datetime import datetime
from ingest.sources.socrata import socrata_get, CAPITAL_SCHEDULES_BUDGETS_ID
from app.models import ProjectFinancial, Project
from app.database import SessionLocal
from sqlalchemy.orm import Session


def load_financials_from_socrata() -> pd.DataFrame:
    """Load financial data from Socrata."""
    print(f"Loading financials from Socrata dataset {CAPITAL_SCHEDULES_BUDGETS_ID}...")
    df = socrata_get(CAPITAL_SCHEDULES_BUDGETS_ID, limit=10000)
    print(f"Loaded {len(df)} records")
    return df


def map_financials_to_schema(df: pd.DataFrame, session: Session) -> pd.DataFrame:
    """
    Map Socrata financial columns to canonical schema.
    
    For school projects dataset, extract budget information from phase data.
    """
    financial_records = []
    
    for _, row in df.iterrows():
        # Find project by source_project_id (dsf_number_s_)
        source_id = str(row.get('dsf_number_s_', ''))
        if not source_id or source_id == 'nan':
            continue
        
        # Handle multiple IDs separated by commas
        source_id = source_id.split(',')[0].strip()
        
        project = session.query(Project).filter_by(source_project_id=source_id).first()
        if not project:
            continue
        
        # Extract fiscal year from description or use current year
        fiscal_year = None
        description = str(row.get('project_description', ''))
        # Look for FY pattern (e.g., "FY25", "FY2025")
        import re
        fy_match = re.search(r'FY(\d{2,4})', description.upper())
        if fy_match:
            year_str = fy_match.group(1)
            if len(year_str) == 2:
                fiscal_year = 2000 + int(year_str)
            else:
                fiscal_year = int(year_str)
        
        # If no fiscal year found, use year from actual start date
        if not fiscal_year:
            start_date = row.get('project_phase_actual_start_date')
            if pd.notna(start_date):
                try:
                    fiscal_year = pd.to_datetime(start_date).year
                except:
                    pass
        
        # Default to current year if still no fiscal year
        if not fiscal_year:
            from datetime import datetime
            fiscal_year = datetime.now().year
        
        # Extract budget amounts
        budget_planned = None
        budget_current = None
        
        # Try to extract from budget columns
        if 'project_budget_amount' in df.columns:
            budget_str = str(row.get('project_budget_amount', ''))
            # Skip if it's not a number (might be text like "DIIR")
            try:
                budget_planned = float(budget_str)
            except:
                pass
        
        if 'final_estimate_of_actual_costs_through_end_of_phase_amount' in df.columns:
            cost_str = str(row.get('final_estimate_of_actual_costs_through_end_of_phase_amount', ''))
            try:
                budget_current = float(cost_str)
            except:
                pass
        
        if 'total_phase_actual_spending_amount' in df.columns:
            spending_str = str(row.get('total_phase_actual_spending_amount', ''))
            try:
                expenditures = float(spending_str)
            except:
                expenditures = None
        else:
            expenditures = None
        
        # Only add if we have some financial data
        if budget_planned or budget_current or expenditures:
            financial_records.append({
                'project_id': project.project_id,
                'fiscal_year': int(fiscal_year),
                'budget_planned': budget_planned,
                'budget_current': budget_current,
                'commitments_planned': None,
                'commitments_actual': None,
                'expenditures_cumulative': expenditures,
            })
    
    return pd.DataFrame(financial_records)


def save_financials_to_db(df: pd.DataFrame, session: Session):
    """Save financials to database, handling duplicates by updating existing records."""
    print(f"Saving {len(df)} financial records to database...")
    
    # Remove duplicates on (project_id, fiscal_year), keeping the last (most complete) record
    df = df.drop_duplicates(subset=['project_id', 'fiscal_year'], keep='last')
    print(f"After deduplication: {len(df)} unique records")
    
    saved = 0
    updated = 0
    errors = 0
    
    # Process in batches to avoid memory issues
    batch_size = 1000
    for i in range(0, len(df), batch_size):
        batch = df.iloc[i:i+batch_size]
        
        for _, row in batch.iterrows():
            try:
                project_id = row['project_id']
                fiscal_year = int(row['fiscal_year'])
                
                # Check if exists
                existing = session.query(ProjectFinancial).filter_by(
                    project_id=project_id,
                    fiscal_year=fiscal_year
                ).first()
                
                if existing:
                    # Update existing record (merge data)
                    for col in ['budget_planned', 'budget_current', 'commitments_planned',
                               'commitments_actual', 'expenditures_cumulative']:
                        if col in row and pd.notna(row[col]):
                            # Only update if new value is not None
                            new_val = float(row[col])
                            if new_val is not None:
                                setattr(existing, col, new_val)
                    existing.updated_at = datetime.utcnow()
                    updated += 1
                else:
                    # Create new
                    financial = ProjectFinancial(
                        project_id=project_id,
                        fiscal_year=fiscal_year,
                        budget_planned=float(row['budget_planned']) if pd.notna(row.get('budget_planned')) else None,
                        budget_current=float(row['budget_current']) if pd.notna(row.get('budget_current')) else None,
                        commitments_planned=float(row['commitments_planned']) if pd.notna(row.get('commitments_planned')) else None,
                        commitments_actual=float(row['commitments_actual']) if pd.notna(row.get('commitments_actual')) else None,
                        expenditures_cumulative=float(row['expenditures_cumulative']) if pd.notna(row.get('expenditures_cumulative')) else None,
                    )
                    session.add(financial)
                    saved += 1
                    
            except Exception as e:
                errors += 1
                if errors <= 5:  # Only print first 5 errors
                    print(f"Error processing financial record: {e}")
        
        # Commit after each batch
        try:
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"Error committing batch {i//batch_size + 1}: {e}")
            errors += len(batch)
    
    print(f"Saved: {saved}, Updated: {updated}, Errors: {errors}")


def load_financials():
    """Main function to load and save financials."""
    try:
        df = load_financials_from_socrata()
        
        if df.empty:
            print("No data retrieved from Socrata")
            return
        
        session = SessionLocal()
        try:
            mapped_df = map_financials_to_schema(df, session)
            if not mapped_df.empty:
                save_financials_to_db(mapped_df, session)
        finally:
            session.close()
            
        print("Financials loaded successfully!")
        
    except Exception as e:
        print(f"Error loading financials: {e}")
        raise


if __name__ == "__main__":
    load_financials()

