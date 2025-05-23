# ------------------------------------------------------------
# Subtask 3: Calculate the Heatwave Threshold (90th Percentile)
# ------------------------------------------------------------
# Objective:
#   - Pool weekly maxima from all reforecast years/ensemble members for Week 2 of March (Hong Kong ECMWF S2S hindcasts)
#   - Compute the 90th percentile of this historical distribution of weekly Tmax values
#   - Output: Print/report threshold, save value to file for next tasks
#
# Input:
#   - data/preprocessed/all_hindcast_weekly_max.csv
#        Columns: year, member, init_date, start_date, end_date, weekly_max
#        weekly_max is the week Tmax (degC)
#
# Output:
#   - data/preprocessed/heatwave_threshold_week2march.csv
#        Columns: percentile, threshold_C
#   - Threshold value printed to stdout
#
# Optional:
#   - Generates a histogram plot of the historical weekly maxima with the 90th percentile marked
#   - Saves plot to plots/heatwave_threshold_histogram.png
#
# Requirements:
#   - Python 3.7+
#   - numpy, pandas, matplotlib
#
# Structure:
#   - Modular, clear, all imports at top, ready to execute from project root
#   - No outside explanation, all context in comments
# ------------------------------------------------------------

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ------------------------------------------
# Paths and Constants
# ------------------------------------------
PREPROC_DIR = os.path.join("data", "preprocessed")
PLOTS_DIR = "plots"
os.makedirs(PLOTS_DIR, exist_ok=True)
# Input file: summary of all weekly maxima (hindcasts, year/member)
HINDCAST_WEEKLYMAX_FILE = os.path.join(PREPROC_DIR, "all_hindcast_weekly_max.csv")
# Output: threshold (90th percentile) value
THRESHOLD_FILE = os.path.join(PREPROC_DIR, "heatwave_threshold_week2march.csv")
# Output: plot (optional)
PLOT_FILE = os.path.join(PLOTS_DIR, "heatwave_threshold_histogram.png")

# Percentile for heatwave threshold (e.g., 90)
HEATWAVE_PERCENTILE = 90

# ------------------------------------------
# Core Functions
# ------------------------------------------

def load_hindcast_weekly_max(filepath):
    """
    Load pooled historical weekly Tmax values for all (year, member)
    Returns: 1D numpy array of weekly maxima in degC
    """
    df = pd.read_csv(filepath)
    if 'weekly_max' not in df.columns:
        raise RuntimeError(f"Column 'weekly_max' missing from {filepath}")
    values = df['weekly_max'].values.astype(np.float64)
    return values

def compute_percentile_threshold(data, percentile):
    """
    Compute percentile-based heatwave threshold (e.g., 90th percentile)
    Returns: float
    """
    threshold = np.percentile(data, percentile)
    return threshold

def save_threshold_csv(outfile, percentile, value):
    """
    Save the threshold (percentile, degC) to CSV for reproducibility.
    """
    outdf = pd.DataFrame({
        "percentile": [percentile],
        "threshold_C": [value]
    })
    outdf.to_csv(outfile, index=False, encoding="utf-8")
    print(f"Saved threshold ({percentile}th percentile) = {value:.2f} °C to {outfile}")

def plot_histogram(data, threshold, percentile, fname):
    """
    Generate and save a histogram of weekly maxima with the threshold shown.
    """
    plt.figure(figsize=(7,5))
    n, bins, patches = plt.hist(data, bins=16, color="#4A90E2", edgecolor="k", alpha=0.76)
    plt.axvline(threshold, color="crimson", linestyle="--", lw=2, label=f"{percentile}th pct = {threshold:.2f} °C")
    plt.xlabel("Weekly Maximum Tmax (°C)")
    plt.ylabel("Count")
    plt.title(f"Hindcast distribution of weekly maximum 2m temperatures\n(Week 2 March, HK, ECMWF S2S, 2005–2022)")
    plt.legend()
    plt.tight_layout()
    plt.savefig(fname, dpi=140)
    plt.close()
    print(f"Saved histogram plot to {fname}")

# ------------------------------------------
# README Updater
# ------------------------------------------

def update_readme_with_threshold(threshold, percentile, threshold_file, plot_file):
    """
    Append description of threshold calculation to README.md.
    """
    readme_path = "README.md"
    if not os.path.exists(readme_path):
        print(f"README.md not found. Skipping update.")
        return
    # Read, then rewrite with new section or replace previous "Heatwave Threshold" if present
    lines = []
    existing = []
    with open(readme_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    # Remove/replace previous threshold block, if found
    out_lines = []
    skip = False
    for line in lines:
        if line.strip().startswith("### Heatwave Threshold"):
            skip = True
        elif skip and (line.startswith("###") or line.startswith("## ")):
            skip = False
        if not skip:
            out_lines.append(line.rstrip('\n'))

    # Append new section
    out_lines.append("### Heatwave Threshold (90th percentile of hindcast weekly Tmax)")
    out_lines.append(f"- `{os.path.relpath(threshold_file)}`: CSV. Threshold value for heatwave (90th percentile of pooled hindcast weekly max 2m T over 2005–2022, all members).")
    out_lines.append(f"- `{os.path.relpath(plot_file)}`: Plot. Histogram of weekly maxima, threshold marked (degC).")
    out_lines.append(f"- Value: {percentile}th percentile = {threshold:.2f} °C\n")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines) + "\n")
    print(f"README.md updated with heatwave threshold info.")

# ------------------------------------------
# Main
# ------------------------------------------

def main():
    if not os.path.exists(HINDCAST_WEEKLYMAX_FILE):
        raise FileNotFoundError(f"Hindcast weekly maxima summary file not found: {HINDCAST_WEEKLYMAX_FILE}")

    print(f"Loading historical hindcast pooled weekly maxima from {HINDCAST_WEEKLYMAX_FILE}")
    tmax_all = load_hindcast_weekly_max(HINDCAST_WEEKLYMAX_FILE)
    # Drop any NA/invalid values
    tmax_all = tmax_all[np.isfinite(tmax_all)]
    if len(tmax_all) < 10:
        raise RuntimeError("Not enough hindcast data points for threshold estimation. Check data.")
    print(f"Loaded {len(tmax_all)} weekly Tmax records from all hindcast years and members.")

    # Calculate threshold
    threshold = compute_percentile_threshold(tmax_all, percentile=HEATWAVE_PERCENTILE)
    print(f"HEATWAVE THRESHOLD ({HEATWAVE_PERCENTILE}th percentile of weekly Tmax): {threshold:.2f} °C")

    # Save to CSV
    save_threshold_csv(THRESHOLD_FILE, HEATWAVE_PERCENTILE, threshold)

    # Plot histogram
    plot_histogram(tmax_all, threshold, HEATWAVE_PERCENTILE, PLOT_FILE)

    # Update README
    update_readme_with_threshold(threshold, HEATWAVE_PERCENTILE, THRESHOLD_FILE, PLOT_FILE)

# ------------------------------------------
# Entrypoint
# ------------------------------------------
if __name__ == "__main__":
    main()
