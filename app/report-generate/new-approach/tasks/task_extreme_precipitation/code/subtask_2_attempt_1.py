# -*- coding: utf-8 -*-
"""
ECMWF S2S Data Download Script: Western Ghats, India, Week 28 2024

Dataset: ECMWF Subseasonal to Seasonal (S2S) Prediction Project, Model: ECMWF
Source: ecmf
Level: Surface (levtype=sfc)
Type: Control forecast (cf) and perturbed forecast (pf)
Period: Week 28 of 2024 (8–14 July 2024)
Variables: 
  - Total precipitation (param: 228228)

This script:
  - Downloads ECMWF S2S real-time forecast (date=2024-06-24) for week 28, 2024 (8–14 July)
  - Downloads hindcast (reforecast) data for the same calendar week, initialized on 24 June in 2005-2023 ("hdate")
  - All files saved in ./data/

Requirements:
  - ECMWF API key and ecmwf-api-client Python package
  - Internet connectivity and S2S data permissions

Directory structure after run:
  /
    data/
      s2s_forecast_total_precip_2024-06-24_wg_week28_pf.grib
      s2s_forecast_total_precip_2024-06-24_wg_week28_cf.grib
      s2s_hindcast_total_precip_<hdate>_wg_week28_pf.grib
      s2s_hindcast_total_precip_<hdate>_wg_week28_cf.grib
    README.md

Author: [Your Name]
Date: 2024-06-XX
"""

import os
from datetime import datetime, timedelta
from ecmwfapi import ECMWFDataServer

# ------------- User-defined Parameters -------------
# Geographical bounds for reference (not used in API call)
lat_min, lat_max = 8, 20
lon_min, lon_max = 73, 78

# ECMWF S2S API Settings
origin = "ecmf"
model = "glob"
param = "228228"        # Total Precipitation
levtype = "sfc"
stream_realtime = "enfo"
stream_hindcast = "enfh"
expver = "prod"

# Target forecast period: Week 28 of 2024 (8-14 July 2024)
target_week_start = datetime(2024, 7, 8)
target_week_end = datetime(2024, 7, 14)

# Real-time forecast initialization date (model Monday nearest ~2 weeks before target period)
realtime_init_date = datetime(2024, 6, 24)

# Directory for downloaded data
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

# Create DataServer connection for API
server = ECMWFDataServer()

# ---- Helper: Calculate ECMWF Steps for Required Forecast Days ----
def get_forecast_steps(init_date, week_start, week_end):
    """
    Given an initialization date, week_start, and week_end (both datetime),
    return a list of step values (in hours) for daily data covering the requested week.

    ECMWF S2S daily forecast steps: every 24 hours since initialization (24, 48, 72, ..., up to 1104)
    Only keep step values that are within 1 to 46 days (i.e., 24 to 1104 hours).
    """
    steps = []
    for day in range((week_start - init_date).days, (week_end - init_date).days + 1):
        if 1 <= day <= 46:          # S2S system runs out to 46 days
            steps.append(str(day * 24))
    return steps

# ---- Download Real-Time Forecast Data (2024-06-24 initialization) ----
def download_realtime_forecast():
    """
    Download ECMWF S2S total precipitation real-time forecast:
      - date: 2024-06-24 (Monday)
      - lead steps: covering 8–14 July 2024 (week 28)
      - type: pf (perturbed, all members), cf (control)
    Output: Two .grib files (pf, cf)
    """
    steps = get_forecast_steps(realtime_init_date, target_week_start, target_week_end)
    steps_str = "/".join(steps)
    # Request pf (perturbed, all 1-50), single init date
    pf_numbers = "1/2/3/4/5/6/7/8/9/10/11/12/13/14/15/16/17/18/19/20/21/22/23/24/25/26/27/28/29/30/31/32/33/34/35/36/37/38/39/40/41/42/43/44/45/46/47/48/49/50"
    target_pf = os.path.join(DATA_DIR, "s2s_forecast_total_precip_2024-06-24_wg_week28_pf.grib")
    target_cf = os.path.join(DATA_DIR, "s2s_forecast_total_precip_2024-06-24_wg_week28_cf.grib")
    print(f"Requesting real-time S2S forecast for {realtime_init_date.strftime('%Y-%m-%d')} (pf: ens 1-50): step={steps_str}")
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": realtime_init_date.strftime("%Y-%m-%d"),
        "expver": expver,
        "levtype": levtype,
        "model": model,
        "origin": origin,
        "param": param,
        "step": steps_str,
        "stream": stream_realtime,
        "time": "00:00:00",
        "type": "pf",         # Perturbed forecast
        "number": pf_numbers,
        "target": target_pf
    })
    # Control (cf)
    print(f"Requesting real-time S2S control forecast for {realtime_init_date.strftime('%Y-%m-%d')}: step={steps_str}")
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": realtime_init_date.strftime("%Y-%m-%d"),
        "expver": expver,
        "levtype": levtype,
        "model": model,
        "origin": origin,
        "param": param,
        "step": steps_str,
        "stream": stream_realtime,
        "time": "00:00:00",
        "type": "cf",         # Control forecast
        "target": target_cf
    })

# ---- Download Hindcast (Reforecast) Data ----
def download_hindcasts():
    """
    Download ECMWF S2S total precipitation hindcast for week 28, initialized on 24 June of each year,
    for 2005-2023 (hdate: 2005-06-24, 2006-06-24, ..., 2023-06-24).

    - Each retrieval is for a *single* hdate
    - type='pf': only number=1/2/3
    Output: Two files per year (pf and cf)
    """
    init_month_day = "06-24"
    init_date_this_year = datetime(2024, 6, 24)
    steps = get_forecast_steps(init_date_this_year, target_week_start, target_week_end)
    steps_str = "/".join(steps)
    hindcast_years = range(2005, 2024)
    # For each hindcast year, request pf (1/2/3) and cf, one file per type per year
    for year in hindcast_years:
        hdate = f"{year}-{init_month_day}"
        fname_prefix = f"s2s_hindcast_total_precip_{hdate}_wg_week28"
        target_pf = os.path.join(DATA_DIR, f"{fname_prefix}_pf.grib")
        target_cf = os.path.join(DATA_DIR, f"{fname_prefix}_cf.grib")
        print(f"Requesting hindcast ({hdate}) pf (1-3): step={steps_str}")
        # --- Perturbed forecast (pf) (ensemble 1-3) ---
        server.retrieve({
            "class": "s2",
            "dataset": "s2s",
            "hdate": hdate,
            "expver": expver,
            "levtype": levtype,
            "model": model,
            "origin": origin,
            "param": param,
            "step": steps_str,
            "stream": stream_hindcast,
            "time": "00:00:00",
            "type": "pf",
            "number": "1/2/3",
            "target": target_pf
        })
        print(f"Requesting hindcast ({hdate}) cf: step={steps_str}")
        # --- Control (cf) ---
        server.retrieve({
            "class": "s2",
            "dataset": "s2s",
            "hdate": hdate,
            "expver": expver,
            "levtype": levtype,
            "model": model,
            "origin": origin,
            "param": param,
            "step": steps_str,
            "stream": stream_hindcast,
            "time": "00:00:00",
            "type": "cf",
            "target": target_cf
        })

# ==============================================================================
# ---- Main Execution ----
# ==============================================================================
if __name__ == "__main__":
    print("Starting ECMWF S2S data download for Western Ghats - Week 28, 2024 ...")
    download_realtime_forecast()
    download_hindcasts()
    print("All requests complete. Check the 'data/' directory for GRIB files.")

    # ---- Generate or Update README.md in Root Task Directory ----
    def update_readme():
        """
        Update or create a README.md with directory listing and file descriptions.
        """
        import glob
        file_entries = []
        for f in sorted(glob.glob(os.path.join(DATA_DIR, "*.grib"))):
            fname = os.path.basename(f)
            if "realtime" in fname or "forecast" in fname:
                if fname.endswith("_pf.grib"):
                    desc = "ECMWF S2S total precipitation real-time forecast (perturbed members 1-50) for week 28, 2024, Western Ghats, init 2024-06-24."
                elif fname.endswith("_cf.grib"):
                    desc = "ECMWF S2S total precipitation real-time control forecast for week 28, 2024, Western Ghats, init 2024-06-24."
                else:
                    desc = "ECMWF S2S real-time forecast file."
            elif "hindcast" in fname:
                init_tag = fname.split("_")[4]
                if fname.endswith("_pf.grib"):
                    desc = f"ECMWF S2S total precipitation hindcast, perturbed ensemble (1–3), for week 28, Western Ghats, init {init_tag}."
                elif fname.endswith("_cf.grib"):
                    desc = f"ECMWF S2S total precipitation hindcast, control forecast, for week 28, Western Ghats, init {init_tag}."
                else:
                    desc = "ECMWF S2S hindcast file."
            else:
                desc = "S2S forecast data file."
            file_entries.append((fname, desc))
        md_lines = [
            "# ECMWF S2S Western Ghats Data Download",
            "",
            "## Directory Structure and Downloaded Data Files",
            "",
            "- **data/**",
        ]
        for fname, desc in file_entries:
            md_lines.append(f"  - `{fname}`: {desc}")
        md_lines.extend([
            "",
            "## File Descriptions",
            "",
            "- **GRIB files** contain total precipitation forecasts from the ECMWF S2S system for the specified week.",
            "- Hindcasts are provided for reforecast ensemble climatologies and model calibration.",
            "- Real-time forecasts are for predictive analysis/probability estimation of week-28 extremes.",
            "",
            "Dataset: ECMWF Subseasonal to Seasonal (S2S) Prediction Project, ECMWF Model (`origin`=ecmf, `model`=glob)",
            "Level: Surface (`levtype`=sfc)",
            "Variables: Total Precipitation (`param`=228228)",
            "Period: Week 28, 2024 (8–14 July 2024)",
            "",
            "For technical details, see ECMWF S2S documentation: https://confluence.ecmwf.int/display/S2S",
            ""
        ])
        with open("README.md", "w", encoding="utf-8") as outf:
            outf.write("\n".join(md_lines))

    update_readme()
