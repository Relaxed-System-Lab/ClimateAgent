import xarray as xr
import numpy as np
from netCDF4 import Dataset
import datetime
import os
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
from cartopy.util import add_cyclic_point
from matplotlib.colors import LinearSegmentedColormap
import matplotlib.colors as mcolors
import pandas as pd
import imageio
from argparse import ArgumentParser

parser = ArgumentParser()

parser.add_argument('--year', type=int, required=True, help='The year in 4-digit format (e.g., 2023)')
parser.add_argument('--month', type=int, required=True, help='month (e.g., 4, 12)')
parser.add_argument('--week', type=int, required=True, help='week (e.g., 1, 2)')
parser.add_argument('--model', type=str, required=True, help='Model (e.g., NCEP, IAP-CAS, ECMWF)')

args = parser.parse_args()

year = args.year
month = args.month
week = args.week
model = args.model.lower()

def get_start_date(year, month, week):
    # Get the first day of the month
    first_day_of_month = datetime.date(year, month, 1)
    
    # Calculate the first day of the specified week (Monday)
    first_week_day = first_day_of_month + datetime.timedelta(weeks=week - 1)
    
    # Adjust to find the Monday of that week
    monday = first_week_day - datetime.timedelta(days=first_week_day.weekday())
        
    # Format the output
    return monday

# ========== Global Parameters =========
predict_AR_path = 'AR/predicted_AR_regional/'
example_initial_date = get_start_date(year, month, week)
timestep_str = str(example_initial_date)  # Convert timestep to string
year1 = int(timestep_str[0:4])
month1 = int(timestep_str[5:7])
day1 = int(timestep_str[8:10])
mypath_EA = predict_AR_path + str(year1) + '/' + str(month1) + '/' + str(day1) + '/'

# Example file name format:
example_file = f"AR_pathway_global_{example_initial_date.strftime('%Y-%m-%d')}_01.nc"
example_pathway = xr.open_dataset(mypath_EA + example_file)

# ---- Define the visualization region boundaries ----
# For example: North America region, latitude from 15° to 75° and longitude from -170° to -50°
region_lat_max = 51    # Northern boundary
region_lat_min = 30    # Southern boundary
region_lon_min = -140  # Western boundary
region_lon_max = -110   # Eastern boundary

# Get the global latitude and longitude arrays (to be used later for subsetting)
global_lat = example_pathway['latitude'].values
global_lon = example_pathway['longitude'].values

# Select the regional subset using xarray.sel (note: latitude dimension is usually in descending order)
region_dataset = example_pathway.sel(latitude=slice(region_lat_max, region_lat_min),
                                     longitude=slice(region_lon_min, region_lon_max))
lat = region_dataset['latitude'].values
lon = region_dataset['longitude'].values

# ============= Main Function ==============
def main():
    initial_date = datetime.datetime.combine(get_start_date(year, month, week), datetime.datetime.min.time())
    lead_weeks = [1, 2, 3]      # Set multiple forecast weeks as needed
    lag_num = 0                 # Lag days (set to 0 when there is no ensemble)
    AR_forcast(initial_date, lead_weeks, lag_num)

    # Uncomment below code to generate a GIF from generated images:
    # image_files = [f'AR_frequency_week{week}_{initial_date.strftime("%Y-%m-%d")}.png' for week in lead_weeks]
    # create_gif(image_files, 'AR_frequency.gif', duration=2)

# =========== Process Functions ============
def AR_count(initial_date, lead_start, lead_end):
    """
    For the given initial time and forecast day range,
    load the AR pathway files (without ensemble dimension)
    and return the accumulated count of AR occurrences for each grid point,
    outputting a global array with shape (121, 240).
    """
    timestep_str = str(initial_date)
    year1 = int(timestep_str[0:4])
    month1 = int(timestep_str[5:7])
    day1 = int(timestep_str[8:10])
    # File storage path (both branches are identical in this example; modify as needed)
    mypath = predict_AR_path + str(year1) + '/' + str(month1) + '/' + str(day1) + '/'
    
    # Initialize the cumulative count array for global data
    count_shape = (121, 240)
    AR_count_days = np.zeros(count_shape)
    for num_step in range(lead_start, lead_end + 1):
        str_num_step = str(num_step).zfill(2)
        pathway_file = f"AR_pathway_global_{timestep_str[0:10]}_{str_num_step}.nc"
        
        if os.path.exists(mypath + pathway_file):
            ar_pathway = xr.open_dataset(mypath + pathway_file)
            if 'AR_pathway' in ar_pathway:
                pathways = ar_pathway['AR_pathway']
            else:
                continue
            # Assume the first dimension corresponds to different AR pathways.
            keys_len = len(pathways[:, 0, 0])
            for key in range(keys_len):
                AR_days = np.where(np.isnan(pathways[key, :, :].values), 0, 1)
                AR_count_days[:, :] += AR_days
            ar_pathway.close()
    return AR_count_days

def cal_AR_level(AR_days):
    """
    Calculate different categories based on AR day count:
      - cat_0: 0 AR days
      - cat_1_2: 1-2 AR days
      - cat_3_7: 3 or more AR days
      - cat_all: Categorized values (1, 2, 3) for each grid point.
    """
    lat_dim, lon_dim = AR_days.shape
    cat_0 = np.zeros((lat_dim, lon_dim))
    cat_1_2 = np.zeros((lat_dim, lon_dim))
    cat_3_7 = np.zeros((lat_dim, lon_dim))
    cat_all = np.zeros((lat_dim, lon_dim))
    
    for i in range(lat_dim):
        for j in range(lon_dim):
            value = AR_days[i, j]
            if value == 0:
                cat_0[i, j] = 1
                cat_all[i, j] = 1
            elif (value >= 1) and (value <= 2):
                cat_1_2[i, j] = 1
                cat_all[i, j] = 2
            else:
                cat_3_7[i, j] = 1
                cat_all[i, j] = 3
    return cat_0, cat_1_2, cat_3_7, cat_all

def cal_AR_level_f(AR_days):
    """
    Calculate AR day count categories without weighting.
    """
    lat_dim, lon_dim = AR_days.shape
    cat_0 = np.zeros((lat_dim, lon_dim))
    cat_1_2 = np.zeros((lat_dim, lon_dim))
    cat_3_7 = np.zeros((lat_dim, lon_dim))
    
    for i in range(lat_dim):
        for j in range(lon_dim):
            value = AR_days[i, j]
            if value < 1:
                cat_0[i, j] = 1
            elif (value >= 1) and (value < 3):
                cat_1_2[i, j] = 1
            else:
                cat_3_7[i, j] = 1
    return cat_0, cat_1_2, cat_3_7

def format_longitude(val, pos):
    """Format longitude ticks."""
    if val < 0:
        return f'{abs(val):.0f}°W'
    elif val == 0:
        return f'{abs(val):.0f}°'
    else:
        return f'{val:.0f}°E'

def format_latitude(val, pos):
    """Format latitude ticks."""
    if val < 0:
        return f'{abs(val):.0f}°S'
    elif val == 0:
        return f'{abs(val):.0f}°'
    else:
        return f'{val:.0f}°N'

def plot_AR_freq(AR_frequency, lon, lat, initial_date, validity_start, validity_end, lead_week):
    """
    Plot the AR frequency figure.
    The function automatically sets the ticks and legend based on the given regional lon/lat arrays.
    """
    fig, ax = plt.subplots(figsize=(12, 6), subplot_kw={'projection': ccrs.PlateCarree()})
    
    # Add cyclic point to ensure smooth plotting in the longitude direction
    data_cyclic, cyclic_lon = add_cyclic_point(AR_frequency, coord=lon)
    cycle_LON, cycle_LAT = np.meshgrid(cyclic_lon, lat)
    
    #colors = [(1, 1, 1), (0, 0, 1), (0, 1, 0), (1, 1, 0), (1, 0, 0)]
    #cmap = LinearSegmentedColormap.from_list('custom_cmap', colors, N=256) 
    #cmap = "Blues" 
    cmap = [
    "#ffffff",  # 浅黄色
    "#f0f9b2",  # 浅绿黄
    #"#d3eeb2",  # 浅绿色
    "#98d6b9",  # 薄荷绿
    #"#5ac0c0",  # 浅青色
    "#2ca8c5",  # 天蓝色
    #"#1c80b9",  # 蓝色
    "#2454a4",  # 深蓝色
    #"#243090",  # 靛蓝色
    "#081d58"   # 深靛蓝
]      
    cmap = mcolors.ListedColormap(cmap)
    contour = ax.contourf(cycle_LON, cycle_LAT, data_cyclic, levels=np.linspace(-0.2, 7, 37),
                          transform=ccrs.PlateCarree(), cmap=cmap, vmin=0, vmax=7)
    
    ax.add_feature(cfeature.LAND, edgecolor='black', facecolor='lightgray')
    ax.add_feature(cfeature.OCEAN, facecolor='lightblue')
    
    ax.add_feature(cfeature.BORDERS, linestyle=':', edgecolor='gray')
    ax.add_feature(cfeature.STATES, linestyle='-', edgecolor='black')
    
    ax.coastlines()
    # Set x and y ticks based on the specified sub-region
    ax.set_xticks(np.linspace(lon.min(), lon.max(), 6), crs=ccrs.PlateCarree())
    ax.set_yticks(np.linspace(lat.min(), lat.max(), 6), crs=ccrs.PlateCarree())
    ax.xaxis.set_major_formatter(plt.FuncFormatter(format_longitude))
    ax.yaxis.set_major_formatter(plt.FuncFormatter(format_latitude))
    
    cbar = plt.colorbar(contour, ax=ax, orientation='vertical', pad=0.04, fraction=0.013)
    cbar.set_label('AR days / week')
    cbar.set_ticks(np.linspace(0, 7, 8))
    plt.suptitle('AR frequency', fontsize=16, y=0.95)
    ax.set_title(f'Initialized on: {initial_date.strftime("%Y-%m-%d")}', loc='left')
    ax.set_title(f'Validity: {validity_start.strftime("%Y-%m-%d")} to {validity_end.strftime("%Y-%m-%d")}', loc='right')
    
    # Check if save directory exists, if not, create it
    save_dir = f'AR/AR_week_freq_region/{model}'
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)
    plt.savefig(os.path.join(save_dir, f'AR_frequency_week{lead_week}_{initial_date.strftime("%Y-%m-%d")}.png'))
    plt.close()

def plot_AR_prob(proportion_0, proportion_1_2, proportion_3_7, lon, lat, initial_date, validity_start, validity_end, lead_week):
    """
    Plot the AR probability figures for three categories in separate subplots.
    The axis ticks are automatically set based on the regional boundaries.
    """
    colors = [(1, 1, 1), (0, 0, 1), (0, 1, 0), (1, 1, 0), (1, 0, 0)]
    cmap = LinearSegmentedColormap.from_list('custom_cmap', colors, N=256)
    
    fig, axs = plt.subplots(3, 1, figsize=(10, 10), subplot_kw={'projection': ccrs.PlateCarree()})
    for ax, data, title in zip(axs, [proportion_0, proportion_1_2, proportion_3_7],
                               ['0 AR days/week', '1-2 AR days/week', '3-7 AR days/week']):
        data_cyclic, cyclic_lon = add_cyclic_point(data, coord=lon)
        cycle_LON, cycle_LAT = np.meshgrid(cyclic_lon, lat)
        contour = ax.contourf(cycle_LON, cycle_LAT, data_cyclic, levels=np.linspace(-0.1, 1, 12),
                              transform=ccrs.PlateCarree(), cmap=cmap, vmin=0, vmax=1)
        ax.add_feature(cfeature.LAND, edgecolor='black')
        ax.coastlines()
        ax.set_xticks(np.linspace(lon.min(), lon.max(), 4), crs=ccrs.PlateCarree())
        ax.set_yticks(np.linspace(lat.min(), lat.max(), 4), crs=ccrs.PlateCarree())
        ax.xaxis.set_major_formatter(plt.FuncFormatter(format_longitude))
        ax.yaxis.set_major_formatter(plt.FuncFormatter(format_latitude))
        ax.set_title(title)
    cbar = plt.colorbar(contour, ax=axs, orientation='horizontal', pad=0.1, fraction=0.02, aspect=50)
    cbar.set_label('Probability', fontsize=12)
    
    save_dir = 'AR/AR_IAP_week_freq_region/'
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)
    plt.savefig(os.path.join(save_dir, f'AR_prob_week{lead_week}_{initial_date.strftime("%Y-%m-%d")}.png'))
    plt.close()

def create_gif(image_files, gif_name, duration=2):
    """
    Create a GIF file from a list of image files.
    """
    with imageio.get_writer(gif_name, mode='I', duration=duration) as writer:
        for filename in image_files:
            image = imageio.imread(filename)
            writer.append_data(image)

def AR_forcast(initial_date, lead_weeks, lag_num):
    """
    Calculate the AR occurrence frequency for the given initial date, forecast period (lead_weeks),
    and different lag days.
    Since AR_count returns global data with a fixed shape (121, 240),
    a regional subset is extracted based on the Global Parameters.
    """
    # Create a list of lag days. If lag_num is 0, at least one lag value is used.
    time_lags = list(range(lag_num, 1))
    if len(time_lags) == 0:
        time_lags = [lag_num]

    # Initialize arrays for global data with shape (time_lags, 121, 240)
    AR_cat0 = np.zeros((len(time_lags), 121, 240))
    AR_cat1_2 = np.zeros((len(time_lags), 121, 240))
    AR_cat3_7 = np.zeros((len(time_lags), 121, 240))
    AR_cat_all = np.zeros((len(time_lags), 121, 240))
    AR_days = np.zeros((len(time_lags), 121, 240))

    # Loop over each forecast week
    for lead_week in lead_weeks:
        lead_start = (lead_week - 1) * 7 + 1
        lead_end = lead_week * 7
        validity_start = initial_date + datetime.timedelta(days=lead_start - 1)
        validity_end = initial_date + datetime.timedelta(days=lead_end - 1)
        
        # Iterate over each lag day
        for l, lag in enumerate(time_lags):
            current_date = initial_date + datetime.timedelta(days=lag)
            if current_date < datetime.datetime(1999, 1, 1):
                AR_days[l, :, :] = AR_count(datetime.datetime(1999, 1, 1), lead_start, lead_end)
            else:
                AR_days[l, :, :] = AR_count(current_date, lead_start, lead_end)
            cat0, cat1_2, cat3_7, cat_all = cal_AR_level(AR_days[l, :, :])
            AR_cat0[l, :, :] = cat0
            AR_cat1_2[l, :, :] = cat1_2
            AR_cat3_7[l, :, :] = cat3_7
            AR_cat_all[l, :, :] = cat_all
        
        # Compute the average over lag days for frequency and probabilities (global data)
        AR_frequency = np.mean(AR_days, axis=0)
        AR_cat0_prob = np.mean(AR_cat0, axis=0)
        AR_cat1_2_prob = np.mean(AR_cat1_2, axis=0)
        AR_cat3_7_prob = np.mean(AR_cat3_7, axis=0)
        
        # ---- Subset the regional data based on the Global Parameters ----
        # Create boolean indices for the target region
        lat_idx = (global_lat <= region_lat_max) & (global_lat >= region_lat_min)
        lon_idx = (global_lon >= region_lon_min) & (global_lon <= region_lon_max)
        region_AR_frequency = AR_frequency[lat_idx, :][:, lon_idx]
        region_AR_cat0_prob = AR_cat0_prob[lat_idx, :][:, lon_idx]
        region_AR_cat1_2_prob = AR_cat1_2_prob[lat_idx, :][:, lon_idx]
        region_AR_cat3_7_prob = AR_cat3_7_prob[lat_idx, :][:, lon_idx]
        
        # Use the regional longitude and latitude obtained earlier for plotting
        plot_AR_freq(region_AR_frequency, lon, lat, initial_date, validity_start, validity_end, lead_week)
        plot_AR_prob(region_AR_cat0_prob, region_AR_cat1_2_prob, region_AR_cat3_7_prob, lon, lat,
                     initial_date, validity_start, validity_end, lead_week)

# ================ Execute =================
if __name__ == "__main__":
    main()