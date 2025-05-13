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

# ECMWF S2S: IVT is param=250202 (ECMWF), param=253002 (NCEP)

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

def download_ecmwf_s2s_ivt_pwat(date, steps, type_):
    """Download IVT and TCWV for ECMWF."""
    target_file = os.path.join(
        DOWNLOAD_DIR,
        f"ecmwf_week2_{type_}_ivt_pwat.grib"
    )
    # Remove "hdate": "", and replace "date" with a string (not a list/range)
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "expver": "prod",
        "levtype": "sfc",
        "model": "glob",
        "origin": "ecmf",
        "param": "250202/137",
        "step": steps,
        "stream": "enfo",
        "time": "00:00:00",
        "type": type_,
        "date": date,
        "target": target_file,
        "area": f"{LAT_MAX}/{LON_MIN}/{LAT_MIN}/{LON_MAX}",
    })

# ECMWF: Steps are every 24h from 192 to 360 (8 to 15 days, i.e., week 2, step in hours)
ECMWF_STEPS_WEEK2 = "/".join(str(x) for x in range(192, 361, 24)) # 192, 216, ..., 360

# Correct: use single initialisation date, not a range!
# For S2S, the forecast for target period (2025-03-17 to 2025-03-24) is available from e.g. initialisation a week before, i.e. March 10.
# So the proper "date" is the forecast start date; to get week-2 (day 8-14), use "2025-03-10" as initialisation.
init_date = "2025-03-10"
download_ecmwf_s2s_ivt_pwat(init_date, ECMWF_STEPS_WEEK2, "cf")
download_ecmwf_s2s_ivt_pwat(init_date, ECMWF_STEPS_WEEK2, "pf")

# ----------- NCEP: Download IVT, PWAT -------------

def download_ncep_s2s_ivt_pwat(date, steps, type_):
    """Download IVT and TCWV for NCEP."""
    target_file = os.path.join(
        DOWNLOAD_DIR,
        f"ncep_week2_{type_}_ivt_pwat.grib"
    )
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "expver": "prod",
        "levtype": "sfc",
        "model": "glob",
        "origin": "kwbc",
        "param": "253002/137",
        "step": steps,
        "stream": "enfo",
        "time": "00:00:00",
        "type": type_,
        "date": date,
        "target": target_file,
        # "area": f"{LAT_MAX}/{LON_MIN}/{LAT_MIN}/{LON_MAX}",
    })

NCEP_STEPS_WEEK2 = ECMWF_STEPS_WEEK2

download_ncep_s2s_ivt_pwat(init_date, NCEP_STEPS_WEEK2, "cf")
download_ncep_s2s_ivt_pwat(init_date, NCEP_STEPS_WEEK2, "pf")

# ----------- Subset Data Spatially (California region) -------------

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
        ds = ds.assign_coords(longitude=(((ds.longitude + 180) % 360) - 180))
    # Select spatial subset
    ds_sub = ds.sel(
        latitude=slice(lat_max, lat_min),
        longitude=slice(lon_min, lon_max)
    )
    ds_sub.to_netcdf(output_path)

for model in ("ecmwf", "ncep"):
    for ftype in ("cf", "pf"):
        gribfile = os.path.join(DOWNLOAD_DIR, f"{model}_week2_{ftype}_ivt_pwat.grib")
        outfile = os.path.join(DOWNLOAD_DIR, f"{model}_week2_{ftype}_ivt_pwat_CAL.nc")
        subset_spatial_california_grib(
            gribfile, outfile, LAT_MIN, LAT_MAX, LON_MIN, LON_MAX
        )

# ------------- End of Script ------------------