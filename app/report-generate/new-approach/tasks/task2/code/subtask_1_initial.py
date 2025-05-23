# ==============================================================================
# Script: define_domain_and_period.py
# Purpose: Define the spatiotemporal domain and analysis period for
#          Madden-Julian Oscillation (MJO) forecasting around Hong Kong,
#          for Week 2 of September 2018.
#
# Author: <Your Name>
# Date: <Date>
#
# Description:
#   - Establishes time and spatial boundaries to be used in later data download
#     and analysis steps.
#   - Week 2 of September 2018 is defined as 8th to 14th September 2018 (inclusive).
#   - South Guangdong region around Hong Kong is defined as a box:
#       Latitude: 21.0°N to 25.0°N
#       Longitude: 112.0°E to 116.0°E
#   - Prints this information for downstream scripts.
#
# ==============================================================================

# -----------------------------
# Imports
# -----------------------------

from datetime import datetime, timedelta
from typing import Tuple, List, Dict

# -----------------------------
# Functions
# -----------------------------

def get_week2_september_2018() -> Tuple[datetime, datetime]:
    """
    Returns datetime objects for start and end of Week 2 of September 2018.
    Week 2 is defined as Sept 8, 2018 (Saturday) to Sept 14, 2018 (Friday).
    """
    week2_start = datetime(2018, 9, 8)
    week2_end   = datetime(2018, 9, 14)
    return week2_start, week2_end

def get_south_guangdong_domain() -> Dict[str, Tuple[float,float]]:
    """
    Returns a dictionary describing the South Guangdong (around Hong Kong) spatial domain.
    """
    domain = {
        'latmin': 21.0,
        'latmax': 25.0,
        'lonmin': 112.0,
        'lonmax': 116.0
    }
    return domain

def domain_to_string(domain: Dict[str, Tuple[float, float]]) -> str:
    """
    Converts spatial domain dictionary into a readable string.
    """
    return (f"Latitude: {domain['latmin']}°N to {domain['latmax']}°N, "
            f"Longitude: {domain['lonmin']}°E to {domain['lonmax']}°E")

def print_spatiotemporal_domain():
    """
    Print the defined time period and spatial region for easy downstream use.
    """
    week2_start, week2_end = get_week2_september_2018()
    domain = get_south_guangdong_domain()
    
    print("===============================================")
    print("MJO Forecast: Spatiotemporal Domain Definition")
    print("===============================================")
    print(f"Temporal domain (Week 2, September 2018):\n"
          f"  Start: {week2_start.strftime('%Y-%m-%d')}\n"
          f"  End:   {week2_end.strftime('%Y-%m-%d')}\n")
    print(f"Spatial domain (South Guangdong around Hong Kong):\n"
          f"  {domain_to_string(domain)}")
    print("===============================================\n")
    
    # For downstream modules, you may want to return these as objects
    return week2_start, week2_end, domain

# -----------------------------
# Main Execution
# -----------------------------

if __name__ == "__main__":
    # Print and store the defined domain and period
    week2_start, week2_end, domain = print_spatiotemporal_domain()
    
    # Example of how these could be accessed in other scripts:
    # print(week2_start, week2_end)
    # print(domain)
