# -----------------------------------------------------------
# Subtask 6: Visualization of ECMWF S2S Week 3 Rainfall Forecast and Climatology
#
# Visualizations included:
#   1. Histogram of bias-corrected week-3 ensemble precipitation for 2025,
#      with 20 mm threshold marked.
#   2. Time series plot: Hindcast (ensemble members, annual), showing probability
#      of >20mm in each year vs. ensemble spread; overlay forecast for 2025.
#   3. "Plume" plot (optional): All week-3 2025 forecast members vs. model
#      hindcast climatology (PDF/quantiles shaded).
#
# INPUTS (relative to working dir):
#   - "ecmwf_s2s_week3_2025_tp_bias_corrected.csv"
#       columns: ['member', 'forecast_raw_mm', 'forecast_corr_mm']
#   - Hindcast week-3 ensemble:
#       Each file: "data_ecmwf_s2s/ecmwf_s2s_tp_sfc_pf_hindcast_Y{year}_M03D03_number{n}_week3.grib"
#   - Uses cfgrib/xarray for GRIB reading (hindcast).
#
# OUTPUT:
#   - Three matplotlib figures, displayed and saved as PNG.
#
# DEPENDENCIES:
#   - numpy, pandas, matplotlib, xarray, cfgrib, glob, seaborn
# -----------------------------------------------------------

import os
import glob
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import xarray as xr

# Check and import seaborn; if not installed, inform user and exit
try:
    import seaborn as sns
except ImportError:
    import sys
    print(
        "\nERROR: The required Python package 'seaborn' is not installed.\n"
        "You can install it using pip:\n"
        "    pip install seaborn\n"
        "Please install seaborn and rerun the script.\n"
    )
    sys.exit(1)

# -----------------------------
# Configurations and constants
# -----------------------------

# File locations
DATA_DIR = "data_ecmwf_s2s"
BIAS_CORR_CSV = "ecmwf_s2s_week3_2025_tp_bias_corrected.csv"
HINDCAST_PATTERN = os.path.join(DATA_DIR, "ecmwf_s2s_tp_sfc_pf_hindcast_Y*_M03D03_number*_week3.grib")

# Hong Kong grid location for all extractions (nearest gridpoint)
HK_LAT, HK_LON = 22.3, 114.2

# Plot settings
RAIN_THRESHOLD_MM = 20.0

# Output plot filenames
OUTPUT_HIST = "figure_week3_2025_ensemble_histogram.png"
OUTPUT_TS = "figure_week3_hindcast_time_series.png"
OUTPUT_PLUME = "figure_week3_2025_forecast_plume.png"

# -----------------------------
# Utility functions
# -----------------------------

def find_nearest_grid_point(ds, lat, lon):
    """
    Find the nearest gridpoint indexes in a DataSet to the specified (lat, lon).
    Returns (ilat, ilon) tuple.
    """
    lat_arr = ds['latitude'].values
    lon_arr = ds['longitude'].values
    # ECMWF S2S is usually regular 1D lat/lon; mesh if necessary
    if lat_arr.ndim == 1 and lon_arr.ndim == 1:
        lat2d, lon2d = np.meshgrid(lat_arr, lon_arr, indexing='ij')
    else:
        lat2d, lon2d = lat_arr, lon_arr
    dist2 = (lat2d - lat) ** 2 + (lon2d - lon) ** 2
    flat_idx = np.argmin(dist2)
    ilat, ilon = np.unravel_index(flat_idx, dist2.shape)
    return ilat, ilon

def extract_week_sum(ds, param="tp", lat=None, lon=None):
    """
    Sum precipitation over week (all time steps in file) at (lat, lon) nearest gridpoint;
    units: mm
    """
    try:
        # param: commonly "tp"; if not found, look for "total_precipitation"
        if param not in ds.variables:
            param_vars = [v for v in ds.variables if "tp" in v]
            if param_vars:
                param = param_vars[0]
            else:
                raise Exception(f"Could not find expected precipitation variable (tp) in ds.variables")
        ilat, ilon = find_nearest_grid_point(ds, lat, lon)
        vard = ds[param]
        # time, lat, lon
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

def load_hindcast_table(hind_files, param="tp", lat=HK_LAT, lon=HK_LON):
    """
    Load hindcast data: returns DataFrame with columns [year, member, week_sum_mm]
    """
    rows = []
    for f in hind_files:
        base = os.path.basename(f)
        try:
            year = int(base.split("Y")[1][:4])
            member = int(base.split("number")[-1].split("_")[0])
        except Exception:
            year, member = None, None
        try:
            ds = xr.load_dataset(f, engine="cfgrib")
            week_sum = extract_week_sum(ds, param=param, lat=lat, lon=lon)
            ds.close()
            if year is not None and member is not None:
                rows.append({"year": year, "member": member, "week_sum_mm": week_sum})
        except Exception as e:
            print(f"  ERROR reading {f}: {e}")
    df = pd.DataFrame(rows)
    return df

def prob_above_threshold(arr, threshold):
    """
    Returns (prob, n_total, n_above) for array arr > threshold
    """
    arr = np.asarray(arr)
    arrv = arr[~np.isnan(arr)]
    n_total = arrv.size
    n_above = np.sum(arrv > threshold)
    prob = n_above / n_total if n_total > 0 else np.nan
    return prob, n_total, n_above

# -----------------------------
# Main visualization routine
# -----------------------------

def main():
    # -----------
    # 0. Load bias-corrected 2025 forecast members
    # -----------
    if not os.path.exists(BIAS_CORR_CSV):
        raise FileNotFoundError("Bias-corrected forecast CSV not found: %s" % BIAS_CORR_CSV)
    df_fcst = pd.read_csv(BIAS_CORR_CSV, encoding="utf-8")
    # Accept both 'forecast_corr_mm' and raw/mm
    forecast_vals = df_fcst["forecast_corr_mm"].values

    # -----------
    # 1. Load hindcast ensemble week sums (with multi-year, multi-member)
    # -----------
    hind_files = sorted(glob.glob(HINDCAST_PATTERN))
    df_hind = load_hindcast_table(hind_files, param="tp", lat=HK_LAT, lon=HK_LON)
    if df_hind.empty:
        raise RuntimeError("No hindcast data loaded (check GRIB files pattern and content).")
    # Organize: group by year for time-series, all for climatology
    years = np.sort(df_hind['year'].unique())

    # -----------
    # 2. Histogram: 2025 ensemble, threshold
    # -----------
    plt.figure(figsize=(8,5))
    n, bins, patches = plt.hist(forecast_vals, bins=np.arange(0, max(50, forecast_vals.max()+8), 4),
                                alpha=0.75, color='royalblue', edgecolor='black', label='2025 Forecast members')
    plt.axvline(RAIN_THRESHOLD_MM, color='red', linestyle='--', lw=2, label=f'Threshold: {RAIN_THRESHOLD_MM:.0f} mm')
    # Stacked: can overlay hindcast climatology for reference
    sns.kdeplot(df_hind["week_sum_mm"], color='darkgrey', lw=2, label='Hindcast model climatology', fill=True, alpha=0.20)
    plt.title('ECMWF S2S Week 3 (Mar 17–23, 2025)\nForecast Precipitation Ensemble (Hong Kong)')
    plt.xlabel('Week-total precip (mm)')
    plt.ylabel('Number of ensemble members')
    plt.legend(loc='upper right', fontsize='medium')
    plt.tight_layout()
    plt.savefig(OUTPUT_HIST, dpi=150)
    print(f"Saved: {OUTPUT_HIST}")

    # -----------
    # 3. Time series of hindcast probabilities & values (yearly probabilities etc)
    # -----------
    yearly_ps = []
    yearly_median = []
    yearly_q25 = []
    yearly_q75 = []
    yearly_max = []
    yearly_min = []
    for y in years:
        vals = df_hind[df_hind.year==y]["week_sum_mm"].values
        p, n, n_above = prob_above_threshold(vals, RAIN_THRESHOLD_MM)
        yearly_ps.append(p)
        yearly_median.append(np.nanmedian(vals))
        yearly_q25.append(np.nanpercentile(vals, 25))
        yearly_q75.append(np.nanpercentile(vals, 75))
        yearly_max.append(np.nanmax(vals))
        yearly_min.append(np.nanmin(vals))
    years_arr = np.array(years)
    # The forecast for 2025
    fcst_prob, fcst_n, fcst_n_above = prob_above_threshold(forecast_vals, RAIN_THRESHOLD_MM)
    fcst_med = np.nanmedian(forecast_vals)
    fcst_q25 = np.nanpercentile(forecast_vals, 25)
    fcst_q75 = np.nanpercentile(forecast_vals, 75)
    # Plot: probabilities of >20mm for each hindcast year; overlay 2025 forecast
    fig, ax1 = plt.subplots(figsize=(10,5))
    color = 'tab:blue'
    ax1.plot(years_arr, yearly_ps, '-o', color=color, label='Hindcast prob(>20mm)')
    ax1.hlines(np.mean(yearly_ps), years_arr[0], years_arr[-1], color='tab:blue', linestyle='dashed', label='Hindcast mean prob')
    # Add 2025 point
    ax1.plot([2025], [fcst_prob], 'o', color='crimson', markersize=11, label='2025 Forecast prob')
    ax1.set_ylabel('Probability >20 mm', color=color)
    ax1.set_xlabel('Year')
    ax1.set_ylim(-0.05, 1.05)
    ax1.tick_params(axis='y', labelcolor=color)
    # Twin axis: spread of members for reference
    ax2 = ax1.twinx()
    ax2.plot(years_arr, yearly_median, '--', color='grey', label='Hindcast median')
    ax2.fill_between(years_arr, yearly_q25, yearly_q75, color='grey', alpha=0.2, label='Hindcast IQR')
    ax2.scatter([2025], [fcst_med], marker='*', s=90, color='teal', label='2025 Forecast median')
    ax2.set_ylabel('Week-total precipitation (mm)', color='grey')
    ax2.tick_params(axis='y', labelcolor='grey')
    plt.title('Week 3 of March: Probability of >20 mm Rain (ECMWF S2S, Hong Kong)')
    # Legends combined: use fig.legend instead of plt.legend on twinx axes
    lines1, labs1 = ax1.get_legend_handles_labels()
    lines2, labs2 = ax2.get_legend_handles_labels()
    fig.legend(lines1 + lines2, labs1 + labs2, loc='upper right', fontsize='medium', bbox_to_anchor=(0.98, 0.98))
    plt.tight_layout()
    plt.savefig(OUTPUT_TS, dpi=150)
    print(f"Saved: {OUTPUT_TS}")

    # -----------
    # 4. "Plume" plot (all hindcast and forecast members as swarms, with PDFs)
    # -----------
    plt.figure(figsize=(10,6))
    # Plot climatology as swarm
    sns.stripplot(y=df_hind["week_sum_mm"], x=np.zeros_like(df_hind["week_sum_mm"]), color='gray',
                  alpha=0.65, jitter=0.18, marker='o', size=5, label='Hindcast ensemble')
    # Overlay KDE for climatology
    sns.kdeplot(y=df_hind["week_sum_mm"], color='gray', fill=True, alpha=0.07, linewidth=1.7)
    # Forecast members as vertical swarm
    sns.stripplot(y=forecast_vals, x=np.ones_like(forecast_vals), color='crimson',
                  size=9, marker='D', alpha=0.8, label='2025 forecast')
    # KDE for forecast (only for sense; small N)
    if len(forecast_vals) > 1:
        sns.kdeplot(y=forecast_vals, color='crimson', fill=True, alpha=0.18, lw=2)
    # Mark 20 mm threshold
    plt.axhline(RAIN_THRESHOLD_MM, color='red', linestyle='--', linewidth=2, label=f'Threshold: {RAIN_THRESHOLD_MM:.0f} mm')
    # Ticks and labels
    plt.xticks([0,1], ["Hindcast\n(2005–2024)", "Forecast\n2025"])
    plt.ylabel("Week-total precip (mm)")
    plt.title("ECMWF S2S: Distribution of Week 3 Rainfall\n(Hong Kong, Hindcast vs. 2025 Forecast Ensemble)")
    plt.gca().set_xlim(-0.5,1.5)
    plt.ylim(0, max(50, forecast_vals.max()+10, df_hind["week_sum_mm"].max()+10))
    plt.legend(loc='upper left', fontsize='medium')
    plt.tight_layout()
    plt.savefig(OUTPUT_PLUME, dpi=150)
    print(f"Saved: {OUTPUT_PLUME}")

    # -----------
    # 5. Show plots
    # -----------
    plt.show()

if __name__ == "__main__":
    main()
