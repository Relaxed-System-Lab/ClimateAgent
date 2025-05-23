# -----------------------------------------------------------
# Subtask 4: Compute Probability of >20 mm Rainfall from Week 3 Forecast Ensemble
#
# Main Objective:
#   Forecast the chance of more than 20 mm rain in week 3 of March 2025 in Hong Kong
#
# This Subtask:
#   - For the bias-corrected forecast ensemble, calculate the proportion of members
#     predicting more than 20 mm *week-total* precipitation at Hong Kong.
#   - Metric:
#       Prob = (number of members with week-3 total > 20 mm) / (total ensemble members)
#
# Inputs:
#   - Output CSV from bias correction step (subtask_3): 
#       "ecmwf_s2s_week3_2025_tp_bias_corrected.csv"
#     with columns: ["member", "forecast_raw_mm", "forecast_corr_mm"]
#
# If you wish to run on raw (not bias-corrected) values or a different file, change INPUT_CSV
# 
# Output:
#   - Prints probability and ensemble member details
#   - (Optionally, save summary as a text file or CSV)
#
# Dependencies:
#   - numpy, pandas
# -----------------------------------------------------------

import os
import numpy as np
import pandas as pd

# -------------------------
# Configurations
# -------------------------

# Bias-corrected ensemble forecast file from subtask_3
INPUT_CSV = "ecmwf_s2s_week3_2025_tp_bias_corrected.csv"

# Threshold for "high rain" in mm
RAIN_THRESHOLD_MM = 20.0

# (Optional) Output summary file for this subtask
OUTPUT_SUMMARY = "ecmwf_s2s_week3_2025_tp_prob_gt20mm.txt"

# -------------------------
# Core analysis function
# -------------------------

def compute_probability_gt_threshold(df, col_forecast, threshold):
    """
    Compute the probability that an ensemble forecast exceeds a threshold.

    Args:
        df : pandas.DataFrame
            Data frame containing at least [col_forecast]
        col_forecast : str
            Column name containing the week-total forecast value per member.
        threshold : float
            Rainfall threshold in mm.

    Returns:
        Tuple of (probability [float], total_members [int], number_above [int])
    """
    valid_mask = df[col_forecast].notnull()
    total_members = valid_mask.sum()
    above_mask = valid_mask & (df[col_forecast] > threshold)
    number_above = above_mask.sum()
    probability = number_above / total_members if total_members > 0 else np.nan
    return probability, total_members, number_above

# -------------------------
# Main routine
# -------------------------

def main():
    # Load the bias-corrected forecast ensemble
    if not os.path.isfile(INPUT_CSV):
        print(f"ERROR: Forecast bias-corrected CSV not found: {INPUT_CSV}")
        return

    df = pd.read_csv(INPUT_CSV, encoding="utf-8")

    # Key: ensure the "forecast_corr_mm" column exists
    if "forecast_corr_mm" not in df.columns:
        print("ERROR: Column 'forecast_corr_mm' not found in input CSV.")
        print(f"Columns are: {df.columns.tolist()}")
        return

    # Compute the probability
    prob, n_total, n_above = compute_probability_gt_threshold(
        df, col_forecast="forecast_corr_mm", threshold=RAIN_THRESHOLD_MM
    )

    # Print a summary table
    print("----------------------------------------------------------")
    print(f"ECMWF S2S Week 3 Precipitation (> {RAIN_THRESHOLD_MM:.1f} mm) - Hong Kong")
    print("Forecast Date: 2025-03-03 (lead time: week 3: Mar 17–23)")
    print("----------------------------------------------------------")
    print(f"Number of forecast ensemble members      : {n_total}")
    print(f"Number with {RAIN_THRESHOLD_MM:.1f} mm or more week-total : {n_above}")
    print(f"Estimated probability (fraction)        : {prob:.3f}")
    print("----------------------------------------------------------")
    print("Details per member:")
    print(df[["member", "forecast_corr_mm"]])

    # Optionally write a summary file
    try:
        with open(OUTPUT_SUMMARY, "w", encoding="utf-8") as f:
            f.write("ECMWF S2S Week 3 Forecast (>20 mm rain in Hong Kong)\n")
            f.write("--------------------------------------------------------\n")
            f.write(f"Forecast period: 2025-03-17 to 2025-03-23\n")
            f.write(f"Ensemble size: {n_total}\n")
            f.write(f"Members > {RAIN_THRESHOLD_MM:.1f} mm: {n_above}\n")
            f.write(f"Probability: {prob:.3f}\n")
            f.write("\nEnsemble member precipitation totals (mm):\n")
            df_subset = df[["member", "forecast_corr_mm"]]
            f.write(df_subset.to_string(index=False))
            f.write("\n")
        print(f"\nSummary written to: {OUTPUT_SUMMARY}")
    except Exception as e:
        print(f"WARNING: Could not write summary file: {e}")

if __name__ == "__main__":
    main()
