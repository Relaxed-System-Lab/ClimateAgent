# -*- coding: utf-8 -*-
"""
Subtask: Download ECMWF S2S total precipitation forecast and hindcast data for Western Ghats, India

Dataset: ECMWF Subseasonal to Seasonal (S2S) Prediction Project, ECMWF Model, S2S real-time and reforecasts
Source: ECMWF (origin: ecmf)
Level: Surface (sfc)
Type: Control/perturbed forecast (cf/pf)
Period: Week 28 of 2024 (8–14 July 2024)
Variable: Total precipitation (param: 228228)

This script downloads:
  a) Real-time forecast ensembles initialized for week 28 2024 (RT: date ~2024-06-24), with valid data for 8–14 July 2024.
  b) Hindcast ensemble initialized on matching calendar days in prior years (hdate: 2005-2023, 24 June),
     to build model precipitation climatology for this region/season.

Downloaded files are saved to the './data' subdirectory.

Requirements:
  - ECMWF API key and ecmwf-api-client Python library installed
  - Internet access and ECMWF S2S data permissions

Directory structure:
  /
    data/
      s2s_forecast_total_precip_2024-06-24_wg_week28.grib
      s2s_hindcast_total_precip_<hdate>_wg_week28.grib
    README.md

Author: [Your Name]
Date: 2024-06-XX
"""

import os
from datetime import datetime, timedelta
from ecmwfapi import ECMWFDataServer

# ------------- User-defined Parameters -------------
# Western Ghats box (rough bounds from subtask 1)
# lat 8N–20N, lon 73E–78E (data is gridded, subset after download)
lat_min, lat_max = 8, 20
lon_min, lon_max = 73, 78

# S2S ECMWF settings
origin = "ecmf"
model = "glob"
param = "228228"     # Total precipitation
levtype = "sfc"
stream_forecast = "enfo"
stream_hindcast = "enfh"
expver = "prod"

# Target period: week 28, 8–14 July 2024
target_week_start = datetime(2024, 7, 8)
target_week_end = datetime(2024, 7, 14)

# For ECMWF S2S, forecast runs are initialized Mondays, output is 1-day steps, up to 46 days ahead.
# Initialization date that produces week 28 forecast: 2024-06-24 (lead time ~2 weeks)
# Use this to fetch both real-time forecast and matching hindcasts (24 June of each year, 2005-2023)

# ---- Set directories ----
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

# ---- ECMWF API Setup ----
server = ECMWFDataServer()

# ---- Helper: Generate steps covering 8–14 July 2024 ----
def get_steps_for_week(init_date, week_start, week_end):
    """
    Given an init date and desired week, return steps (in hours) covering each day of target week
    (ECMWF S2S has 1-day/daily steps: 24, 48,... up to 1008 (~42 days); steps are hours since init).
    Returns list of step strings ['360', '384', ...] to request from ECMWF API.
    """
    steps = []
    for day in range((week_start - init_date).days, (week_end - init_date).days + 1):
        if day < 1 or day > 46:  # skip outside forecast range (ECMWF S2S runs 46d)
            continue
        steps.append(str(day * 24))
    return steps

# ---- a) Download Real-time Forecast ----
def download_realtime_forecast():
    """
    Download ECMWF S2S total precipitation, real-time forecast for week 28, 2024,
    initialization: 2024-06-24, type: pf (all members).
    """
    init_date = datetime(2024, 6, 24)
    steps = get_steps_for_week(init_date, target_week_start, target_week_end)
    # ECMWF S2S data: up to 51 ensemble members (number=1/2/../51)
    # We request all 51 for both cf and pf
    numbers = "/".join(str(i) for i in range(0, 51))  # 0=cf, 1–50=pf
    target_file = os.path.join(DATA_DIR, "s2s_forecast_total_precip_2024-06-24_wg_week28.grib")
    # See ECMWF API docs: https://apps.ecmwf.int/webmars
    print(f"Requesting real-time S2S forecast: steps={steps}")
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": "2024-06-24",          # Initialization date
        "expver": expver,
        "levtype": levtype,
        "model": model,
        "origin": origin,
        "param": param,
        "step": "/".join(steps),       # e.g. "360/384/408/432/456/480/504"
        "stream": stream_forecast,
        "time": "00:00:00",
        "type": "pf",                  # All perturbed forecast members: for S2S analysis
        "number": "1/2/3/4/5/6/7/8/9/10/11/12/13/14/15/16/17/18/19/20/21/22/23/24/25/26/27/28/29/30/31/32/33/34/35/36/37/38/39/40/41/42/43/44/45/46/47/48/49/50",
        "target": target_file
    })
    # Also download control forecast (cf)
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": "2024-06-24",
        "expver": expver,
        "levtype": levtype,
        "model": model,
        "origin": origin,
        "param": param,
        "step": "/".join(steps),
        "stream": stream_forecast,
        "time": "00:00:00",
        "type": "cf",                  # Control member
        "target": target_file.replace(".grib", "_cf.grib")
    })

# ---- b) Download Hindcasts ----
def download_hindcasts():
    """
    Download ECMWF S2S total precipitation, hindcast/reforecast
    for 24 June in prior years (2005 to 2023),
    for the same week 28.
    - For each hdate, download pf for number=1/2/3 (recommended), and also control (cf).
    """
    hindcast_years = range(2005, 2024)
    init_month_day = "06-24"
    init_date_this_year = datetime(2024, 6, 24)
    steps = get_steps_for_week(init_date_this_year, target_week_start, target_week_end)
    # Hindcast: only the first 3 pf members permitted (number=1/2/3)
    for year in hindcast_years:
        hdate = f"{year}-{init_month_day}"
        fname_prefix = f"s2s_hindcast_total_precip_{hdate}_wg_week28"
        target_pf = os.path.join(DATA_DIR, f"{fname_prefix}_pf.grib")
        target_cf = os.path.join(DATA_DIR, f"{fname_prefix}_cf.grib")
        print(f"Requesting hindcast: hdate={hdate}, steps={steps}")
        # Perturbed forecasts (pf, numbers 1,2,3)
        server.retrieve({
            "class": "s2",
            "dataset": "s2s",
            "hdate": hdate,
            "expver": expver,
            "levtype": levtype,
            "model": model,
            "origin": origin,
            "param": param,
            "step": "/".join(steps),
            "stream": stream_hindcast,
            "time": "00:00:00",
            "type": "pf",
            "number": "1/2/3",
            "target": target_pf
        })
        # Control forecast (cf)
        server.retrieve({
            "class": "s2",
            "dataset": "s2s",
            "hdate": hdate,
            "expver": expver,
            "levtype": levtype,
            "model": model,
            "origin": origin,
            "param": param,
            "step": "/".join(steps),
            "stream": stream_hindcast,
            "time": "00:00:00",
            "type": "cf",
            "target": target_cf
        })

# ---- Main execution ----
if __name__ == "__main__":
    print("Starting ECMWF S2S data download for Western Ghats - Week 28, 2024 ...")
    download_realtime_forecast()
    download_hindcasts()
    print("All requests complete. Check the 'data/' directory for GRIB files.")

    # ---- Update the README.md ----
    readme_path = "README.md"
    def update_readme():
        """
        Update or create a README.md with data file inventory and descriptions.
        """
        from glob import glob
        file_entries = []
        # List all .grib files in 'data'
        for f in sorted(glob(os.path.join(DATA_DIR, "*.grib"))):
            desc = "ECMWF S2S total precipitation "
            if "_forecast_" in f:
                desc += "real-time forecast (all ensemble members) for week 28, Western Ghats"
            elif "_hindcast_" in f and "_pf" in f:
                desc += "hindcast, perturbed ensemble (members 1–3), for week 28, Western Ghats, init " + f.split("_")[4]
            elif "_hindcast_" in f and "_cf" in f:
                desc += "hindcast, control forecast, for week 28, Western Ghats, init " + f.split("_")[4]
            else:
                desc += "file"
            file_entries.append((f, desc))
        md_lines = []
        md_lines.append("# ECMWF S2S Western Ghats Data Download\n")
        md_lines.append("## Directory Structure and Downloaded Data Files\n")
        md_lines.append(f"- **data/**\n")
        for f, desc in file_entries:
            md_lines.append(f"  - `{os.path.basename(f)}`: {desc}")
        md_lines.extend([
            "",
            "## File Descriptions\n",
            "- **GRIB files** contain total precipitation forecasts from the ECMWF S2S system for the specified week.",
            "- Hindcasts can be used for constructing model climatologies and percentile-based thresholds.",
            "- Real-time forecasts are used for probability calculation of extremes in week 28, 2024."
        ])
        # Write/update README (append if file exists)
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines) + "\n")

    update_readme()

