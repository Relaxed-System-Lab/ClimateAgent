# -----------------------------------------------------------
# Dataset: ECMWF Subseasonal-to-Seasonal (S2S) Hindcast Ensemble Forecasts
# Source: ECMWF (origin: "ecmf")
# Level: Surface (levtype: "sfc")
# Type: Perturbed Hindcast ("pf", ensemble members 1-3)
# Period: Week 3 of March in each year, 2005–2024
# Variables: Total Precipitation (TP), param=228228, surface
#
# TASK: Download hindcast (“reforecast”) ECMWF S2S ensemble forecasts for
#       total precipitation for Week 3 in March (e.g. Mar 17–23 each year)
#       for Hong Kong region, for years 2005–2024.
#
# PURPOSE: Establish forecast climatology and perform bias correction for
#          subsequent real-time forecast assessment.
#
# INSTRUCTIONS:
#  - For the ECMWF S2S hindcast (stream="enfh"), the initialization date
#    ("hdate") must be in past years (not the "date" field!).
#  - S2S hindcasts for a given calendar week (e.g., Mar 17–23) are based on
#    model runs from approximately 2 weeks prior (e.g., Mar 3 for week 3).
#  - For each year, set hdate=YYYY-03-03 to target week 3 March (Mar 17–23).
#  - date=<future matching date> (see rule, must not equal "hdate")
#  - Do not set "area" (restricting to Hong Kong is done post-download).
#  - For ensemble hindcast, use type="pf" and number=1/2/3 (each request).
#  - param=228228 (total precipitation), levtype=sfc, time=00:00:00, expver=prod,
#    origin=ecmf, class=s2, dataset=s2s, stream=enfh, model=glob.
#  - Steps: 336,360,384,408,432,456,480 (Mar 17–23, relative to Mar 3).
#
# THIS SCRIPT:
#   - Loops over years 2005–2024 (20 years).
#   - Downloads for each year, each ensemble member (1–3), for
#     initialization date YYYY-03-03 (closest to target week).
#   - Saves each to data_ecmwf_s2s/ as:
#     ecmwf_s2s_tp_sfc_pf_hindcast_Y<year>_M03D03_number<N>_week3.grib
#   - Updates README.md with files and descriptions.
# -----------------------------------------------------------

import os
from ecmwfapi import ECMWFDataServer
import datetime

# Standard data libraries (if needed for later analysis)
import numpy as np
import pandas as pd
import xarray as xr

# ---------------------------
# Configuration parameters
# ---------------------------

DATA_DIR = "data_ecmwf_s2s"
os.makedirs(DATA_DIR, exist_ok=True)

# ECMWF S2S params
PARAM_TP = "228228"
LEVT = "sfc"
ORIGIN = "ecmf"
EXPVER = "prod"
MODEL = "glob"
STREAM = "enfh"      # S2S hindcast stream
CLASS = "s2"
DATASET = "s2s"
TIME = "00:00:00"

# Start/end years for long hindcast climatology
YR_START = 2005
YR_END = 2024

# Hong Kong location (for reference/documentation)
HK_LAT, HK_LON = 22.3, 114.2

# For week 3 of March: select initialization date Mar 3 each year
MONTH_INIT = 3
DAY_INIT = 3

# Steps (in hours) for week 3 from Mar 3: steps 336 to 480 by 24 (0-indexed from init)
STEPS_WEEK3 = [str(s) for s in range(336, 481, 24)]
STEPS_WEEK3_STR = "/".join(STEPS_WEEK3)

# S2S hindcast ensemble members (perturbed forecast, pf)
ENSEMBLE_NUMBERS = [1, 2, 3]

# For "date" field (must differ from hdate): pick 2025-03-03 (the real forecast initialization date)
DATE_FIELD = "2025-03-03"

# Target filename template
TARGET_FMT = "ecmwf_s2s_tp_sfc_pf_hindcast_Y{y}_M03D03_number{n}_week3.grib"

# ---------------------------
# Download function
# ---------------------------

def download_ecmwf_s2s_tp_hindcast_week3():
    """
    Downloads ECMWF S2S ensemble hindcast (reforecast) for total precipitation
    (surface), all ensemble members, for week 3 of March in 2005–2024 (each year: Mar 3 init).
    """
    server = ECMWFDataServer()
    for year in range(YR_START, YR_END + 1):
        # Hindcast initialization
        hdate = f"{year:04d}-{MONTH_INIT:02d}-{DAY_INIT:02d}"
        for number in ENSEMBLE_NUMBERS:
            target_file = os.path.join(
                DATA_DIR,
                TARGET_FMT.format(y=year, n=number)
            )
            print(f"Requesting ECMWF S2S hindcast: Year={year}, Number={number}, hdate={hdate} ...")
            # API requires number as string
            try:
                server.retrieve({
                    "class": CLASS,
                    "dataset": DATASET,
                    "date": DATE_FIELD,
                    "expver": EXPVER,
                    "levtype": LEVT,
                    "model": MODEL,
                    "origin": ORIGIN,
                    "param": PARAM_TP,
                    "step": STEPS_WEEK3_STR,
                    "stream": STREAM,
                    "time": TIME,
                    "type": "pf",
                    "hdate": hdate,
                    "number": str(number),
                    "target": target_file,
                })
                print(f"Downloaded: {target_file}")
            except Exception as e:
                print(f"ERROR: Could not download hindcast for year={year}, number={number}: {e}")

# ------------------------------
# README update function
# ------------------------------

def update_readme():
    """
    Updates (or creates) README.md with information about the downloaded ECMWF S2S files.
    """
    readme_file = "README.md"
    lines = []
    if os.path.exists(readme_file):
        with open(readme_file, "r", encoding="utf-8") as f:
            lines = f.readlines()

    # Compose a new section
    new_section = []
    new_section.append("\n## ECMWF S2S Hindcast Data for Hong Kong Rain Week 3 (Climatology)\n\n")
    new_section.append("**Directory Structure:**\n")
    for year in range(YR_START, YR_END + 1):
        for number in ENSEMBLE_NUMBERS:
            gribname = TARGET_FMT.format(y=year, n=number)
            new_section.append(f"- `{DATA_DIR}/{gribname}`\n")
    new_section.append("\n**File Descriptions:**\n")
    new_section.append("- Each GRIB file contains one ensemble member (number 1–3) from ECMWF S2S hindcast (origin=ecmf), total precipitation (param 228228) at the surface, initialized {year}-03-03 for years 2005–2024, with steps from +336 to +480 hours (corresponding to March 17–23). This is used to build hindcast model climatology (for bias correction and forecast verification) for Hong Kong for Week 3 of March.\n")

    # Write back with pre-existing content minus previous ECMWF Hindcast section (if any)
    with open(readme_file, "w", encoding="utf-8") as f:
        filtered = []
        found_section = False
        for line in lines:
            if line.strip().startswith("## ECMWF S2S Hindcast Data for Hong Kong Rain Week 3 (Climatology)"):
                found_section = True
            if not found_section:
                filtered.append(line)
            if found_section and line.strip() == "":
                found_section = False  # End at next blank line
        f.writelines(filtered)
        f.write("".join(new_section))
    print("README.md updated.")

# ------------------------------
# Main routine
# ------------------------------

if __name__ == "__main__":
    download_ecmwf_s2s_tp_hindcast_week3()
    update_readme()
