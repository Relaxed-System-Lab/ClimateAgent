# -*- coding: utf-8 -*-
"""
================================================================================
Dataset: ECMWF Subseasonal to Seasonal (S2S) Prediction Project, Model: ECMWF
Source: ecmf
Level: Surface (`levtype=sfc`)
Type: Control forecast (`cf`) and perturbed forecast (`pf`)
Period: Week 28 of 2024 (8–14 July 2024)
Variables: 
  - Total precipitation (`param: 228228`)
Statistical process: Accumulated forecast (see ECMWF S2S docs for details)
================================================================================

This script downloads S2S real-time forecast and hindcast data:

- Real-time forecast: Initialization 2024-06-24 (try also 2024-06-20 or 2024-06-17 if unavailable)
- Hindcast: 2005–2023, each 24 June (hdate), 3 ensemble members (pf), and cf

All output files saved in ./data/
README.md gets generated describing the files.

Required:
- `ecmwf-api-client` package installed
- ECMWF API key present (`.ecmwfapirc` in home directory)
================================================================================
"""

import os
import glob
from datetime import datetime, timedelta
from ecmwfapi import ECMWFDataServer

# ================= USER PARAMETERS ====================================
# Dataset: ECMWF Subseasonal to Seasonal (S2S) Prediction Project, ECMWF Model
# Source: ecmf
# Level: sfc
# Type: cf, pf
# Period: Week 28 of 2024 (8–14 July 2024)
# Variable: Total Precipitation (param: 228228)

lat_min, lat_max = 8, 20
lon_min, lon_max = 73, 78

origin = "ecmf"
model = "glob"
param = "228228"        # Total Precipitation (see above)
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

# ===================== UTILITY FUNCTIONS ==============================

def get_forecast_steps(init_date, week_start, week_end):
    """
    Given init_date, week_start and week_end (as datetime), 
    return list of forecast steps (in hours), 1 value per daily lead in the target week.
    ECMWF S2S allows steps up to 46 days (1104h).
    Result: list of strings suitable for '/'-separated step string.
    """
    steps = []
    for day in range((week_start-init_date).days, (week_end-init_date).days+1):
        if 1 <= day <= 46:
            steps.append(str(day*24))
    return steps

# ===================== REAL-TIME FORECAST DOWNLOAD ====================

def download_realtime_forecast(init_date):
    """
    Download ECMWF S2S real-time forecast (control + perturbed ensemble 1-50)
    for week 28, 2024. 
    Writes to:
        data/s2s_forecast_total_precip_<date>_wg_week28_pf.grib
        data/s2s_forecast_total_precip_<date>_wg_week28_cf.grib
    """
    steps = get_forecast_steps(init_date, target_week_start, target_week_end)
    if not steps:
        raise ValueError("No valid forecast steps computed for the given init_date and week.")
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

# ===================== HINDCAST DOWNLOAD ==============================

def download_hindcasts(real_time_init_date):
    """
    Download ECMWF S2S total precipitation hindcast for week 28,
    for each year 2005–2023, each with hdate=24 June (i.e. MM-DD matches real-time init).
    Each pf (1/2/3) and cf. Result: one pf and one cf file per hindcast year.
    Writes to data/s2s_hindcast_total_precip_<hdate>_wg_week28_pf.grib and ..._cf.grib
    
    Critical: For hindcast, must issue _one separate request per (year, cf/pf)_ 
    and for pf, also per member (number=1, number=2, number=3), because the S2S API 
    for hindcasts expects only one number per PF request and only one hdate per request.
    """
    # Always use 24 June as MM-DD for hdate (so week matches real-time init)
    init_month_day = "06-24"
    # All hindcasts use the same step as the real-time requested week
    steps = get_forecast_steps(real_time_init_date, target_week_start, target_week_end)
    if not steps:
        raise ValueError("No valid forecast steps computed for the given init_date and week in hindcast.")
    steps_str = "/".join(steps)
    hindcast_years = range(2005, 2024)  # 2024 not included

    for year in hindcast_years:
        hdate = f"{year}-{init_month_day}"
        fname_prefix = f"s2s_hindcast_total_precip_{hdate}_wg_week28"

        # First: download control forecast (cf)
        target_cf = os.path.join(DATA_DIR, f"{fname_prefix}_cf.grib")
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

        # Next: download perturbed forecast for each member (1,2,3) SEPARATELY,
        # then concatenate files, because 'number: 1/2/3' in one request is not supported for hindcast!
        pf_files = []
        for n in range(1, 4):   # numbers 1–3
            pf_file = os.path.join(DATA_DIR, f"{fname_prefix}_pf{n}.grib")
            print(f"Requesting hindcast pf (member={n}), hdate: {hdate}, steps: {steps_str}")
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
                "number": str(n),
                "target": pf_file
            })
            pf_files.append(pf_file)
        # Concatenate all three PF files into one combined *_pf.grib file,
        # then remove intermediate pfN files
        import shutil
        target_pf = os.path.join(DATA_DIR, f"{fname_prefix}_pf.grib")
        with open(target_pf, "wb") as outfile:
            for fname in pf_files:
                with open(fname, "rb") as infile:
                    shutil.copyfileobj(infile, outfile)
        for fname in pf_files:
            try:
                os.remove(fname)
            except Exception as e:
                print(f"Warning: Temporary file {fname} could not be deleted. ({e})")

# ===================== README GENERATION ===============================

def update_readme():
    """
    Update or create a README.md with directory listing and file descriptions.
    """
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

# ===================== MAIN EXECUTION BLOCK ==============================

if __name__ == "__main__":
    print("Starting ECMWF S2S data download for Western Ghats - Week 28, 2024 ...")

    # Try the most likely available realtime init dates (try in order)
    tried = False
    realtime_dates_to_try = [datetime(2024,6,24), datetime(2024,6,20), datetime(2024,6,17)]
    selected_realtime_init_date = None
    for realtime_init_date in realtime_dates_to_try:
        try:
            download_realtime_forecast(realtime_init_date)
            selected_realtime_init_date = realtime_init_date
            tried = True
            break
        except Exception as e:
            print(f"Real-time forecast download failed for {realtime_init_date.strftime('%Y-%m-%d')}: {e}")
    if not tried:
        raise RuntimeError("All attempted real-time S2S forecast dates failed. Try a different initialization date available in ECMWF S2S.")

    # Download hindcasts (do not fallback; always use 06-24 for 2005–2023)
    download_hindcasts(selected_realtime_init_date)
    print("All requests complete. Check the 'data/' directory for GRIB files.")

    # Update README file
    update_readme()
