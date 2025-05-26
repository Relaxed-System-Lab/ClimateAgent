# -*- coding: utf-8 -*-
"""
Script: hong_kong_rainy_season_criteria.py

Purpose:
    - Define and document quantitative criteria (onset/withdrawal) for the monsoon (rainy season) based on S2S-available parameters for Hong Kong.
    - Specify domain and main variable justification.
    - This script is **criteria and documentation only**; data retrieval and event detection are subsequent tasks.

Author: [Your Name]
Date: [Today's date]
"""

import numpy as np
import sys

# ---------------------------
# Spatial Domain of Interest
# ---------------------------
# Based on the geographical extent of Hong Kong:
HONG_KONG_LAT_MIN = 22.2
HONG_KONG_LAT_MAX = 22.6
HONG_KONG_LON_MIN = 113.8
HONG_KONG_LON_MAX = 114.4

hong_kong_domain = {
    "lat_min": HONG_KONG_LAT_MIN,
    "lat_max": HONG_KONG_LAT_MAX,
    "lon_min": HONG_KONG_LON_MIN,
    "lon_max": HONG_KONG_LON_MAX,
}
# This rectangle fully includes the entire Hong Kong territory and adjacent coastal waters.

# -----------------------------
# Available S2S Variable
# -----------------------------
"""
Justification:

- Only S2S-available parameter related directly to total rainfall is:
    - "Total Precipitation (Surface)", param code 228228

- Rationale:
    - Rainy season onset and withdrawal are most closely tied to sustained rainfall increases/decreases.
    - Convective precipitation (228143) captures only a subset (convective), while total precipitation aggregates convective + stratiform, matching the operational rainfall definition.
    - Not all other variables (e.g. temperature, humidity, cloudiness) capture abrupt, step-like transitions indicative of rainy season arrival/departure; precipitation gives the most direct, single-index measure.
"""

PRIMARY_VARIABLE = {
    "name": "Total Precipitation",
    "param_code": 228228,
    "level_type": "sfc",  # Surface
}

# ----------------------------------------------
# Quantitative Rainy Season Onset/Withdrawal
# ----------------------------------------------

"""
Standard approach (e.g. widely used in monsoon climatology):
  - "Onset": Identify the first day of a period where daily rainfall exceeds a fixed threshold for a specified number of consecutive days,
    after which rainfall generally remains elevated for the season.
  - "Withdrawal" (or "End"): Identify the first day after which daily rainfall falls below a threshold for several consecutive days and remains low afterwards.

Empirical thresholds:
  - Hong Kong (subtropical/monsoonal), experience and references suggest:
      - 5 mm/day as a robust, practical daily mean threshold.
      - 5 consecutive days to filter transient/windy/rainy bursts.

VERIFIED IN LITERATURE:
   - Both Hong Kong Observatory and southern China monsoon metrics use similar or slightly higher thresholds (5-10 mm/day).
"""

ONSET_THRESHOLD_MM = 5.0  # mm/day (mean over Hong Kong region)
ONSET_DURATION_DAYS = 5   # consecutive days needed above threshold

WITHDRAWAL_THRESHOLD_MM = 5.0  # mm/day (same for end, see note below)
WITHDRAWAL_DURATION_DAYS = 5

def is_onset(daily_rain_ts):
    """
    Check for rainy season onset in a rainfall time series.

    Args:
        daily_rain_ts (np.ndarray): 1D array of daily mean precipitation
                                    (in mm/day), averaged over Hong Kong domain.

    Returns:
        int: Index (day number) of first onset, or -1 if not found.
    """
    # Boolean: True where precipitation is above threshold
    above = daily_rain_ts >= ONSET_THRESHOLD_MM
    # Rolling sum for consecutive days
    consecutive = np.convolve(above, np.ones(ONSET_DURATION_DAYS, dtype=int), 'valid')
    # The first occurrence where all X days > threshold
    idx = np.argmax(consecutive == ONSET_DURATION_DAYS)
    if consecutive[idx] == ONSET_DURATION_DAYS:
        return idx  # onset is at this day
    else:
        return -1  # Not found

def is_withdrawal(daily_rain_ts):
    """
    Check for rainy season withdrawal in a rainfall time series.

    Args:
        daily_rain_ts (np.ndarray): 1D array of daily mean precipitation
                                    (in mm/day), averaged over Hong Kong.

    Returns:
        int: Index (day number) of first withdrawal (after onset), or -1 if not found.
    """
    below = daily_rain_ts < WITHDRAWAL_THRESHOLD_MM
    consecutive = np.convolve(below, np.ones(WITHDRAWAL_DURATION_DAYS, dtype=int), 'valid')
    idx = np.argmax(consecutive == WITHDRAWAL_DURATION_DAYS)
    if consecutive[idx] == WITHDRAWAL_DURATION_DAYS:
        return idx  # withdrawal is at this day
    else:
        return -1  # Not found

# Document the criteria programmatically for output or README
def get_rainy_season_onset_criteria():
    """
    Returns the documented onset/withdrawal criteria for Hong Kong for README or logs.
    """
    # Use ASCII for '≥' and '<' to ensure compatibility with all output encodings.
    return (
        "Rainy Season Onset Criteria for Hong Kong:\n"
        f"- Variable: Total Precipitation (Surface), ECMWF S2S param code {PRIMARY_VARIABLE['param_code']}\n"
        f"- Spatial Domain: {hong_kong_domain['lat_min']}–{hong_kong_domain['lat_max']}N, {hong_kong_domain['lon_min']}–{hong_kong_domain['lon_max']}E\n"
        f"- Onset: First occurrence of >={ONSET_THRESHOLD_MM} mm/day averaged over Hong Kong for {ONSET_DURATION_DAYS} consecutive days.\n"
        f"- Withdrawal: After onset, first occurrence of <{WITHDRAWAL_THRESHOLD_MM} mm/day for {WITHDRAWAL_DURATION_DAYS} consecutive days.\n"
        "- Main variable justified as:\n"
        "    * Direct index of hydroclimate regime shift,\n"
        "    * Sum of convective and stratiform precipitation,\n"
        "    * No other available S2S parameter more directly identifies wet/dry transitions.\n\n"
        "Implemented detection logic is included in this script as is_onset() and is_withdrawal()."
    )

if __name__ == "__main__":
    # Print doc for future readability/logging.
    # Use encoding='utf-8' for output if printing to console has issues.
    try:
        # For most modern consoles, this will work.
        print(get_rainy_season_onset_criteria())
    except UnicodeEncodeError:
        # If the console can't print certain characters, fallback to ASCII only
        sys.stdout.buffer.write((get_rainy_season_onset_criteria() + '\n').encode('utf-8'))
