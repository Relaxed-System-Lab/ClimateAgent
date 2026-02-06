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
import pandas as pd
import imageio


# ========== Global Parameters =========

predict_AR_path = 'AR/predicted_AR_regional/'
example_initial_date = datetime.datetime(2025, 1, 1, 0)
timestep_str = str(example_initial_date)  # Convert timestep to string
year1 = int(timestep_str[0:4])
month1 = int(timestep_str[5:7])
day1 = int(timestep_str[8:10])
mypath_EA = predict_AR_path + str(year1) + '/' + str(month1) + '/' + str(day1) + '/'
# Example file name format:
example_file = f"AR_pathway_global_2025-01-01_01.nc"
example_pathway = xr.open_dataset(mypath_EA + example_file)
shape = example_pathway['AR_pathway'].shape
lat = example_pathway['latitude'].values
lon = example_pathway['longitude'].values



# ============= Main Function ==============

def main():
    initial_date = datetime.datetime(2025, 1, 1)
    lead_weeks = [1, 2, 3]      # Set multiple lead weeks as needed
    lag_num = 0           # Lag days (set to 0 when no ensemble)
    AR_forcast(initial_date, lead_weeks, lag_num)

    # If you want to generate a GIF:
    # image_files = [f'AR_frequency_week{week}_{initial_date.strftime("%Y-%m-%d")}.png' for week in lead_weeks]
    # create_gif(image_files, 'AR_frequency.gif', duration=2)


# =========== Process Functions ============

def AR_count(initial_date, lead_start, lead_end):
    """
    For the given initial time and forecast day range,
    load the AR pathway files (without ensemble dimension)
    and return the accumulated count of AR occurrences for each grid point,
    with shape (121, 240).
    """
    timestep_str = str(initial_date)
    year1 = int(timestep_str[0:4])
    month1 = int(timestep_str[5:7])
    day1 = int(timestep_str[8:10])
    # File storage path (the two branches are identical here; modify as needed)
    if year1 < 2011:
        mypath_EA = predict_AR_path + str(year1) + '/' + str(month1) + '/' + str(day1) + '/'
    else:
        mypath_EA = predict_AR_path + str(year1) + '/' + str(month1) + '/' + str(day1) + '/'
    
    # Initialize cumulative count array
    count_shape = (121, 240)
    AR_count_days = np.zeros(count_shape)
    for num_step in range(lead_start, lead_end + 1):
        str_num_step = str(num_step).zfill(2)
        # File name format without ensemble identifier
        pathway_file = f"AR_pathway_global_{timestep_str[0:10]}_{str_num_step}.nc"
        
        if os.path.exists(mypath_EA + pathway_file):
            ar_pathway = xr.open_dataset(mypath_EA + pathway_file)
            # Get the variable "AR_pathway" (assuming the variable name is "AR_pathway")
            if 'AR_pathway' in ar_pathway:
                pathways = ar_pathway['AR_pathway']
            else:
                continue
            # Assume the first dimension of pathways represents different AR pathways
            keys_len = len(pathways[:, 0, 0])
            for key in range(keys_len):
                AR_days = np.where(np.isnan(pathways[key, :, :].values), 0, 1)
                AR_count_days[:, :] += AR_days
            ar_pathway.close()
    return AR_count_days

def cal_AR_level(AR_days):
    """
    Calculate different categories based on the AR day count:
      - cat_0: 0 AR days
      - cat_1_2: 1-2 AR days
      - cat_3_7: 3 or more AR days
      - cat_all: Categorized values as 0, 2, 3 for each grid point.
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
    Calculate different categories based on the AR day count without weighting.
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
    if val < 0:
        return f'{abs(val):.0f}°W'
    elif val == 0:
        return f'{abs(val):.0f}°'
    else:
        return f'{val:.0f}°E'

def format_latitude(val, pos):
    if val < 0:
        return f'{abs(val):.0f}°S'
    elif val == 0:
        return f'{abs(val):.0f}°'
    else:
        return f'{val:.0f}°N'

def plot_AR_freq(AR_frequency, lon, lat, initial_date, validity_start, validity_end, lead_week):
    # Create map --- only drawing for the Northern Hemisphere as an example
    north_lat_mask = lat > 0
    north_lat = lat[north_lat_mask]
    north_AR_frequency = AR_frequency[north_lat_mask, :]
    
    fig, ax = plt.subplots(figsize=(12, 6), subplot_kw={'projection': ccrs.PlateCarree()})
    data = north_AR_frequency
    cycle_ivt, cycle_lon = add_cyclic_point(data, coord=lon)
    cycle_LON, cycle_LAT = np.meshgrid(cycle_lon, north_lat)
    
    colors = [(1, 1, 1), (0, 0, 1), (0, 1, 0), (1, 1, 0), (1, 0, 0)]
    cmap = LinearSegmentedColormap.from_list('custom_cmap', colors, N=256)        
    contour = ax.contourf(cycle_LON, cycle_LAT, cycle_ivt, levels=np.linspace(-0.2, 7, 37),
                          transform=ccrs.PlateCarree(), cmap=cmap, vmin=0, vmax=7)
    ax.add_feature(cfeature.LAND, edgecolor='black')
    ax.coastlines()
    ax.set_xticks(np.arange(-150, 181, 30), crs=ccrs.PlateCarree())
    ax.set_yticks(np.arange(0, 91, 30), crs=ccrs.PlateCarree())
    ax.xaxis.set_major_formatter(plt.FuncFormatter(format_longitude))
    ax.yaxis.set_major_formatter(plt.FuncFormatter(format_latitude))
    cbar = plt.colorbar(contour, ax=ax, orientation='vertical', pad=0.04, fraction=0.013)
    cbar.set_label('AR days / week')
    cbar.set_ticks(np.linspace(0, 7, 8))
    plt.suptitle('AR frequency', fontsize=16, y=0.78)
    ax.set_title(f'Initialized on: {initial_date.strftime("%Y-%m-%d")}', loc='left')
    ax.set_title(f'Validity: {validity_start.strftime("%Y-%m-%d")} to {validity_end.strftime("%Y-%m-%d")}', loc='right')
    
    # Before saving, check and create the target directory
    save_dir = os.environ.get("AR_IAP_WEEK_FREQ_DIR", os.path.join("AR", "AR_IAP_week_freq"))
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)
    plt.savefig(os.path.join(save_dir, f'AR_frequency_week{lead_week}_{initial_date.strftime("%Y-%m-%d")}.png'))
    plt.close()

def plot_AR_prob(proportion_0, proportion_1_2, proportion_3_7, lon, lat, initial_date, validity_start, validity_end, lead_week):
    colors = [(1, 1, 1), (0, 0, 1), (0, 1, 0), (1, 1, 0), (1, 0, 0)]
    cmap = LinearSegmentedColormap.from_list('custom_cmap', colors, N=256)
    north_lat_mask = lat > 0
    lat_north = lat[north_lat_mask]
    proportion_0 = proportion_0[north_lat_mask, :]
    proportion_1_2 = proportion_1_2[north_lat_mask, :]
    proportion_3_7 = proportion_3_7[north_lat_mask, :]
    
    fig, axs = plt.subplots(3, 1, figsize=(10, 10), subplot_kw={'projection': ccrs.PlateCarree()})
    for ax, data, title in zip(axs, [proportion_0, proportion_1_2, proportion_3_7],
                               ['0 AR days/week', '1-2 AR days/week', '3-7 AR days/week']):
        cycle_data, cycle_lon = add_cyclic_point(data, coord=lon)
        cycle_LON, cycle_LAT = np.meshgrid(cycle_lon, lat_north)
        contour = ax.contourf(cycle_LON, cycle_LAT, cycle_data, levels=np.linspace(-0.1, 1, 12),
                              transform=ccrs.PlateCarree(), cmap=cmap, vmin=0, vmax=1)
        ax.add_feature(cfeature.LAND, edgecolor='black')
        ax.coastlines()
        ax.set_xticks(np.arange(-150, 181, 60), crs=ccrs.PlateCarree())
        ax.set_yticks(np.arange(0, 91, 30), crs=ccrs.PlateCarree())
        ax.xaxis.set_major_formatter(plt.FuncFormatter(format_longitude))
        ax.yaxis.set_major_formatter(plt.FuncFormatter(format_latitude))
        ax.set_title(title)
    cbar = plt.colorbar(contour, ax=axs, orientation='horizontal', pad=0.1, fraction=0.02, aspect=50)
    cbar.set_label('Probability', fontsize=12)
    
    # Before saving, check and create the target directory
    save_dir = 'AR/AR_IAP_week_freq/'
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)
    plt.savefig(os.path.join(save_dir, f'AR_prob_week{lead_week}_{initial_date.strftime("%Y-%m-%d")}.png'))
    plt.close()

def create_gif(image_files, gif_name, duration=2):
    with imageio.get_writer(gif_name, mode='I', duration=duration) as writer:
        for filename in image_files:
            image = imageio.imread(filename)
            writer.append_data(image)

def AR_forcast(initial_date, lead_weeks, lag_num):
    """
    Calculate the AR occurrence frequency for the given initial date, forecast period (lead_weeks),
    and different lags (delay days).
    """
    # time_lags: using range(lag_num, 1) here; if lag_num == 0, then there is only one delay (i.e., no lag)
    time_lags = list(range(lag_num, 1))
    if len(time_lags) == 0:
        time_lags = [lag_num]  # At least one lag value

    # Initialize arrays with dimensions: (time_lags, lat, lon)
    AR_cat0 = np.zeros((len(time_lags), 121, 240))
    AR_cat1_2 = np.zeros((len(time_lags), 121, 240))
    AR_cat3_7 = np.zeros((len(time_lags), 121, 240))
    AR_cat_all = np.zeros((len(time_lags), 121, 240))
    AR_days = np.zeros((len(time_lags), 121, 240))

    for lead_week in lead_weeks:
        lead_start = (lead_week - 1) * 7 + 1
        lead_end = lead_week * 7
        validity_start = initial_date + datetime.timedelta(days=lead_start - 1)
        validity_end = initial_date + datetime.timedelta(days=lead_end - 1)
        # Iterate over lag values
        for l, lag in enumerate(time_lags):
            if (initial_date + datetime.timedelta(days=lag)) < datetime.datetime(1999, 1, 1):
                AR_days[l, :, :] = AR_count(datetime.datetime(1999, 1, 1), lead_start, lead_end)
            else:
                AR_days[l, :, :] = AR_count(initial_date + datetime.timedelta(days=lag), lead_start, lead_end)
            cat0, cat1_2, cat3_7, cat_all = cal_AR_level(AR_days[l, :, :])
            AR_cat0[l, :, :] = cat0
            AR_cat1_2[l, :, :] = cat1_2
            AR_cat3_7[l, :, :] = cat3_7
            AR_cat_all[l, :, :] = cat_all
        
        # Calculate probabilities by averaging over different lags
        AR_frequency = np.mean(AR_days, axis=0)
        AR_cat0_prob = np.mean(AR_cat0, axis=0)
        AR_cat1_2_prob = np.mean(AR_cat1_2, axis=0)
        AR_cat3_7_prob = np.mean(AR_cat3_7, axis=0)
        
        # Plot the images
        plot_AR_freq(AR_frequency, lon, lat, initial_date, validity_start, validity_end, lead_week)
        plot_AR_prob(AR_cat0_prob, AR_cat1_2_prob, AR_cat3_7_prob, lon, lat, initial_date, validity_start, validity_end, lead_week)



# ================ Execute =================

if __name__ == "__main__":
    main()
