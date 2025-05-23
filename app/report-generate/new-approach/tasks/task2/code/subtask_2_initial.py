# ==============================================================================
# Dataset: S2S ECMWF (European Centre for Medium-Range Weather Forecasts)
# Model: ECMWF
# S2S set: ECMWF Extended Range (Realtime and Hindcast/Refforecast)
# Statistical Process: Download of 200-hPa and 850-hPa zonal wind, Outgoing longwave radiation (proxy), Precipitation for MJO RMM calculation & regional activity
# Source: ecmf
# Level: pl (pressure level) and sfc (surface)
# Type: cf (control forecast) and pf (perturbed forecast, for hindcast/reforecast climatology)
# Period: Week 2 of September 2018 (13 September 2018 [Thursday] to 19 September 2018 [Wednesday])
# Variables:
#   - 200-hPa U component of wind ('u', param=131.128, level=200)
#   - 850-hPa U component of wind ('u', param=131.128, level=850)
#   - Top net longwave radiation (proxy for OLR, param=179.128)
#   - Total precipitation (param=228.128)
#
# This script will:
#    (1) Download the required forecast data for the above period and variables for 2018-09-13 initialization
#    (2) Download a set of hindcast/reforecast data for the same date for anomaly and bias correction
#    (3) Preprocess by converting downloaded GRIB data into xarray datasets and organize for later RMM analysis
# ==============================================================================

import os
from datetime import datetime, timedelta
from ecmwfapi import ECMWFDataServer
import xarray as xr
import numpy as np

# === CONFIGURATION ===

# Output folders for forecast and hindcast downloads
DATA_DIR = "ecmwf_s2s_data"
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

# Forecast initialization (must be a Thursday: 2018-09-13)
FORECAST_INIT_DATE = "2018-09-13"

# Hindcast origin earliest date
HINDCAST_EARLIEST_YEAR = 2005

# Pressure levels (for U wind)
PRESSURE_LEVELS = [200, 850]
U_PARAM = "131.128"  # U wind GRIB parameter code

# Surface variables (proxy OLR, precipitation)
OLR_PARAM = "179.128"   # Top net long-wave radiation, W/m^2
PRECIP_PARAM = "228.128"  # Total precipitation, kg/m^2

# S2S Steps: ECMWF S2S is 0 to 46 days; we want Week 2 (i.e., days 8-14, steps in hours)
# Find available steps at: https://apps.ecmwf.int/datasets/data/s2s-realtime-instantaneous-accum-ecmf/levtype=pl/type=cf/
# Commonly, steps are in 24h increments after day 1:
WEEK2_STEP_START = 8*24  # 192
WEEK2_STEP_END = 14*24   # 336
WEEK2_STEPS = list(range(WEEK2_STEP_START, WEEK2_STEP_END+1, 24))  # [192, 216, ..., 336]
WEEK2_STEP_STR = '/'.join(str(s) for s in WEEK2_STEPS)

# ECMWF S2S API settings
SERVER = ECMWFDataServer()

# Number of perturbed ensemble members for hindcast (e.g., 3 for quick demo)
HINDCAST_MEMBERS = 3

# Outfile naming helpers
def build_target_file(var, level=None, stream='enfo', hindcast_date=None, member=None):
    base = f"{var}"
    if level:
        base += f"_{level}hPa"
    if stream == 'enfh':
        base += "_hindcast"
        if hindcast_date:
            base += f"_{hindcast_date}"
        if member:
            base += f"_pf{member}"
        else:
            base += "_cf"
    else:
        base += "_forecast"
    return os.path.join(DATA_DIR, f"{base}.grib")

# === API DOWNLOAD FUNCTIONS ===

def download_ecmwf_s2s_forecast_uwind(date, level, step, levtype='pl', varcode=U_PARAM):
    """
    Download ECMWF S2S U wind forecast for a specific pressure level and steps.
    """
    target = build_target_file("u", level=level)
    SERVER.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": date,
        "expver": "prod",
        "levelist": str(level),
        "levtype": levtype,
        "model": "glob",
        "origin": "ecmf",
        "param": varcode,
        "step": step,
        "stream": "enfo",
        "time": "00:00:00",
        "type": "cf",
        "target": target
    })
    return target

def download_ecmwf_s2s_forecast_sfc(date, param, stream="enfo", varname="var"):
    """
    Download ECMWF S2S surface variable forecast (OLR, precipitation). 
    """
    target = build_target_file(varname, stream=stream)
    SERVER.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": date,
        "expver": "prod",
        "levtype": "sfc",
        "model": "glob",
        "origin": "ecmf",
        "param": param,
        "step": WEEK2_STEP_STR,
        "stream": stream,
        "time": "00:00:00",
        "type": "cf",
        "target": target
    })
    return target

def download_ecmwf_s2s_hindcast_uwind(hdate, level, member=None, levtype='pl', varcode=U_PARAM):
    """
    Download ECMWF S2S U wind hindcast (by hdate, level, pf/cf).
    """
    stream = "enfh"
    type_ = "pf" if member else "cf"
    target = build_target_file("u", level=level, stream=stream, hindcast_date=hdate, member=member)
    req = {
        "class": "s2",
        "dataset": "s2s",
        "date": FORECAST_INIT_DATE,
        "expver": "prod",
        "levelist": str(level),
        "levtype": levtype,
        "model": "glob",
        "origin": "ecmf",
        "param": varcode,
        "step": WEEK2_STEP_STR,
        "stream": stream,
        "time": "00:00:00",
        "type": type_,
        "target": target,
        "hdate": hdate
    }
    if type_ == "pf":
        req["number"] = str(member)
    SERVER.retrieve(req)
    return target

def download_ecmwf_s2s_hindcast_sfc(hdate, param, member=None, varname="var"):
    """
    Download ECMWF S2S surface hindcast (OLR or precipitation), per hdate and (optionally) ensemble member.
    """
    stream = "enfh"
    type_ = "pf" if member else "cf"
    target = build_target_file(varname, stream=stream, hindcast_date=hdate, member=member)
    req = {
        "class": "s2",
        "dataset": "s2s",
        "date": FORECAST_INIT_DATE,
        "expver": "prod",
        "levtype": "sfc",
        "model": "glob",
        "origin": "ecmf",
        "param": param,
        "step": WEEK2_STEP_STR,
        "stream": stream,
        "time": "00:00:00",
        "type": type_,
        "target": target,
        "hdate": hdate
    }
    if type_ == "pf":
        req["number"] = str(member)
    SERVER.retrieve(req)
    return target

# === Download Loop ===

def download_all_forecast_and_hindcast():
    # --- Download Forecast (Realtime)
    for level in PRESSURE_LEVELS:
        print(f"Downloading forecast Uwind {level} hPa ...")
        download_ecmwf_s2s_forecast_uwind(FORECAST_INIT_DATE, level, WEEK2_STEP_STR)
    print("Downloading forecast - Top net longwave radiation (OLR proxy) ...")
    download_ecmwf_s2s_forecast_sfc(FORECAST_INIT_DATE, OLR_PARAM, varname="olr")
    print("Downloading forecast - Total precipitation ...")
    download_ecmwf_s2s_forecast_sfc(FORECAST_INIT_DATE, PRECIP_PARAM, varname="precip")

    # --- Download Hindcast for bias correction/anomaly
    # Find hindcast available dates for same month-day (i.e., all available Thursdays between 2005-01-01 and 2018-09-13 matching MM-DD)
    # For efficiency, here we just use the previous 5 years for demonstration. In practice, you may want as many as possible.
    year_list = range(HINDCAST_EARLIEST_YEAR, datetime.strptime(FORECAST_INIT_DATE, "%Y-%m-%d").year)
    fc_init_dt = datetime.strptime(FORECAST_INIT_DATE, "%Y-%m-%d")
    hdates = []
    for year in year_list:
        try:
            hdate = datetime(year, fc_init_dt.month, fc_init_dt.day).strftime("%Y-%m-%d")
            # Ensure Thursday only
            if datetime.strptime(hdate, "%Y-%m-%d").weekday() == 3: # 3 = Thursday
                hdates.append(hdate)
        except ValueError:
            continue
    print(f"Found {len(hdates)} hindcast dates matching 13 Sep (Thursday): {hdates}")

    # Download hindcast Uwind, OLR proxy, and Precip
    for hdate in hdates:
        for level in PRESSURE_LEVELS:
            print(f"Hindcast Uwind {level} hPa for {hdate}")
            download_ecmwf_s2s_hindcast_uwind(hdate, level)
            for member in range(1, HINDCAST_MEMBERS+1):
                download_ecmwf_s2s_hindcast_uwind(hdate, level, member=member)
        print(f"Hindcast OLR for {hdate}")
        download_ecmwf_s2s_hindcast_sfc(hdate, OLR_PARAM, varname="olr")
        for member in range(1, HINDCAST_MEMBERS+1):
            download_ecmwf_s2s_hindcast_sfc(hdate, OLR_PARAM, member=member, varname="olr")
        print(f"Hindcast Precip for {hdate}")
        download_ecmwf_s2s_hindcast_sfc(hdate, PRECIP_PARAM, varname="precip")
        for member in range(1, HINDCAST_MEMBERS+1):
            download_ecmwf_s2s_hindcast_sfc(hdate, PRECIP_PARAM, member=member, varname="precip")

# === Data Preprocessing Example (xarray open_mfdataset, for downstream analysis) ===

def preprocess_grib_to_xarray(variable, level=None, pattern=None):
    """
    Loads multiple GRIB files for a given variable and level to xarray, concatenated over time.
    """
    import glob

    if level:
        search = os.path.join(DATA_DIR, f"{variable}_{level}hPa*.grib")
    else:
        search = os.path.join(DATA_DIR, f"{variable}*.grib")
    if pattern:
        search = os.path.join(DATA_DIR, pattern)
    files = sorted(glob.glob(search))
    if not files:
        print(f"No files found for {search}")
        return None
    print(f"Opening {len(files)} files for {variable} {'('+str(level)+' hPa)' if level else ''} ...")
    ds = xr.open_mfdataset(files, engine="cfgrib", combine="nested", concat_dim="time")
    return ds

# === Main Script ===

if __name__ == "__main__":
    # Step 1: Download
    # (Comment out the next line if you do NOT want to re-download)
    download_all_forecast_and_hindcast()

    # Step 2: Preprocess all U wind, OLR, and precipitation into xarray Datasets
    # (Downstream analysis: RMM calculation, MJO forecast, bias/anomaly etc.)

    # Example for U at 200 hPa:
    # ds_u_200 = preprocess_grib_to_xarray("u", level=200)
    # Example for OLR:
    # ds_olr = preprocess_grib_to_xarray("olr")

    # Further domain subsetting, averaging, anomaly calculation etc. can be added here
