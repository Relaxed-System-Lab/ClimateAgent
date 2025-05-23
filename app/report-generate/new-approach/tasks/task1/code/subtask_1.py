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
# - This script downloads ECMWF model hindcast data (2005-2024) initializing on Thursdays closest to April 7
# - ECMWF S2S API expects only available forecast steps for each variable; for sfc, these are 24, 48, ... up to 744
# - To capture 7-13 April (Week 2), must use steps corresponding to 144,168,192,216,240,264,288,312
# - Each API request must use single dates for both 'date' and 'hdate'
# - Only required API fields are passed, per ECMWF guidelines
# - Requires: ecmwf-api-client, xarray, numpy, pandas, matplotlib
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
VARIABLE_CFGRIB_NAMES = {
    "2t": "t2m",
    "tp": "tp",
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

# ECMWF S2S surface available steps (in hours): [0, 24, ... 744]
ALL_STEPS = np.arange(0, 744 + 24, 24)

# To cover 7-13 April after Thursday init:
# For steps, need valid 24-hour steps from 144 (day 7) to 312 (day 13), inclusive
WEEK2_START_STEP = 144   # 6*24
WEEK2_END_STEP = 312     # 13*24
WEEK2_STEPS = list(range(WEEK2_START_STEP, WEEK2_END_STEP + 24, 24))

# ------------------------------
# Helper functions
# ------------------------------

def ensure_dir(dirname):
    """Ensure directory exists (like mkdir -p)."""
    if not os.path.isdir(dirname):
        os.makedirs(dirname)

def get_closest_thursday(year, month, day):
    """
    Given a target date, return the Thursday closest within +/-3 days (prefer previous if equidistant).
    """
    target = datetime.date(year, month, day)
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
    Download ECMWF S2S hindcast for a variable and initialization date.
    Only required API fields are passed!
    """
    steps_str = "/".join(str(s) for s in steps)
    req_common = {
        "class": "s2",
        "dataset": "s2s",
        "date": init_date_str,
        "expver": "prod",
        "levtype": LEVEL_TYPE,
        "model": "glob",
        "origin": MODEL_ORIGIN,
        "param": param,
        "step": steps_str,
        "stream": "enfh",
        "time": "00:00:00",
        "hdate": init_date_str,
    }
    # Download control forecast (cf)
    cf_req = dict(req_common)
    cf_req["type"] = "cf"
    cf_req["target"] = target_file.replace(".grib", ".cf.grib")
    print(f"Downloading {variable} (cf) {init_date_str} steps {steps_str} ...")
    server.retrieve(cf_req)
    # Download perturbed forecast (pf)
    pf_req = dict(req_common)
    pf_req["type"] = "pf"
    pf_req["target"] = target_file.replace(".grib", ".pf.grib")
    print(f"Downloading {variable} (pf) {init_date_str} steps {steps_str} ...")
    server.retrieve(pf_req)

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
    """Select grid point closest to Hong Kong."""
    grid_lats = ds[lat_name].values
    grid_lons = ds[lon_name].values
    # Handle longitude convention
    if np.any(grid_lons > 180):
        target_lon = lon
    else:
        target_lon = lon if lon <= 180 else lon - 360
    lat_idx = np.abs(grid_lats - lat).argmin()
    lon_idx = np.abs(grid_lons - target_lon).argmin()
    return {lat_name: lat_idx, lon_name: lon_idx}

def compute_weekly_mean(ds, cfgrib_varname, steps):
    """
    For 2t: mean over steps. For tp: sum of daily increments over week.
    Steps must be all available in ds.
    ds: xarray.Dataset (may be one member or one gridpoint sliced)
    cfgrib_varname: actual variable name (i.e. 't2m', 'tp')
    steps: list of step hours (ints)
    """
    ds_sel = ds.sel(step=steps)
    arr = ds_sel[cfgrib_varname].values
    if cfgrib_varname == "tp":
        # Accumulated; difference between consecutive steps (daily totals)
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
        # 2t: mean over all time steps
        if arr.ndim == 1:
            return float(np.nanmean(arr))
        elif arr.ndim == 2:
            # shape: (number, step)
            return np.nanmean(arr, axis=1)
        else:
            return np.nan

def compute_model_climatology(var, years, data_dir):
    """
    Compute model hindcast mean and std for a variable over Hong Kong for each year (control & ensemble).
    Returns dict with control & ensemble mean, std.
    """
    cfgrib_varname = VARIABLE_CFGRIB_NAMES[var]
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
        # Only use steps which exist in the file and in the required range
        available_steps = [int(s) for s in ds_cf.step.values]
        steps = sorted(list(set(WEEK2_STEPS) & set(available_steps)))
        if cfgrib_varname == "tp":
            # Need steps for diff, so must ensure at least 2 steps, ideally the full WEEK2_STEPS
            if len(steps) < 2:
                print(f"Not enough steps for {var} in year {year}, skipping")
                continue
        else:
            if len(steps) == 0:
                print(f"No valid steps for {var} in year {year}, skipping")
                continue
        cf_val = compute_weekly_mean(ds_cf.isel(**point), cfgrib_varname, steps)
        values_cf.append(cf_val)
        if "number" in ds_pf.dims:
            ens = []
            for mbr in range(ds_pf.dims["number"]):
                ds_mbr = ds_pf.isel(number=mbr, **point)
                mval = compute_weekly_mean(ds_mbr, cfgrib_varname, steps)
                ens.append(mval)
            ens = np.array(ens)
            ensemble_mn.append(float(np.nanmean(ens)))
        else:
            print(f"No ensemble members for {var} in year {year}")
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
    # Get list of hindcast initialization (Thursdays for week 2 April each year)
    init_dates = get_hindcast_init_dates(YEAR_START, YEAR_END, WEEK2_START["month"], WEEK2_START["day"])
    print("Hindcast initialization dates for 7–13 April week (per year):")
    for d in init_dates:
        print(f"  {d.isoformat()}")
    years = [d.year for d in init_dates]
    print("Forecast steps requested for week 2 April:", WEEK2_STEPS)
    server = ECMWFDataServer()
    # Download hindcast data for each year, for each variable (skip if exists)
    for varname, param in VARIABLE_PARAMS.items():
        for d in init_dates:
            basefn = os.path.join(DATA_DIR, f"{varname}_{d.year}.grib")
            cfexists = os.path.exists(basefn.replace(".grib", ".cf.grib"))
            pfexists = os.path.exists(basefn.replace(".grib", ".pf.grib"))
            if cfexists and pfexists:
                print(f"Already downloaded: {varname} for {d.year}")
                continue
            # ------------ FIX: request only steps present in ECMWF S2S -----------
            # ECMWF S2S allows only steps that are present for BOTH the variable and that run.
            # If a year fails (APIException: expected N, got 0), try with available steps only.
            try:
                download_s2s_hindcast(
                    server=server,
                    variable=varname,
                    param=param,
                    init_date_str=d.strftime("%Y-%m-%d"),
                    steps=WEEK2_STEPS,
                    target_file=basefn
                )
            except Exception as e:
                print(f"Failed to download {varname} for {d.year}: {e}")
                # Try again with only steps that are available for this run
                # For simplicity, try a reduced list with fallback (e.g. some years have shorter runs)
                fallback_steps = [s for s in WEEK2_STEPS if s <= 240]
                if len(fallback_steps) > 1:
                    try:
                        print(f"Retrying with fallback steps: {fallback_steps}")
                        download_s2s_hindcast(
                            server=server,
                            variable=varname,
                            param=param,
                            init_date_str=d.strftime("%Y-%m-%d"),
                            steps=fallback_steps,
                            target_file=basefn
                        )
                    except Exception as ee:
                        print(f"Retry failed for {varname} {d.year}: {ee}")
                else:
                    print(f"Could not download data for {varname} {d.year}")
    # Compute climatologies over years for week 2 April, for HK
    climatologies = {}
    for varname in VARIABLE_PARAMS.keys():
        print(f"\n=== Computing climatology for {varname} (Hong Kong, 7–13 April, {years[0]}–{years[-1]}) ===")
        clim = compute_model_climatology(varname, years, DATA_DIR)
        climatologies[varname] = clim
        print(f"{varname}: Control mean={clim['control_mean']:.3f}, std={clim['control_std']:.3f}, "
              f"Ens mean={clim['ensemble_mean']:.3f}, std={clim['ensemble_std']:.3f}")
    # Plotting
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
