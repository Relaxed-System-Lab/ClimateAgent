# ------------------------------------------------------------
# Visualization and Reporting Script for Heatwave Probability
# ------------------------------------------------------------
# Subtask: Visualization and summary reporting for ECMWF S2S Tmax heatwave forecast
#
# Objective:
#   - Plot the distribution of historical (hindcast) weekly maxima with heatwave threshold indicated.
#   - Plot the distribution of 2025 forecast ensemble weekly maxima with threshold, and indicate
#     the fraction/probability of ensemble members exceeding the threshold.
#   - Produce a concise probability summary and key figures.
#   - Save plots in 'plots/' directory, update the 'README.md' as required.
#
# Inputs:
#   - 'data/preprocessed/all_hindcast_weekly_max.csv'
#   - 'data/preprocessed/forecast_exceedance_summary_2025-02-27.csv'
#   - 'data/preprocessed/heatwave_threshold_week2march.csv'
#
# Outputs:
#   - 'plots/heatwave_threshold_histogram.png' (already produced by previous subtask, will use if present)
#   - 'plots/forecast_ensemble_weeklymax_histogram_2025-02-27.png'
#   - README.md: New/updated sections describing these plots and the estimated probability
#
# Requirements:
#   - Python 3.7+
#   - numpy, pandas, matplotlib
#
# Usage:
#   python subtask_5_visualization_and_reporting.py
# ------------------------------------------------------------

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ----------------------------
# Configuration and Paths
# ----------------------------

PREPROC_DIR = os.path.join("data", "preprocessed")
PLOTS_DIR = "plots"
os.makedirs(PLOTS_DIR, exist_ok=True)
FORECAST_INIT_DATE = "2025-02-27"

HIST_MAX_FILE = os.path.join(PREPROC_DIR, "all_hindcast_weekly_max.csv")
THRESH_CSV_FILE = os.path.join(PREPROC_DIR, "heatwave_threshold_week2march.csv")
FCST_EXCEEDANCE_FILE = os.path.join(PREPROC_DIR, f"forecast_exceedance_summary_{FORECAST_INIT_DATE}.csv")

HIST_HISTOGRAM_FILE = os.path.join(PLOTS_DIR, "heatwave_threshold_histogram.png")  # consistent with previous script
FCST_HISTOGRAM_FILE = os.path.join(PLOTS_DIR, f"forecast_ensemble_weeklymax_histogram_{FORECAST_INIT_DATE}.png")

# ----------------------------
# Utility / Data-Access Functions
# ----------------------------

def load_hindcast_weekly_max(filepath):
    """Load pooled historical hindcast weekly maxima (degC), with year/member for annotation if needed."""
    df = pd.read_csv(filepath)
    return df

def load_forecast_exceedance(filepath):
    """Load per-member forecast weekly maxima and exceedance status."""
    df = pd.read_csv(filepath)
    return df

def load_threshold(filepath):
    """Load heatwave threshold from CSV."""
    df = pd.read_csv(filepath)
    val = float(df["threshold_C"].iloc[0])
    percentile = int(df["percentile"].iloc[0])
    return val, percentile

# ----------------------------
# Visualization: Plots
# ----------------------------

def plot_histogram_hindcast(hindcast_df, threshold, percentile, out_file):
    """Plot histogram of historical weekly Tmax with threshold."""
    vals = hindcast_df["weekly_max"].astype(np.float64)
    plt.figure(figsize=(7,5))
    plt.hist(vals, bins=16, color="#619CFF", edgecolor="k", alpha=0.80, label="Hindcast (reforecast) years/members")
    plt.axvline(threshold, color="crimson", linestyle="--", lw=2, label=f"{percentile}th percentile ({threshold:.2f} °C)")
    plt.xlabel("Weekly Max 2m Temperature (°C)")
    plt.ylabel("Number of Cases")
    plt.title("Hindcast Distribution of Weekly Max 2m Tmax\n(Week 2 March, Hong Kong, ECMWF S2S, 2005–2022)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_file, dpi=140)
    plt.close()
    print(f"[INFO] Saved hindcast histogram to {out_file}")

def plot_histogram_forecast(fcst_df, threshold, out_file, percentile):
    """Plot histogram of 2025 forecast ensemble weekly maxima, indicate members exceeding threshold."""
    vals = fcst_df["weekly_max"].astype(np.float64)
    exceeds = fcst_df["exceeds_threshold"]
    n_exceed = int(exceeds.sum())
    n_total = len(fcst_df)

    plt.figure(figsize=(7,5))
    # Separate bins for members below/above threshold
    below = vals[exceeds == 0]
    above = vals[exceeds == 1]
    bins = np.histogram(vals, bins='auto')[1]
    plt.hist([below, above],
             bins=bins,
             color=["#74C476", "#E41A1C"],
             alpha=0.82,
             label=[f"Below threshold ({n_total-n_exceed})", f"Exceeds threshold ({n_exceed})"])
    plt.axvline(threshold, color="crimson", linestyle="--", lw=2, label=f"Heatwave threshold ({percentile}th pct, {threshold:.2f} °C)")
    plt.xlabel("Forecast Ensemble Weekly Max 2m Tmax (°C)")
    plt.ylabel("Number of Ensemble Members")
    plt.title("2025 ECMWF S2S Forecast Ensemble: Weekly Max 2m Tmax\n(Week 2 March, Hong Kong, Init 2025-02-27)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_file, dpi=140)
    plt.close()
    print(f"[INFO] Saved forecast ensemble histogram to {out_file}")

# ----------------------------
# Reporting: Probability Summary
# ----------------------------

def summary_probability(fcst_df, threshold, percentile):
    """Return a formatted probability summary string."""
    n_total = len(fcst_df)
    n_exceed = int(fcst_df["exceeds_threshold"].sum())
    prob = n_exceed / n_total if n_total > 0 else float('nan')

    lines = []
    lines.append("Heatwave Probability Report: Hong Kong, Week 2 March 2025")
    lines.append("-------------------------------------------------------")
    lines.append(f"Heatwave threshold (historical {percentile}th percentile): {threshold:.2f} °C")
    lines.append(f"Number of forecast ensemble members: {n_total}")
    lines.append(f"Number exceeding threshold: {n_exceed}")
    lines.append(f"Estimated probability of heatwave (Tmax > {threshold:.2f} °C): {prob:.3f}")
    return "\n".join(lines), prob, n_exceed, n_total

def save_probability_summary(summary, out_file):
    """Save concise summary to a .txt file (optional)."""
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(summary)
    print(f"[INFO] Saved probability summary to {out_file}")

# ----------------------------
# README Updater
# ----------------------------

def update_readme(plots, prob, n_exceed, n_total, threshold, percentile, prob_summary_file):
    """
    Update README.md with plot information and probability summary.
    """
    readme_path = "README.md"
    if not os.path.exists(readme_path):
        print("README.md not found, skipping update.")
        return
    with open(readme_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    # Remove any old "Visualization and Reporting" section
    new_lines = []
    inside_block = False
    for line in lines:
        if "### Visualization and Reporting" in line:
            inside_block = True
            continue
        # End old block if we're at a new section
        if inside_block and (line.strip().startswith("###") or line.strip().startswith("## ")):
            inside_block = False
        if not inside_block:
            new_lines.append(line.rstrip('\n'))

    # Add new section at the end
    new_lines.append("### Visualization and Reporting")
    new_lines.append(f"- `{os.path.relpath(plots['hist_hc'])}`: Histogram of hindcast (historical) weekly Tmax distribution, threshold marked.")
    new_lines.append(f"- `{os.path.relpath(plots['hist_fc'])}`: Histogram of 2025 forecast ensemble weekly Tmax, threshold marked. Color shows number exceeding threshold.")
    new_lines.append(f"- Heatwave threshold (historical {percentile}th percentile): {threshold:.2f} °C.")
    pstr = f"- Estimated probability heatwave (ensemble members >{threshold:.2f} °C): {prob:.3f} ({n_exceed} of {n_total})"
    new_lines.append(pstr)
    new_lines.append(f"- `{os.path.relpath(prob_summary_file)}`: Text summary report of heatwave probability, threshold, and figures.")
    new_lines.append("")

    with open(readme_path, "w", encoding="utf-8") as f:
        f.write('\n'.join(new_lines) + '\n')
    print(f"[INFO] Updated README.md with visualization and heatwave probability summary.")

# ----------------------------
# Main logic
# ----------------------------

def main():
    # 1. Load data
    hindcast_df = load_hindcast_weekly_max(HIST_MAX_FILE)
    fcst_df = load_forecast_exceedance(FCST_EXCEEDANCE_FILE)
    threshold, percentile = load_threshold(THRESH_CSV_FILE)

    # 2. Create/replot histogram for hindcast (historical distribution)
    if not os.path.exists(HIST_HISTOGRAM_FILE):
        plot_histogram_hindcast(hindcast_df, threshold, percentile, HIST_HISTOGRAM_FILE)
    else:
        print(f"[INFO] Using existing hindcast histogram at {HIST_HISTOGRAM_FILE}")

    # 3. Plot forecast ensemble distribution (with above/below threshold marking)
    plot_histogram_forecast(fcst_df, threshold, FCST_HISTOGRAM_FILE, percentile)

    # 4. Probability summary text, print to console and save
    summary, prob, n_exceed, n_total = summary_probability(fcst_df, threshold, percentile)
    print("\n" + summary + "\n")
    PROB_SUMMARY_FILE = os.path.join(PREPROC_DIR, f"forecast_heatwave_summary_{FORECAST_INIT_DATE}.txt")
    save_probability_summary(summary, PROB_SUMMARY_FILE)

    # 5. Update README
    plots = {"hist_hc": HIST_HISTOGRAM_FILE, "hist_fc": FCST_HISTOGRAM_FILE}
    update_readme(plots, prob, n_exceed, n_total, threshold, percentile, PROB_SUMMARY_FILE)

# ----------------------------
# Entrypoint
# ----------------------------

if __name__ == "__main__":
    main()
