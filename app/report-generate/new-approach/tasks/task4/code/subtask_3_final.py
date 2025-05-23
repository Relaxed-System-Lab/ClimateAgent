# ------------------------------------------------------------------------------------------
# Script to Preprocess and Aggregate ECMWF S2S Total Precipitation Data for July Week 1, 2024
#
# Subtask: Preprocess and Aggregate Data
#   - For each ensemble member (forecast and reforecast), compute weekly-accumulated total precipitation
#     over 2024-07-01 to 2024-07-07.
#   - Save outputs in a directory (one NetCDF/CSV per member or combined).
#   - For each grid point (or regional average over South Korea), aggregate for both forecast
#     and reforecast (hindcast) ensembles.
#
# Inputs:
#   - All forecast and reforecast (hindcast) downloaded file paths as per README.md.
#   - Files are GRIB, containing 24-hourly or multi-step accumulated total precipitation.
#   - South Korea bounding box: 33°N–39°N, 124°E–132°E.
#
# Outputs:
#   - For each member (forecast and hindcast), a weekly total precipitation field over the South Korea domain
#     (as gridded output and optionally regional-mean).
#   - Output directory: `preprocessed`.
#
# Usage:
#   - Place this script in the project root, ensure necessary Python libraries are installed.
#   - Run directly. Script will output files and update README.md.
#
# Requirements:
#   - Python >=3.8
#   - eccodes, cfgrib, xarray, numpy, pandas
#
# Notes:
#   - Works for both forecast and hindcast (all relevant files as described in README.md).
#   - Computation is robust to missing or extra forecast steps (as long as covers target week).
#
# ------------------------------------------------------------------------------------------

import os
import glob
import re
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import xarray as xr

# Set constants and directories
DATA_DIR = os.path.join("data")
OUTPUT_DIR = os.path.join("preprocessed")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ECMWF param code for total precipitation (mm): 228228
TP_GRIB_CODE = 228228

# Target domain: South Korea bounding box
LAT_MIN, LAT_MAX = 33.0, 39.0
LON_MIN, LON_MAX = 124.0, 132.0

# Target week period (inclusive)
TARGET_DATE_START = np.datetime64("2024-07-01")
TARGET_DATE_END   = np.datetime64("2024-07-07")

# Regex Patterns for filename parsing
FORECAST_RE = re.compile(
    r"228228_ecmf_forecast_sfc_(cf|pf)_date-(\d{4}-\d{2}-\d{2})(?:_mem(\d+))?\.grib$")
HINDCAST_RE = re.compile(
    r"228228_ecmf_hindcast_sfc_(cf|pf)_date-(\d{4}-\d{2}-\d{2})(?:_mem(\d+))?_hdate-(\d{4}-\d{2}-\d{2})\.grib$")

# Helper: crop domain (handles longitude 0-360 and -180-180)
def crop_domain(ds):
    # Ensure longitude in [0,360] or [0, 360->-180,180 conversion]
    lon_name = "longitude" if "longitude" in ds.coords else "lon"
    lat_name = "latitude" if "latitude" in ds.coords else "lat"
    if ds[lon_name].max() > 180:
        # ECMWF S2S is 0-360, but domain is 124-132
        domain = ds.where(
            (ds[lat_name] >= LAT_MIN) & (ds[lat_name] <= LAT_MAX) &
            (ds[lon_name] >= LON_MIN) & (ds[lon_name] <= LON_MAX), drop=True)
    else:
        # If -180/180, adjust accordingly
        lon1 = LON_MIN
        lon2 = LON_MAX
        domain = ds.where(
            (ds[lat_name] >= LAT_MIN) & (ds[lat_name] <= LAT_MAX) &
            (ds[lon_name] >= lon1) & (ds[lon_name] <= lon2), drop=True)
    return domain

def get_tp_variable_name(ds):
    # ECMWF S2S via cfgrib/xarray is usually 'tp', 'total_precipitation', or 'unknown'
    candidates = [v for v in ds.data_vars if v in ('tp', 'total_precipitation')]
    if candidates:
        return candidates[0]
    # fallback: search by units=mm or long_name
    for v in ds.data_vars:
        var = ds[v]
        attrs = var.attrs
        if attrs.get('long_name','').lower() == 'total precipitation':
            return v
        if attrs.get('units','').lower() == 'mm':
            return v
    # Otherwise fallback to first variable
    return list(ds.data_vars)[0]

def read_grib_file(filepath):
    # Try to open with xarray/cfgrib, catch errors
    try:
        ds = xr.open_dataset(filepath, engine="cfgrib")
    except Exception as e:
        print(f"[ERROR] Could not read {filepath} as GRIB: {e}")
        return None
    return ds

def get_step_datetimes(ds):
    # ECMWF S2S: for accumulated variables, step is forecast hour since initialization.
    # ds.coords usually include 'step', 'time' (init), maybe 'valid_time'
    base_time = pd.to_datetime(ds['time'].values[0])
    steps = ds['step'].values  # numpy.timedelta64[ns]
    dt_list = []
    for s in steps:
        # Handle both int (hour) and np.timedelta64
        if isinstance(s, np.timedelta64):
            delta = pd.to_timedelta(s)
            dt = base_time + delta
        else:
            delta = timedelta(hours=int(s))
            dt = base_time + delta
        dt_list.append(dt)
    return np.array(dt_list)

def accumulated_weekly_precip(ds):
    # Returns np.array [lat, lon] of total-precip for target week
    tpvar = get_tp_variable_name(ds)
    steps = ds['step'].values
    valid_times = get_step_datetimes(ds)
    tp = ds[tpvar].values  # Should be shape (step, lat, lon)

    # Find indices for target period
    target_mask = (valid_times >= TARGET_DATE_START) & (valid_times <= TARGET_DATE_END)
    if not np.any(target_mask):
        raise ValueError("Target week not found in valid_time steps.")

    # For ECMWF S2S, totalprecip is usually forecast *accumulated* from init
    # So, to get total over an interval: diff(A(t2), A(t1)), not sum.
    # Find start/end step indices (use first and last in mask)
    idx_start = np.argmax(target_mask)
    idx_end = len(target_mask) - 1 - np.argmax(target_mask[::-1])

    # For weekly sum: total = A(t_end) - A(t_start-1)
    # If idx_start == 0, then first included step, so total = A(idx_end)
    if idx_start == 0:
        total = tp[idx_end, :, :]
    else:
        total = tp[idx_end, :, :] - tp[idx_start - 1, :, :]

    return total, ds

def spatial_average(field, ds):
    # Weighted spatial average over lat/lon
    lat_name = "latitude" if "latitude" in ds.coords else "lat"
    lats = ds[lat_name].values
    weights = np.cos(np.deg2rad(lats))
    # weights shape: (n_lat, ) => expand to lat/lon grid
    # Assume gridded field shape is (lat, lon)
    weighted = field * weights[:, np.newaxis]
    avg = weighted.sum() / weights[:, np.newaxis].sum()
    return avg

def save_agg_results_netcdf(arr, ds, outpath, meta):
    # Save accumulated weekly field as NetCDF, with attributes.
    da = xr.DataArray(
        arr,
        dims=('latitude', 'longitude'),
        coords=dict(
            latitude=ds.latitude.values,
            longitude=ds.longitude.values,
        ),
        name='tp_weekly',
        attrs=dict(
            long_name='Weekly Accumulated Total Precipitation',
            units='mm',
            start_date=str(TARGET_DATE_START),
            end_date=str(TARGET_DATE_END),
            **meta
        )
    )
    da.to_netcdf(outpath)
    print(f"[OK] Saved grid to {outpath}")

def save_regional_mean_csv(val, meta, outpath):
    # Save regional mean value for this member as CSV (append if exists)
    df = pd.DataFrame([{**meta, 'tp_weekly_mean_mm': float(val)}])
    header = not os.path.isfile(outpath)
    df.to_csv(outpath, mode='a', header=header, index=False, encoding='utf-8')

def process_one_file(filepath, is_hindcast):
    # Returns info dict: meta (forecast/hindcast, cf/pf, date/member/hdate), grid_file, mean_file
    fname = os.path.basename(filepath)
    if is_hindcast:
        m = HINDCAST_RE.match(fname)
        if not m:
            print(f"[SKIP] Not a recognized hindcast file: {fname}")
            return
        type_str, date, mem, hdate = m.groups()
        mem = None if mem is None else int(mem)
        meta = dict(type='hindcast', ens_type=type_str, init_date=date, member=mem, hdate=hdate)
        out_prefix = f"weekly_tp_hindcast_{type_str}_"
        out_prefix += f"date-{date}"
        if mem is not None:
            out_prefix += f"_mem{mem}"
        out_prefix += f"_hdate-{hdate}"
    else:
        m = FORECAST_RE.match(fname)
        if not m:
            print(f"[SKIP] Not a recognized forecast file: {fname}")
            return
        type_str, date, mem = m.groups()
        mem = None if mem is None else int(mem)
        meta = dict(type='forecast', ens_type=type_str, init_date=date, member=mem)
        out_prefix = f"weekly_tp_forecast_{type_str}_"
        out_prefix += f"date-{date}"
        if mem is not None:
            out_prefix += f"_mem{mem}"

    # Read grib data and crop
    ds = read_grib_file(filepath)
    if ds is None:
        print(f"[ERROR] Skipping {fname}")
        return
    ds_crop = crop_domain(ds)
    try:
        total_field, ds_slice = accumulated_weekly_precip(ds_crop)
    except Exception as e:
        print(f"[ERROR] Failed weekly accumulation for {fname}: {e}")
        return

    # Save grid output
    grid_outfile = os.path.join(OUTPUT_DIR, out_prefix + ".nc")
    save_agg_results_netcdf(total_field, ds_slice, grid_outfile, meta)

    # Compute and save domain-mean
    regmean = spatial_average(total_field, ds_slice)
    mean_outfile = os.path.join(OUTPUT_DIR, "regional_means.csv")
    save_regional_mean_csv(regmean, meta, mean_outfile)
    return dict(meta=meta, grid_file=grid_outfile, regmean=regmean, mean_file=mean_outfile)

def find_all_forecast_hindcast_files():
    # Scan data dir for all available forecast and hindcast files by pattern
    all_files = glob.glob(os.path.join(DATA_DIR, "*.grib"))
    forecast_files = []
    hindcast_files = []
    for f in all_files:
        fname = os.path.basename(f)
        if FORECAST_RE.match(fname):
            forecast_files.append(f)
        elif HINDCAST_RE.match(fname):
            hindcast_files.append(f)
    return forecast_files, hindcast_files

def main():
    # -------------- PROCESS ALL FILES --------------
    forecast_files, hindcast_files = find_all_forecast_hindcast_files()
    print(f"# Found {len(forecast_files)} forecast and {len(hindcast_files)} hindcast GRIB files.")

    # Process forecasts
    print("Processing real-time forecast ensemble members...")
    for f in forecast_files:
        process_one_file(f, is_hindcast=False)
    # Process hindcasts
    print("Processing hindcast/reforecast ensemble members...")
    for f in hindcast_files:
        process_one_file(f, is_hindcast=True)

    print("# Finished aggregating all available forecast and hindcast members.")

    # -------------- UPDATE README.md ---------------
    update_readme()

def update_readme():
    # Append/Update README.md with preprocessing outputs
    README = "README.md"
    with open(README, "a", encoding="utf-8") as f:
        f.write("\n\n# ECMWF S2S Preprocessing Output\n")
        f.write("## Preprocessed Files in `preprocessed/`\n")
        for fname in sorted(os.listdir(OUTPUT_DIR)):
            fpath = os.path.join(OUTPUT_DIR, fname)
            if fname.endswith(".nc"):
                f.write(f"- `{fpath}`\n")
                f.write("    - Weekly total precipitation field (gridded) for week 1 July 2024, one member/period.\n")
            elif fname.endswith(".csv") and fname.startswith("regional"):
                f.write(f"- `{fpath}`\n")
                f.write("    - Table of regional-mean weekly total precipitation [mm], all members (forecast and hindcast).\n")
        f.write("\n## Preprocessing Description\n")
        f.write("- For each ensemble member (forecast and reforecast), computed accumulated total precipitation for 2024-07-01 to 2024-07-07.\n")
        f.write("- Output includes:\n")
        f.write("  - NetCDF files with grid of weekly total precipitation for each member\n")
        f.write("  - CSV with regional (South Korea) average for each member, for later calibration and probability computation.\n")
        f.write("- Domain: 33–39°N, 124–132°E (South Korea bounding box)\n")
        f.write("- Units: mm (consistent with ECMWF param 228228)\n")
    print("README.md updated with preprocessing outputs.")

if __name__ == "__main__":
    main()
