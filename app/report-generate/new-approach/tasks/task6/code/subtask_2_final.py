# ------------------------------------------------------------
# Subtask: Preprocess Temperature Data
# ------------------------------------
# For each year/member:
#   1. Aggregate 6-hourly max temperature data (param 121) to daily maxima for each day.
#   2. For each forecast member (or reforecast year), compute the weekly maximum temperature (the highest daily max within the week).
#
# Input files:
#   - Forecast:  data/ecmwf_s2s_forecast_tmax2m_hongkong_20250227.grib
#   - Hindcast:  data/ecmwf_s2s_hindcast_cf_tmax2m_hongkong_YYYY-MM-DD.grib
#                data/ecmwf_s2s_hindcast_pfN_tmax2m_hongkong_YYYY-MM-DD.grib  (N=1,2,3)
#   (see README.md for complete list)
#
# Output: Processed .csv files with daily/weekly maxima for each year/member
#
# Requirements:
#   - Python 3.7+
#   - Packages: numpy, pandas, xarray, cfgrib
#
# Notes:
#   - Processes each GRIB file separately.
#   - Assumes each file covers only the Hong Kong grid (or very small subset) and contains 6-hourly steps.
#   - Produces daily maxima, then computes the weekly maximum per year/member.
#   - Handles real-time forecast and all hindcast members.
#   - All outputs are written to "data/preprocessed/".
# ------------------------------------------------------------

import os
import re
import numpy as np
import pandas as pd
import xarray as xr

# Change if necessary
DATA_DIR = "data"
OUT_DIR = os.path.join(DATA_DIR, "preprocessed")
os.makedirs(OUT_DIR, exist_ok=True)

# The variable to process: Maximum 2m temperature (param=121); ECMWF code: 121
# The field is 'mx2t6', using cfgrib variable name conventions.
GRIB_VAR_NAMES = ["mx2t6", "maximum_temperature_at_2m_in_the_last_6_hours"]  # Try both

# The spatial domain (only HK grid, e.g., 1-4 gridpoints typical after download)
SPATIAL_AVG = True  # Take spatial mean if multiple gridpoints

# Time conventions
FORECAST_INIT_DATE = "2025-02-27"
FORECAST_FILE = os.path.join(DATA_DIR, f"ecmwf_s2s_forecast_tmax2m_hongkong_{FORECAST_INIT_DATE.replace('-', '')}.grib")
HINDCAST_FILE_PATTERN = re.compile(
    r"ecmwf_s2s_hindcast_(cf|pf\d)_tmax2m_hongkong_(\d{4}-\d{2}-\d{2})\.grib"
)

# Output file helpers
def get_outfile_daily(name, yymmdd, kind):
    # Returns output csv filename for daily max
    return os.path.join(OUT_DIR, f"{name}_dailymax_{yymmdd}_{kind}.csv")

def get_outfile_weekly(name, yymmdd, kind):
    # Returns output csv filename for weekly max
    return os.path.join(OUT_DIR, f"{name}_weeklymax_{yymmdd}_{kind}.csv")

def get_outfile_weekly_summary(kind):
    # Returns output csv filename for summarized all-weekly-max table
    return os.path.join(OUT_DIR, f"all_{kind}_weekly_max.csv")

# -----------
# Data Loader
# -----------

def open_grib_dataset(filepath):
    """
    Open GRIB file for single point/patch around Hong Kong using xarray and cfgrib.
    Tries both 'mx2t6' and ECMWF full variable name (for better forward-compatibility).
    Returns xarray.Dataset or None if not found.
    """
    try:
        for var_name in GRIB_VAR_NAMES:
            try:
                ds = xr.open_dataset(filepath, engine="cfgrib", backend_kwargs={"read_keys": [("paramId", 121)]})
                # Confirm mx2t6 exists
                if var_name in ds:
                    return ds
            except Exception:
                continue
        # Try open without backend_kwargs (last resort)
        ds = xr.open_dataset(filepath, engine="cfgrib")
        for var_name in GRIB_VAR_NAMES:
            if var_name in ds:
                return ds
        raise ValueError(f"Did not find expected variable {GRIB_VAR_NAMES} in {filepath}")
    except Exception as e:
        print(f"Error opening {filepath}: {e}")
        return None

def extract_variable(ds):
    """Extracts and returns the mx2t6 (maximum Tmax) DataArray from the Dataset"""
    for var in GRIB_VAR_NAMES:
        if var in ds:
            return ds[var]
    raise ValueError(f"None of {GRIB_VAR_NAMES} found in input dataset!")

# --------------
# Aggregation Logic
# --------------

def aggregate_daily_max(tmax_da):
    """
    Given a DataArray of shape (time, lat, lon), resample to daily maxima using the 'valid_time' coordinate,
    then spatial-average for multi-gridpoint domain.
    Returns pd.DataFrame: index=date, col="daily_max"
    """
    # Extract time coordinate (should be 'time' or 'valid_time')
    for time_dim in ["valid_time", "time"]:
        if time_dim in tmax_da.coords:
            time_coord = tmax_da[time_dim]
            break
    else:
        raise ValueError("No 'valid_time' or 'time' coordinate found in data array.")

    # Convert to DataArray indexed by valid_time (and possibly multiple lats/lons)
    da = tmax_da
    # Collapse spatial dims if needed
    if SPATIAL_AVG:
        for spatial_dim in ["latitude", "lat"]:
            if spatial_dim in da.dims:
                da = da.mean(dim=spatial_dim)
        for spatial_dim in ["longitude", "lon"]:
            if spatial_dim in da.dims:
                da = da.mean(dim=spatial_dim)

    # Convert to DataFrame indexed by valid_time
    df = da.to_dataframe(name="tmax").reset_index()
    df["date"] = pd.to_datetime(df[time_dim]).dt.date
    # Daily max (already 6hr maxes, so take max of these per day)
    daily_max = df.groupby("date")["tmax"].max().rename("daily_max")
    # Convert K to degC (ECMWF outputs temp in K)
    daily_max = daily_max - 273.15
    return daily_max.to_frame()

def compute_weekly_max(daily_max_df):
    """
    Return the weekly max value (maximum of daily maxima in the week).
    """
    weekly_max = daily_max_df["daily_max"].max()
    start_day = daily_max_df.index.min()
    end_day = daily_max_df.index.max()
    # Return as a DataFrame row
    out_df = pd.DataFrame({
        "start_date": [start_day],
        "end_date": [end_day],
        "weekly_max": [weekly_max]
    })
    return out_df

# --------------
# Processing Functions
# --------------

def process_forecast_file(forecast_file):
    """Process the real-time forecast: aggregate daily and weekly max. Write CSVs."""
    basename = os.path.basename(forecast_file)
    yymmdd = FORECAST_INIT_DATE
    kind = "forecast"
    ds = open_grib_dataset(forecast_file)
    if ds is None:
        print(f"Skipping forecast file {forecast_file} (open failed)")
        return None

    tmax_da = extract_variable(ds)
    dailymax = aggregate_daily_max(tmax_da)
    weeklymax = compute_weekly_max(dailymax)

    # Write daily max
    outfile_daily = get_outfile_daily("forecast", yymmdd, kind)
    dailymax.to_csv(outfile_daily, encoding="utf-8")
    # Write weekly max
    outfile_weekly = get_outfile_weekly("forecast", yymmdd, kind)
    weeklymax.to_csv(outfile_weekly, encoding="utf-8", index=False)

    print(f"Processed {forecast_file}: daily and weekly maxima written to {outfile_daily}, {outfile_weekly}")


def process_hindcast_files(datadir):
    """
    Process all reforecast/hindcast files: cf and pfN.
    Returns:
        hindcast_results: list of dicts with columns: year, member, init_date, start_date, end_date, weekly_max
    """
    hindcast_files = [f for f in os.listdir(datadir) if f.startswith("ecmwf_s2s_hindcast_") and f.endswith(".grib")]
    hindcast_results = []
    # REGEX: ecmwf_s2s_hindcast_(cf|pf\d)_tmax2m_hongkong_(YYYY-MM-DD).grib
    for fname in sorted(hindcast_files):
        m = HINDCAST_FILE_PATTERN.match(fname)
        if not m:
            continue
        kind, yymmdd = m.group(1), m.group(2)
        ds = open_grib_dataset(os.path.join(datadir, fname))
        if ds is None:
            print(f"Skipping hindcast file {fname} (open failed)")
            continue
        tmax_da = extract_variable(ds)
        dailymax = aggregate_daily_max(tmax_da)
        weeklymax = compute_weekly_max(dailymax)

        # Save daily max file
        outfile_daily = get_outfile_daily(kind, yymmdd, "hindcast")
        dailymax.to_csv(outfile_daily, encoding="utf-8")
        # Save weekly max file
        outfile_weekly = get_outfile_weekly(kind, yymmdd, "hindcast")
        weeklymax.to_csv(outfile_weekly, encoding="utf-8", index=False)

        # For summary output: extract year/member info
        init_dt = pd.to_datetime(yymmdd)
        member = "cf" if kind == "cf" else f"pf{kind[-1]}"
        result = dict(
            year=init_dt.year,
            member=member,
            init_date=init_dt.strftime("%Y-%m-%d"),
            start_date=str(weeklymax["start_date"].iloc[0]),
            end_date=str(weeklymax["end_date"].iloc[0]),
            weekly_max=weeklymax["weekly_max"].iloc[0]
        )
        hindcast_results.append(result)
        print(f"Processed {fname}: daily & weekly maxima written ({outfile_daily}, {outfile_weekly})")
    return hindcast_results

def write_hindcast_summary(hindcast_results):
    """Write all-weekly-max table (for next analysis steps)"""
    df = pd.DataFrame(hindcast_results)
    df.sort_values(["year", "member"], inplace=True)
    outfile = get_outfile_weekly_summary("hindcast")
    df.to_csv(outfile, encoding="utf-8", index=False)
    print(f"Wrote hindcast weekly maxima summary to {outfile}")

# ------------
# Main
# ------------

def main():
    # 1. Process the forecast file (real-time)
    process_forecast_file(FORECAST_FILE)

    # 2. Process hindcast
    hindcast_results = process_hindcast_files(DATA_DIR)
    if hindcast_results:
        write_hindcast_summary(hindcast_results)

    # Optionally, update README.md (not required by subtask, but can be included if wanted)
    update_readme_with_preprocessing()

def update_readme_with_preprocessing():
    """Update README.md file to reflect outputs of preprocessing step."""
    readme_path = "README.md"
    if not os.path.exists(readme_path):
        return
    # Append/replace "Preprocessed Data" section
    lines = []
    # Read whole file
    with open(readme_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    # Remove any existing "### Preprocessed Data" section and after
    found = False
    new_lines = []
    for line in lines:
        if line.strip().startswith("### Preprocessed Data"):
            found = True
            break
        new_lines.append(line.rstrip("\n"))
    # Add our new section
    new_lines.append("### Preprocessed Data")
    new_lines.append(f"`{OUT_DIR}/` contains:")
    for f in sorted(os.listdir(OUT_DIR)):
        if f.endswith(".csv"):
            new_lines.append(f"- `{OUT_DIR}/{f}`")
    new_lines.append("")
    # File descriptions
    new_lines.append("- `*_dailymax_*.csv`: Daily maximum 2m Tmax in degC for each init (forecast and all hindcast years/members).")
    new_lines.append("- `*_weeklymax_*.csv`: Weekly maximum 2m Tmax in degC for each forecast/hindcast file.")
    new_lines.append("- `all_hindcast_weekly_max.csv`: Table of all hindcast (reforecast) weekly maxima for each year/member/date.")
    new_lines.append("")
    # Write back
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("\n".join(new_lines))
    print("README.md updated with preprocessed data information.")

# ------------
# Entrypoint
# ------------
if __name__ == "__main__":
    main()
