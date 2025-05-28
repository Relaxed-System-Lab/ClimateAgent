# -------------------------------------------------------------
# ERA5 S2S Data Acquisition and Preprocessing Script
# Task: Download daily precipitation and 2m temperature for North America,
# extract Week 2 of March 2025, assign regime labels, and compute weekly means
# -------------------------------------------------------------
# Necessary imports
import os
import xarray as xr
import numpy as np
import pandas as pd

# -------------------------------------------------------------
# 1. DATA DOWNLOADING SECTION: ECMWF S2S API
# -------------------------------------------------------------
# Dataset: S2S, ECMWF, Real time, Instantaneous and accumulation
# Source: ecmf for ECMWF
# Level: sfc (Surface Level)
# Type: cf (control forecast)
# Period: Week 2 of March 2025 (8 March 2025 - 14 March 2025)
# Variables:
#   - Total precipitation (parameter=228228)
#   - 2 metre temperature (parameter=167)
#   - Domain: 15°N-75°N, 200°W-45°W (approx. 160E-315E, 15N-75N)
#   Steps: 
#      For ECMWF S2S:
#         - Precipitation: available at steps 24/48/72/96/120/144/168/192/216/240/264/288/312/336 (accumulated, daily, 00 UTC)
#         - 2m Temperature: available at steps 24/48/72/96/120/144/168/192/216/240/264/288/312/336 (instantaneous, 00 UTC)

# Before running, install API if missing:
# pip install ecmwf-api-client
# See https://confluence.ecmwf.int/display/WEBAPI/ECMWF+Web+API+Home for credentials setup.

from ecmwfapi import ECMWFDataServer

def download_era5_s2s_ecmwf(variables, start_date, stop_date, steps, target, expver='prod'):
    """
    Download ERA5 S2S ECMWF control forecast fields.
    Args:
        variables (str): Parameter string (e.g., "228228" for tp, "167" for t2m).
        start_date (str): Starting date in 'YYYY-MM-DD'.
        stop_date (str): Ending date in 'YYYY-MM-DD'.
        steps (str): Steps as string (e.g. '24/48/72/.../336').
        target (str): Output file name.
        expver (str): Experiment version (default 'prod').
    """
    server = ECMWFDataServer()
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": f"{start_date}/to/{stop_date}",
        "expver": expver,
        "levtype": "sfc",
        "model": "glob",
        "origin": "ecmf",
        "param": variables,
        "step": steps,
        "stream": "enfo",
        "time": "00:00:00",
        "type": "cf",
        "target": target,
    })

# Only run download if files do not exist.
if not os.path.exists("s2s_tp_week2.grib"):
    # Download ECMWF S2S total precipitation for 8-14 March 2025, steps daily (24 to 168 by 24)
    # NOTE: For S2S lead time retrieval, ECMWF expects *all steps for one forecast initialization (start date only)*.
    # So, initialization at 2025-03-08, step=24/48/72/96/120/144/168 gets you 7 days, matching one forecast run (not multiple dates).
    download_era5_s2s_ecmwf(
        variables="228228",  # total precipitation
        start_date="2025-03-08",
        stop_date="2025-03-08",
        steps="/".join(str(x) for x in range(24, 169, 24)),  # "24/48/72/96/120/144/168"
        target="s2s_tp_week2.grib"
    )
if not os.path.exists("s2s_t2m_week2.grib"):
    # Download ECMWF S2S 2m temperature for 8-14 March 2025, steps daily (24 to 168 by 24)
    download_era5_s2s_ecmwf(
        variables="167",  # 2m temperature
        start_date="2025-03-08",
        stop_date="2025-03-08",
        steps="/".join(str(x) for x in range(24, 169, 24)),  # "24/48/72/96/120/144/168"
        target="s2s_t2m_week2.grib"
    )

# -------------------------------------------------------------
# 2. LOAD & PREPROCESS DATA
# -------------------------------------------------------------
# Open GRIB files using xarray (cfgrib)
#   - Requires: pip install cfgrib
#   - Will work for S2S real-time, single forecast run (control forecast)

# Helper to open S2S forecast for surface fields and convert to daily fields
def load_s2s_field(filename, var_name_cfgrib, area_lat=(15, 75), area_lon=(-160, -45)):
    """
    Load S2S field, subset for North American domain, return daily DataArray [time, lat, lon].
    Args:
        filename (str): GRIB filename.
        var_name_cfgrib (str): cfgrib variable name ('t2m', 'tp', etc.)
        area_lat (tuple): (south, north) in degrees.
        area_lon (tuple): (west, east), in degrees east.
    Returns:
        xarray.DataArray: [time, lat, lon]
    """

    # Open with cfgrib engine; use filter for param if necessary
    ds = xr.open_dataset(filename, engine="cfgrib")
    # S2S time dimension is 'step', 'time' is initial date. Build forecast date as time + step.
    steps = ds["step"].values
    init_time = pd.to_datetime(ds["time"].values[0])
    forecast_times = [init_time + pd.Timedelta(hours=int(s / np.timedelta64(1, 'h')))
                      for s in steps]

    # Build DataArray with new time axis (i.e., forecast step as forecast date)
    data = ds[var_name_cfgrib]
    data = data.assign_coords(time=("step", pd.to_datetime(forecast_times)))
    # Drop "step" dimension, replace as "time"
    data = data.swap_dims({"step": "time"}).drop_vars("step")
    # Subset domain
    if data.lon.max() > 180:  # 0-360
        lon_min = area_lon[0] % 360
        lon_max = area_lon[1] % 360
        if lon_min < lon_max:
            data = data.sel(lat=slice(area_lat[1], area_lat[0]),
                            lon=slice(lon_min, lon_max))
        else:
            # crossing Greenwich: two slices
            data1 = data.sel(lat=slice(area_lat[1], area_lat[0]),
                             lon=slice(lon_min, 360))
            data2 = data.sel(lat=slice(area_lat[1], area_lat[0]),
                             lon=slice(0, lon_max))
            data = xr.concat([data1, data2], dim='lon')
    else:  # -180 to 180
        data = data.sel(lat=slice(area_lat[1], area_lat[0]),
                        lon=slice(area_lon[0], area_lon[1]))
    return data

# Load daily total precipitation and 2m temperature for North America
tp = load_s2s_field("s2s_tp_week2.grib", "tp", area_lat=(15,75), area_lon=(-160, -45))  # mm
t2m = load_s2s_field("s2s_t2m_week2.grib", "t2m", area_lat=(15,75), area_lon=(-160, -45))  # K

# Rescale TP to mm/day if accumulated in meters (S2S TP is in m per day per ECMWF, need *1000)
tp = tp * 1000  # convert m to mm

# -------------------------------------------------------------
# 3. DEFINE/LOAD WEATHER REGIME LABELS FOR WEEK 2 (8-14 March 2025)
# -------------------------------------------------------------
# Here, we define an example regime label array of length 7, user should load their own if available

# Example: hypothetical weather regime labels for 8 to 14 March 2025
# 0 = regime 1, 1 = regime 2, 2 = regime 3, etc.
weather_regime_labels = np.array([0, 1, 0, 2, 2, 1, 0])  # Replace with real data if available

# -------------------------------------------------------------
# 4. AGGREGATE DAILY DATA TO WEEKLY MEANS (if data is daily/hourly)
# -------------------------------------------------------------

def compute_weekly_mean(data, time_dim='time'):
    """
    Compute mean over entire week (all days in data).
    Args:
        data (xr.DataArray): Data with 'time' dimension covering one week (7 values).
    Returns:
        xr.DataArray: Mean over week [lat, lon].
    """
    return data.mean(dim=time_dim)

tp_weekly_mean = compute_weekly_mean(tp)
t2m_weekly_mean = compute_weekly_mean(t2m)

# Outputs: tp, t2m (xarray DataArrays: [time, lat, lon]), their weekly mean, and regime labels
# Example usage:
print("TP shape (time, lat, lon):", tp.shape)
print("2mT shape (time, lat, lon):", t2m.shape)
print("Weather regime labels (Week 2):", weather_regime_labels)
print("Weekly mean TP shape:", tp_weekly_mean.shape)
print("Weekly mean 2mT shape:", t2m_weekly_mean.shape)
