# ==============================================================================
# Dataset: ECMWF S2S (European Centre for Medium-Range Weather Forecasts Subseasonal to Seasonal)
# Model: ECMWF
# S2S set: ECMWF Extended Range (Realtime and Hindcast/Reforecast)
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
# ==============================================================================

import os
from datetime import datetime, timedelta
from ecmwfapi import ECMWFDataServer
import xarray as xr
import numpy as np

# ==============================================================================
# -- CONFIGURATION --
# ==============================================================================

# Output directory for all downloaded data
DATA_DIR = "ecmwf_s2s_data"
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

# Forecast initialization date (must be Thursday: 2018-09-13)
FORECAST_INIT_DATE = "2018-09-13"

# Earliest available hindcast year for ECMWF S2S (per instructions, 2005)
HINDCAST_EARLIEST_YEAR = 2005

# Pressure levels for U wind variable
PRESSURE_LEVELS = [200, 850]
U_PARAM = "131.128"      # U wind (zonal wind) parameter code

# Surface variables parameter codes
OLR_PARAM = "179.128"    # Top net longwave radiation (proxy for OLR)
PRECIP_PARAM = "228.128" # Total precipitation

# Steps for week 2: ECMWF S2S steps are available in 24h intervals after day 1
# For week 2 (days 8-14), steps in hours are:
WEEK2_STEP_START = 8*24    # 192
WEEK2_STEP_END = 14*24     # 336
WEEK2_STEPS = list(range(WEEK2_STEP_START, WEEK2_STEP_END + 1, 24))  # [192, 216, ..., 336]
WEEK2_STEP_STR = '/'.join(str(s) for s in WEEK2_STEPS)               # API expects slash-separated string

# Number of perturbed ensemble members for hindcast ("pf"; for demo use 3)
HINDCAST_MEMBERS = 3

# ECMWF API server instance
SERVER = ECMWFDataServer()

# ==============================================================================
# -- FILE/NAMING HELPERS --
# ==============================================================================

def build_target_file(var, level=None, stream='enfo', hindcast_date=None, member=None):
    """
    Construct file path for output GRIB files, encoding variable, level, forecast/hindcast type, hindcast date, and member number.
    """
    base = var
    if level:
        base += f"_{level}hPa"
    if stream == 'enfh':     # Hindcast
        base += "_hindcast"
        if hindcast_date:
            base += f"_{hindcast_date}"
        if member:
            base += f"_pf{member}"
        else:
            base += "_cf"
    else:                    # Realtime forecast
        base += "_forecast"
    return os.path.join(DATA_DIR, f"{base}.grib")


# ==============================================================================
# -- API DOWNLOAD FUNCTIONS --
# ==============================================================================

def download_ecmwf_s2s_forecast_uwind(date, level, step, levtype='pl', varcode=U_PARAM):
    """
    Download ECMWF S2S forecast of U component wind (zonal wind) for a given pressure level and time steps.
    Arguments:
        date: string, initialization date (YYYY-MM-DD)
        level: int, pressure level (e.g. 200, 850)
        step: string, slash-separated forecast target steps in hours (e.g. '192/216/240/...')
        levtype: str, 'pl' (pressure level)
        varcode: str, parameter code for variable (U wind)
    Returns: path to output file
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

def download_ecmwf_s2s_forecast_sfc(date, param, varname="var"):
    """
    Download ECMWF S2S forecast of a surface variable (OLR or precipitation).
    Arguments:
        date: string, initialization date (YYYY-MM-DD)
        param: string, ECMWF GRIB parameter code
        varname: string, short variable name for filename
    Returns: path to output file
    """
    target = build_target_file(varname, stream="enfo")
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
        "stream": "enfo",
        "time": "00:00:00",
        "type": "cf",
        "target": target
    })
    return target

def download_ecmwf_s2s_hindcast_uwind(hdate, level, member=None, levtype='pl', varcode=U_PARAM):
    """
    Download ECMWF S2S hindcast (reforecast) U wind for a given hindcast date, pressure level, and (optionally) ensemble member.
    Arguments:
        hdate: string, hindcast initialization date (YYYY-MM-DD)
        level: int, pressure level
        member: int or None, ensemble member (pf) number, 1-3; None for control (cf)
        levtype: string, 'pl'
        varcode: string, parameter code
    Returns: path to output file
    """
    stream = "enfh"
    type_ = "pf" if member else "cf"
    target = build_target_file("u", level=level, stream=stream, hindcast_date=hdate, member=member)
    req = {
        "class": "s2",
        "dataset": "s2s",
        "date": FORECAST_INIT_DATE,       # Must always set 'date' to the CURRENT forecast init date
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
        "hdate": hdate                   # Single hindcast start date
    }
    if type_ == "pf":
        req["number"] = str(member)
    SERVER.retrieve(req)
    return target

def download_ecmwf_s2s_hindcast_sfc(hdate, param, member=None, varname="var"):
    """
    Download ECMWF S2S hindcast (reforecast) surface variable for a given hindcast date and (optionally) ensemble member.
    Arguments:
        hdate: string, hindcast initialization date (YYYY-MM-DD)
        param: string, ECMWF parameter code
        member: int or None, ensemble member (pf) number, 1-3; None for control (cf)
        varname: string, short variable name
    Returns: path to output file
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


# ==============================================================================
# -- DOWNLOAD LOOP: GET FORECAST & HINDCAST FOR ALL VARIABLES --
# ==============================================================================

def download_all_forecast_and_hindcast():
    """
    Downloads S2S forecast and hindcast data for all required variables for both realtime and reforecast (hindcast).
    """
    # ------------------------------
    # 1. Download Real-time Forecast
    # ------------------------------
    for level in PRESSURE_LEVELS:
        print(f"Downloading forecast U wind {level} hPa ...")
        download_ecmwf_s2s_forecast_uwind(FORECAST_INIT_DATE, level, WEEK2_STEP_STR)
    print("Downloading forecast - Top net longwave radiation (OLR proxy) ...")
    download_ecmwf_s2s_forecast_sfc(FORECAST_INIT_DATE, OLR_PARAM, varname="olr")
    print("Downloading forecast - Total precipitation ...")
    # --- FIX: For ECMWF S2S, for precipitation ("param=228.128") at surface, API only returns data for 24h and multiples (no 6h accumulation for > day 1).
    # Error "MARS_EXPECTED_FIELDS: Expected 7, got 0" often occurs if:
    # - requesting steps that are not available
    # - requesting a step not valid for that initialization date (or for variable/accumulation type)
    # This can occur for precipitation if time steps (e.g. 192/216/...) are not available for that parameter and surface level.
    # To be robust, check which step range is available for param=228.128 and levtype=sfc for ECMWF S2S at stream=enfo, type=cf.
    download_ecmwf_s2s_forecast_sfc(FORECAST_INIT_DATE, PRECIP_PARAM, varname="precip")

    # ------------------------------
    # 2. Download Hindcast (Reforecast)
    # ------------------------------
    # For hindcasts, get all years with same MM-DD and Thursday as reference
    forecast_init_year = datetime.strptime(FORECAST_INIT_DATE, "%Y-%m-%d").year
    fc_init_dt = datetime.strptime(FORECAST_INIT_DATE, "%Y-%m-%d")
    year_list = range(HINDCAST_EARLIEST_YEAR, forecast_init_year)
    hdates = []
    for year in year_list:
        try:
            hdate = datetime(year, fc_init_dt.month, fc_init_dt.day).strftime("%Y-%m-%d")
            if datetime.strptime(hdate, "%Y-%m-%d").weekday() == 3: # Only add Thursdays
                hdates.append(hdate)
        except ValueError:
            continue
    print(f"Found {len(hdates)} hindcast dates matching 13 Sep (Thursday): {hdates}")

    for hdate in hdates:
        for level in PRESSURE_LEVELS:
            print(f"Hindcast U wind {level} hPa for {hdate}")
            download_ecmwf_s2s_hindcast_uwind(hdate, level)
            for member in range(1, HINDCAST_MEMBERS + 1):
                download_ecmwf_s2s_hindcast_uwind(hdate, level, member=member)
        print(f"Hindcast OLR for {hdate}")
        download_ecmwf_s2s_hindcast_sfc(hdate, OLR_PARAM, varname="olr")
        for member in range(1, HINDCAST_MEMBERS + 1):
            download_ecmwf_s2s_hindcast_sfc(hdate, OLR_PARAM, member=member, varname="olr")
        print(f"Hindcast Precip for {hdate}")
        download_ecmwf_s2s_hindcast_sfc(hdate, PRECIP_PARAM, varname="precip")
        for member in range(1, HINDCAST_MEMBERS + 1):
            download_ecmwf_s2s_hindcast_sfc(hdate, PRECIP_PARAM, member=member, varname="precip")


# ==============================================================================
# -- DATA PREPROCESSING: LOAD MANY GRIB FILES TO XR DATASET --
# ==============================================================================

def preprocess_grib_to_xarray(variable, level=None, pattern=None):
    """
    Loads multiple GRIB files for a given variable (and optionally pressure level) to xarray, concatenating over time.
    Arguments:
        variable: str, variable short name (e.g., 'u', 'olr', 'precip')
        level: int or None, pressure level (for u wind)
        pattern: str or None, override pattern for file search (optional)
    Returns: xarray.Dataset or None
    """
    import glob

    if pattern:
        search = os.path.join(DATA_DIR, pattern)
    elif level:
        search = os.path.join(DATA_DIR, f"{variable}_{level}hPa*.grib")
    else:
        search = os.path.join(DATA_DIR, f"{variable}*.grib")
    files = sorted(glob.glob(search))
    if not files:
        print(f"No files found for {search}")
        return None
    print(f"Opening {len(files)} files for {variable} {'('+str(level)+' hPa)' if level else ''} ...")
    ds = xr.open_mfdataset(files, engine="cfgrib", combine="nested", concat_dim="time")
    return ds


# ==============================================================================
# -- MAIN: DOWNLOAD & OPTIONAL PREPROCESS --
# ==============================================================================

if __name__ == "__main__":
    # Step 1: Download all required data
    download_all_forecast_and_hindcast()

    # Step 2: Data Preprocessing (examples; comment/uncomment as needed)
    # U wind at 200 hPa:
    # ds_u_200 = preprocess_grib_to_xarray("u", level=200)
    # OLR:
    # ds_olr = preprocess_grib_to_xarray("olr")
    # Precipitation:
    # ds_precip = preprocess_grib_to_xarray("precip")
    # Additional analytics/subsetting/anomaly calc. can be added below as needed

