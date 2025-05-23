# -----------------------------------------------------------
# Subtask 5: Compare ECMWF S2S Week 3 Forecast Probability of >20 mm Rain
#            with Climatological (Hindcast) Probability for Hong Kong
#
# Main Task:
#   Forecast the chance of >20 mm week-total rain in Week 3 of March 2025 at Hong Kong.
#
# This Script (subtask_5_compare_climatology_vs_forecast.py):
#   - Computes the climatological (model hindcast) probability of >20 mm rainfall in
#     Week 3 of March for Hong Kong, using ECMWF S2S hindcast ensembles (20 years x 3 members: 2005–2024).
#   - Compares this climatological probability to the 2025 forecasted probability (output of subtask 4).
#   - Prints and saves a summary of results: both probabilities, counts, and discussion of significance.
#
# Inputs:
#   - Bias-corrected forecast ensemble CSV:
#       "ecmwf_s2s_week3_2025_tp_bias_corrected.csv"
#     (from subtask 3, columns: ["member", "forecast_raw_mm", "forecast_corr_mm"])
#   - Hindcast ensemble GRIB files (60 files, 2005–2024, 3 members per year), e.g.:
#       "data_ecmwf_s2s/ecmwf_s2s_tp_sfc_pf_hindcast_Y2005_M03D03_number1_week3.grib"
#
# Dependencies:
#   - numpy, pandas, xarray, cfgrib, glob
#
# Output:
#   - Prints both probabilities (hindcast and forecast), total/above counts.
#   - Optionally saves a summary as a text file.
#
# -----------------------------------------------------------

import os
import glob
import numpy as np
import pandas as pd
import xarray as xr

# -----------------------------------------------------------
# Configurations and Constants
# -----------------------------------------------------------

# Directory and file names
DATA_DIR = "data_ecmwf_s2s"
HINDCAST_PATTERN = os.path.join(DATA_DIR, "ecmwf_s2s_tp_sfc_pf_hindcast_Y*_M03D03_number*_week3.grib")
BIAS_CORR_CSV = "ecmwf_s2s_week3_2025_tp_bias_corrected.csv"

# Precipitation threshold (mm)
THRESHOLD_MM = 20.0

# Hong Kong Lat/Lon
HK_LAT, HK_LON = 22.3, 114.2

# Hindcast year range and ensemble numbers
YR_START, YR_END = 2005, 2024
ENSEMBLE_NUMS = [1, 2, 3]

# Output summary text file
SUMMARY_TXT = "ecmwf_s2s_week3_2025_tp_prob_comparison.txt"

# -----------------------------------------------------------
# Utility functions
# -----------------------------------------------------------

def find_nearest_grid_point(ds, lat, lon):
    """
    Find the indexes of the nearest grid point to (lat, lon) in xarray DataSet.
    """
    lat_vals = ds['latitude'].values
    lon_vals = ds['longitude'].values
    # If 1D, mesh
    if lat_vals.ndim == 1 and lon_vals.ndim == 1:
        lat2d, lon2d = np.meshgrid(lat_vals, lon_vals, indexing='ij')
    else:
        lat2d, lon2d = lat_vals, lon_vals
    d2 = (lat2d - lat)**2 + (lon2d - lon)**2
    flat_idx = np.argmin(d2)
    ilat, ilon = np.unravel_index(flat_idx, d2.shape)
    return ilat, ilon

def extract_week_sum(ds, param="tp", lat=None, lon=None):
    """
    Extract the week-sum total precipitation (mm) at the nearest grid point to (lat, lon).
    Returns float (mm), or np.nan on error.
    """
    try:
        if param not in ds.variables:
            # Try alternatives
            param_vars = [v for v in ds.variables if "tp" in v]
            if param_vars:
                param = param_vars[0]
            else:
                raise Exception("No precipitation variable found in GRIB")
        # Index to nearest point
        ilat, ilon = find_nearest_grid_point(ds, lat, lon)
        vard = ds[param]
        # If [time, lat, lon]
        if ("latitude" in vard.dims and "longitude" in vard.dims):
            arr = vard[:, ilat, ilon].values
        elif ("lat" in vard.dims and "lon" in vard.dims):
            arr = vard[:, ilat, ilon].values
        else:
            arr = vard.values
            arr = arr.reshape((arr.shape[0], -1))[:,0]
        week_sum_mm = float(np.nansum(arr) * 1000.)
        return week_sum_mm
    except Exception as e:
        print(f"  ERROR extracting week sum: {e}")
        return np.nan

def read_hindcast_week_sums(files, param, lat, lon):
    """
    Read all hindcast files and extract (year, member, week_sum_mm) for each.
    Returns DataFrame: columns [year, member, week_sum_mm]
    """
    rows = []
    for f in files:
        base = os.path.basename(f)
        try:
            year = int(base.split("Y")[1][:4])
            number = int(base.split("number")[-1].split("_")[0])
        except Exception:
            year, number = None, None
        try:
            ds = xr.load_dataset(f, engine="cfgrib")
            week_sum = extract_week_sum(ds, param=param, lat=lat, lon=lon)
            ds.close()
            if year is not None and number is not None:
                rows.append({"year": year, "member": number, "week_sum_mm": week_sum})
        except Exception as e:
            print(f"  ERROR reading {f}: {e}")
    return pd.DataFrame(rows)

def compute_probability_over_threshold(arr, threshold):
    """
    Given 1D array of values, compute (probability, total count, number above threshold)
    """
    arr = np.asarray(arr)
    arr_valid = arr[~np.isnan(arr)]
    n_total = arr_valid.size
    n_above = np.sum(arr_valid > threshold)
    prob = n_above / n_total if n_total > 0 else np.nan
    return prob, n_total, n_above

def read_forecast_probability(csvfile, threshold):
    """
    Read bias-corrected forecast CSV and compute probability of exceeding threshold.
    """
    df = pd.read_csv(csvfile, encoding="utf-8")
    if "forecast_corr_mm" not in df.columns:
        raise ValueError("Expected column 'forecast_corr_mm' in forecast CSV.")
    arr = df["forecast_corr_mm"].values
    prob, n_total, n_above = compute_probability_over_threshold(arr, threshold)
    return prob, n_total, n_above, df

# -----------------------------------------------------------
# Main routine
# -----------------------------------------------------------

def main():
    print("---------- ECMWF S2S Week 3 Rainfall Probability Comparison ----------\n")
    print("Hong Kong (22.3N, 114.2E)")
    print(f"Target threshold: > {THRESHOLD_MM:.1f} mm week-total precipitation\n")
    print("Step 1: Calculating CLIMATOLOGICAL (hindcast) probability based on 2005–2024 S2S hindcasts ...")

    # Gather all hindcast files
    hind_files = sorted(glob.glob(HINDCAST_PATTERN))
    if len(hind_files) == 0:
        print("ERROR: No hindcast files found.")
        return

    # Read all hindcast sums
    df_clim = read_hindcast_week_sums(
        files=hind_files, param="tp", lat=HK_LAT, lon=HK_LON
    )

    if df_clim.empty:
        print("ERROR: No valid hindcast sums extracted.")
        return

    # Calculate probability in model climatology
    prob_clim, n_clim_total, n_clim_above = compute_probability_over_threshold(
        df_clim["week_sum_mm"].values, threshold=THRESHOLD_MM
    )

    print(f"  Hindcast ensemble size: {n_clim_total} (years x members)")
    print(f"  Hindcast members > {THRESHOLD_MM:.1f} mm: {n_clim_above}")
    print(f"  Climatological probability (> {THRESHOLD_MM:.1f} mm): {prob_clim:.3f}\n")

    print("Step 2: Calculating FORECASTED probability for March 2025 S2S ...")
    # Read forecast (bias-corrected) probability from CSV file
    try:
        prob_fcst, n_fcst_total, n_fcst_above, df_fcst = read_forecast_probability(
            BIAS_CORR_CSV, threshold=THRESHOLD_MM
        )
    except Exception as e:
        print(f"ERROR: Problem reading forecast file: {e}")
        return

    print(f"  Forecast ensemble size             : {n_fcst_total}")
    print(f"  Forecast members > {THRESHOLD_MM:.1f} mm : {n_fcst_above}")
    print(f"  Forecast probability (> {THRESHOLD_MM:.1f} mm): {prob_fcst:.3f}\n")

    # Print both probabilities side-by-side
    print("---------------------------------------------------------------------")
    print("   Metric                        |      Hindcast     |   Forecast")
    print("---------------------------------------------------------------------")
    print(f"   Probability (> {THRESHOLD_MM:.1f} mm) |   {prob_clim:.3f}          |   {prob_fcst:.3f}")
    print(f"   Number above threshold        |   {n_clim_above}/{n_clim_total}    |   {n_fcst_above}/{n_fcst_total}")
    print("---------------------------------------------------------------------")
    if prob_fcst > prob_clim:
        rel = "HIGHER than historical"
    elif prob_fcst < prob_clim:
        rel = "LOWER than historical"
    else:
        rel = "EQUAL to historical"
    print(f"  --> The forecasted chance is {rel} average.\n")

    # Optional: Save summary
    try:
        with open(SUMMARY_TXT, "w", encoding="utf-8") as f:
            f.write("ECMWF S2S Week 3 Forecast Probability (>20 mm precipitation) vs. Climatology\n")
            f.write("==========================================================================\n")
            f.write(f"Hong Kong (22.3N, 114.2E), Week 3 of March (forecast: 2025-03-17 to 2025-03-23)\n\n")
            f.write(f"Rainfall threshold: > {THRESHOLD_MM:.1f} mm week-total\n\n")
            f.write("HINDCAST (model climatology, 2005–2024):\n")
            f.write(f"  Ensemble size (years x members): {n_clim_total}\n")
            f.write(f"  Number > {THRESHOLD_MM:.1f} mm           : {n_clim_above}\n")
            f.write(f"  Probability              : {prob_clim:.3f}\n\n")
            f.write("FORECAST 2025 S2S (bias-corrected):\n")
            f.write(f"  Ensemble size                   : {n_fcst_total}\n")
            f.write(f"  Number > {THRESHOLD_MM:.1f} mm           : {n_fcst_above}\n")
            f.write(f"  Probability              : {prob_fcst:.3f}\n")
            f.write(f"\nINTERPRETATION: The forecast probability is {rel} model climatology.\n")
            f.write("\nDetails of hindcast and forecast (week-total precipitation, mm):\n\n")
            f.write("Hindcast (climatology) week sums (first 10 rows):\n")
            f.write(df_clim.head(10).to_string(index=False))
            f.write("\n\nForecast member values:\n")
            f.write(df_fcst[["member", "forecast_corr_mm"]].to_string(index=False))
        print(f"\nSummary written to: {SUMMARY_TXT}")
    except Exception as e:
        print(f"WARNING: Could not write summary file: {e}")

if __name__ == "__main__":
    main()
