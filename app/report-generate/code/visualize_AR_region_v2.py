import sys
import argparse
import datetime
import os
import logging

import numpy as np
import xarray as xr
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from cartopy.util import add_cyclic_point
import matplotlib.colors as mcolors

# =============== Set Up Logging ==============
logging.basicConfig(stream=sys.stderr,
    format='[%(asctime)s] %(levelname)s:%(name)s:%(message)s', level=logging.INFO)
logger = logging.getLogger("AR_visualization")

# =============== Constants ===================
DATA_SHAPE = (121, 240)  # TODO: parametrize if needed
AR_DATA_ROOT = 'AR/predicted_AR_regional'
REGION = {
    'lat_max': 51,
    'lat_min': 30,
    'lon_min': -140,
    'lon_max': -110
}
SAFE_MODELS = {'ncep', 'iap-cas', 'ecmwf'} # Define allowable models

# =============== CLI ARGUMENT PARSING =======
def valid_year(val):
    year = int(val)
    if not (1900 <= year <= 2100):
        raise argparse.ArgumentTypeError("Year out of realistic bounds.")
    return year

def valid_month(val):
    m = int(val)
    if not 1 <= m <= 12:
        raise argparse.ArgumentTypeError("Month must be 1-12")
    return m

def valid_week(val):
    w = int(val)
    if not 1 <= w <= 5:
        raise argparse.ArgumentTypeError("Week must be 1-5")
    return w

parser = argparse.ArgumentParser()
parser.add_argument('--year', type=valid_year, required=True, help='Year (e.g., 2023)')
parser.add_argument('--month', type=valid_month, required=True, help='Month (1-12)')
parser.add_argument('--week', type=valid_week, required=True, help='Week (1-5)')
parser.add_argument('--model', type=str, required=True, help='Model (NCEP, IAP-CAS, ECMWF)')
parser.add_argument('--center-lat', type=float, help='Latitude of map center, e.g., 22.3 for Hong Kong')
parser.add_argument('--center-lon', type=float, help='Longitude of map center, e.g., 114.2 for Hong Kong')
parser.add_argument('--width', type=float, default=20, help='Longitude span (degrees, default 20)')
parser.add_argument('--height', type=float, default=20, help='Latitude span (degrees, default 20)')

args = parser.parse_args()

if args.center_lat is not None and args.center_lon is not None:
    half_height = args.height / 2
    half_width = args.width / 2
    REGION = {
        'lat_max': args.center_lat + half_height,
        'lat_min': args.center_lat - half_height,
        'lon_min': args.center_lon - half_width,
        'lon_max': args.center_lon + half_width
    }
else:
    # Default region
    REGION = {
        'lat_max': 51,
        'lat_min': 30,
        'lon_min': -140,
        'lon_max': -110
    }

model = args.model.strip().lower()
if model not in SAFE_MODELS:
    logger.error(f"Model '{model}' is not in the approved list {SAFE_MODELS}")
    sys.exit(1)

def get_start_date(year, month, week):
    """Returns the start date (Monday) of the given week in the month."""
    first_day = datetime.date(year, month, 1)
    # Find Monday of week (ISO weekday: Monday=0)
    first_week_monday = first_day + datetime.timedelta(weeks=week-1)
    monday = first_week_monday - datetime.timedelta(days=first_week_monday.weekday())
    return monday

# Ensure directories are contained where we expect them to be
def safe_join(base, *paths):
    abs_base = os.path.abspath(base)
    out_path = os.path.abspath(os.path.join(abs_base, *paths))
    if not out_path.startswith(abs_base):
        raise RuntimeError("Attempted path traversal detected")
    return out_path

# ============ Load Dataset Info for Region ====
start_date = get_start_date(args.year, args.month, args.week)
date_str = start_date.strftime('%Y-%m-%d')
# Compose path: AR/predicted_AR_regional/YYYY/M/D/
date_path = safe_join(AR_DATA_ROOT, f"{start_date.year}", f"{start_date.month}", f"{start_date.day}")

filename = f"AR_pathway_global_{date_str}_01.nc"
dataset_path = safe_join(date_path, filename)
if not os.path.isfile(dataset_path):
    logger.error(f"File does not exist: {dataset_path}")
    sys.exit(1)

with xr.open_dataset(dataset_path) as ds_example:
    if 'latitude' not in ds_example.variables or 'longitude' not in ds_example.variables:
        logger.error(f"Missing expected variables in: {dataset_path}")
        sys.exit(1)
    global_lat = ds_example['latitude'].values
    global_lon = ds_example['longitude'].values
    # Regional cutting via slice, ensure correct direction
    reg_ds = ds_example.sel(
        latitude=slice(REGION['lat_max'], REGION['lat_min']),
        longitude=slice(REGION['lon_min'], REGION['lon_max'])
    )
    lat = reg_ds['latitude'].values
    lon = reg_ds['longitude'].values

# ================== Main Functions ==============
def AR_count(initial_date, lead_start, lead_end):
    """
    Count AR occurrences per grid in a time range.
    Returns: 2D numpy array (lat,lon)
    """
    # Validate inputs
    if not isinstance(initial_date, (datetime.date, datetime.datetime)):
        logger.error("initial_date must be a date or datetime object")
        return np.zeros(DATA_SHAPE)

    year, month, day = initial_date.year, initial_date.month, initial_date.day
    dir_path = safe_join(AR_DATA_ROOT, f"{year}", f"{month}", f"{day}")
    AR_count_days = np.zeros(DATA_SHAPE, dtype=int)

    for step in range(lead_start, lead_end+1):
        step_str = str(step).zfill(2)
        fname = f"AR_pathway_global_{initial_date.strftime('%Y-%m-%d')}_{step_str}.nc"
        fpath = safe_join(dir_path, fname)
        if not os.path.isfile(fpath):
            logger.warning(f"File not found: {fpath}")
            continue
        try:
            with xr.open_dataset(fpath) as ds:
                path_var = ds.get('AR_pathway')
                if path_var is None:
                    logger.warning(f"AR_pathway not found in {fpath}")
                    continue
                for i in range(path_var.shape[0]):
                    AR_days = np.where(np.isnan(path_var[i, :, :].values), 0, 1)
                    AR_count_days += AR_days
        except Exception as ex:
            logger.warning(f"Failed to process {fpath}: {ex}")
            continue
    return AR_count_days

def cal_AR_level(data):
    """ Categorize AR days on grid into 3 level masks and an integer mask. """
    cat_0 = (data == 0).astype(int)
    cat_1_2 = ((data >= 1) & (data <= 2)).astype(int)
    cat_3_7 = (data >= 3).astype(int)
    cat_all = cat_0 + 2*cat_1_2 + 3*cat_3_7
    return cat_0, cat_1_2, cat_3_7, cat_all

def format_longitude(val, pos):
    if val < 0:
        return f"{abs(val):.0f}°W"
    elif val == 0:
        return "0°"
    else:
        return f"{val:.0f}°E"

def format_latitude(val, pos):
    if val < 0:
        return f"{abs(val):.0f}°S"
    elif val == 0:
        return "0°"
    else:
        return f"{val:.0f}°N"

def plot_AR_freq(AR_frequency, lon, lat, initial_date, validity_start, validity_end, lead_week):
    """Visualize AR frequency (regional) as color map."""
    fig, ax = plt.subplots(figsize=(12, 6), subplot_kw={'projection': ccrs.PlateCarree()})
    ax.set_extent([REGION['lon_min'], REGION['lon_max'], REGION['lat_min'], REGION['lat_max']], crs=ccrs.PlateCarree())     
    data_cyclic, cyclic_lon = add_cyclic_point(AR_frequency, coord=lon)
    LONm, LATm = np.meshgrid(cyclic_lon, lat)
    cmap = mcolors.ListedColormap([
        "#ffffff", "#f0f9b2", "#98d6b9", "#2ca8c5", "#2454a4", "#081d58"
    ])
    contour = ax.contourf(LONm, LATm, data_cyclic, levels=np.linspace(0, 7, 36),
                          cmap=cmap, transform=ccrs.PlateCarree(), vmin=0, vmax=7)
    ax.add_feature(cfeature.LAND, edgecolor='black', facecolor='lightgray')
    ax.add_feature(cfeature.OCEAN, facecolor='lightblue')
    ax.add_feature(cfeature.BORDERS, linestyle=':', edgecolor='gray')
    ax.add_feature(cfeature.STATES, linestyle='-', edgecolor='black')
    ax.coastlines()
    # Ticks
    ax.set_xticks(np.linspace(lon.min(), lon.max(), 6), crs=ccrs.PlateCarree())
    ax.set_yticks(np.linspace(lat.min(), lat.max(), 6), crs=ccrs.PlateCarree())
    ax.xaxis.set_major_formatter(plt.FuncFormatter(format_longitude))
    ax.yaxis.set_major_formatter(plt.FuncFormatter(format_latitude))
    cbar = plt.colorbar(contour, ax=ax, orientation='vertical', pad=0.04, fraction=0.013)
    cbar.set_label('AR days / week')
    plt.suptitle('AR frequency', fontsize=16, y=0.95)
    ax.set_title(f'Initialized: {initial_date.strftime("%Y-%m-%d")}', loc='left')
    ax.set_title(f'Validity: {validity_start.strftime("%Y-%m-%d")} to {validity_end.strftime("%Y-%m-%d")}', loc='right')    # Output
    out_dir = safe_join('AR/AR_week_freq_region', model)
    os.makedirs(out_dir, exist_ok=True)
    fname = f'AR_frequency_week{lead_week}_{initial_date.strftime("%Y-%m-%d")}.png'
    out_path = safe_join(out_dir, fname)
    plt.savefig(out_path)
    plt.close()
    logger.info(f"Saved AR frequency plot: {out_path}")

def AR_forecast(initial_date, lead_weeks, lag_num):
    # Defensive: weeks must be in range
    if not all(1 <= lw <= 4 for lw in lead_weeks):
        logger.error("Lead weeks must be integers from 1 to 4.")
        return
    # Only 0 lag (no ensemble) supported as per original
    lag_list = [lag_num] if lag_num == 0 else list(range(lag_num, 1))
    # Preallocate
    AR_days = np.zeros((len(lag_list), *DATA_SHAPE))
    AR_cat0 = np.zeros_like(AR_days)
    AR_cat1_2 = np.zeros_like(AR_days)
    AR_cat3_7 = np.zeros_like(AR_days)
    AR_cat_all = np.zeros_like(AR_days)

    for week in lead_weeks:
        lead_start = (week-1)*7 + 1
        lead_end = week*7
        validity_start = initial_date + datetime.timedelta(days=lead_start-1)
        validity_end = initial_date + datetime.timedelta(days=lead_end-1)
        for lidx, lag in enumerate(lag_list):
            cur_date = initial_date + datetime.timedelta(days=lag)
            # Defensive time boundary
            if cur_date < datetime.datetime(1999, 1, 1):
                logger.warning("Start date before 1999-01-01, using 1999-01-01 instead")
                cur_date = datetime.datetime(1999, 1, 1)
            AR_days[lidx, :, :] = AR_count(cur_date, lead_start, lead_end)
            cat0, cat1_2, cat3_7, cat_all = cal_AR_level(AR_days[lidx, :, :])
            AR_cat0[lidx, :, :] = cat0
            AR_cat1_2[lidx, :, :] = cat1_2
            AR_cat3_7[lidx, :, :] = cat3_7
            AR_cat_all[lidx, :, :] = cat_all
        # Average over lag days
        AR_frequency = AR_days.mean(axis=0)
        # Subset region (by global_lat/lon logic)
        lat_idx = (global_lat <= REGION['lat_max']) & (global_lat >= REGION['lat_min'])
        lon_idx = (global_lon >= REGION['lon_min']) & (global_lon <= REGION['lon_max'])
        regional_AR_frequency = AR_frequency[lat_idx, :][:, lon_idx]
        # Plot regional frequency
        plot_AR_freq(regional_AR_frequency, lon, lat, initial_date, validity_start, validity_end, week)

def main():
    initial_datetime = datetime.datetime.combine(get_start_date(args.year, args.month, args.week), datetime.time.min)   
    lead_weeks = [1, 2, 3]
    lag_num = 0
    AR_forecast(initial_datetime, lead_weeks, lag_num)
    # (Generate GIF code omitted unless strictly needed.)

# ================ Main Entry ==================
if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.critical(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)