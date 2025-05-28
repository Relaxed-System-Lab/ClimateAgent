
# =================================================================================================
# Dataset: ECMWF S2S (Subseasonal to Seasonal) Ensemble Realtime Forecasts
# Model: ECMWF (origin: 'ecmf'), Globally gridded, Perturbed forecast ('pf')
# Level: Surface ('sfc') for 2-m temperature (mean/max/min), total precipitation; Pressure (pl) for 850-hPa variables
# Type: Perturbed forecast ('pf')
# Period: Week 2 of April 2025 (7 April 2025 to 13 April 2025; initialization around 27 March 2025)
# Variables:
#   - 2-metre temperature (mean, min [122], max [121]); param: 121 (max), 122 (min)
#   - Total precipitation (accumulated); param: 228228
#   - (Optional) 850-hPa temperature (130), specific humidity (133); param: 130, 133 (levtype: pl, levelist: 850)
# =================================================================================================

import os
from datetime import datetime, timedelta
import numpy as np
import xarray as xr
import pandas as pd
import matplotlib.pyplot as plt
from ecmwfapi import ECMWFDataServer

# ====================== Configuration ======================
DATA_DIR = 'data'
PLOTS_DIR = 'plots'
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(PLOTS_DIR, exist_ok=True)

# Define Hong Kong regional box (21°N-23.5°N, 113°E-115.5°E)
HK_BOX = {
    'lat_min': 21.0,
    'lat_max': 23.5,
    'lon_min': 113.0,
    'lon_max': 115.5
}

# S2S ECMWF provides weekly forecast from a single initial date per week, usually on Thursdays (00 UTC)
# To target week 2 (7-13 April 2025), use initialization from two Thursdays prior: 2025-03-27
FORECAST_INIT_DATE = '2025-03-27'
FORECAST_WEEK2_START = datetime(2025, 4, 7)
FORECAST_WEEK2_END = datetime(2025, 4, 13)
VAR_DEFS = [
    # (param_code, descriptive_name, levtype, (levelist if pl else None))
    {'param': '121', 'name': '2m_temperature_max', 'levtype': 'sfc', 'levelist': None},
    {'param': '122', 'name': '2m_temperature_min', 'levtype': 'sfc', 'levelist': None},
    {'param': '228228', 'name': 'total_precipitation', 'levtype': 'sfc', 'levelist': None},
    {'param': '130', 'name': 't_850', 'levtype': 'pl', 'levelist': '850'},
    {'param': '133', 'name': 'q_850', 'levtype': 'pl', 'levelist': '850'},
]

# Ensemble members to use (1-51): All possible perturbed forecasts
ENSEMBLE_MEMBERS = '/'.join(str(i) for i in range(1, 51 + 1))

# ====================== Helper Functions ======================
def get_required_steps(meta_steps, init_date, week_start, week_end):
    """
    Map week 2 target period to ECMWF S2S forecast 'step' days/hours.
    ECMWF S2S steps are in hours: 24, 48, ..., up to ~46 days (=1104h).
    meta_steps is a sorted list of available steps for this variable.
    Returns list of step values (str) for the required target period.
    """
    steps = []
    init_dt = datetime.strptime(init_date, '%Y-%m-%d')
    # Steps are forecast lead times in hours; S2S uses 24h intervals
    for step in meta_steps:
        forecast_dt = init_dt + timedelta(hours=int(step))
        if week_start <= forecast_dt.date() <= week_end:
            steps.append(str(step))
    return steps

def save_netcdf_to_hk_box(path_in, path_out, var_name):
    """
    Load netcdf, subselect HK box, interpolate if not on fine grid, and save new netcdf.
    """
    ds = xr.open_dataset(path_in)
    # Find coordinate names (latitude/longitude), handling possible variations
    lat_name = [n for n in ds.dims if n.lower().startswith('lat')][0]
    lon_name = [n for n in ds.dims if n.lower().startswith('lon')][0]

    # Normalize longitude to [0,360] or [-180,180]
    lons = ds[lon_name].values
    if (lons > 180).any():  # 0-360
        hk_lonmin = HK_BOX['lon_min']
        hk_lonmax = HK_BOX['lon_max']
    else:  # -180/180
        hk_lonmin = HK_BOX['lon_min'] if HK_BOX['lon_min'] <= 180 else HK_BOX['lon_min'] - 360
        hk_lonmax = HK_BOX['lon_max'] if HK_BOX['lon_max'] <= 180 else HK_BOX['lon_max'] - 360

    # Subset domain (buffer 0.05 for grid tolerance)
    ds_box = ds.sel(
        {
            lat_name: slice(HK_BOX['lat_max']+0.05, HK_BOX['lat_min']-0.05), # descending order latitude
            lon_name: slice(hk_lonmin-0.05, hk_lonmax+0.05)
        }
    )
    ds_box.to_netcdf(path_out, encoding={var_name: {"zlib": True}})
    ds.close()

def plot_variable_mean(ds_path, var_name, title, plot_path):
    """
    Plot ensemble mean for one variable over HK region and save.
    """
    ds = xr.open_dataset(ds_path)
    ens_dim = [d for d in ds.dims if 'number' in d or 'ensemble' in d]
    time_dim = [d for d in ds.dims if 'time' in d or d=='date']
    if ens_dim:
        # Compute ensemble mean over member/number dimension
        ds_mean = ds[var_name].mean(ens_dim)
    else:
        ds_mean = ds[var_name]
    if time_dim:
        ds_mean = ds_mean.mean(time_dim)
    plt.figure(figsize=(6, 4))
    ds_mean.plot()
    plt.title(title)
    plt.savefig(plot_path)
    plt.close()
    ds.close()

# ====================== Metadata for Steps (Manually Inserted) ======================
# From meta_ecmf_*_pf_real_time.json metadata (assume available steps as in S2S):
# Example: ["24", "48", ..., "1104"] (hourly steps every 24h, for 46 days)
# S2S real-time pf
AVAILABLE_STEPS = [str(24*i) for i in range(1, 47)]  # 24h ... 1104h

# Week 2 (7-13 April 2025) forecast for init 2025-03-27:
# lead time: days from 2025-03-27 to 2025-04-07 (11 days, 264h) to 2025-04-13 (17 days, 408h)
WEEK2_START_STEP = (FORECAST_WEEK2_START - datetime.strptime(FORECAST_INIT_DATE, "%Y-%m-%d")).days * 24
WEEK2_END_STEP   = (FORECAST_WEEK2_END - datetime.strptime(FORECAST_INIT_DATE, "%Y-%m-%d")).days * 24
# Find all available steps for the requested period
WEEK2_STEPS = [s for s in AVAILABLE_STEPS if WEEK2_START_STEP <= int(s) <= WEEK2_END_STEP]

# ====================== ECMWF Data Downloading ======================
def download_s2s_ecmwf(param, out_filename, levtype, levelist=None):
    """
    Download ECMWF S2S data for selected variable, saving to the 'data' directory.
    """
    server = ECMWFDataServer()
    req = {
        'class': 's2',
        'dataset': 's2s',
        'date': FORECAST_INIT_DATE,
        'expver': 'prod',
        'levtype': levtype,
        'model': 'glob',
        'origin': 'ecmf',
        'param': param,
        'step': '/'.join(WEEK2_STEPS),
        'stream': 'enfo',
        'time': '00:00:00',
        'type': 'pf',
        'target': out_filename,
        'number': ENSEMBLE_MEMBERS
    }
    if levtype == 'pl' and levelist:
        req['levelist'] = levelist
    # Remove None values (e.g. levelist for sfc)
    req = {k: v for k, v in req.items() if v is not None}
    print(f"Requesting ECMWF S2S {param} to {out_filename} ...")
    server.retrieve(req)

# ====================== Main Execution ======================
if __name__ == '__main__':
    filelist = []
    file_descs = {}

    # Download each variable
    for vardef in VAR_DEFS:
        param = vardef['param']
        varname = vardef['name']
        levtype = vardef['levtype']
        levelist = vardef['levelist']
        # Compose filename ('data' subdir); e.g. data/ecmf_pf_20250327_week2_2mtmax.nc
        fname = f"ecmf_pf_{FORECAST_INIT_DATE.replace('-','')}_week2_{varname}.grib"
        fpath = os.path.join(DATA_DIR, fname)
        download_s2s_ecmwf(param, fpath, levtype, levelist)
        filelist.append(fpath)
        # Subset and save NetCDF to HK region
        try:
            # Convert .grib to .nc and subselect region using xarray's cfgrib engine
            ds = xr.open_dataset(fpath, engine='cfgrib', backend_kwargs={'indexpath': ''})
            # Use variable shortName or paramId for variable extraction
            vnames = list(ds.data_vars)
            if len(vnames) == 1:
                vshort = vnames[0]
            else:
                vshort = vnames[0] if varname in vnames[0] else vnames[1]
            nc_out = fpath.replace('.grib', '.nc')
            save_netcdf_to_hk_box(fpath, nc_out, vshort)
            filelist.append(nc_out)
            file_descs[nc_out] = f'NetCDF for {varname} over Hong Kong box ({HK_BOX["lat_min"]}-{HK_BOX["lat_max"]}N, {HK_BOX["lon_min"]}-{HK_BOX["lon_max"]}E).'
            ds.close()
        except Exception as e:
            print(f"Skipping NetCDF subsetting for {fpath}: {e}")
            nc_out = None
        # (Optional) Plotting
        if nc_out:
            plot_file = os.path.join(PLOTS_DIR, os.path.basename(nc_out).replace('.nc','.png'))
            plot_variable_mean(nc_out, vshort, f"{varname} (mean, HK box)", plot_file)
            filelist.append(plot_file)
            file_descs[plot_file] = f'Plot: Ensemble mean of {varname} for week 2 April 2025 over Hong Kong region.'

        file_descs[fpath] = f"Raw ECMWF S2S ensemble forecast GRIB file for {varname} ({param}), origin ECMWF, init {FORECAST_INIT_DATE}, week2 (steps {WEEK2_STEPS[0]}-{WEEK2_STEPS[-1]} h)."

    # ====================== README Generation/Update ======================
    readme_lines = []
    if os.path.exists('README.md'):
        with open('README.md', 'r', encoding='utf-8') as r0:
            readme_lines = r0.readlines()

    # Update Directory Structure and File List
    struct_section = ["\n## Directory Structure and File List\n"]
    for fp in filelist:
        rel_path = os.path.relpath(fp)
        struct_section.append(f"- `{rel_path}`")
        if fp in file_descs:
            struct_section.append(f"    - {file_descs[fp]}")
    struct_section.append("\n")

    # Overwrite or append to README.md
    with open('README.md', 'w', encoding='utf-8') as outf:
        # Write any previous content if exists
        if readme_lines:
            outf.writelines(readme_lines)
        outf.writelines(struct_section)
