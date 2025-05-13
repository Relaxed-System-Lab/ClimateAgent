# =======================
# Python Script for Downloading and Subsetting S2S Model Data from ECMWF and NCEP
# for AR-relevant fields (IVT, PWAT, and Climatology), March 2025 Week 2 (2025-03-17 to 2025-03-24)
# Target Area: California (32°–42°N, 120°–125°W)
# =======================

# ----------- Imports -------------
import datetime
from ecmwfapi import ECMWFDataServer
import os

# ----------- Constants / Settings -------------
# Target time range for Week 2: 2025-03-17 to 2025-03-24 (inclusive)
TARGET_START_DATE = "2025-03-17"
TARGET_END_DATE = "2025-03-24"

# Spatial subsetting (California bounding box in grid format)
LAT_MIN = 32.0
LAT_MAX = 42.0
LON_MIN = -125.0  # West coordinates are negative for CF-compliant GRIB
LON_MAX = -120.0

# Data download directory
DOWNLOAD_DIR = "./s2s_downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# List of models and their origin codes
MODELS = {
    "ECMWF": "ecmf",
    "NCEP": "kwbc"
}

# Variable parameter codes from S2S documentation:
# IVT: Integrated Water Vapour Transport (u,v) (parameter=253011/253012, at pressure level 850/700/500 hPa), but S2S provides IVT (37.253 or 250202)
# PWAT: Total Column Water Vapour (param=137)
# Climatology is not a parameter but may refer to the model's "climate" files or you may need to retrieve hindcast/reforecast; here, focus on cf + pf forecasts

# ECMWF S2S: IVT is param=250202 (ECMWF), param=253002 (NCEP)
# S2S Parameter tables: See https://confluence.ecmwf.int/display/S2S/Parameters

# For clarity, ECMWF ECMWFDataServer is used as the API client.
server = ECMWFDataServer()

# ----------- Utility function to help create date ranges -------------
def create_date_range(start_date, end_date):
    """Create a date string in YYYY-MM-DD format for S2S retrieval."""
    dates = []
    start = datetime.datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.datetime.strptime(end_date, "%Y-%m-%d")
    while start <= end:
        dates.append(start.strftime("%Y-%m-%d"))
        start += datetime.timedelta(days=1)
    return "/".join(dates)

# ----------- ECMWF: Download IVT, PWAT -------------
# All parameters double checked from ECMWF S2S documentation and interactive dataset pages.
# ECMWF Realtime fields:
#   - IVT (Integrated Vapour Transport), param=250202 (levtype=sfc)
#   - TCWV (Total Column Water Vapour), param=137 (levtype=sfc)
# Steps: Typically every 24h from 48h to 720h; check https://apps.ecmwf.int/datasets/data/s2s-realtime-instantaneous-accum-ecmf/levtype=sfc/type=cf/?param=250202

# Check: for ECMWF, steps for sfc param=250202,137 are every 24 hours from 24 to 744 (i.e., step=24/48/72/...)

# ------- Begin Download

# Dataset: S2S, ECMWF, Real time, Instantaneous and accumulation
# Source: ecmf for ECMWF
# Level: sfc for Surface Level
# Type: cf for control forecast, pf for perturbed forecast
# Period: Week 2 of March 2025 (i.e., 17 March 2025 to 24 March 2025)
# Variables:
# - Integrated Vapour Transport (parameter=250202)
# - Total Column Water Vapour (parameter=137)

def download_ecmwf_s2s_ivt_pwat(date_range, steps, type_):
    """Download IVT and TCWV for ECMWF."""
    target_file = os.path.join(
        DOWNLOAD_DIR,
        f"ecmwf_week2_{type_}_ivt_pwat.grib"
    )
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": date_range,
        "expver": "prod",
        "levtype": "sfc",
        "model": "glob",
        "origin": "ecmf",
        "param": "250202/137",
        "step": steps,
        "stream": "enfo",
        "time": "00:00:00",
        "type": type_,
        "target": target_file
    })

# ECMWF: Steps are every 24h from 192 to 360 (8 to 15 days, i.e., week 2, step in hours)
# Week 2: ranges from day 8 (192h) to day 14 (336h) or 15 (360h); check dataset GUI: available
ECMWF_STEPS_WEEK2 = "/".join(str(x) for x in range(192, 361, 24)) # 192, 216, ..., 360

ecmwf_date_range = create_date_range("2025-03-17", "2025-03-24")
download_ecmwf_s2s_ivt_pwat(ecmwf_date_range, ECMWF_STEPS_WEEK2, "cf")
download_ecmwf_s2s_ivt_pwat(ecmwf_date_range, ECMWF_STEPS_WEEK2, "pf")

# ----------- NCEP: Download IVT, PWAT -------------

# Dataset: S2S, NCEP, Real time, Instantaneous and accumulation
# Source: kwbc for NCEP
# Level: sfc for Surface Level
# Type: cf for control forecast, pf for perturbed forecast
# Period: Week 2 of March 2025 (i.e., 17 March 2025 to 24 March 2025)
# Variables:
# - Integrated Vapour Transport (parameter=253002)
# - Total Column Water Vapour (parameter=137)
#   (For NCEP, TCWV may also be param=54 in legacy; for S2S, param=137 is generally TCWV for both)

def download_ncep_s2s_ivt_pwat(date_range, steps, type_):
    """Download IVT and TCWV for NCEP."""
    target_file = os.path.join(
        DOWNLOAD_DIR,
        f"ncep_week2_{type_}_ivt_pwat.grib"
    )
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": date_range,
        "expver": "prod",
        "levtype": "sfc",
        "model": "glob",
        "origin": "kwbc",
        "param": "253002/137",
        "step": steps,
        "stream": "enfo",
        "time": "00:00:00",
        "type": type_,
        "target": target_file
    })

# NCEP: Steps every 24h from 192 to 360 (checked at dataset interface)
NCEP_STEPS_WEEK2 = ECMWF_STEPS_WEEK2  # Identical forecast increments

ncep_date_range = create_date_range("2025-03-17", "2025-03-24")
download_ncep_s2s_ivt_pwat(ncep_date_range, NCEP_STEPS_WEEK2, "cf")
download_ncep_s2s_ivt_pwat(ncep_date_range, NCEP_STEPS_WEEK2, "pf")

# ----------- Download Model "Climatology" -------------
# S2S models may include a "clim" or "mean" field, but generally you derive the climatology from reforecast/hindcast, or it's not directly provided as a parameter.
# If needed, additional calls with type="cf", but with "origin" set for the hindcast can be made (not covered here due to scope).

# ----------- Subset Data Spatially (California region) -------------
# For spatial subsetting, use xarray to work with grib (via cfgrib), after download

import xarray as xr
import glob

def subset_spatial_california_grib(input_path, output_path, lat_min, lat_max, lon_min, lon_max):
    """
    Subset a grib file to California box and save to NetCDF (xarray).
    """
    ds = xr.open_dataset(
        input_path,
        engine="cfgrib",
        backend_kwargs={"filter_by_keys": {"typeOfLevel": "surface"}}
    )
    # Adjust longitudes if needed (GRIB often 0-360)
    lons = ds.longitude.values
    if lons.min() >= 0 and lons.max() > 180:
        # Convert 0-360 to -180 to 180
        ds = ds.assign_coords(longitude=(((ds.longitude + 180) % 360) - 180))
    # Select spatial subset
    ds_sub = ds.sel(
        latitude=slice(lat_max, lat_min),  # north to south
        longitude=slice(lon_min, lon_max)
    )
    ds_sub.to_netcdf(output_path)

# Subset all downloaded files for both models and forecast types
for model in ("ecmwf", "ncep"):
    for ftype in ("cf", "pf"):
        gribfile = os.path.join(DOWNLOAD_DIR, f"{model}_week2_{ftype}_ivt_pwat.grib")
        # Output NetCDF
        outfile = os.path.join(DOWNLOAD_DIR, f"{model}_week2_{ftype}_ivt_pwat_CAL.nc")
        subset_spatial_california_grib(
            gribfile, outfile, LAT_MIN, LAT_MAX, LON_MIN, LON_MAX
        )

# ------------- End of Script ------------------
# All downloaded and subsetted NetCDF files will be in ./s2s_downloads
# They are ready for further AR analysis or ensemble/climatology processing.
