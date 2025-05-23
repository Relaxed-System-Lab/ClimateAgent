# -----------------------------------------------------------
# Dataset: S2S ECMWF (ecmf) S2S - Realtime, Control Forecast
# Source: ecmf
# Level: sfc (Surface)
# Type: cf (Control Forecast)
# Period: Week 3 of March 2025 (17 March 2025 to 23 March 2025)
# Variables: Total Precipitation (Parameter code: 228228)
# -----------------------------------------------------------
# The script downloads ECMWF S2S control forecast for total precipitation (TP)
# over surface level, for week 3 of March 2025.
# Forecast initialization is chosen to target the week of March 17-23 (2025),
# typically by selecting a start date approximately 2 weeks prior.
#
# The ECMWF S2S dataset steps are daily (in hours) from forecast initialization.
# We select steps that correspond to March 17-23 for an initialization
# date of March 3, 2025.
#
# After download, a README.md is created/updated describing the files.
# -----------------------------------------------------------

import os
from ecmwfapi import ECMWFDataServer

# Standard data libraries (for later steps if needed)
import numpy as np
import xarray as xr
import pandas as pd

# ---------------------------
# Configuration parameters
# ---------------------------

# ECMWF S2S (ecmf) parameters
DATA_DIR = "data_ecmwf_s2s"
TARGET_FILE = os.path.join(DATA_DIR, "ecmwf_s2s_tp_sfc_cf_20250303_week3.grib")

# Hong Kong coordinates (for reference — not used directly in API call)
HK_LAT, HK_LON = 22.3, 114.2

# ECMWF "param" code for total precipitation (TP)
PARAM_TP = "228228"

# S2S control forecast ("type": "cf")
TYPE = "cf"

# Surface level ("levtype": "sfc")
LEVT = "sfc"

# ECMWF S2S origin code
ORIGIN = "ecmf"

# S2S release version
EXPVER = "prod"

# Model
MODEL = "glob"

# Realtime forecast (stream)
STREAM = "enfo"

# Dataset class+name
CLASS = "s2"
DATASET = "s2s"

# Forecast initialization closest to 2 weeks prior to Mar 17, 2025:
# Chosen: 2025-03-03
DATE_INIT = "2025-03-03"

# Forecast week 3: March 17–23, 2025
# Need steps from forecast initialization (Mar 3) to each day in Mar 17–23 (inclusive)
# Each step is in hours from initialization; ECMWF S2S is daily (steps: 24,48,...,512, etc)
# Mar 3: step=0
# Mar 4: step=24 (Day 1)
# ...
# Mar 17 = Mar 3 + 14 days ==> step=336
# Mar 23 = Mar 3 + 20 days ==> step=480
# So steps needed: step=336,360,384,408,432,456,480 (corresponds to 17th to 23rd Mar)
STEPS_WEEK3 = [str(s) for s in range(336, 481, 24)]
STEPS_WEEK3_STR = "/".join(STEPS_WEEK3)  # ECMWF API expects "/"-separated steps

# 00 UTC analysis time (standard for S2S)
TIME = "00:00:00"

# Create data dir if missing
os.makedirs(DATA_DIR, exist_ok=True)

# ---------------------------
# Download function
# ---------------------------

def download_ecmwf_s2s_tp_week3():
    """
    Downloads ECMWF S2S total precipitation control forecast (surface)
    for Hong Kong for Week 3 of March 2025, initialized on 2025-03-03.
    Output is saved to TARGET_FILE.
    """
    print("Starting ECMWF S2S download for total precipitation (TP), week 3 of March 2025...")

    server = ECMWFDataServer()

    server.retrieve({
        # Required fields ONLY—DO NOT add extra fields!
        "class": CLASS,
        "dataset": DATASET,
        "date": DATE_INIT,
        "expver": EXPVER,
        "levtype": LEVT,
        "model": MODEL,
        "origin": ORIGIN,
        "param": PARAM_TP,
        "step": STEPS_WEEK3_STR,
        "stream": STREAM,
        "time": TIME,
        "type": TYPE,
        "target": TARGET_FILE,
    })

    print(f"Download complete: {TARGET_FILE}")

# ---------------------------
# README creation/update
# ---------------------------

def update_readme():
    """
    Creates or updates a README.md file with information about downloaded files.
    """
    readme_file = "README.md"
    lines = []
    if os.path.exists(readme_file):
        # Read existing lines
        with open(readme_file, "r", encoding="utf-8") as f:
            lines = f.readlines()

    # New section header and file info
    new_section = []
    new_section.append("\n## ECMWF S2S Data Download for Hong Kong Rain Forecast\n\n")
    new_section.append("**Directory Structure:**\n")
    new_section.append(f"- `{DATA_DIR}/ecmwf_s2s_tp_sfc_cf_20250303_week3.grib`\n")
    new_section.append("\n**File Descriptions:**\n")
    new_section.append("- `ecmwf_s2s_tp_sfc_cf_20250303_week3.grib`: Control forecast of total precipitation (parameter 228228, surface) from ECMWF Subseasonal-to-Seasonal (S2S) dataset; initialized 2025-03-03; steps 336 to 480 hours for Hong Kong region, covering week 3 of March 2025 (Mar 17–23).\n")

    # Write back with any pre-existing content, plus new section appended
    with open(readme_file, "w", encoding="utf-8") as f:
        # Write back previous content, minus previous ECMWF-specific section (if present)
        filtered = []
        found_section = False
        for line in lines:
            if line.strip().startswith("## ECMWF S2S Data Download for Hong Kong Rain Forecast"):
                found_section = True
            if not found_section:
                filtered.append(line)
            if found_section and line.strip() == "":
                found_section = False  # End current section at next blank line
        f.writelines(filtered)
        f.write("".join(new_section))
    print("README.md updated.")

# ------------------------------
# Main routine
# ------------------------------

if __name__ == "__main__":
    download_ecmwf_s2s_tp_week3()
    update_readme()
