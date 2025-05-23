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
import glob
from datetime import datetime
from ecmwfapi import ECMWFDataServer
import xarray as xr
import numpy as np

# ==============================================================================
# -- CONFIGURATION --
# ==============================================================================

# Output directory for downloaded data
DATA_DIR = "ecmwf_s2s_data"
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

# Forecast initialization date (must be a Thursday)
FORECAST_INIT_DATE = "2018-09-13"

# Hindcast start year for ECMWF (as per instructions, not before 2005-01-01)
HINDCAST_EARLIEST_YEAR = 2005

# Pressure levels for U component of wind
PRESSURE_LEVELS = [200, 850]
U_PARAM = "131.128"      # Zonal wind (U) parameter code

# Surface parameter codes
OLR_PARAM = "179.128"    # Top net longwave radiation (proxy for OLR)
PRECIP_PARAM = "228.128" # Total precipitation

# -- Available steps per ECMWF S2S model (prod 2018, as of app/online docs) --
# All variables will be requested only for their supported steps!
# 200-hPa/850-hPa U wind: available steps for Week 2 (days 8-14, from 192 to 336 hours by 24)
PL_STEP_LIST = [192, 216, 240, 264, 288, 312, 336]
PL_STEP_STR = '/'.join(str(s) for s in PL_STEP_LIST)
# OLR (Top net longwave sfc): available same steps as above for sfc instantaneous vars
OLR_STEP_LIST = [192, 216, 240, 264, 288, 312, 336]
OLR_STEP_STR = '/'.join(str(s) for s in OLR_STEP_LIST)
# Precipitation (Total precipitation): available same steps as above for sfc accumulated vars
PRECIP_STEP_LIST = [192, 216, 240, 264, 288, 312, 336]
PRECIP_STEP_STR = '/'.join(str(s) for s in PRECIP_STEP_LIST)

# Number of perturbed ensemble members for hindcast (ECMWF S2S usually 10, use 3 here as sample)
HINDCAST_MEMBERS = 3

# ECMWF API server instance
SERVER = ECMWFDataServer()

# ==============================================================================
# -- FILE/NAMING HELPERS --
# ==============================================================================

def build_target_file(var, level=None, stream='enfo', hindcast_date=None, member=None):
    """
    Construct file path for output GRIB files.
    """
    base = var
    if level:
        base += f"_{level}hPa"
    if stream == 'enfh':  # Hindcast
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

# ==============================================================================
# -- API DOWNLOAD FUNCTIONS --
# ==============================================================================

def download_ecmwf_s2s_forecast_uwind(date, level, stepstr):
    """
    Download ECMWF S2S forecast of U wind for a given pressure level and time steps.
    """
    target = build_target_file("u", level=level)
    SERVER.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": date,
        "expver": "prod",
        "levelist": str(level),
        "levtype": "pl",
        "model": "glob",
        "origin": "ecmf",
        "param": U_PARAM,
        "step": stepstr,
        "stream": "enfo",
        "time": "00:00:00",
        "type": "cf",
        "target": target
    })
    return target

def download_ecmwf_s2s_forecast_sfc(date, param, varname="var", stepstr=None):
    """
    Download ECMWF S2S forecast of a surface variable (e.g., OLR, precipitation) using available forecast steps.
    """
    # Select correct step string according to variable
    if param == OLR_PARAM:
        stepstr = OLR_STEP_STR
    elif param == PRECIP_PARAM:
        stepstr = PRECIP_STEP_STR
    else:
        raise ValueError("Unknown param for forecast surface download")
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
        "step": stepstr,
        "stream": "enfo",
        "time": "00:00:00",
        "type": "cf",
        "target": target
    })
    return target

def download_ecmwf_s2s_hindcast_uwind(hdate, level, member=None):
    """
    Download ECMWF S2S hindcast (reforecast) U wind for a given hindcast date, pressure level, and ensemble member (or control).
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
        "levtype": "pl",
        "model": "glob",
        "origin": "ecmf",
        "param": U_PARAM,
        "step": PL_STEP_STR,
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
    Download ECMWF S2S hindcast (reforecast) surface variable for given hindcast date and ensemble member (or control).
    """
    stream = "enfh"
    type_ = "pf" if member else "cf"
    if param == OLR_PARAM:
        stepstr = OLR_STEP_STR
    elif param == PRECIP_PARAM:
        stepstr = PRECIP_STEP_STR
    else:
        raise ValueError("Unknown param for hindcast surface download")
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
        "step": stepstr,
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
    Downloads S2S forecast and hindcast data for all required variables.
    """
    # ------------------------------
    # 1. Download Real-time Forecast
    # ------------------------------
    for level in PRESSURE_LEVELS:
        print(f"Downloading forecast U wind {level} hPa ...")
        download_ecmwf_s2s_forecast_uwind(FORECAST_INIT_DATE, level, PL_STEP_STR)
    print("Downloading forecast - Top net longwave radiation (OLR proxy) ...")
    download_ecmwf_s2s_forecast_sfc(FORECAST_INIT_DATE, OLR_PARAM, varname="olr")
    print("Downloading forecast - Total precipitation ...")
    download_ecmwf_s2s_forecast_sfc(FORECAST_INIT_DATE, PRECIP_PARAM, varname="precip")
    # ------------------------------
    # 2. Download Hindcast (Reforecast)
    # ------------------------------
    # Build hindcast date list: all previous years with same MM-DD, Thursday, between HINDCAST_EARLIEST_YEAR and forecast init year
    forecast_init_year = datetime.strptime(FORECAST_INIT_DATE, "%Y-%m-%d").year
    fc_init_dt = datetime.strptime(FORECAST_INIT_DATE, "%Y-%m-%d")
    year_list = range(HINDCAST_EARLIEST_YEAR, forecast_init_year)
    hdates = []
    for year in year_list:
        try:
            hdate = datetime(year, fc_init_dt.month, fc_init_dt.day).strftime("%Y-%m-%d")
            if datetime.strptime(hdate, "%Y-%m-%d").weekday() == 3:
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
    Loads multiple GRIB files for a given variable (optionally pressure level) to xarray, concatenating over time.
    """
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
    # Step 2: Data Preprocessing (optional)
    # Uncomment below as needed:
    # ds_u_200 = preprocess_grib_to_xarray("u", level=200)
    # ds_olr = preprocess_grib_to_xarray("olr")
    # ds_precip = preprocess_grib_to_xarray("precip")
    # Further analytics or subsetting can be scripted below as needed
