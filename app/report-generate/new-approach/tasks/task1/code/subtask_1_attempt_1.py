# ----------------------------------------
# Dataset: ECMWF S2S, ECMWF System (ecmf), S2S Subseasonal Hindcasts, Statistical process: model climatology
# Source: ecmf
# Level: sfc (surface)
# Type: cf (control) and pf (perturbed)
# Period: Week 2 of April (7 April - 13 April; for hindcasts: 2005-2024)
# Variables:
#     - 2-metre Temperature (param=167)
#     - Total Precipitation (param=228)
#
# Notes:
# - This script downloads model hindcast data (2005-2024) initializing on Thursdays closest to April 7
# - "hdate" = each Thursday between 2005-04-07 and 2024-04-13
# - Steps: Download data for 2-metre temperature and total precipitation for week 2
# - For each API request, 'date' and 'hdate' must be set to the same single day (the Thursday in question)
# - Only the allowed API keys are used; do not use 'area' or other non-required parameters
# - Requires: `ecmwf-api-client`, `xarray`, `numpy`, `pandas`, `matplotlib`
# ----------------------------------------

import os
import datetime
import numpy as np
import pandas as pd
import xarray as xr
import matplotlib.pyplot as plt
from ecmwfapi import ECMWFDataServer

# ------------------------------
# Parameters and configuration
# ------------------------------

DATA_DIR = "s2s_hindcast_downloads"
MODEL_ORIGIN = "ecmf"
MODEL_NAME = "ECMWF"
LEVEL_TYPE = "sfc"
VARIABLE_PARAMS = {
    "2t": "167",        # 2-metre temperature
    "tp": "228",        # Total precipitation
}
WEEK2_START = {"month": 4, "day": 7}  # April 7
WEEK2_DAYS = 7

# Hong Kong coordinates (approximate)
HK_LAT = 22.3
HK_LON = 114.2
HK_LOCATION_NAME = "HongKong"

# S2S ECMWF available data period
YEAR_START = 2005
YEAR_END = 2024

# For sfc, available steps for S2S ECMWF are 0,24,...,744 (some years have less)
# To capture "Week 2" (7 April inclusive to 13 April inclusive given initialization on closest Thursday):
#   - Find steps for days 7-13 = 144,168,192,216,240,264,288,312 (hours after init)
# Note: For total precipitation ("tp", param=228), must use boundaries for accumulation
WEEK2_START_STEP = 144  # 6*24, start of day 7
WEEK2_END_STEP = 312    # 13*24, end of day 13
# To cover all days, include both boundaries
WEEK2_STEPS = list(range(WEEK2_START_STEP, WEEK2_END_STEP + 24, 24))
# For "2t", mean over these steps (these are at 24-hour intervals, valid at each step)
# For "tp", accumulate stepping from step i to i+1:
#   - compute np.diff over TP for these steps for each day (i.e. steps: 144,168,192,216,240,264,288,312)

# ------------------------------
# Helper functions
# ------------------------------

def ensure_dir(dirname):
    """Ensure directory exists (like mkdir -p)."""
    if not os.path.isdir(dirname):
        os.makedirs(dirname)

def get_closest_thursday(year, month, day):
    """
    Given a target date, return the date of the Thursday within 3 days (prefers previous if equidistant).
    """
    target = datetime.date(year, month, day)
    # Find previous or next Thursday within +/- 3 days
    weekday = target.weekday()  # Monday=0, ..., Thursday=3
    offset = 3 - weekday
    thursday = target + datetime.timedelta(days=offset)
    # Ensure Thursday within April week (avoid crossing month)
    if thursday.month != month:
        thursday = target - datetime.timedelta(days=(weekday - 3) % 7)
    return thursday

def get_hindcast_init_dates(year_start, year_end, month, day):
    """
    Compute list of Thursday hindcast initializations for target week, for each year.
    """
    dates = []
    for year in range(year_start, year_end + 1):
        thursday = get_closest_thursday(year, month, day)
        dates.append(thursday)
    return dates

def download_s2s_hindcast(server, variable, param, init_date_str, steps, target_file):
    """
    Download ECMWF S2S hindcast for a given variable and initialization date.
    - variable: e.g. "2t", "tp"
    - param: parameter code (string)
    - init_date_str: "YYYY-MM-DD", must be a Thursday
    - steps: list of forecast steps (hours)
    - target_file: base filename, .cf.grib/.pf.grib will be appended as needed
    """
    steps_str = "/".join(str(s) for s in steps)
    base_request = {
        "class": "s2",
        "dataset": "s2s",
        "date": init_date_str,
        "expver": "prod",
        "levtype": LEVEL_TYPE,
        "model": "glob",
        "origin": MODEL_ORIGIN,
        "param": param,
        "step": steps_str,
        "stream": "enfh",              # Hindcast stream
        "time": "00:00:00",
        # No "area"! All data downloaded, subset later.
        "hdate": init_date_str,
    }
    # Download control forecast (type='cf')
    req_cf = dict(base_request)
    req_cf["type"] = "cf"
    req_cf["target"] = target_file.replace(".grib", ".cf.grib")
    print(f"Downloading {variable} (cf) {init_date_str} steps {steps_str} ...")
    server.retrieve(req_cf)
    # Download perturbed forecast (type='pf')
    req_pf = dict(base_request)
    req_pf["type"] = "pf"
    req_pf["target"] = target_file.replace(".grib", ".pf.grib")
    print(f"Downloading {variable} (pf) {init_date_str} steps {steps_str} ...")
    server.retrieve(req_pf)

def grib_to_xarray(filename):
    """
    Open a GRIB file with xarray+cfgrib engine.
    """
    try:
        ds = xr.open_dataset(filename, engine="cfgrib")
        return ds
    except Exception as e:
        print(f"Could not open {filename}: {e}")
        return None

def select_hongkong_point(ds, lat=HK_LAT, lon=HK_LON, lon_name="longitude", lat_name="latitude"):
    """
    Select grid point closest to Hong Kong in given xarray.Dataset.
    Returns indices {latitude: idx, longitude: idx}
    """
    # Handle longitude ranges (0-360 or -180-180)
    grid_lons = ds[lon_name].values
    if np.any(grid_lons > 180):
        # grid is 0...360, HK_LON is 114.2
        target_lon = lon
    else:
        # grid is -180...180
        if lon > 180:
            target_lon = lon - 360
        else:
            target_lon = lon
    lat_idx = np.abs(ds[lat_name].values - lat).argmin()
    lon_idx = np.abs(grid_lons - target_lon).argmin()
    return {lat_name: lat_idx, lon_name: lon_idx}

def compute_weekly_mean(ds, varname, steps):
    """
    For 2t: mean over steps; for tp: sum of daily increments over week.
    ds: xarray.Dataset; expected to have correct steps loaded.
    steps: list of forecast steps (hours)
    """
    ds_sel = ds.sel(step=steps)
    if varname == "tp":
        # For TP, ECMWF S2S files are accumulated; diff over steps to get daily value
        arr = ds_sel["tp"].values
        # arr shape: (step,) or (number, step) for perturbed
        if arr.ndim == 1:
            # shape: (step,)
            daily = np.diff(arr)
            week_sum = np.nansum(daily)
            return float(week_sum)
        elif arr.ndim == 2:
            # shape: (number, step)
            daily = np.diff(arr, axis=1)
            week_sum = np.nansum(daily, axis=1)
            return week_sum
        else:
            return np.nan
    else:
        # 2t: mean over "step"
        arr = ds_sel[varname].values
        if arr.ndim == 1:
            return float(np.nanmean(arr))
        elif arr.ndim == 2:
            # ensemble: (number, step)
            return np.nanmean(arr, axis=1)
        else:
            return np.nan

def compute_model_climatology(var, years, data_dir):
    """
    Compute model hindcast mean and std for a given var over Hong Kong for each year (control & ensemble).
    Returns a dict with control & ensemble (mean, std).
    """
    values_cf = []
    ensemble_mn = []
    for year in years:
        fn_cf = os.path.join(data_dir, f"{var}_{year}.cf.grib")
        fn_pf = os.path.join(data_dir, f"{var}_{year}.pf.grib")
        if not (os.path.exists(fn_cf) and os.path.exists(fn_pf)):
            print(f"Missing year {year} files, skipping")
            continue
        ds_cf = grib_to_xarray(fn_cf)
        ds_pf = grib_to_xarray(fn_pf)
        if (ds_cf is None) or (ds_pf is None):
            print(f"No data for year {year}")
            continue
        point = select_hongkong_point(ds_cf)
        steps = [int(s) for s in ds_cf.step.values if WEEK2_START_STEP <= int(s) <= WEEK2_END_STEP + 24]
        steps = sorted(list(set(steps) & set(WEEK2_STEPS)))
        if len(steps) < 2:
            print(f"Insufficient steps for year {year} ({steps}), skipping")
            continue
        # Control forecast
        cf_val = compute_weekly_mean(ds_cf.isel(**point), var, steps)
        values_cf.append(cf_val)
        # Ensemble
        if ("number" in ds_pf.dims):
            ens = []
            for mbr in range(ds_pf.dims["number"]):
                ds_mbr = ds_pf.isel(number=mbr, **point)
                mval = compute_weekly_mean(ds_mbr, var, steps)
                ens.append(mval)
            ens = np.array(ens)
            ensemble_mn.append(float(np.nanmean(ens)))
        else:
            print(f"No ensemble members for {year}")
            ensemble_mn.append(np.nan)
    ret = {
        "control_mean": float(np.nanmean(values_cf)) if values_cf else np.nan,
        "control_std": float(np.nanstd(values_cf)) if values_cf else np.nan,
        "ensemble_mean": float(np.nanmean(ensemble_mn)) if ensemble_mn else np.nan,
        "ensemble_std": float(np.nanstd(ensemble_mn)) if ensemble_mn else np.nan
    }
    return ret

# ------------------------------
# Main program
# ------------------------------

def main():
    # Ensure output directory exists
    ensure_dir(DATA_DIR)
    # Step 1: Compute list of hindcast initialization dates (Thursdays for week 2 April each year)
    init_dates = get_hindcast_init_dates(YEAR_START, YEAR_END, WEEK2_START["month"], WEEK2_START["day"])
    print("Hindcast initialization dates for 7–13 April week (per year):")
    for d in init_dates:
        print(f"  {d.isoformat()}")
    years = [d.year for d in init_dates]
    # Steps to use for this week (hours since init)
    print("Forecast steps requested (hours):", WEEK2_STEPS)
    server = ECMWFDataServer()
    # Step 2: Download hindcast data for each year, for each variable (skip if exists)
    for varname, param in VARIABLE_PARAMS.items():
        for d in init_dates:
            basefn = os.path.join(DATA_DIR, f"{varname}_{d.year}.grib")
            cfexists = os.path.exists(basefn.replace(".grib", ".cf.grib"))
            pfexists = os.path.exists(basefn.replace(".grib", ".pf.grib"))
            if cfexists and pfexists:
                print(f"Already downloaded: {varname} for {d.year}")
                continue
            download_s2s_hindcast(
                server=server,
                variable=varname,
                param=param,
                init_date_str=d.strftime("%Y-%m-%d"),
                steps=WEEK2_STEPS,
                target_file=basefn
            )
    # Step 3: Compute climatologies over years for week 2 April, for HK
    climatologies = {}
    for varname in VARIABLE_PARAMS.keys():
        print(f"\n=== Computing climatology for {varname} (Hong Kong, 7–13 April, {years[0]}–{years[-1]}) ===")
        clim = compute_model_climatology(varname, years, DATA_DIR)
        climatologies[varname] = clim
        print(f"{varname}: Control mean={clim['control_mean']:.3f}, std={clim['control_std']:.3f}, "
              f"Ens mean={clim['ensemble_mean']:.3f}, std={clim['ensemble_std']:.3f}")
    # Optional: Plotting
    try:
        if climatologies.get("2t"):
            plt.figure(figsize=(5,4))
            vals = climatologies["2t"]
            plt.bar(["Control", "Ensemble"], [vals["control_mean"], vals["ensemble_mean"]],
                    yerr=[vals["control_std"], vals["ensemble_std"]],
                    color=["#5599dd","#77cce0"], alpha=0.7)
            plt.ylabel("2m Temperature (K)")
            plt.title(f"ECMWF S2S Hindcast 2m Temp Climatology (7–13 April)\nHong Kong ({years[0]}–{years[-1]})")
            plt.tight_layout()
            plt.show()
        if climatologies.get("tp"):
            plt.figure(figsize=(5,4))
            vals = climatologies["tp"]
            plt.bar(["Control", "Ensemble"], [vals["control_mean"], vals["ensemble_mean"]],
                    yerr=[vals["control_std"], vals["ensemble_std"]],
                    color=["#4cae4c","#c9ec9c"], alpha=0.7)
            plt.ylabel("Precipitation (kg/m²)")
            plt.title(f"ECMWF S2S Hindcast Precip Climatology (7–13 April)\nHong Kong ({years[0]}–{years[-1]})")
            plt.tight_layout()
            plt.show()
    except Exception as e:
        print("Plotting failed:", e)

if __name__ == "__main__":
    main()
