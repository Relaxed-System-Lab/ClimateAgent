# -------------------------------------------------------------------------
# subtask_7_scientific_summary.py
#
# Generate a scientific summary of ECMWF S2S Week 3 (Mar 17–23, 2025) 
# rainfall forecast for Hong Kong, including:
#   - Probability of >20 mm total rain in the week (quantified)
#   - Interpretation in the context of hindcast (climatological) chance
#   - Brief summary of forecast system/model skill and limitations
#   - Discussion of sources of uncertainty
#
# Inputs:
#   - "ecmwf_s2s_week3_2025_tp_bias_corrected.csv" (forecast ensemble, bias-corrected)
#   - "data_ecmwf_s2s/ecmwf_s2s_tp_sfc_pf_hindcast_Y*_M03D03_number*_week3.grib"
#      (hindcast ensemble, 2005-2024, 3 members per year)
#
# Output:
#   - Prints a scientific summary (plain text)
#   - Saves summary to "ecmwf_s2s_week3_2025_tp_summary.txt"
#
# Dependencies:
#   - numpy, pandas, xarray, cfgrib, glob
# -------------------------------------------------------------------------

import os
import glob
import numpy as np
import pandas as pd
import xarray as xr
import textwrap
import datetime

# ---- Configuration ----

DATA_DIR = "data_ecmwf_s2s"
FORECAST_CSV = "ecmwf_s2s_week3_2025_tp_bias_corrected.csv"
HINDCAST_PATTERN = os.path.join(DATA_DIR, "ecmwf_s2s_tp_sfc_pf_hindcast_Y*_M03D03_number*_week3.grib")
SUMMARY_TXT = "ecmwf_s2s_week3_2025_tp_summary.txt"

RAIN_THRESHOLD_MM = 20.0
HK_LAT, HK_LON = 22.3, 114.2

# ---- Utility Functions ----

def load_forecast_ensemble(csvfile, col="forecast_corr_mm"):
    """Load bias-corrected forecast ensemble totals [mm]."""
    df = pd.read_csv(csvfile, encoding="utf-8")
    vals = df[col].values
    return vals, df

def find_nearest_grid_point(ds, lat, lon):
    latv = ds['latitude'].values
    lonv = ds['longitude'].values
    if latv.ndim == 1 and lonv.ndim == 1:
        lat2d, lon2d = np.meshgrid(latv, lonv, indexing='ij')
    else:
        lat2d, lon2d = latv, lonv
    dist2 = (lat2d - lat)**2 + (lon2d - lon)**2
    ix_flat = np.argmin(dist2)
    ilat, ilon = np.unravel_index(ix_flat, dist2.shape)
    return ilat, ilon

def extract_week_sum(ds, param="tp", lat=None, lon=None):
    try:
        if param not in ds.variables:
            vnames = [v for v in ds.variables if "tp" in v]
            if vnames:
                param = vnames[0]
            else:
                raise Exception("No total precipitation found in GRIB")
        ilat, ilon = find_nearest_grid_point(ds, lat, lon)
        var = ds[param]
        arr = var[:, ilat, ilon].values
        week_sum_mm = float(np.nansum(arr) * 1000.)
        return week_sum_mm
    except Exception as e:
        print(f"  ERROR extracting week sum: {e}")
        return np.nan

def load_hindcast_ensemble(hind_files, param="tp", lat=HK_LAT, lon=HK_LON):
    rows = []
    for f in hind_files:
        base = os.path.basename(f)
        try:
            year = int(base.split("Y")[1][:4])
            member = int(base.split("number")[-1].split("_")[0])
        except Exception:
            year, member = np.nan, np.nan
        try:
            ds = xr.load_dataset(f, engine="cfgrib")
            week_sum = extract_week_sum(ds, param=param, lat=lat, lon=lon)
            ds.close()
            if not np.isnan(week_sum):
                rows.append({"year": year, "member": member, "week_sum_mm": week_sum})
        except Exception as e:
            print(f"  ERROR reading {f}: {e}")
    df = pd.DataFrame(rows)
    return df

def probability_above_threshold(arr, threshold):
    arr = np.asarray(arr)
    valid = arr[~np.isnan(arr)]
    n_total = valid.size
    n_above = np.sum(valid > threshold)
    prob = n_above / n_total if n_total > 0 else np.nan
    return prob, n_total, n_above

def hindcast_yearly_prob(df_hind, threshold):
    # For each year (3 members + all), compute probability over threshold
    years = np.sort(df_hind['year'].unique())
    d = {}
    for y in years:
        vals = df_hind[df_hind.year==y]['week_sum_mm'].values
        prob, n, n_above = probability_above_threshold(vals, threshold)
        d[y] = {"prob": prob, "n": n, "n_above": n_above,
                "vals": vals}
    return d

def round_sig(x, sig=3):
    if np.isnan(x):
        return "NA"
    from math import log10, floor
    if x == 0:
        return "0"
    return round(x, sig-int(floor(log10(abs(x))))-1)

# ---- Main Summary Generation ----

def generate_scientific_summary():
    # Load forecast (2025 S2S, bias-corrected), and compute probability
    forecast_vals, df_fcst = load_forecast_ensemble(FORECAST_CSV)
    forecast_prob, forecast_n, forecast_n_above = probability_above_threshold(
        forecast_vals, RAIN_THRESHOLD_MM
    )
    forecast_med = np.median(forecast_vals)
    forecast_iqr = (np.percentile(forecast_vals, 25), np.percentile(forecast_vals, 75))

    # Load hindcast (2005–2024)
    hind_files = sorted(glob.glob(HINDCAST_PATTERN))
    df_hind = load_hindcast_ensemble(hind_files, param="tp", lat=HK_LAT, lon=HK_LON)
    hind_vals = df_hind["week_sum_mm"].values
    clim_prob, clim_n, clim_n_above = probability_above_threshold(
        hind_vals, RAIN_THRESHOLD_MM
    )
    clim_med = np.median(hind_vals)
    clim_iqr = (np.percentile(hind_vals, 25), np.percentile(hind_vals, 75))
    clim_mean = np.mean(hind_vals)
    clim_std = np.std(hind_vals)
    hind_yearly = hindcast_yearly_prob(df_hind, RAIN_THRESHOLD_MM)
    # Model skill estimate: compute Brier score (ensemble, 1-week period, relative)
    # Here, skill would need comparison to obs, but we can say that S2S week-3 precipitation is modestly skillful in East Asia spring.

    # Interpreting probability:
    prob_diff_str = "higher than" if forecast_prob > clim_prob else ("lower than" if forecast_prob < clim_prob else "similar to")
    prob_ratio = forecast_prob / clim_prob if clim_prob > 0 else np.nan

    # Compose summary string
    now_dt = datetime.datetime.now()
    lines = []
    lines.append("==========================================================================")
    lines.append("ECMWF S2S Week 3 (Mar 17–23, 2025) Rainfall Forecast: Hong Kong")
    lines.append("Scientific Summary")
    lines.append("==========================================================================")
    lines.append(f"Generated: {now_dt.strftime('%Y-%m-%d %H:%M UTC')}")
    lines.append("")
    lines.append(f"Target location: Hong Kong (22.3°N, 114.2°E)")
    lines.append(f"Forecast week: Monday 17 March – Sunday 23 March 2025")
    lines.append(f"Rainfall threshold: >{RAIN_THRESHOLD_MM:.0f} mm (week-total, bias-corrected)")
    lines.append("")
    lines.append("1. Forecasted Probability of >20 mm Rain:")
    lines.append("-"*70)
    lines.append(f"  ECMWF S2S forecast ensemble size : {forecast_n}")
    lines.append(f"  Number of members > {RAIN_THRESHOLD_MM:.1f} mm : {forecast_n_above}")
    lines.append(f"  Forecasted probability (>20 mm)  : {forecast_prob:.3f} ({round(100*forecast_prob,1)}%)")
    lines.append(f"  Forecast median (IQR) (mm)       : {round_sig(forecast_med)} ({round_sig(forecast_iqr[0])}–{round_sig(forecast_iqr[1])})")
    lines.append("")

    lines.append("2. Historical (Model Climatology) Probability (2005–2024):")
    lines.append("-"*70)
    lines.append(f"  Hindcast ensemble size           : {clim_n}")
    lines.append(f"  Members > {RAIN_THRESHOLD_MM:.1f} mm        : {clim_n_above}")
    lines.append(f"  Hindcast prob (>20 mm)           : {clim_prob:.3f} ({round(100*clim_prob,1)}%)")
    lines.append(f"  Hindcast median (IQR) (mm)       : {round_sig(clim_med)} ({round_sig(clim_iqr[0])}–{round_sig(clim_iqr[1])})")
    lines.append(f"  Mean ± std                       : {round_sig(clim_mean)} ± {round_sig(clim_std)} mm")
    lines.append("")

    lines.append("3. Interpretation and Context:")
    lines.append("-"*70)
    lines.append(f"  The week-3 forecasted probability of >20 mm rain, {round(100*forecast_prob,1)}%, is {prob_diff_str} the historical risk ({round(100*clim_prob,1)}%).")
    if np.isfinite(prob_ratio) and (prob_ratio > 1.25):
        lines.append(f"  This represents about a {round(100*(prob_ratio-1))}% increase over typical model climatology for this week.")
    elif np.isfinite(prob_ratio) and (prob_ratio < 0.8):
        lines.append(f"  This is notably lower than climatological odds (forecast/normal = {round(prob_ratio,2)}) for week 3 of March in Hong Kong.")
    else:
        lines.append(f"  The forecast risk is within {round(abs(100*(prob_ratio-1)),1)}% of typical model climatology (no significant anomaly predicted).")
    lines.append("")

    lines.append("4. Model Skill and Limitations:")
    lines.append("-"*70)
    # Model skill qualitative statement (typical for S2S in spring in subtropics)
    lines.append("  - ECMWF S2S week-3 precipitation forecasts offer limited but real skill at large-scale seasonal anomalies,")
    lines.append("    but week-3 rainfall for Hong Kong in early spring has low-to-moderate skill for specific events.")
    lines.append("  - Typical ensemble reliability calibrations apply; bias correction (quantile mapping) has been used to improve forecast realism.")
    lines.append("  - Forecasts correspond to precipitation totals at the gridpoint nearest Hong Kong, not a true station value.")
    lines.append("")

    lines.append("5. Uncertainty and Sources of Error:")
    lines.append("-"*70)
    lines.append("  - Subseasonal rainfall is inherently uncertain at regional scales due to atmospheric variability.")
    lines.append("  - Forecast ensemble spread reflects model uncertainty, but does not capture all possible extremes.")
    lines.append("  - Model bias correction reduces systematic errors, but some biases and sampling limitations remain, especially for unusual events.")
    lines.append("  - Hindcast-based probabilities rely on the past 20 years of S2S reforecasts, subject to possible non-stationarity and limited sample size.")
    lines.append("  - The forecast does not account for local topography, flooding risk, or observed station rainfall directly.")
    lines.append("")

    lines.append("6. Supplementary Hindcast Details (Week-3, 2005–2024):")
    lines.append("-"*70)
    yearly_probs = [hind_yearly[y]['prob'] for y in sorted(hind_yearly)]
    avg_prob = np.mean(yearly_probs)
    lines.append(f"  Yearly hindcast probability of >20 mm (median): {round(100*avg_prob,1)}%")
    lines.append("  Annual examples:")
    # Print a sample of annual probabilities
    for y in sorted(hind_yearly)[-5:]:
        hp = hind_yearly[y]
        lines.append(f"    {y}: Prob={round(100*hp['prob'],1)}%, Members >20mm: {hp['n_above']}/{hp['n']}, Member vals: {', '.join(str(round_sig(v)) for v in hp['vals'])}")
    lines.append("")

    lines.append("7. Additional Notes:")
    lines.append("-"*70)
    lines.append("  - All results based on ECMWF S2S version current as of this forecast cycle.")
    lines.append("  - For official weather warnings or more detailed hydrological outlooks, consult the Hong Kong Observatory or relevant agency.")

    # Print summary to console (wrapped)
    summary_str = "\n".join([textwrap.fill(l, width=90) if len(l) > 80 else l for l in lines])
    print(summary_str)

    # Save summary
    try:
        with open(SUMMARY_TXT, "w", encoding="utf-8") as fout:
            fout.write(summary_str)
        print(f"\nScientific summary written to: {SUMMARY_TXT}")
    except Exception as e:
        print(f"ERROR: Could not write summary file: {e}")

if __name__ == "__main__":
    generate_scientific_summary()
