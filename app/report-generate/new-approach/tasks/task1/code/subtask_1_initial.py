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
# - Steps: Download data for 2-metre temperature and total precipitation for week 2 (appropriate step ranges)
# - Optionally, script computes model climatologies for the given week over Hong Kong (approximate location lat: 22.3N, lon: 114.2E)
# - Optionally, if ERA5 data is available at the user site, can compare model to observed climatology
# - Requires: `ecmwf-api-client`, `xarray`, `numpy`, `pandas`, `matplotlib`
#
# BEFORE RUNNING: 
# - Must have valid ECMWF API key set up in ~/.ecmwfapirc
# - Optionally, set up direct download folder and permissions
# ----------------------------------------

import os
import datetime
import numpy as np
import pandas as pd
import xarray as xr
import matplotlib.pyplot as plt
from ecmwfapi import ECMWFDataServer

# ------------------------------ #
# Parameters: user may customize #
# ------------------------------ #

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

# For Hong Kong (approximate)
HK_LAT = 22.3
HK_LON = 114.2
HK_LOCATION_NAME = "HongKong"

# Hindcast years available
YEAR_START = 2005
YEAR_END = 2024

# Forecast step settings (hours since forecast start for S2S ECMWF init 00 UTC Thursday)
# For S2S ECMWF, forecast steps are in 24-hour increments, step0 = 0h, step1=24h, ...
# Week 2 (7 days after start): days 7-13 -> 144-312h (start inclusive, end exclusive)
WEEK2_START_STEP = 144  # 6*24, start of day 7
WEEK2_END_STEP = 312    # 13*24, end of day 13 (exclusive)

# ------------------------------ #
# Helper Functions               #
# ------------------------------ #

def ensure_dir(dirname):
    if not os.path.isdir(dirname):
        os.makedirs(dirname)

def get_closest_thursday(year, month, day):
    """
    Given a target date, return the date of the Thursday within 3 days (prefers previous if equidistant).
    """
    target = datetime.date(year, month, day)
    weekday = target.weekday()  # Monday=0, ... Thursday=3
    offset = (3 - weekday)      # Thursday is 3
    thursday = target + datetime.timedelta(days=offset)
    # ensure we don't go outside the same April week
    while thursday.month != month:
        thursday -= datetime.timedelta(days=7)
    return thursday

def get_hindcast_init_dates(year_start, year_end, month, day):
    """
    Compute list of Thursdays (hindcast initializations) corresponding to the target week.
    (S2S ECMWF reforecasts are initialized once per week on Thursdays.)
    """
    dates = []
    for year in range(year_start, year_end+1):
        thursday = get_closest_thursday(year, month, day)
        dates.append(thursday)
    return dates

def download_s2s_hindcast(server, variable, param, init_date, steps, target_file):
    """
    Download S2S hindcast data for specified variable and initialization date.
    Only for levtype='sfc', type='cf' (control) and 'pf' (perturbed) is straightforward.
    """
    steps_str = "/".join(str(s) for s in steps)
    # Download control forecast (type='cf')
    print(f"Downloading {variable} (control) for {init_date} steps {steps_str} ...")
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": str(init_date),
        "expver": "prod",
        "levtype": LEVEL_TYPE,
        "model": "glob",
        "origin": MODEL_ORIGIN,
        "param": param,
        "step": steps_str,
        "stream": "enfh",             # hindcast
        "time": "00:00:00",
        "type": "cf",
        "target": target_file.replace(".grib", ".cf.grib"),
        "hdate": str(init_date)
    })
    # Download perturbed forecasts (type='pf')
    print(f"Downloading {variable} (perturbed) for {init_date} steps {steps_str} ...")
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": str(init_date),
        "expver": "prod",
        "levtype": LEVEL_TYPE,
        "model": "glob",
        "origin": MODEL_ORIGIN,
        "param": param,
        "step": steps_str,
        "stream": "enfh",
        "time": "00:00:00",
        "type": "pf",
        "target": target_file.replace(".grib", ".pf.grib"),
        "hdate": str(init_date)
    })

def grib_to_xarray(filename):
    """
    Open GRIB file with xarray. Requires cfgrib backend.
    """
    try:
        ds = xr.open_dataset(filename, engine="cfgrib")
        return ds
    except Exception as e:
        print(f"Could not open {filename}: {e}")
        return None

def select_hongkong_point(ds, lat=HK_LAT, lon=HK_LON, lon_name='longitude', lat_name='latitude'):
    """
    Select grid point closest to Hong Kong from dataset.
    """
    lat_idx = np.abs(ds[lat_name]-lat).argmin().item()
    lon_shifted = ds[lon_name]
    # Works for ECMWF (0-360 or -180-180), but correct to [0,360] if needed:
    if lon > 180 and lon_shifted.max() < 180:
        lon = lon - 360
    lon_idx = np.abs(lon_shifted - lon).argmin().item()
    return dict({lat_name: lat_idx, lon_name: lon_idx})

def compute_weekly_mean(ds, varname, steps):
    """
    Compute mean for variable over required steps (representing a week).
    For TP, compute mean or sum as appropriate.
    """
    # ECMWF S2S TP is accumulated from forecast start; for daily means,
    # difference consecutive steps.
    if varname == "tp":
        # steps must include the full interval boundaries, e.g. 144, 168, ..., 312
        # We'll compute daily increments, sum for week
        d = ds.sel(step=steps)
        tp_accum = d['tp'].values
        # Assumes step ordering, e.g. [144,168,192,216,240,264,288,312]
        daily_tp = np.diff(tp_accum, axis=0)
        weekly_tp = daily_tp.sum(axis=0)
        return weekly_tp
    else:
        d = ds.sel(step=steps)
        return d[varname].mean(dim="step").values

def compute_model_climatology(var, years, data_dir):
    """
    Computes the model hindcast climatology for Hong Kong over the given range of years.
    Assumes all required grib files are available in data_dir as '{var}_{year}.cf.grib', '{var}_{year}.pf.grib'
    Returns (mean, std) for control forecast and ensemble.
    """
    values_cf = []
    ensemble_values = []
    for idx, year in enumerate(years):
        fn_cf = os.path.join(data_dir, f"{var}_{year}.cf.grib")
        fn_pf = os.path.join(data_dir, f"{var}_{year}.pf.grib")
        ds_cf = grib_to_xarray(fn_cf)
        ds_pf = grib_to_xarray(fn_pf)
        if ds_cf is None or ds_pf is None:
            print(f"Skipping {year} due to missing data.")
            continue
        point = select_hongkong_point(ds_cf)
        if var == "tp":
            # For TP, must use all steps (e.g. 144,168,...,312)
            steps = sorted(list(set(ds_cf['step'].values) & set(range(WEEK2_START_STEP, WEEK2_END_STEP+24, 24))))
        else:
            # For 2T, can use all steps available in week 2
            steps = sorted(list(set(ds_cf['step'].values) & set(range(WEEK2_START_STEP, WEEK2_END_STEP, 24))))
        # Control forecast
        value_cf = compute_weekly_mean(ds_cf.isel(**point), var, steps)
        values_cf.append(value_cf)
        # Ensemble (over 'number')
        if ("number" in ds_pf.dims):
            pf_values = []
            for member in range(ds_pf.dims["number"]):
                member_ds = ds_pf.isel(number=member, **point)
                pf_value = compute_weekly_mean(member_ds, var, steps)
                pf_values.append(pf_value)
            pf_values = np.array(pf_values)
            ensemble_values.append(np.mean(pf_values))
        else:
            print(f"Perturbed forecast data missing 'number' for {year}")

    mean_cf = np.nanmean(values_cf)
    std_cf = np.nanstd(values_cf)
    mean_pf = np.nanmean(ensemble_values)
    std_pf = np.nanstd(ensemble_values)
    return {"control_mean": mean_cf, "control_std": std_cf,
            "ensemble_mean": mean_pf, "ensemble_std": std_pf}

# ------------------------------ #
# Main steps                     #
# ------------------------------ #

def main():
    ensure_dir(DATA_DIR)
    # Step 1: Get list of initialization dates (Thursdays for week 2 of April)
    init_dates = get_hindcast_init_dates(YEAR_START, YEAR_END, WEEK2_START['month'], WEEK2_START['day'])
    print(f"Downloading for init dates:")
    for d in init_dates:
        print(f"  {d.isoformat()}")
    # Steps for week 2
    week2_steps = list(range(WEEK2_START_STEP, WEEK2_END_STEP+24, 24))
    print("Week 2 forecast steps (hours):", week2_steps)

    # Step 2: Download model hindcast data (per year and variable)
    server = ECMWFDataServer()

    for varname, param in VARIABLE_PARAMS.items():
        for d in init_dates:
            fname = os.path.join(DATA_DIR, f"{varname}_{d.year}.grib")
            if (os.path.exists(fname.replace(".grib", ".cf.grib")) and
                os.path.exists(fname.replace(".grib", ".pf.grib"))):
                print(f"Already downloaded: {fname}")
                continue
            download_s2s_hindcast(
                server=server,
                variable=varname,
                param=param,
                init_date=d.strftime("%Y-%m-%d"),
                steps=week2_steps,
                target_file=fname
            )

    # Step 3: Compute model climatologies over 2005-2024 for week 2 of April
    years = [d.year for d in init_dates]
    climatologies = {}
    for varname in VARIABLE_PARAMS.keys():
        print(f"\n=== Computing model climatology for {varname} (week 2 April, Hong Kong) ===")
        clim = compute_model_climatology(varname, years, DATA_DIR)
        climatologies[varname] = clim
        print(f"{varname}: Control mean={clim['control_mean']:.2f}, std={clim['control_std']:.2f}, "
              f"Ens mean={clim['ensemble_mean']:.2f}, std={clim['ensemble_std']:.2f}")

    # Optional: Visualization
    try:
        plt.figure(figsize=(8,4))
        t_clim = climatologies.get("2t", {})
        if t_clim:
            plt.bar(["Control", "Ensemble"], [t_clim["control_mean"], t_clim["ensemble_mean"]],
                   yerr=[t_clim["control_std"], t_clim["ensemble_std"]],
                   color=['b','c'], alpha=0.6)
            plt.ylabel("2m Temperature (K)")
            plt.title("ECMWF S2S Hindcast (2005–2024) 2m Temp Climatology (7–13 Apr), Hong Kong")
            plt.show()
        p_clim = climatologies.get("tp", {})
        if p_clim:
            plt.bar(["Control", "Ensemble"], [p_clim["control_mean"], p_clim["ensemble_mean"]],
                   yerr=[p_clim["control_std"], p_clim["ensemble_std"]],
                   color=['g','lime'], alpha=0.5)
            plt.ylabel("Total Precipitation (kg/m² = mm)")
            plt.title("ECMWF S2S Hindcast (2005–2024) Precip Climatology (7–13 Apr), Hong Kong")
            plt.show()
    except Exception as e:
        print("Plotting failed:", e)

    # Optional: Compare to observed (ERA5) climatology if user has access
    # (code can be added here)

if __name__ == "__main__":
    main()
