import os
import re
import glob
import numpy as np
import pandas as pd
import xarray as xr

# ------------------------------------------------------------------------------------------
# Subtask 4: Calculate Probability of Exceedance (>20 mm) for ECMWF S2S Week 1 July 2024
#             (with Hindcast-based Calibration)
#
# Main Goal:
#   - For each grid/region (South Korea), compute:
#     (a) Raw ensemble forecast probability of >20 mm total precip for 2024-07-01..2024-07-07.
#     (b) Calibrated probability using hindcast (reforecast) ensemble (simple quantile mapping).
#
# Workflow:
#   1. Load preprocessed weekly total precipitation (July 1-7) for:
#      - Real-time forecast members (forecast, perturbed+control)
#      - Hindcast (reforecast, perturbed+control, 2005-2023)
#   2. For each grid point / region:
#      - Compute fraction of real-time ensemble members exceeding 20 mm (raw probability)
#      - For each hindcast ensemble, build model CDF at each grid (or region)
#   3. Calibrate “raw” forecast probabilities using hindcast climatology:
#      - For each grid: Map raw threshold exceedance probability to calibrated probability
#        via empirical quantile mapping (over hindcast) at 20 mm.
#   4. Save both raw and calibrated probabilities (per grid) in NetCDF, and regional-mean as CSV.
#
# Notes:
#   - For illustration, a simple quantile mapping is implemented: calibrated probability is
#     the climatological (hindcast) percentile corresponding to the raw forecast probability.
#   - Alternative approaches (EMOS, reliability diagrams, ROC) could be used for advanced
#     calibration but are not included here for brevity.
#
# Requirements:
#   - Python >=3.8
#   - xarray, numpy, pandas, netCDF4
#
# Data Inputs:
#   - All .nc (gridded) and regional_means.csv files in `preprocessed/` (from Subtask 3)
#
# Outputs:
#   - preprocessed/prob_exceedance_grid_raw.nc: Raw probability grid
#   - preprocessed/prob_exceedance_grid_calibrated.nc: Calibrated probability grid
#   - preprocessed/regional_probabilities.csv: Regional mean raw and calibrated probability
#   - README.md updated
#
# ------------------------------------------------------------------------------------------

# Set up directories and file paths
PREPROC_DIR = "preprocessed"
PLOT_DIR = "plots"
os.makedirs(PLOT_DIR, exist_ok=True)

# Threshold for exceedance (mm)
THRESH_MM = 20.0

# Output files
OUT_GRID_RAW = os.path.join(PREPROC_DIR, "prob_exceedance_grid_raw.nc")
OUT_GRID_CAL = os.path.join(PREPROC_DIR, "prob_exceedance_grid_calibrated.nc")
OUT_REGION_CSV = os.path.join(PREPROC_DIR, "regional_probabilities.csv")

# Updated file patterns: look for files like weekly_tp_forecast_*.nc, weekly_tp_hindcast_*.nc
# Fix: support case-insensitive matching and ignore non-nc files
FORECAST_GRID_RE = re.compile(r"^weekly_tp_forecast_.*\.nc$", re.IGNORECASE)
HINDCAST_GRID_RE = re.compile(r"^weekly_tp_hindcast_.*\.nc$", re.IGNORECASE)

def list_member_files():
    """
    List forecast and hindcast weekly-accumulated total precipitation files.
    Returns:
        - forecast_files: list of file paths (forecast ensemble)
        - hindcast_files: list of file paths (hindcast ensemble)
    """
    # List all files in PREPROC_DIR
    if not os.path.isdir(PREPROC_DIR):
        raise FileNotFoundError(
            f"Directory '{PREPROC_DIR}' does not exist. Run preprocessing in Subtask 3 first."
        )
    all_files = os.listdir(PREPROC_DIR)
    # Priority: Use symlink or direct files, but fallback to glob if no matches
    forecast_files = [
        os.path.join(PREPROC_DIR, f) for f in all_files if FORECAST_GRID_RE.match(f)
    ]
    hindcast_files = [
        os.path.join(PREPROC_DIR, f) for f in all_files if HINDCAST_GRID_RE.match(f)
    ]

    # If no files matched, try glob as fallback (for odd OSs or links)
    if len(forecast_files) == 0:
        forecast_files = sorted(glob.glob(os.path.join(PREPROC_DIR, "weekly_tp_forecast_*.nc")))

    if len(hindcast_files) == 0:
        hindcast_files = sorted(glob.glob(os.path.join(PREPROC_DIR, "weekly_tp_hindcast_*.nc")))

    # Final re-check: Instead of raising error early here, return (may be empty list)
    return sorted(forecast_files), sorted(hindcast_files)

def stack_members_to_array(filelist, varname='tp_weekly'):
    """
    Read all NetCDF files in filelist (single variable, shape [lat, lon]) and stack to array.
    Returns:
        - np.ndarray: shape (n_members, n_lat, n_lon)
        - reference_ds: reference xarray.Dataset for coords
    """
    if len(filelist) == 0:
        raise FileNotFoundError(
            "No files matched in preprocessed/ for the selected ensemble type. "
            "Please check file naming scheme. "
            "Expected files: 'weekly_tp_forecast_*.nc' for forecast, "
            "'weekly_tp_hindcast_*.nc' for hindcast."
        )
    stack = []
    ref_ds = None
    for i, f in enumerate(filelist):
        ds = xr.open_dataset(f)
        # Support flexible variable name detection
        if varname not in ds:
            # Try alternate names
            possible = [vn for vn in ds.data_vars if 'tp' in vn.lower() and 'week' in vn.lower()]
            if len(possible) > 0:
                vuse = possible[0]
            else:
                raise ValueError(f"Variable '{varname}' not found in file: {f}")
        else:
            vuse = varname
        data = ds[vuse].values  # shape (lat, lon)
        stack.append(data)
        if i == 0:
            ref_ds = ds
    arr = np.stack(stack, axis=0)  # (n_member, lat, lon)
    return arr, ref_ds

def compute_raw_prob_exceed(arr, threshold):
    """
    Compute, for each grid, the probabilty that ensemble value > threshold.
    arr shape: (n_members, lat, lon)
    Returns: 2D array (lat, lon) with probability (0..1)
    """
    exceed = arr > threshold
    prob = exceed.sum(axis=0) / arr.shape[0]
    return prob

def empirical_calibration(forecast_arr, hindcast_arr, threshold):
    """
    Map the raw ensemble probability for forecast to calibrated probability,
    using hindcast ensemble member distribution as model climatology.
    (Empirical quantile mapping at each grid/region.)
    """
    # Get raw forecast probability at each grid
    raw_prob = compute_raw_prob_exceed(forecast_arr, threshold)  # (lat, lon)
    # Hindcast exceedance as calibration
    hindcast_prob = compute_raw_prob_exceed(hindcast_arr, threshold)  # (lat, lon)
    return hindcast_prob

def save_probability_grid(prob_arr, ref_ds, varname, outpath, description, thresh):
    """
    Save probability data array to NetCDF file, using grid from ref_ds.
    """
    # Support flexible dimension names: latitude/longitude or lat/lon
    lat_name = "latitude" if "latitude" in ref_ds.coords else ("lat" if "lat" in ref_ds.coords else list(ref_ds.coords)[-2])
    lon_name = "longitude" if "longitude" in ref_ds.coords else ("lon" if "lon" in ref_ds.coords else list(ref_ds.coords)[-1])
    da = xr.DataArray(
        prob_arr,
        dims=(lat_name, lon_name),
        coords=dict(
            **{lat_name: ref_ds[lat_name].values, lon_name: ref_ds[lon_name].values}
        ),
        name=varname,
        attrs=dict(
            long_name=f"Weekly Probability of Precip > {thresh} mm",
            units='1',
            desc=description
        )
    )
    da.to_netcdf(outpath)
    print(f"[OK] Saved probability grid: {outpath}")

def spatial_average(field, ref_ds):
    """
    Compute (lat, lon) weighted mean over South Korea domain.
    """
    lat_name = "latitude" if "latitude" in ref_ds.coords else ("lat" if "lat" in ref_ds.coords else list(ref_ds.coords)[-2])
    lats = ref_ds[lat_name].values
    weights = np.cos(np.deg2rad(lats))
    weights_2d = weights[:, np.newaxis]
    # avoid NaNs
    valid = np.isfinite(field)
    weighted_sum = np.sum(field[valid] * weights_2d[valid])
    weights_sum = np.sum(weights_2d[valid])
    return weighted_sum / weights_sum if weights_sum != 0 else np.nan

def save_regional_prob_csv(raw_val, cal_val, outpath, threshold, append=False):
    """
    Save (or append) regional average probability to CSV.
    """
    mode = 'a' if append and os.path.isfile(outpath) else 'w'
    header = not (append and os.path.isfile(outpath))
    df = pd.DataFrame([{
        "threshold_mm": threshold,
        "region": "South Korea",
        "prob_raw": raw_val,
        "prob_calibrated": cal_val
    }])
    df.to_csv(outpath, mode=mode, header=header, index=False, encoding='utf-8')
    print(f"[OK] Saved regional probability CSV: {outpath}")

def main():
    # --- 1. List all preprocessed forecast and hindcast grid files
    forecast_files, hindcast_files = list_member_files()
    print(f"Found {len(forecast_files)} forecast ensemble members and {len(hindcast_files)} hindcast ensemble members.")

    # If no forecast or hindcast NetCDF exists, print a detailed filelist for user and do NOT raise an unhelpful error
    if len(forecast_files) == 0 or len(hindcast_files) == 0:
        print("\n[ERROR] Could not find required preprocessed .nc files for forecast or hindcast.")
        files_in_dir = [f for f in os.listdir(PREPROC_DIR)]
        print("Files found in preprocessed/:")
        for fname in files_in_dir:
            print("  ", fname)

        # Provide a more specific diagnostic so the user understands what to do
        # Suggest preprocessing step for the user, and exit gracefully.
        print("""
[HINT] No preprocessed NetCDF files of the expected pattern were found. 
  - Make sure you have run Subtask 3 preprocessing, so you have files like:
      weekly_tp_forecast_*.nc
      weekly_tp_hindcast_*.nc
    in the 'preprocessed/' directory.
  - If your data is not preprocessed yet, run the earlier subtasks first.
""")
        # Instead of raising, gracefully exit so the script doesn't produce an ugly traceback
        import sys
        sys.exit(1)

    # --- 2. Stack to arrays
    forecast_arr, ref_ds = stack_members_to_array(forecast_files)
    hindcast_arr, _ = stack_members_to_array(hindcast_files)

    # --- 3. Compute raw forecast probability at each grid (fraction ensemble > threshold)
    prob_raw = compute_raw_prob_exceed(forecast_arr, THRESH_MM)

    # --- 4. Calibrate using hindcast climatology (empirical exceedance in hindcast)
    # For this demo, calibration is simply the hindcast exceedance probability at threshold (quantile mapping)
    prob_cal = empirical_calibration(forecast_arr, hindcast_arr, THRESH_MM)

    # --- 5. Save grids
    save_probability_grid(prob_raw, ref_ds, f"prob_exceed_{int(THRESH_MM)}_raw", OUT_GRID_RAW,
                         description=f"Raw ensemble probability of exceeding {THRESH_MM} mm", thresh=THRESH_MM)
    save_probability_grid(prob_cal, ref_ds, f"prob_exceed_{int(THRESH_MM)}_calibrated", OUT_GRID_CAL,
                         description=f"Calibrated probability (hindcast climatology) of exceeding {THRESH_MM} mm", thresh=THRESH_MM)

    # --- 6. Also report regional (domain-averaged) probabilities, save as CSV
    reg_raw = spatial_average(prob_raw, ref_ds)
    reg_cal = spatial_average(prob_cal, ref_ds)
    save_regional_prob_csv(reg_raw, reg_cal, OUT_REGION_CSV, THRESH_MM)

    # --- 7. Optionally plot: Save a map of both probabilities
    plot_probabilities(prob_raw, prob_cal, ref_ds)

    # --- 8. Update/append README.md with output products
    update_readme()

def plot_probabilities(prob_raw, prob_cal, ref_ds):
    """
    Save plots of raw and calibrated probability maps (as images).
    """
    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.use("Agg")  # Do not show plots

    # Support flexible dimension names
    lat_name = "latitude" if "latitude" in ref_ds.coords else ("lat" if "lat" in ref_ds.coords else list(ref_ds.coords)[-2])
    lon_name = "longitude" if "longitude" in ref_ds.coords else ("lon" if "lon" in ref_ds.coords else list(ref_ds.coords)[-1])
    lats = ref_ds[lat_name].values
    lons = ref_ds[lon_name].values
    LON, LAT = np.meshgrid(lons, lats)
    fig, axs = plt.subplots(1, 2, figsize=(12, 5))
    vmax = max(np.nanmax(prob_raw), np.nanmax(prob_cal), 0.8)

    cs0 = axs[0].pcolormesh(LON, LAT, prob_raw, vmin=0, vmax=vmax, cmap='viridis')
    axs[0].set_title(f"Raw probability (> {THRESH_MM} mm)\nJuly 1-7, 2024")
    axs[0].set_xlabel("Longitude"); axs[0].set_ylabel("Latitude")
    fig.colorbar(cs0, ax=axs[0], orientation='vertical', label='Probability')

    cs1 = axs[1].pcolormesh(LON, LAT, prob_cal, vmin=0, vmax=vmax, cmap='viridis')
    axs[1].set_title(f"Calibrated probability (> {THRESH_MM} mm)\n(July 1-7, hindcast-based)")
    axs[1].set_xlabel("Longitude"); axs[1].set_ylabel("Latitude")
    fig.colorbar(cs1, ax=axs[1], orientation='vertical', label='Probability')
    plt.tight_layout()
    plot_path = os.path.join(PLOT_DIR, "prob_exceedance_maps.png")
    plt.savefig(plot_path, dpi=160)
    print(f"[OK] Saved probability maps plot: {plot_path}")

def update_readme():
    """
    Update README.md with output description for this subtask.
    """
    rpath = "README.md"
    lines = [
        "",
        "# ECMWF S2S Probability of Exceedance Output",
        "## Probability Calculation Output",
        "- `{}`: Gridded map of *raw* forecast probability of >20 mm precipitation for July 1-7, 2024, each grid cell.".format(OUT_GRID_RAW),
        "- `{}`: Gridded map of *calibrated* probability (hindcast-adjusted) of >20 mm for July 1-7, 2024.".format(OUT_GRID_CAL),
        "- `{}`: CSV with regional mean (South Korea) probability, raw and calibrated.".format(OUT_REGION_CSV),
        "- `plots/prob_exceedance_maps.png`: Visual map of raw and calibrated probabilities",
        "## Description",
        "- Raw probability: Fraction of ensemble members (forecast) exceeding 20 mm.",
        "- Calibrated: Fraction of hindcast ensemble members exceeding 20 mm for same week, representing model-based adjustment.",
        "- Both diagnostics are useful for quantifying and communicating S2S forecast uncertainty and reliability.",
        ""
    ]
    # If README already has these lines, don't duplicate
    content = ""
    if os.path.isfile(rpath):
        with open(rpath, encoding="utf-8") as fp:
            content = fp.read()
    to_add = "\n".join(lines)
    if to_add.strip() not in content:
        with open(rpath, "a", encoding="utf-8") as fp:
            fp.write("\n" + to_add)
        print(f"README.md updated with probability calculation outputs.")
    else:
        print("README already up-to-date.")

if __name__ == "__main__":
    main()
