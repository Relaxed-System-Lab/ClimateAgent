# ------------------------------------------------------------
# Subtask 4: Estimate Probability for 2025 Forecast
# ------------------------------------------------------------
# Objective:
#   - For Week 2 of March 2025 in Hong Kong, estimate the probability that the ECMWF S2S forecast
#     weekly maximum temperature exceeds the "heatwave" threshold (90th percentile of hindcast weekly max).
#   - For each ensemble member:
#       1. Read its weekly max temperature (degC) from preprocessed output.
#       2. Mark member as 'exceeds threshold' if its weekly max > 90th percentile threshold.
#   - Calculate the probability: fraction of members exceeding threshold.
#
# Inputs:
#   - data/preprocessed/forecast_weeklymax_2025-02-27_forecast.csv
#        Columns: start_date, end_date, weekly_max_1, weekly_max_2, ... (if multiple members)
#        or:      start_date, end_date, weekly_max      (if single member, typical ECMWF config)
#     If each member's weekly max is stored in separate files, adjust code below accordingly.
#   - data/preprocessed/heatwave_threshold_week2march.csv
#        Columns: percentile, threshold_C
#
# Output:
#   - Probability estimate (printed and saved)
#   - CSV: data/preprocessed/forecast_exceedance_summary_2025-02-27.csv
#       Columns: member, weekly_max, exceeds_threshold (1/0)
#   - Update README.md with results and output file.
#
# Requirements:
#   - Python 3.7+
#   - numpy, pandas
# ------------------------------------------------------------

import os
import pandas as pd
import numpy as np

# ----------------------------
# Configuration and Paths
# ----------------------------
PREPROC_DIR = os.path.join("data", "preprocessed")
FORECAST_INIT_DATE = "2025-02-27"

# Preprocessed forecast weekly Tmax (all ensemble members)
FORECAST_WEEKLYMAX_FILE = os.path.join(
    PREPROC_DIR, f"forecast_weeklymax_{FORECAST_INIT_DATE}_forecast.csv")

# Heatwave threshold
THRESHOLD_FILE = os.path.join(PREPROC_DIR, "heatwave_threshold_week2march.csv")

# Output: exceedance summary
OUT_EXCEEDANCE_FILE = os.path.join(
    PREPROC_DIR, f"forecast_exceedance_summary_{FORECAST_INIT_DATE}.csv")

# Result: probability text file (optional)
OUT_PROB_RESULT_FILE = os.path.join(
    PREPROC_DIR, f"forecast_probability_heatwave_{FORECAST_INIT_DATE}.txt")

# ----------------------------
# Functions
# ----------------------------

def load_heatwave_threshold(threshold_file):
    """
    Load the 90th percentile heatwave threshold from CSV.
    Returns:
        float: threshold in degC
    """
    df = pd.read_csv(threshold_file)
    if "threshold_C" not in df:
        raise ValueError(f"Cannot find column 'threshold_C' in {threshold_file}")
    return float(df["threshold_C"].iloc[0])

def load_forecast_weeklymax(forecast_file):
    """
    Load the weekly maximum temperatures for all ensemble members from CSV.
    Returns:
        pandas DataFrame with columns: member, weekly_max
    """
    # Try to handle both "wide" (one row, columns for each member) and "long" (one row per member) formats
    df = pd.read_csv(forecast_file)
    # Wide format: columns = start_date, end_date, weekly_max, weekly_max_1, ...
    if any(col.startswith("weekly_max_") for col in df.columns):
        # Extract all "weekly_max_*" columns as ensemble members
        members = []
        vals = []
        for col in df.columns:
            if col.startswith("weekly_max_"):
                m = col.split("_")[-1]
                members.append(f"member{m}")
                # Forecasts usually only have one row, but future-proof for more
                vals.append(df[col].values)
        arr = np.array(vals)
        n_members, n_cases = arr.shape
        # Typically 1 case, N members. Transpose and build DataFrame.
        out_df = pd.DataFrame({
            "member": members,
            "weekly_max": arr[:, 0]
        })
        return out_df
    elif "member" in df.columns:
        # Already long format; use as-is but set float
        df = df[["member", "weekly_max"]]
        df["weekly_max"] = df["weekly_max"].astype(float)
        return df
    elif "weekly_max" in df.columns:
        # Single-member case (deterministic forecast or control only)
        return pd.DataFrame({
            "member": ["cf"],
            "weekly_max": [float(df["weekly_max"].iloc[0])]
        })
    else:
        raise ValueError("Unrecognized format in forecast weekly max file.")

def check_exceedances(forecast_df, threshold):
    """
    For each member, mark whether weekly_max > threshold.
    Returns:
        DataFrame with 'member', 'weekly_max', 'exceeds_threshold'
    """
    forecast_df = forecast_df.copy()
    forecast_df["exceeds_threshold"] = (
        forecast_df["weekly_max"] > threshold
    ).astype(int)
    return forecast_df

def estimate_probability(exceed_df):
    """
    Fraction of members exceeding the threshold.
    Returns:
        float: probability (0–1)
    """
    n_total = len(exceed_df)
    n_exceed = exceed_df["exceeds_threshold"].sum()
    probability = n_exceed / n_total if n_total > 0 else np.nan
    return probability, n_exceed, n_total

def save_exceedance_results(outfile, exceed_df):
    """
    Save a summary table of exceedances per ensemble member.
    """
    exceed_df.to_csv(outfile, index=False, encoding="utf-8")
    print(f"Wrote member exceedance summary to {outfile}")

def save_probability_txt(outfile, prob, n_exceed, n_total, threshold):
    """
    Save probability as a simple one-line text (optional).
    """
    line = (f"Probability that weekly maximum Tmax exceeds {threshold:.2f} °C: "
            f"{prob:.3f}  ({n_exceed} / {n_total} members)\n")
    with open(outfile, "w", encoding="utf-8") as f:
        f.write(line)
    print(f"Probability result saved to {outfile}")

def update_readme_with_result(probability, n_exceed, n_total, threshold, summary_file):
    """
    Append/update a section in README.md with info on the probability result and table.
    """
    readme_path = "README.md"
    if not os.path.exists(readme_path):
        return
    with open(readme_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    new_lines = []
    in_block = False
    for line in lines:
        if "### Forecast Probability Estimate" in line:
            in_block = True
            continue
        if in_block and (line.strip().startswith("###") or line.strip().startswith("## ")):
            in_block = False
        if not in_block:
            new_lines.append(line.rstrip('\n'))
    new_lines.append("### Forecast Probability Estimate")
    new_lines.append(f"- `{os.path.relpath(summary_file)}`: CSV table. For each ensemble member: weekly max temperature and indicator for exceeding the {threshold:.2f} °C heatwave threshold.")
    new_lines.append(f"- Probability: {probability:.3f} ({n_exceed} of {n_total} members exceed threshold)\n")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("\n".join(new_lines) + "\n")
    print("README.md updated with probability forecast results.")

# ----------------------------
# Main Logic
# ----------------------------

def main():
    # 1. Load threshold
    if not os.path.exists(THRESHOLD_FILE):
        raise FileNotFoundError(f"Heatwave threshold CSV is missing: {THRESHOLD_FILE}")
    threshold = load_heatwave_threshold(THRESHOLD_FILE)
    print(f"Loaded 90th percentile heatwave threshold: {threshold:.2f} °C")

    # 2. Load forecast weekly maxima for all ensemble members
    if not os.path.exists(FORECAST_WEEKLYMAX_FILE):
        raise FileNotFoundError(f"Forecast weekly max file missing: {FORECAST_WEEKLYMAX_FILE}")
    forecast_df = load_forecast_weeklymax(FORECAST_WEEKLYMAX_FILE)
    print(f"Loaded weekly max for {len(forecast_df)} forecast ensemble members.")

    # 3. For each member, mark threshold exceedance
    exceed_df = check_exceedances(forecast_df, threshold)
    save_exceedance_results(OUT_EXCEEDANCE_FILE, exceed_df)

    # 4. Estimate probability
    prob, n_exceed, n_total = estimate_probability(exceed_df)
    print(f"Probability of exceeding {threshold:.2f} °C: {prob:.3f} "
          f"({n_exceed} / {n_total} ensemble members)")

    # 5. Save probability result text file
    save_probability_txt(OUT_PROB_RESULT_FILE, prob, n_exceed, n_total, threshold)

    # 6. Update README with output file info and probability
    update_readme_with_result(prob, n_exceed, n_total, threshold, OUT_EXCEEDANCE_FILE)

# ----------------------------
# Script Entrypoint
# ----------------------------
if __name__ == "__main__":
    main()
