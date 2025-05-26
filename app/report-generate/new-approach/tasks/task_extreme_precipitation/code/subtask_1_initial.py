# -*- coding: utf-8 -*-
"""
Script to define the Western Ghats region, target forecast week, and climatological 95th percentile threshold for extreme precipitation analysis.

Main Objective:
- To forecast the probability of extreme precipitation (rainfall > 95th percentile) for week 28 (July 8–14, 2024) in the Western Ghats region, India.

This script:
    - Defines the Western Ghats spatial box (lat/lon bounds).
    - Defines the target date range (forecast week).
    - Specifies the variable and its ECMWF param code.
    - Provides function to calculate the 95th percentile threshold for total weekly precipitation for this region and season, using model climatological hindcasts.
    - Ensures good code structure, modularity, and descriptive comments.

General Notes:
    - All input/output data files are saved in ./data subdirectory.
    - All plots (if made) should be saved to ./plots directory.
    - This script is self-contained, and may be reused as a module in the overall workflow.

Requirements:
    - numpy
    - pandas
    - xarray
    - os

Author: [Your Name]
Date: [Current Date]
"""

# ====================
# Imports and Settings
# ====================

import os
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import xarray as xr

# Seed for reproducibility (if needed)
np.random.seed(42)

# ==========
# Constants
# ==========

# Western Ghats bounding box (adjust if needed!)
WESTERN_GHATS_BOUNDS = {
    'lat_min': 8.0,   # Southernmost extent (Kerala/TN border)
    'lat_max': 20.0,  # Roughly Maharashtra/Northern Karnataka edge
    'lon_min': 73.0,  # Western coastal edge
    'lon_max': 78.0,  # Just east of the Ghats escarpment
}

# Variable of interest: Total Precipitation (Surface)
TARGET_VAR = {
    'short_name': 'tp',  # total precipitation
    'ecmwf_code': '228228',
    'long_name': 'Total precipitation',
    'units': 'm',  # ECMWF convention (meters)
    'level_type': 'sfc'
}

# Target forecast week: 2024-07-08 to 2024-07-14 (ISO Week 28)
TARGET_WEEK_START = datetime(2024, 7, 8)
TARGET_WEEK_END   = datetime(2024, 7, 14)

# S2S hindcast climatology period:
HINDCAST_START_YEAR = 2005
HINDCAST_END_YEAR   = 2023  # exclude 2024 (for real-time only)
HINDCAST_MONTH      = TARGET_WEEK_START.month
HINDCAST_DAY        = TARGET_WEEK_START.day

# Directory where data files will be stored
DATA_DIR = os.path.join('.', 'data')
os.makedirs(DATA_DIR, exist_ok=True)

# ===========================
# Region, Time, and Threshold
# ===========================

def get_western_ghats_slice(ds):
    """
    Restrict a given xarray Dataset/DataArray to the Western Ghats defined bounding box.
    """
    lat_slice = slice(WESTERN_GHATS_BOUNDS['lat_min'], WESTERN_GHATS_BOUNDS['lat_max'])
    lon_slice = slice(WESTERN_GHATS_BOUNDS['lon_min'], WESTERN_GHATS_BOUNDS['lon_max'])
    # Handle longitude convention (0-360 or -180 to 180)
    if ds.lon.min() > 0 and ds.lon.max() > 180:
        # e.g. 0 - 360
        lon_slice = slice(WESTERN_GHATS_BOUNDS['lon_min'], WESTERN_GHATS_BOUNDS['lon_max'])
    else:
        # e.g. -180 to 180
        lon_min = WESTERN_GHATS_BOUNDS['lon_min'] if WESTERN_GHATS_BOUNDS['lon_min'] <= 180 else WESTERN_GHATS_BOUNDS['lon_min'] - 360
        lon_max = WESTERN_GHATS_BOUNDS['lon_max'] if WESTERN_GHATS_BOUNDS['lon_max'] <= 180 else WESTERN_GHATS_BOUNDS['lon_max'] - 360
        lon_slice = slice(lon_min, lon_max)
    return ds.sel(lat=lat_slice, lon=lon_slice)

def define_target_period():
    """
    Returns the list of datetime objects that define the target week (inclusive).
    """
    days = [(TARGET_WEEK_START + timedelta(days=d)).strftime('%Y-%m-%d') 
            for d in range((TARGET_WEEK_END - TARGET_WEEK_START).days + 1)]
    return days

def get_climatology_hindcast_dates():
    """
    Returns list of hindcast initialization dates corresponding to the start of week 28 (same calendar week)
    for all years in the climatology period [HINDCAST_START_YEAR, HINDCAST_END_YEAR].
    """
    hdates = []
    for year in range(HINDCAST_START_YEAR, HINDCAST_END_YEAR + 1):
        date = datetime(year, HINDCAST_MONTH, HINDCAST_DAY)
        # If in that year, week 28 starts on a different date, you may want to expand here.
        hdates.append(date.strftime('%Y-%m-%d'))
    return hdates

def calculate_extreme_threshold(model_climatology_ds, 
                                ghats_bounds=WESTERN_GHATS_BOUNDS, 
                                week_days=None, 
                                percentile=95):
    """
    Given a model climatology dataset (xarray),
    computes the 95th percentile (default) of WEEKLY total precipitation
    aggregated spatially over the Western Ghats (mean or max, as required).

    Arguments:
    - model_climatology_ds (xr.Dataset or xr.DataArray): Dataset containing 'tp' for ALL hindcast years, 
      for at least the 1-week window of interest (must have dims: time, lat, lon, (ensemble))
    - ghats_bounds: dict with 'lat_min', 'lat_max', 'lon_min', 'lon_max' (default: global)
    - week_days: list of days (as strings) representing the week (default: 7 days as needed)
    - percentile: Value for percentile threshold (e.g., 95)

    Returns:
    - threshold value (float, in the same units as the ds)
    """
    # Restrict to specified region
    if isinstance(model_climatology_ds, xr.Dataset):
        tp = model_climatology_ds[TARGET_VAR['short_name']]
    else:
        tp = model_climatology_ds

    # Subset to region
    tp_reg = get_western_ghats_slice(tp)

    # Subset by week_days (if provided)
    if week_days is not None:
        # Find time dim
        if 'time' in tp_reg.dims:
            mask = tp_reg['time'].dt.strftime('%Y-%m-%d').isin(week_days)
            tp_reg = tp_reg.sel(time=tp_reg.time[mask])
        # Otherwise, trust it's been subset

    # Assume accumulated precipitation, sum over the week per hindcast realization.
    # Dims: (hdate, ensemble_member, lat, lon, time)
    if 'hdate' in tp_reg.dims:
        # Pivot: groupby hdate, ensemble, (if present), and sum over time (7 days)
        group_dims = [dim for dim in tp_reg.dims if dim not in ['time', 'lat', 'lon']]
        tp_reg_sum = tp_reg.sum(dim='time')
    else:
        tp_reg_sum = tp_reg.sum(dim='time')

    # Option 1: Aggregate spatially (mean over all gridpoints in region)
    tp_reg_area_mean = tp_reg_sum.mean(dim=['lat', 'lon'])

    # Option 2 (if desired): Use spatial maximum (most extreme locations)
    # tp_reg_area_max = tp_reg_sum.max(dim=['lat', 'lon'])

    # Stack over all years (and ensemble members if present)
    # This gives an array of 1-week totals (area-averaged) per hindcast realization
    arr = tp_reg_area_mean.values.flatten()  # 1D array across (hdate, ensemble)

    # Remove NaNs
    arr_nonan = arr[~np.isnan(arr)]

    # Compute percentile
    threshold = np.percentile(arr_nonan, percentile)

    return threshold

# ===========================
# Example Usage (Main)
# ===========================

if __name__ == "__main__":
    # Print defined region and period for clarity
    print("="*60)
    print("WESTERN GHATS EXTREME PRECIPITATION FORECAST - REGION & THRESHOLD DEFINITION")
    print(f"Western Ghats Region: {WESTERN_GHATS_BOUNDS['lat_min']}°N - {WESTERN_GHATS_BOUNDS['lat_max']}°N, " +
          f"{WESTERN_GHATS_BOUNDS['lon_min']}°E - {WESTERN_GHATS_BOUNDS['lon_max']}°E")
    print(f"Forecast Week: {TARGET_WEEK_START.strftime('%Y-%m-%d')} to {TARGET_WEEK_END.strftime('%Y-%m-%d')} (ISO Week 28, 2024)")
    print(f"Climatology Years: {HINDCAST_START_YEAR} - {HINDCAST_END_YEAR}")
    print(f"Target Variable: {TARGET_VAR['long_name']} ({TARGET_VAR['short_name']}), ECMWF param code {TARGET_VAR['ecmwf_code']}")
    print("="*60)

    # List the days in the forecast week
    week_days = define_target_period()
    print("Target week days:")
    print(week_days)

    # Get Hindcast dates for climatology
    clim_hdates = get_climatology_hindcast_dates()
    print("Hindcast initialization dates for model climatology:")
    print(clim_hdates)

    # --- PLACEHOLDER: Read/download your hindcast model data here! ---
    # For demonstration only:
    # model_ds = xr.open_dataset('data/s2s_hindcast_tp_sample.nc')
    # threshold = calculate_extreme_threshold(model_ds, week_days=week_days, percentile=95)
    # print(f"95th percentile (weekly, area-mean) threshold over Western Ghats: {threshold:.4g} m")

    print("\n# To compute the empirical 95th percentile, load the ECMWF S2S hindcast total precipitation data for")
    print("# these dates and the region above, at daily or weekly aggregated resolution, then call:")
    print("#    calculate_extreme_threshold(...)\n")
