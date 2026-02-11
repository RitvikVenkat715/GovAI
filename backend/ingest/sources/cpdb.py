"""
CPDB (NYC Planning Capital Projects Database) ingestion.

CPDB is published by NYC Planning and contains metadata about current
and future capital projects.
"""
import pandas as pd
import requests
from typing import Optional, Dict
from io import StringIO


def load_cpdb_from_url(url: str) -> pd.DataFrame:
    """
    Load CPDB data from a URL (CSV or Excel).

    Args:
        url: URL to the CPDB dataset

    Returns:
        DataFrame with CPDB project data
    """
    try:
        # Try CSV first
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        
        # Check if it's CSV or Excel
        if url.endswith('.xlsx') or url.endswith('.xls'):
            return pd.read_excel(StringIO(response.text))
        else:
            return pd.read_csv(StringIO(response.text))
    except Exception as e:
        print(f"Error loading CPDB from URL: {e}")
        raise


def load_cpdb_from_file(file_path: str) -> pd.DataFrame:
    """
    Load CPDB data from a local file.

    Args:
        file_path: Path to the CPDB file (CSV or Excel)

    Returns:
        DataFrame with CPDB project data
    """
    if file_path.endswith('.xlsx') or file_path.endswith('.xls'):
        return pd.read_excel(file_path)
    else:
        return pd.read_csv(file_path)


# CPDB URLs (update these with actual URLs from NYC Planning)
CPDB_CSV_URL = "https://www1.nyc.gov/assets/planning/download/pdf/data-maps/nyc-population/cpdb.csv"
CPDB_EXCEL_URL = "https://www1.nyc.gov/assets/planning/download/excel/data-maps/nyc-population/cpdb.xlsx"


if __name__ == "__main__":
    # Test the function
    print("Testing CPDB ingestion...")
    # Note: You'll need to update the URL with the actual CPDB download link
    # For now, this is a placeholder
    print("CPDB ingestion module ready. Update CPDB URLs with actual download links.")

