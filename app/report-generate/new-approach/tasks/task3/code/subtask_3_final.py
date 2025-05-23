# -----------------------------------------------------------
# Subtask 3: Bias Correction of ECMWF S2S Forecasts for Precipitation
#
# Dataset: ECMWF S2S (Subseasonal-to-Seasonal Prediction Project) - Total Precipitation
# Source: ECMWF (origin: "ecmf")
# Level: Surface (levtype: "sfc")
# Type: cf (real-time Control Forecast), pf (perturbed - hindcast ensemble)
# Period: Week 3 of March (March 17–23), matching 00 UTC steps
# Variables: Total Precipitation (param 228228), surface
#
# TASK:
#   - Apply bias correction (quantile mapping or mean/variance adjustment) to the raw
#     (week-3) forecast using hindcast model climatology for Hong Kong.
#   - Perform correction for each ensemble member individually.
#   - Output result as pandas DataFrame for subsequent forecast postprocessing.
#
# INPUTS:
#   - Real-time forecast: data_ecmwf_s2s/ecmwf_s2s_tp_sfc_cf_20250303_week3.grib
#   - Hindcast ensembles: data_ecmwf_s2s/ecmwf_s2s_tp_sfc_pf_hindcast_Y{year}_M03D03_number{n}_week3.grib
#
# KEY LOCATIONS:
#   - Hong Kong center: 22.3°N, 114.2°E
#   - All fields are extracted at the gridpoint nearest Hong Kong
#
# OUTPUT (in memory):
#   - DataFrame (`df_corr`) with columns:
#      ['member', 'forecast_raw_mm', 'forecast_corr_mm']  (per ensemble)
#   - (Optionally) Save bias-corrected values to CSV or npy for forecast use
#
# DEPENDENCIES:
#   - xarray, cfgrib, numpy, pandas, scipy
#   - (cfgrib: for GRIB file reading)
# -----------------------------------------------------------

import os
import glob
import numpy as np
import pandas as pd
import xarray as xr
import scipy.stats

# -----------------------------
# User and data configuration
# -----------------------------

DATA_DIR = "data_ecmwf_s2s"

# Real-time forecast file (control or single member of forecast ensemble)
FORECAST_FILE = os.path.join(DATA_DIR, "ecmwf_s2s_tp_sfc_cf_20250303_week3.grib")

# Hindcast files pattern (for all ensemble members and years)
HINDCAST_PATTERN = os.path.join(DATA_DIR, "ecmwf_s2s_tp_sfc_pf_hindcast_Y*_M03D03_number*_week3.grib")

# If multiple forecast ensemble members are available, use e.g. glob to find all
FORECAST_FILES = [FORECAST_FILE]  # Modify to glob if using forecast members

# Parameter to correct
PARAM = "tp"  # "tp" for total precipitation

# Coordinate: Hong Kong (nearest gridpoint)
HK_LAT, HK_LON = 22.3, 114.2

# Correction method: "quantile_mapping" or "meanvar"
CORRECTION_METHOD = "quantile_mapping"  # "meanvar" also available

# Output options
OUTPUT_BIAS_CORRECTED_CSV = "ecmwf_s2s_week3_2025_tp_bias_corrected.csv"

# -----------------------------
# Utility Functions
# -----------------------------

def find_nearest_grid_point(ds, lat, lon):
    """
    Find the nearest gridpoint to (lat, lon) in a DataSet.
    Returns (ilat, ilon) indexes.
    """
    # ECMWF S2S data is (lat, lon) arrays
    lat_arr = ds['latitude'].values
    lon_arr = ds['longitude'].values
    # If 1D, expand to meshgrid
    if lat_arr.ndim == 1 and lon_arr.ndim == 1:
        lat2d, lon2d = np.meshgrid(lat_arr, lon_arr, indexing='ij')
    else:
        lat2d, lon2d = lat_arr, lon_arr
    dist2 = (lat2d - lat) ** 2 + (lon2d - lon) ** 2
    flat_idx = np.argmin(dist2)
    ilat, ilon = np.unravel_index(flat_idx, lat2d.shape)
    return ilat, ilon

def extract_week_sum(ds, param="tp", lat=None, lon=None):
    """
    Extract the sum of param over week (all steps in GRIB),
    at (lat, lon) nearest gridpoint.
    Returns: float (week sum), or np.nan on error.
    """
    # Usually, time dimension is named "time"
    # Precipitation values are accumulated per step, but S2S archive usually provides values at each day (often no double accumulation)
    try:
        # Find the variable -- prefer "tp" or similar
        if param not in ds.variables:
            # Try other names
            param_vars = [v for v in ds.variables if "tp" in v]
            if param_vars:
                param = param_vars[0]
            else:
                raise Exception(f"Parameter '{param}' not found in GRIB file variables: {ds.variables.keys()}")
        # Get all times/steps
        if lat is not None and lon is not None:
            ilat, ilon = find_nearest_grid_point(ds, lat, lon)
            # Find proper index names if 1D coords
            # try to use x,y indexes if dims are [latitude, longitude] or [lat, lon]
            grid_var = ds[param]
            if ("latitude" in grid_var.dims) and ("longitude" in grid_var.dims):
                arr = grid_var[:, ilat, ilon].values
            elif ("lat" in grid_var.dims) and ("lon" in grid_var.dims):
                arr = grid_var[:, ilat, ilon].values
            else:
                # Flatten and get closest point from 1D
                arr = grid_var[:, ...].values
                arr = arr.reshape((arr.shape[0], -1))
                arr = arr[:,0]
        else:
            # Global mean (should not be used)
            arr = ds[param].mean(dim=("latitude", "longitude"), skipna=True).values
        # Precipitation units are usually meters; convert to mm
        week_sum_m = np.nansum(arr)
        week_sum_mm = float(week_sum_m * 1000.)
        return week_sum_mm
    except Exception as e:
        print(f"  ERROR extracting sum for param {param}: {e}")
        return np.nan

def read_forecast_members(files, param, lat, lon):
    """
    Given a list of forecast files (each may be a member), extract (member, week_sum_mm)
    Returns: list of (member label, week_sum_mm)
    """
    results = []
    for f in files:
        # Extract member id from filename
        base = os.path.basename(f)
        # Try to parse member id (number=[N]) if present, else "cf"
        if "number" in base:
            member = base.split("number")[-1].split("_")[0]
        elif "_cf_" in base:
            member = "cf"
        else:
            member = base
        try:
            ds = xr.load_dataset(f, engine="cfgrib")
            week_sum_mm = extract_week_sum(ds, param=param, lat=lat, lon=lon)
            results.append((member, week_sum_mm))
            ds.close()
        except Exception as e:
            print(f"  ERROR reading forecast file '{f}': {e}")
    return results

def read_hindcast_climatology(files, param, lat, lon):
    """
    Read hindcast files: extract (year, member, week_sum_mm) for each.
    Returns:
      DataFrame [columns: year, member, week_sum_mm]
    """
    rows = []
    for f in files:
        base = os.path.basename(f)
        # Parse year and member
        try:
            y = int(base.split("Y")[1][:4])
            member = int(base.split("number")[-1].split("_")[0])
        except Exception:
            y, member = None, None
        try:
            ds = xr.load_dataset(f, engine="cfgrib")
            week_sum_mm = extract_week_sum(ds, param=param, lat=lat, lon=lon)
            if y is not None and member is not None:
                rows.append({"year": y, "member": member, "week_sum_mm": week_sum_mm})
            ds.close()
        except Exception as e:
            print(f"  ERROR reading hindcast file '{f}': {e}")
    df = pd.DataFrame(rows)
    return df

def meanvar_correction(f_raw, clim_mu, clim_sigma):
    """
    Mean/variance bias correction (simple scaling).
    If observed climatology available, can provide (obs_mu, obs_sigma) for further adjustment.
    """
    # Calculate mean and std of hindcast climatology
    f_mean, f_std = clim_mu, clim_sigma
    # For climatological mean bias correction (additive)
    f_corr = (f_raw - f_mean) / (f_std + 1e-9)  # Standardize
    f_corr = f_corr * f_std + f_mean           # Re-scale (no change, identity if only hindcast)
    # But if want to shift mean *to observed* in future, can set obs_mean, obs_std
    return f_corr

def quantile_mapping(f_raw, clim_week_mm, method="interp"):
    """
    Bias correction by Empirical Quantile Mapping.
    - f_raw: scalar or array (forecast week sum, mm)
    - clim_week_mm: hindcast model week sums, array-like
    Returns: mapped value(s) (array same shape as f_raw)
    """
    clim_week_mm = np.asarray(clim_week_mm)
    x = np.sort(clim_week_mm)
    # Estimate CDF for forecast
    # For each value in f_raw, compute percentile in model
    # Output is the empirical value at the same CDF as raw value, by interpolation
    if np.isscalar(f_raw):
        f_raw = np.array([f_raw])
    mapped = []
    for val in f_raw:
        # Empirical CDF for value
        perc = scipy.stats.percentileofscore(x, val, kind="weak") / 100.
        # Map to the same quantile in model climatology (identity if well-calibrated)
        if perc <= 0.:
            corr = x[0]
        elif perc >= 1.:
            corr = x[-1]
        else:
            # Interpolate
            cdf_vals = np.linspace(0, 1, len(x), endpoint=True)
            corr = np.interp(perc, cdf_vals, x)
        mapped.append(corr)
    mapped = np.array(mapped)
    return mapped.squeeze()

# -----------------------------
# Load Data and Bias Correct
# -----------------------------

def main():
    # 1. Gather all hindcast ensemble files (should be ~60 files: 20 years x 3 numbers)
    hindcast_files = sorted(glob.glob(HINDCAST_PATTERN))
    print(f"Loading {len(hindcast_files)} hindcast files ...")
    df_hind = read_hindcast_climatology(
        hindcast_files, param=PARAM, lat=HK_LAT, lon=HK_LON
    )
    # Error if not enough hindcast data
    if df_hind.empty:
        print("ERROR: No hindcast data loaded. Check input files.")
        return

    # 2. Read week-3 forecast(s)
    forecast_files = FORECAST_FILES
    forecast_results = read_forecast_members(
        forecast_files, param=PARAM, lat=HK_LAT, lon=HK_LON
    )
    if not forecast_results:
        print("ERROR: No forecast data loaded. Check input file.")
        return

    # Build forecast DataFrame
    df_fcst = pd.DataFrame(forecast_results, columns=["member", "forecast_raw_mm"])

    # 3. Bias correction for each forecast member
    hindcast_week_mm = df_hind["week_sum_mm"].values
    mu = np.nanmean(hindcast_week_mm)
    sigma = np.nanstd(hindcast_week_mm)

    # Correction per member
    forecast_corr_list = []
    for idx, row in df_fcst.iterrows():
        raw = row["forecast_raw_mm"]
        if CORRECTION_METHOD == "quantile_mapping":
            corr = quantile_mapping(raw, hindcast_week_mm)
        elif CORRECTION_METHOD == "meanvar":
            corr = meanvar_correction(raw, mu, sigma)
        else:
            raise ValueError("Unknown correction method: %s" % CORRECTION_METHOD)
        forecast_corr_list.append(corr)
    df_fcst["forecast_corr_mm"] = forecast_corr_list

    # Print results summary
    print("\nBias Correction Results (Forecast, Units: mm)\n")
    print(df_fcst)

    # 4. Optionally save as CSV
    try:
        df_fcst.to_csv(OUTPUT_BIAS_CORRECTED_CSV, index=False, encoding="utf-8")
        print(f"\nBias-corrected forecast written to: {OUTPUT_BIAS_CORRECTED_CSV}")
    except Exception as e:
        print(f"  ERROR writing output CSV: {e}")

    # 5. (OPTIONAL) Show hindcast climatology summary, for QC
    print("\nHindcast Climatology Summary (Week 3 total, mm):")
    print(df_hind.describe())

if __name__ == "__main__":
    main()
