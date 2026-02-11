"""
MTA GTFS-Realtime feed ingestion.

Fetches real-time transit data from MTA GTFS-RT feeds and processes
them into reliability metrics.
"""
import os
import requests
from typing import Dict, Optional, List
from datetime import datetime
import time

try:
    from google.transit import gtfs_realtime_pb2
    GTFS_RT_AVAILABLE = True
except ImportError:
    print("Warning: gtfs-realtime-bindings not installed. Install with: pip install gtfs-realtime-bindings")
    GTFS_RT_AVAILABLE = False
    gtfs_realtime_pb2 = None


# MTA GTFS-RT feed URLs
MTA_SUBWAY_FEEDS = {
    "1": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs",
    "2": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-2",
    "3": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-3",
    "4": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-4",
    "5": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-5",
    "6": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-6",
    "7": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-7",
    "A": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-ace",
    "B": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-bdfm",
    "C": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-ace",
    "D": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-bdfm",
    "E": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-ace",
    "F": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-bdfm",
    "G": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-g",
    "J": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-jz",
    "L": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-l",
    "M": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-bdfm",
    "N": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-nqrw",
    "Q": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-nqrw",
    "R": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-nqrw",
    "W": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-nqrw",
    "Z": "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/nyct%2Fgtfs-jz",
}

MTA_BUS_FEEDS = {
    "trip_updates": "https://gtfsrt.prod.obanyc.com/tripUpdates",
    "vehicle_positions": "https://gtfsrt.prod.obanyc.com/vehiclePositions",
    "alerts": "https://gtfsrt.prod.obanyc.com/alerts",
}


def fetch_gtfsrt(feed_url: str, api_key: Optional[str] = None) -> bytes:
    """
    Fetch raw GTFS-RT protobuf bytes from an MTA feed.

    Args:
        feed_url: URL to the GTFS-RT feed
        api_key: MTA API key (optional - MTA feeds are now open access)

    Returns:
        Raw protobuf bytes
    """
    headers: Dict[str, str] = {}
    
    # MTA feeds are now open access and don't require API keys
    # But we'll still send it if provided for backwards compatibility
    if api_key:
        headers["x-api-key"] = api_key
    
    r = requests.get(feed_url, headers=headers, timeout=30)
    r.raise_for_status()
    return r.content


def parse_gtfsrt_feed(feed_bytes: bytes) -> Optional[Dict]:
    """
    Parse GTFS-RT feed bytes into a structured format.

    Args:
        feed_bytes: Raw protobuf bytes from GTFS-RT feed

    Returns:
        Dictionary with parsed feed data, or None if parsing fails
    """
    if not GTFS_RT_AVAILABLE or gtfs_realtime_pb2 is None:
        print("Warning: gtfs-realtime-bindings not available. Cannot parse feed.")
        return None
    
    try:
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(feed_bytes)
        
        result = {
            "header": {
                "gtfs_realtime_version": feed.header.gtfs_realtime_version,
                "timestamp": feed.header.timestamp,
            },
            "entities": []
        }
        
        for entity in feed.entity:
            entity_data = {
                "id": entity.id,
                "is_deleted": entity.is_deleted,
            }
            
            if entity.HasField("trip_update"):
                entity_data["trip_update"] = {
                    "trip": {
                        "trip_id": entity.trip_update.trip.trip_id,
                        "route_id": entity.trip_update.trip.route_id,
                    },
                    "stop_time_updates": [
                        {
                            "stop_sequence": stu.stop_sequence,
                            "stop_id": stu.stop_id,
                            "arrival": {
                                "delay": stu.arrival.delay if stu.HasField("arrival") else None,
                                "time": stu.arrival.time if stu.HasField("arrival") else None,
                            } if stu.HasField("arrival") else None,
                        }
                        for stu in entity.trip_update.stop_time_update
                    ]
                }
            
            if entity.HasField("vehicle"):
                entity_data["vehicle"] = {
                    "trip": {
                        "trip_id": entity.vehicle.trip.trip_id,
                        "route_id": entity.vehicle.trip.route_id,
                    },
                    "position": {
                        "latitude": entity.vehicle.position.latitude,
                        "longitude": entity.vehicle.position.longitude,
                    } if entity.vehicle.HasField("position") else None,
                }
            
            result["entities"].append(entity_data)
        
        return result
        
    except Exception as e:
        print(f"Error parsing GTFS-RT feed: {e}")
        return None


def compute_headway_metrics(trip_updates: List[Dict], route_id: str) -> Dict:
    """
    Compute headway irregularity metrics from trip updates.

    Args:
        trip_updates: List of trip update entities
        route_id: Route identifier

    Returns:
        Dictionary with computed metrics
    """
    # This is a simplified version - in production, you'd want more sophisticated
    # headway calculation based on scheduled vs actual arrivals
    delays = []
    for update in trip_updates:
        if "trip_update" in update and update["trip_update"]:
            for stu in update["trip_update"].get("stop_time_updates", []):
                if stu.get("arrival") and stu["arrival"].get("delay"):
                    delays.append(stu["arrival"]["delay"])
    
    if not delays:
        return {
            "route_id": route_id,
            "mean_delay": None,
            "delay_std": None,
            "headway_cv": None,  # Coefficient of variation
        }
    
    import numpy as np
    delays_array = np.array(delays)
    
    return {
        "route_id": route_id,
        "mean_delay": float(np.mean(delays_array)),
        "delay_std": float(np.std(delays_array)),
        "headway_cv": float(np.std(delays_array) / np.mean(delays_array)) if np.mean(delays_array) > 0 else None,
        "sample_size": len(delays),
    }


if __name__ == "__main__":
    # Test the function
    print("Testing MTA GTFS-RT ingestion...")
    api_key = os.getenv("MTA_API_KEY")
    if not api_key:
        print("Warning: MTA_API_KEY not set. Cannot test feed fetching.")
    else:
        try:
            # Test with a subway feed
            feed_url = list(MTA_SUBWAY_FEEDS.values())[0]
            feed_bytes = fetch_gtfsrt(feed_url, api_key)
            print(f"Fetched {len(feed_bytes)} bytes from feed")
            
            parsed = parse_gtfsrt_feed(feed_bytes)
            if parsed:
                print(f"Parsed feed with {len(parsed['entities'])} entities")
        except Exception as e:
            print(f"Error: {e}")

