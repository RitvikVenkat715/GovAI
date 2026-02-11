"""
Socrata (NYC Open Data) ingestion helper.

NYC Open Data datasets are hosted on Socrata and support the SODA API.
This module provides functions to query and download data from Socrata.
"""
import os
import time
import requests
import pandas as pd
from typing import Dict, Optional, List
from datetime import datetime


SOCRATA_DOMAIN = "https://data.cityofnewyork.us"


def socrata_get(
    dataset_id: str,
    where: Optional[str] = None,
    limit: int = 50000,
    select: Optional[str] = None,
    order: Optional[str] = None
) -> pd.DataFrame:
    """
    Pulls a whole dataset (or filtered subset) from NYC Open Data using the SODA API.
    Uses pagination via $offset.

    Args:
        dataset_id: Socrata dataset identifier (e.g., "2xh6-psuq")
        where: SOQL WHERE clause for filtering (e.g., "agency='DOT'")
        limit: Number of records per page (max 50000)
        select: SOQL SELECT clause for specific columns
        order: SOQL ORDER BY clause

    Returns:
        DataFrame with the dataset records

    Example:
        >>> df = socrata_get("2xh6-psuq", where="agency='DOT'", limit=1000)
    """
    headers: Dict[str, str] = {}
    app_token = os.getenv("SOCRATA_APP_TOKEN")
    if app_token:
        headers["X-App-Token"] = app_token

    rows: List[Dict] = []
    offset = 0

    while True:
        params: Dict[str, any] = {"$limit": limit, "$offset": offset}
        if where:
            params["$where"] = where
        if select:
            params["$select"] = select
        if order:
            params["$order"] = order

        url = f"{SOCRATA_DOMAIN}/resource/{dataset_id}.json"
        
        try:
            r = requests.get(url, headers=headers, params=params, timeout=60)
            r.raise_for_status()
            batch = r.json()
            
            if not batch:
                break
                
            rows.extend(batch)
            
            # If we got fewer records than the limit, we've reached the end
            if len(batch) < limit:
                break
                
            offset += limit
            time.sleep(0.2)  # Be polite to the API
            
        except requests.exceptions.RequestException as e:
            print(f"Error fetching data from Socrata: {e}")
            raise

    if not rows:
        return pd.DataFrame()
    
    df = pd.DataFrame(rows)
    
    # Convert date columns if they exist
    date_columns = [col for col in df.columns if 'date' in col.lower() or 'time' in col.lower()]
    for col in date_columns:
        try:
            df[col] = pd.to_datetime(df[col], errors='coerce')
        except:
            pass
    
    return df


def get_dataset_info(dataset_id: str) -> Dict:
    """
    Get metadata about a Socrata dataset.

    Args:
        dataset_id: Socrata dataset identifier

    Returns:
        Dictionary with dataset metadata
    """
    url = f"{SOCRATA_DOMAIN}/api/views/{dataset_id}.json"
    headers: Dict[str, str] = {}
    app_token = os.getenv("SOCRATA_APP_TOKEN")
    if app_token:
        headers["X-App-Token"] = app_token
    
    r = requests.get(url, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json()


# Common NYC Open Data dataset IDs
CAPITAL_SCHEDULES_BUDGETS_ID = "2xh6-psuq"  # Capital Project Schedules and Budgets
CAPITAL_COMMITMENT_PLAN_ID = "xubg-57v2"   # Capital Commitment Plan
CAPITAL_COMMITMENT_ACTUALS_ID = "xubg-57v2"  # May need to verify actual ID


if __name__ == "__main__":
    # Test the function
    print("Testing Socrata ingestion...")
    try:
        df = socrata_get(CAPITAL_SCHEDULES_BUDGETS_ID, limit=10)
        print(f"Retrieved {len(df)} records")
        print(f"Columns: {list(df.columns)}")
        print(df.head())
    except Exception as e:
        print(f"Error: {e}")

