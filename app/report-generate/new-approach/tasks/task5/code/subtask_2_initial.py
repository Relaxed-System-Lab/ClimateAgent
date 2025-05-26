# -*- coding: utf-8 -*-
"""
Script: download_preprocess_s2s_precip_hk_2025.py

Purpose:
    - Download and preprocess ECMWF S2S (ecmf origin) total precipitation (Surface, param=228228)
      forecasts covering the Hong Kong domain for early 2025.
    - Restrict to the domain: 22.2°–22.6°N, 113.8°–114.4°E (Hong Kong area)
    - Cover all forecast initialization dates from January–June 2025 (for rainy season "onset").
    - Regrid or spatial-average model data to the defined Hong Kong area.
    - Store outputs for downstream onset/withdrawal detection.

Author: [Your Name]
Date: [Today's date]
"""

import os
import numpy as np
import xarray as xr

# Use tool abstraction for downloading - replaces manual ecmwf-api-client usage
from tools import download_s2s_data, preprocess_spatial_hk, update_readme

# -------------------------------
# --- Dataset Download Metadata
# -------------------------------
# Dataset: ECMWF S2S (ecmf origin, ensemble forecast)
# Source: ecmf (ECMWF)
# Level: Surface ('sfc')
# Type: cf (control) and pf (perturbed forecasts)
# Period: All Jan–June 2025 initializations (onset detection window)
# Variables: Total Precipitation, param=228228

# -------------------------------
# --- User-Defined PARAMETERS
# -------------------------------

DATA_DIR = "data/hk_s2s_2025_tp"
PLOTS_DIR = "plots"
DOMAIN = {
    "lat_min": 22.2,
    "lat_max": 22.6,
    "lon_min": 113.8,
    "lon_max": 114.4
}
VARIABLE = {"param": "228228", "name": "total_precipitation"}
LEVELTYPE = "sfc"
MODEL = "glob"
ORIGIN = "ecmf"
TYPE_LIST = ["cf", "pf"]  # control and perturbed
ENSEMBLE_PF_COUNT = 3     # get first 3 perturbed members for manageability
STREAM = "enfo"
EXPVER = "prod"
TIME = "00:00:00"

# Generate list of initialization dates for Jan–June 2025 (weekly S2S initializations on Thursdays)
from datetime import datetime, timedelta

def get_forecast_init_dates(start, end, weekday=3):
    """
    Return all YYYY-MM-DD strings between start and end (inclusive)
    that fall on the specified weekday (Monday=0,...,Sunday=6).
    Default is Thursday=3.
    """
    date_list = []
    dt = datetime.strptime(start, "%Y-%m-%d")
    end_dt = datetime.strptime(end, "%Y-%m-%d")
    # First desired weekday >= start
    while dt <= end_dt:
        if dt.weekday() == weekday:
            date_list.append(dt.strftime("%Y-%m-%d"))
            dt += timedelta(days=7)
        else:
            dt += timedelta(days=1)
    return date_list

START_DATE = "2025-01-02"
END_DATE = "2025-06-26"
init_dates = get_forecast_init_dates(START_DATE, END_DATE, weekday=3)  # Thursdays

# ECMWF S2S steps: 0–46 days in 24h increments (step 24/48/.../1104 for 46 days) so use day steps
STEPS = [str(i*24) for i in range(1, 47)]  # 1 to 46 (forecast days, in hours)

# Create output directories if not exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(PLOTS_DIR, exist_ok=True)

# -------------------------------
# --- Download loop (via tools)
# -------------------------------

def main():
    downloaded_files = []

    for date in init_dates:
        # Download control forecast
        cf_filename = os.path.join(
            DATA_DIR,
            f"ecmwf_s2s_cf_tp_{date}_HK.grib"
        )
        if not os.path.exists(cf_filename):
            download_s2s_data(
                date=date,
                param=VARIABLE["param"],
                levtype=LEVELTYPE,
                type="cf",
                origin=ORIGIN,
                model=MODEL,
                stream=STREAM,
                expver=EXPVER,
                step="/".join(STEPS),
                time=TIME,
                target=cf_filename
            )
        downloaded_files.append(cf_filename)

        # Download perturbed forecasts
        for pf_number in range(1, ENSEMBLE_PF_COUNT + 1):
            pf_filename = os.path.join(
                DATA_DIR,
                f"ecmwf_s2s_pf{pf_number:02d}_tp_{date}_HK.grib"
            )
            if not os.path.exists(pf_filename):
                download_s2s_data(
                    date=date,
                    param=VARIABLE["param"],
                    levtype=LEVELTYPE,
                    type="pf",
                    origin=ORIGIN,
                    model=MODEL,
                    stream=STREAM,
                    expver=EXPVER,
                    step="/".join(STEPS),
                    time=TIME,
                    number=str(pf_number),
                    target=pf_filename
                )
            downloaded_files.append(pf_filename)

    # -------------------------------
    # --- Preprocess: Restrict to HK spatial domain using provided tool
    # -------------------------------
    processed_files = []
    for file_path in downloaded_files:
        out_path = file_path.replace(".grib", "_HK.nc")
        preprocess_spatial_hk(
            input_file=file_path,
            output_file=out_path,
            domain=DOMAIN
        )
        processed_files.append(out_path)

    # -------------------------------
    # --- Update README.md with file and directory information
    # -------------------------------
    file_info = []
    for orig, proc in zip(downloaded_files, processed_files):
        file_info.append({
            "orig_file": orig,
            "proc_file": proc,
            "desc": (
                "ECMWF S2S total precipitation forecast for Hong Kong (surface, "
                f"{'control' if 'cf' in orig else 'perturbed ens.'}), " +
                f"init: {orig.split('_')[-3]}, steps: 1–46d, domain: 22.2–22.6N, 113.8–114.4E"
            )
        })
    update_readme(
        data_files=[fi["proc_file"] for fi in file_info],
        descriptions=[fi["desc"] for fi in file_info],
        data_dir=DATA_DIR,
        plots_dir=PLOTS_DIR
    )
    print("Download and preprocessing complete. HK domain S2S total precipitation ready for further analysis.")

if __name__ == "__main__":
    main()
