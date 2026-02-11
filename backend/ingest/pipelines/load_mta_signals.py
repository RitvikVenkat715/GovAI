"""
Pipeline to load MTA transit signals from GTFS-RT feeds.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import os
import pandas as pd
from datetime import datetime, date
from ingest.sources.mta_gtfsrt import (
    fetch_gtfsrt, parse_gtfsrt_feed, compute_headway_metrics,
    MTA_SUBWAY_FEEDS
)
from app.models import TransitSignalDaily
from app.database import SessionLocal
from sqlalchemy.orm import Session


def load_transit_signals(route_ids: list = None) -> pd.DataFrame:
    """
    Load transit signals from MTA GTFS-RT feeds.
    
    Args:
        route_ids: List of route IDs to fetch (e.g., ['1', '2', 'A']). 
                   If None, fetches all available routes.
    """
    # MTA feeds are now open access - no API key required
    api_key = os.getenv("MTA_API_KEY")  # Optional, for backwards compatibility
    
    if route_ids is None:
        route_ids = list(MTA_SUBWAY_FEEDS.keys())
    
    signals = []
    today = date.today()
    
    for route_id in route_ids:
        if route_id not in MTA_SUBWAY_FEEDS:
            continue
        
        try:
            feed_url = MTA_SUBWAY_FEEDS[route_id]
            feed_bytes = fetch_gtfsrt(feed_url, api_key)
            parsed = parse_gtfsrt_feed(feed_bytes)
            
            if parsed:
                # Extract trip updates for this route
                trip_updates = [
                    e for e in parsed['entities']
                    if 'trip_update' in e and e.get('trip_update', {}).get('trip', {}).get('route_id') == route_id
                ]
                
                # Compute metrics
                metrics = compute_headway_metrics(trip_updates, route_id)
                
                # Store metrics
                if metrics.get('headway_cv') is not None:
                    signals.append({
                        'date': today,
                        'route_or_line': route_id,
                        'metric_name': 'headway_cv',
                        'metric_value': metrics['headway_cv'],
                        'source': 'mta_gtfsrt',
                    })
                
                if metrics.get('mean_delay') is not None:
                    signals.append({
                        'date': today,
                        'route_or_line': route_id,
                        'metric_name': 'mean_delay',
                        'metric_value': metrics['mean_delay'],
                        'source': 'mta_gtfsrt',
                    })
        
        except Exception as e:
            print(f"Error fetching data for route {route_id}: {e}")
            continue
    
    return pd.DataFrame(signals)


def save_transit_signals_to_db(df: pd.DataFrame, session: Session):
    """Save transit signals to database."""
    if df.empty:
        print("No transit signals to save")
        return
    
    print(f"Saving {len(df)} transit signal records to database...")
    
    saved = 0
    errors = 0
    
    for _, row in df.iterrows():
        try:
            # Check if exists
            existing = session.query(TransitSignalDaily).filter_by(
                date=row['date'],
                route_or_line=row['route_or_line'],
                metric_name=row['metric_name'],
                source=row.get('source', 'mta_gtfsrt')
            ).first()
            
            if existing:
                # Update
                existing.metric_value = float(row['metric_value'])
            else:
                # Create new
                signal = TransitSignalDaily(
                    date=row['date'],
                    route_or_line=row['route_or_line'],
                    metric_name=row['metric_name'],
                    metric_value=float(row['metric_value']),
                    source=row.get('source', 'mta_gtfsrt'),
                )
                session.add(signal)
                saved += 1
                
        except Exception as e:
            print(f"Error processing transit signal: {e}")
            errors += 1
    
    session.commit()
    print(f"Saved: {saved}, Errors: {errors}")


def load_mta_signals():
    """Main function to load and save transit signals."""
    try:
        # Load signals for all routes
        df = load_transit_signals()
        
        if df.empty:
            print("No transit signals retrieved")
            return
        
        session = SessionLocal()
        try:
            save_transit_signals_to_db(df, session)
        finally:
            session.close()
            
        print("Transit signals loaded successfully!")
        
    except Exception as e:
        print(f"Error loading transit signals: {e}")
        raise


if __name__ == "__main__":
    load_mta_signals()

