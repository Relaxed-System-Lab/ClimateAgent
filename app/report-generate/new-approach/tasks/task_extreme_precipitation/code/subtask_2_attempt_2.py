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

This script downloads S2S real-time forecast and hindcast data:
- Real-time forecast: Initialization 2024-06-20 (change to a date with available data if 2024-06-24 fails; e.g., 2024-06-20)
- Hindcast: 2005–2023, init 24 June each year (hdate), 3 ensemble members (pf), cf

Usage notes:
- All files saved in ./data/
- Requires ECMWF API key, `ecmwf-api-client` Python package, and net connection
- Only required API fields used (see instructions above)
"""

import os
from datetime import datetime, timedelta
from ecmwfapi import ECMWFDataServer

# ================= USER PARAMETERS ===========================
# Dataset: ECMWF Subseasonal to Seasonal (S2S) Prediction Project, ECMWF Model
# Source: ecmf
# Level: sfc
# Type: cf, pf
# Period: Week 28 of 2024 (8–14 July 2024)
# Variables: Total Precipitation (param: 228228)

lat_min, lat_max = 8, 20
lon_min, lon_max = 73, 78

origin = "ecmf"
model = "glob"
param = "228228"        # Total Precipitation (see available params above)
levtype = "sfc"
stream_realtime = "enfo"
stream_hindcast = "enfh"
expver = "prod"

# Week 28: 8–14 July 2024
target_week_start = datetime(2024, 7, 8)
target_week_end = datetime(2024, 7, 14)

# Directory for downloaded data
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

# ----- ECMWF API connection
server = ECMWFDataServer()

# ===== Utility: Compute required ECMWF forecast steps for the target week ==========
def get_forecast_steps(init_date, week_start, week_end):
    """
    Given init_date, week_start and week_end (as datetime), 
    return string of forecast steps (in hours), 1 value per daily lead in the target week.
    MAX step: 46 days (1104h).
    """
    steps = []
    for day in range((week_start-init_date).days, (week_end-init_date).days+1):
        if 1 <= day <= 46:
            steps.append(str(day*24))
    return steps

# ============ DOWNLOAD REAL-TIME FORECAST ==============
def download_realtime_forecast(init_date):
    """
    Download ECMWF S2S real-time forecast (control + perturbed ensemble 1-50)
    for week 28, 2024 (8–14 July), initialization: supplied init_date (Monday closest to 2 weeks before).
    Output: data/s2s_forecast_total_precip_<date>_wg_week28_pf.grib
            data/s2s_forecast_total_precip_<date>_wg_week28_cf.grib
    """
    steps = get_forecast_steps(init_date, target_week_start, target_week_end)
    steps_str = "/".join(steps)
    pf_numbers = "/".join(str(n) for n in range(1, 51))
    date_str = init_date.strftime('%Y-%m-%d')
    target_pf = os.path.join(DATA_DIR, f"s2s_forecast_total_precip_{date_str}_wg_week28_pf.grib")
    target_cf = os.path.join(DATA_DIR, f"s2s_forecast_total_precip_{date_str}_wg_week28_cf.grib")

    print(f"Requesting real-time S2S forecast, init {date_str}, pf=1-50, steps: {steps_str}")
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": date_str,
        "expver": expver,
        "levtype": levtype,
        "model": model,
        "origin": origin,
        "param": param,
        "step": steps_str,
        "stream": stream_realtime,
        "time": "00:00:00",
        "type": "pf",
        "number": pf_numbers,
        "target": target_pf
    })

    print(f"Requesting real-time S2S control forecast, init {date_str}, steps: {steps_str}")
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": date_str,
        "expver": expver,
        "levtype": levtype,
        "model": model,
        "origin": origin,
        "param": param,
        "step": steps_str,
        "stream": stream_realtime,
        "time": "00:00:00",
        "type": "cf",
        "target": target_cf
    })

# ============= DOWNLOAD HINDCAST DATA =============
def download_hindcasts(real_time_init_date):
    """
    Download ECMWF S2S total precipitation hindcast for week 28, 
    init 24 June hdate each year, 2005–2023.
    Each pf (1/2/3) and cf. Result: one pf and one cf file per hindcast year.
    Save to data/s2s_hindcast_total_precip_<hdate>_wg_week28_pf.grib and ..._cf.grib
    """
    # For week 28 always want init 24 June (Monday, matches real-time init). 
    # Use steps corresponding to week 28 regardless of hdate (safe approx).
    init_month_day = "06-24"
    steps = get_forecast_steps(real_time_init_date, target_week_start, target_week_end)
    steps_str = "/".join(steps)
    hindcast_years = range(2005, 2024)  # 2024 not included

    for year in hindcast_years:
        hdate = f"{year}-{init_month_day}"
        fname_prefix = f"s2s_hindcast_total_precip_{hdate}_wg_week28"
        target_pf = os.path.join(DATA_DIR, f"{fname_prefix}_pf.grib")
        target_cf = os.path.join(DATA_DIR, f"{fname_prefix}_cf.grib")
        print(f"Requesting hindcast pf (1/2/3), hdate: {hdate}, steps: {steps_str}")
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
        print(f"Requesting hindcast cf, hdate: {hdate}, steps: {steps_str}")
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

# ==================== EXECUTION BLOCK ==========================
if __name__ == "__main__":
    print("Starting ECMWF S2S data download for Western Ghats - Week 28, 2024 ...")
    
    # Try the most likely available realtime init dates (only one needed!)
    # If an API error occurs with the Monday 2024-06-24, try 2024-06-20 (Thursday before)
    # The actual available init dates may vary; always choose one RUNNING BEFORE the forecast week.
    tried = False
    realtime_dates_to_try = [datetime(2024,6,24), datetime(2024,6,20), datetime(2024,6,17)]
    for realtime_init_date in realtime_dates_to_try:
        try:
            download_realtime_forecast(realtime_init_date)
            # If successful, remember the date for hindcast calculation:
            selected_realtime_init_date = realtime_init_date
            tried = True
            break
        except Exception as e:
            print(f"Real-time forecast download failed for {realtime_init_date.strftime('%Y-%m-%d')}: {e}")
    if not tried:
        raise RuntimeError("All attempted real-time S2S forecast dates failed. Try a different initialization date available in ECMWF S2S.")

    # Download hindcasts (don't fall back if fails; always init date: 06-24 for 2005–2023)
    download_hindcasts(selected_realtime_init_date)
    print("All requests complete. Check the 'data/' directory for GRIB files.")

    # ===== README.md creation/updating =====
    def update_readme():
        """
        Update or create a README.md with directory listing and descriptions.
        """
        import glob
        file_entries = []
        for f in sorted(glob.glob(os.path.join(DATA_DIR, "*.grib"))):
            fname = os.path.basename(f)
            if fname.startswith("s2s_forecast_total_precip"):
                if fname.endswith("_pf.grib"):
                    desc = "ECMWF S2S total precipitation real-time forecast (perturbed members 1–50) for week 28, 2024, Western Ghats."
                elif fname.endswith("_cf.grib"):
                    desc = "ECMWF S2S total precipitation real-time control forecast for week 28, 2024, Western Ghats."
                else:
                    desc = "ECMWF S2S real-time forecast file."
            elif fname.startswith("s2s_hindcast_total_precip"):
                # e.g. s2s_hindcast_total_precip_2005-06-24_wg_week28_pf.grib
                parts = fname.split("_")    # ['s2s','hindcast','total','precip','2005-06-24', ...]
                init_tag = parts[4] if len(parts)>=5 else ""
                if fname.endswith("_pf.grib"):
                    desc = f"ECMWF S2S total precipitation hindcast (ensemble members 1–3), week 28, Western Ghats, init {init_tag}."
                elif fname.endswith("_cf.grib"):
                    desc = f"ECMWF S2S total precipitation hindcast (control), week 28, Western Ghats, init {init_tag}."
                else:
                    desc = "ECMWF S2S hindcast file."
            else:
                desc = "S2S forecast data."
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
