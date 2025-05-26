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
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from typing import List, Dict, Any
import subprocess

# -------------------------------
# -- Helper Functions: Download (using ecmwf-api-client)
# -------------------------------

def download_s2s_data(
    date: str,
    param: str,
    levtype: str,
    type: str,
    origin: str,
    model: str,
    stream: str,
    expver: str,
    step: str,
    time: str,
    target: str,
    number: str = None
):
    """
    Download ECMWF S2S data using ecmwf-api-client.
    - Supports only required fields, no area cropping (handles all cropping post-download).
    - Only supports surface fields as required for this script.
    - Designed for ECMWF S2S, ecmf origin, total precipitation.
    """
    import ecmwfapi

    server = ecmwfapi.ECMWFDataServer()
    request = {
        'class': 's2',
        'dataset': 's2s',
        'date': date,
        'expver': expver,
        'levtype': levtype,
        'model': model,
        'origin': origin,
        'param': param,
        'step': step,
        'stream': stream,
        'time': time,
        'type': type,
        'target': target
    }
    if type == "pf" and number is not None:
        request['number'] = number
    # Remove any empty values (ECMWF API errors if extra fields are present)
    request = {k: v for k, v in request.items() if v is not None}

    server.retrieve(request)

# -------------------------------
# -- Helper Function: Crop/Preprocess to HK domain
# -------------------------------

def preprocess_spatial_hk(input_file: str, output_file: str, domain: Dict[str, float]):
    """
    Crop input GRIB/NetCDF file to given HK domain and save as netCDF.
    - input_file: Input .grib file path.
    - output_file: Output .nc file path.
    - domain: Dictionary with lat_min, lat_max, lon_min, lon_max.
    """
    # xarray.open_dataset needs engine as 'cfgrib' for .grib files
    ds = xr.open_dataset(input_file, engine="cfgrib")
    # Some ECMWF data have lats descending; use slice appropriately
    lat = ds.latitude
    if lat[0] > lat[-1]:
        lat_slice = slice(domain["lat_max"], domain["lat_min"])
    else:
        lat_slice = slice(domain["lat_min"], domain["lat_max"])
    if "longitude" in ds.dims:
        lon = ds.longitude
        # Handle possible 0-360 or -180~180 longitudes
        lon_vals = lon.values
        if np.any(lon_vals > 180):
            # Convert HK domain to 0-360
            lon_min = (domain["lon_min"] + 360) if domain["lon_min"] < 0 else domain["lon_min"]
            lon_max = (domain["lon_max"] + 360) if domain["lon_max"] < 0 else domain["lon_max"]
            lon_slice = slice(lon_min, lon_max)
        else:
            lon_slice = slice(domain["lon_min"], domain["lon_max"])
        ds_hk = ds.sel(latitude=lat_slice, longitude=lon_slice)
    else:
        raise ValueError("Longitude variable not found in data!")
    # Convert/crop and write as netCDF for downstream processing
    ds_hk.to_netcdf(output_file)
    ds.close()

# -------------------------------
# -- Helper Function: Update README
# -------------------------------

def update_readme(
    data_files: List[str],
    descriptions: List[str],
    data_dir: str,
    plots_dir: str
):
    """
    Generates/updates README.md in root, giving file, directory & description info.
    """
    readme_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "README.md")
    # Build Directory and Descriptions sections
    dir_section = "## Directory Structure\n\n"
    dir_section += f"**Data directory (`{data_dir}`):**\n\n"
    for f in data_files:
        fname_rel = os.path.relpath(f, start=os.path.dirname(readme_path))
        dir_section += f"- {fname_rel}\n"
    dir_section += f"\n**Plots directory (`{plots_dir}`):**\n\n"
    if os.path.isdir(plots_dir):
        plot_files = [os.path.join(plots_dir, pf) for pf in os.listdir(plots_dir) if os.path.isfile(os.path.join(plots_dir, pf))]
        for pf in plot_files:
            pf_rel = os.path.relpath(pf, start=os.path.dirname(readme_path))
            dir_section += f"- {pf_rel}\n"
    else:
        dir_section += "- (No plots yet)\n"

    desc_section = "## File Descriptions\n\n"
    for f, d in zip(data_files, descriptions):
        fname_rel = os.path.relpath(f, start=os.path.dirname(readme_path))
        desc_section += f"- **{fname_rel}**: {d}\n"

    # Write README
    mode = "w"
    try:
        with open(readme_path, "r", encoding="utf-8") as rf:
            existing = rf.read()
        if "## Directory Structure" in existing:
            before = existing.split("## Directory Structure")[0]
            content = before + dir_section + "\n" + desc_section
        else:
            content = existing + "\n" + dir_section + "\n" + desc_section
        mode = "w"
    except FileNotFoundError:
        content = "# Data & Output Summary\n\n" + dir_section + "\n" + desc_section

    with open(readme_path, mode, encoding="utf-8") as wf:
        wf.write(content)

# -------------------------------
# --- Dataset Download Metadata (for REFERENCE)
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
TYPE_LIST = ["cf", "pf"]
ENSEMBLE_PF_COUNT = 3
STREAM = "enfo"
EXPVER = "prod"
TIME = "00:00:00"

# Generate list of initialization dates for Jan–June 2025 (weekly S2S initializations on Thursdays)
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

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(PLOTS_DIR, exist_ok=True)

# -------------------------------
# --- Download loop (using helper)
# -------------------------------

def main():
    # Dataset: ECMWF S2S (ecmf origin, ensemble forecast)
    # Source: ecmf (ECMWF)
    # Level: Surface ('sfc')
    # Type: cf (control) and pf (perturbed forecasts)
    # Period: January–June 2025 initializations (for rainy season onset)
    # Variables: Total Precipitation, param=228228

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
    # --- Preprocess: Restrict to HK spatial domain using helper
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
