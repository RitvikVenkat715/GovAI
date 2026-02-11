#!/usr/bin/env python3
"""
Helper script to run all data ingestion pipelines.
"""
import sys
from pathlib import Path

# Add backend to path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

from ingest.pipelines.load_projects import load_capital_projects
from ingest.pipelines.load_financials import load_financials
from ingest.pipelines.load_milestones import load_milestones
from scoring.misalignment import compute_all_scores
from app.database import SessionLocal

def main():
    """Run all ingestion pipelines in sequence."""
    print("=" * 60)
    print("NYC Misalignment MVP - Data Ingestion")
    print("=" * 60)
    
    try:
        # Step 1: Load projects
        print("\n[1/4] Loading capital projects...")
        load_capital_projects()
        
        # Step 2: Load financials
        print("\n[2/4] Loading project financials...")
        load_financials()
        
        # Step 3: Load milestones
        print("\n[3/4] Loading project milestones...")
        load_milestones()
        
        # Step 4: Compute scores
        print("\n[4/4] Computing misalignment scores...")
        session = SessionLocal()
        try:
            compute_all_scores(session, model_version="v0")
        finally:
            session.close()
        
        print("\n" + "=" * 60)
        print("Ingestion complete!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\nError during ingestion: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

