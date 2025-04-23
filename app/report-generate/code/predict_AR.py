#!/opt/anaconda3/bin/python
# -*- coding: utf-8 -*-

import numpy as np 
import pandas as pd
from geopy.distance import distance
import math
from concurrent.futures import ProcessPoolExecutor
import xarray as xr
from os import listdir
from os.path import isfile, join
import datetime
import os
import matplotlib.pyplot as plt
import time
import calendar
from argparse import ArgumentParser

# =========== Global Parameters ==========

parser = ArgumentParser()

parser.add_argument('--year', type=int, required=True, help='The year in 4-digit format (e.g., 2023)')
parser.add_argument('--month', type=int, required=True, help='The month in 2-digit format (e.g., 04)')
parser.add_argument('--week', type=int, required=True, help='The month in 2-digit format (e.g., 04)')
parser.add_argument('--model', type=str, required=True, help='model name')

args = parser.parse_args()

year = args.year
month = args.month
week = args.week
model = args.model

resolution_lat = 1.5
resolution_long = 1.5
predict_step = 21
len_thres = 10  # Consider the condition not satisfied when the number of grid points is less than this value
str_dual_thres = 'IVT_dual_thres_1999-2018_mon-'
# Storage path for FGOALS output IVT field
location_read = f'AR/IVT/{model.lower()}'
# Processed data save path
location_save = f"AR/predicted_AR_regional"
# Threshold data path
location_thres = 'predicted_IVT_thres/'

def get_start_date(year, month, week):
    # Get the first day of the month
    first_day_of_month = datetime.date(year, month, 1)
    
    # Calculate the first day of the specified week (Monday)
    first_week_day = first_day_of_month + datetime.timedelta(weeks=week - 1)
    
    # Adjust to find the Monday of that week
    monday = first_week_day - datetime.timedelta(days=first_week_day.weekday())
        
    # Format the output
    return monday

def get_end_date(year, month, week):
    # Get the first day of the month
    first_day_of_month = datetime.date(year, month, 1)
    
    # Calculate the first day of the specified week (Monday)
    first_week_day = first_day_of_month + datetime.timedelta(weeks=week - 1)
    
    # Adjust to find the Monday of that week
    monday = first_week_day - datetime.timedelta(days=first_week_day.weekday())
    sunday = monday + datetime.timedelta(days=6)
    
    # Format the output
    return sunday

# ============= Main Function ==============

def main():
    # Get the number of days in the given month and year
    num_days = calendar.monthrange(year, month)[1]
    
    # Create start and end date strings
    start_date = get_start_date(year, month, week).strftime('%Y%m%d')
    end_date = get_end_date(year, month, week).strftime('%Y%m%d')
    
    # Main flow: loop only by timestep and step (ensemble dimension removed)
    timesteps = pd.date_range(start=start_date, end=end_date, freq='D')
    # Assume that there are 21 steps in each IVT file; hence, step from 0 to 20
    data_tuple = [(timestep, step) for timestep in timesteps for step in range(21)]
    print("Starting parallel processing for each timestep data...")
    with ProcessPoolExecutor(max_workers=20) as executor:
        executor.map(process_step, data_tuple)
    print("All timestep data processing completed.")


# =========== Process Functions ============

def Area_matrix_calculation(IVT_lat, IVT_long):
    Area_global = np.zeros([len(IVT_lat), len(IVT_long)])
    for i in range(len(IVT_lat)):
        lat = IVT_lat[i]
        for j in range(len(IVT_long)):
            lon = IVT_long[j]
            long_dist = distance((lat, lon-0.75), (lat, lon+0.75)).km
            if lat + 0.75 > 90:
                lat_dist = distance((lat-0.75, lon), (lat, lon)).km
            elif lat - 0.75 < -90:
                lat_dist = distance((lat, lon), (lat+0.75, lon)).km
            else:
                lat_dist = distance((lat-0.75, lon), (lat+0.75, lon)).km 
            Area_global[i, j] = long_dist * lat_dist
    return Area_global

def find_nearest_index(array, value):
    idx = (np.abs(array - value)).argmin()
    return idx

# Detect AR pathways based on IVT field (returns whether AR exists and the corresponding pathway field)
def AR_pathway_detection(ivt_total, ivt_minus, IVT_lat, IVT_long):
    add = np.array([0, 1, 0, -1, -1, 0, 1, 0, 1, 1, 1, -1, -1, 1, -1, -1])
    add = add.reshape([8, 2])
    ar_pathway = np.full(ivt_minus.shape, np.nan)
    ar_pathwaynew = np.full(ivt_minus.shape, np.nan)
    
    pos_thres = IVT_lat[len(IVT_lat)-int(round((max(IVT_lat)-80)/resolution_lat))]
    neg_thres = IVT_lat[-int(round((min(IVT_lat)+80)/resolution_lat))]
    lat_stop_small_index = min(np.where(IVT_lat == neg_thres)[0][0],
                               np.where(IVT_lat == pos_thres)[0][0])
    lat_stop_large_index = max(np.where(IVT_lat == neg_thres)[0][0],
                               np.where(IVT_lat == pos_thres)[0][0])
    
    # The following area is used as reference only for adjustments across longitudes (e.g., 0° longitude)
    index_lat_large = np.where(IVT_lat == 0)[0][0]
    
    ivt_minus_EA = np.full(ivt_minus.shape, -999, dtype=ivt_minus.dtype)
    ivt_minus_EA[:index_lat_large, :] = ivt_minus[:index_lat_large, :]
    
    ivt__minus_max = np.max(ivt_minus_EA)
    if ivt__minus_max < 0:
        exist = 0
        print("No valid AR pathway detected.")
    else:
        exist = 1
        index_max_lat = np.where(ivt_minus == ivt__minus_max)[0][0]
        index_max_long = np.where(ivt_minus == ivt__minus_max)[1][0]
        ar_pathway[index_max_lat, index_max_long] = ivt_total[index_max_lat, index_max_long]
        ar_pathwaynew[index_max_lat, index_max_long] = ivt_total[index_max_lat, index_max_long]
        
        for loop in range(0, 10000):
            new_point = np.where(~np.isnan(ar_pathwaynew))
            if len(new_point[0]) == 0:
                break
            new_point_lat = new_point[0]
            new_point_long = new_point[1]                     
            ar_pathwaynew[:] = np.nan
            for l in range(len(new_point_lat)):
                lati = new_point_lat[l]
                longi = new_point_long[l]
                for a in range(8):
                    if lati + add[a, 0] < lat_stop_small_index or lati + add[a, 0] > lat_stop_large_index:
                        continue
                    elif longi + add[a, 1] < 0:
                        idx_long = longi + add[a, 1] + ivt_minus.shape[1]
                        if ivt_minus[lati+add[a,0], idx_long] > 0 and np.isnan(ar_pathway[lati+add[a,0], idx_long]):
                            ar_pathway[lati+add[a,0], idx_long] = ivt_total[lati+add[a,0], idx_long]
                            ar_pathwaynew[lati+add[a,0], idx_long] = ivt_total[lati+add[a,0], idx_long]
                    elif longi + add[a, 1] >= ivt_minus.shape[1]:
                        idx_long = longi + add[a, 1] - ivt_minus.shape[1]
                        if ivt_minus[lati+add[a,0], idx_long] > 0 and np.isnan(ar_pathway[lati+add[a,0], idx_long]):
                            ar_pathway[lati+add[a,0], idx_long] = ivt_total[lati+add[a,0], idx_long]
                            ar_pathwaynew[lati+add[a,0], idx_long] = ivt_total[lati+add[a,0], idx_long]
                    else:
                        if ivt_minus[lati+add[a,0], longi+add[a,1]] > 0 and np.isnan(ar_pathway[lati+add[a,0], longi+add[a,1]]):
                            ar_pathway[lati+add[a,0], longi+add[a,1]] = ivt_total[lati+add[a,0], longi+add[a,1]]
                            ar_pathwaynew[lati+add[a,0], longi+add[a,1]] = ivt_total[lati+add[a,0], longi+add[a,1]]
    # print("AR pathway detection completed.")
    return exist, ar_pathway

# Find local nearest neighbors along the IVT field based on the weighted centroid
def find_nearest_neighbors(xstart_center, ystart_center, NNratio, ar_pathway,
                             ivt_east, ivt_north, IVT_lat, IVT_long,
                             resolution_long, resolution_lat):
    # print(f"Searching nearest neighbors: starting center (x, y)=({xstart_center}, {ystart_center})")
    ar_num_grids = len(np.where(~np.isnan(ar_pathway))[0])
    NN_num = max(1, int(ar_num_grids * NNratio))
    stop = 0

    add = np.array([0, 1, 0, -1, -1, 0, 1, 0, 1, 1, 1, -1, -1, 1, -1, -1])
    add = add.reshape([8, 2])
       
    ar_pathway1 = np.full(ar_pathway.shape, np.nan)
    ar_pathwaynew1 = np.full(ar_pathway.shape, np.nan)

    round_lon = np.round(xstart_center / resolution_long) * resolution_long
    if round_lon < -180:
        round_lon = round_lon + 360
    elif round_lon > 180 - resolution_long:
        round_lon = round_lon - 360
        
    startgrid_long_index = find_nearest_index(IVT_long, (xstart_center / resolution_long) * resolution_long)
    startgrid_lat_index = find_nearest_index(IVT_lat, (ystart_center / resolution_lat) * resolution_lat)

    ar_pathway1[startgrid_lat_index, startgrid_long_index] = 1
    ar_pathwaynew1[startgrid_lat_index, startgrid_long_index] = 1

    lat_NN = []
    long_NN = []
    ivt_intensity_NN = []
    ivteast_NN = []
    ivtnorth_NN = []
    d_NN = []
    for loop in range(0, 1000):
        new_point = np.where(~np.isnan(ar_pathwaynew1))
        if len(new_point[0]) == 0:
            break
        new_point_lat_index = new_point[0]
        new_point_long_index = new_point[1]
        dist_list = []
        for l in range(len(new_point_lat_index)):
            dist = distance((IVT_lat[new_point_lat_index[l]], IVT_long[new_point_long_index[l]]),
                            (ystart_center, xstart_center)).km
            dist_list.append(dist)
        dist_list = np.array(dist_list)
        sort_index = np.argsort(dist_list)  
        for l in range(len(sort_index)):
            if len(lat_NN) >= NN_num:
                stop = 1
                break
            lat_NN.append(IVT_lat[new_point_lat_index[sort_index[l]]])
            long_NN.append(IVT_long[new_point_long_index[sort_index[l]]])
            ivt_e = ivt_east[new_point_lat_index[sort_index[l]], new_point_long_index[sort_index[l]]]
            ivt_n = ivt_north[new_point_lat_index[sort_index[l]], new_point_long_index[sort_index[l]]]
            ivteast_NN.append(ivt_e)
            ivtnorth_NN.append(ivt_n)
            ivt_intensity_NN.append(np.sqrt(ivt_e**2 + ivt_n**2))
            d_NN.append(dist_list[sort_index[l]])
        if stop == 1:
            lat_NN = np.array(lat_NN)
            long_NN = np.array(long_NN)
            ivt_intensity_NN = np.array(ivt_intensity_NN)
            ivteast_NN = np.array(ivteast_NN)
            ivtnorth_NN = np.array(ivtnorth_NN)
            d_NN = np.array(d_NN)
            break            
                     
        ar_pathwaynew1[:] = np.nan

        if loop == 0:
            lati = new_point_lat_index[0]
            longi = new_point_long_index[0]
            for latadd in np.arange(-2, 3):
                for longadd in np.arange(-2, 3):
                    lati_add = lati + latadd
                    longi_add = longi + longadd
                    if lati_add >= ar_pathway.shape[0] or lati_add < 0:
                        continue
                    if longi_add < 0:
                        longi_add = longi_add + ar_pathway.shape[1]
                    elif longi_add >= ar_pathway.shape[1]:
                        longi_add = longi_add - ar_pathway.shape[1]
                    if not np.isnan(ar_pathway[lati_add, longi_add]) and np.isnan(ar_pathway1[lati_add, longi_add]):
                        ar_pathway1[lati_add, longi_add] = ar_pathway[lati_add, longi_add]
                        ar_pathwaynew1[lati_add, longi_add] = ar_pathway[lati_add, longi_add]
            for loop_search in np.arange(2, 100, 5):
                new_point1 = np.where(~np.isnan(ar_pathwaynew1))
                if len(new_point1[0]) == 0:
                    lati = new_point_lat_index[0]
                    longi = new_point_long_index[0]
                    for latadd in np.arange(-loop_search, loop_search+1):
                        for longadd in np.arange(-loop_search, loop_search+1):
                            lati_add = lati + latadd
                            longi_add = longi + longadd
                            if lati_add >= ar_pathway.shape[0] or lati_add < 0:
                                continue        
                            if longi_add < 0:
                                longi_add = longi_add + ar_pathway.shape[1]
                            elif longi_add >= ar_pathway.shape[1]:
                                longi_add = longi_add - ar_pathway.shape[1]
                            if not np.isnan(ar_pathway[lati_add, longi_add]) and np.isnan(ar_pathway1[lati_add, longi_add]):
                                ar_pathway1[lati_add, longi_add] = ar_pathway[lati_add, longi_add]
                                ar_pathwaynew1[lati_add, longi_add] = ar_pathway[lati_add, longi_add]
                else:
                    break
        else:         
            for l in range(len(new_point_lat_index)):
                lati = new_point_lat_index[l]
                longi = new_point_long_index[l]
                for a in range(8):
                    lati_add = lati + add[a, 0]
                    longi_add = longi + add[a, 1]
                    if lati_add >= ar_pathway.shape[0] or lati_add < 0:
                        continue
                    if longi_add < 0:
                        longi_add = longi_add + ar_pathway.shape[1]
                    elif longi_add >= ar_pathway.shape[1]:
                        longi_add = longi_add - ar_pathway.shape[1]
                    if not np.isnan(ar_pathway[lati_add, longi_add]) and np.isnan(ar_pathway1[lati_add, longi_add]):
                        ar_pathway1[lati_add, longi_add] = ar_pathway[lati_add, longi_add]
                        ar_pathwaynew1[lati_add, longi_add] = ar_pathway[lati_add, longi_add]
    # print("Nearest neighbor search completed.")
    return long_NN, lat_NN, ivt_intensity_NN, ivteast_NN, ivtnorth_NN, d_NN

def move100km(x_centroid, y_centroid, angle_centroid, direction):
    # print(f"move100km: Start moving, direction: {direction}")
    if direction == 'forward':
        degree_large = 2
        degree_small = 0.5
    elif direction == 'backward':
        degree_large = -2
        degree_small = -0.5
        
    degree_initial = (degree_large + degree_small) / 2
    for loop in range(100):
        y_centroid1 = y_centroid + degree_initial * math.sin(angle_centroid)
        distance_geo = distance((y_centroid, x_centroid),
                                (y_centroid1, x_centroid + degree_initial * math.cos(angle_centroid))).km
        if abs(distance_geo - 100) < 0.01:
            break
        if distance_geo > 100:
            degree_large = degree_initial
        else:
            degree_small = degree_initial
        degree_initial = (degree_large + degree_small) / 2
    y_referpoint = y_centroid1
    x_referpoint = x_centroid + degree_initial * math.cos(angle_centroid)
    # print(f"move100km: Movement finished, new center: ({x_referpoint}, {y_referpoint})")
    return x_referpoint, y_referpoint

def shift(xstart_center, ystart_center, long_NN, lat_NN, angle):
    # Rotate points counterclockwise
    angle = -angle
    ox, oy = xstart_center, ystart_center
    px, py = long_NN, lat_NN
    qx = math.cos(angle) * (px - ox) - math.sin(angle) * (py - oy)
    qy = math.sin(angle) * (px - ox) + math.cos(angle) * (py - oy)
    return qx, qy

def shift_back(xstart_center, ystart_center, y_pre, angle):
    ox, oy = xstart_center, ystart_center
    px, py = 0, y_pre
    qx = ox + math.cos(angle) * (px) - math.sin(angle) * (py)
    qy = oy + math.sin(angle) * (px) + math.cos(angle) * (py)
    return qx, qy

def dotproduct(v1, v2):
    return sum((a * b) for a, b in zip(v1, v2))

def length_vector(v):
    return math.sqrt(dotproduct(v, v))

def angle_vector(v1, v2):
    if length_vector(v1) * length_vector(v2) == 0:
        return 0
    cos_value = dotproduct(v1, v2) / (length_vector(v1) * length_vector(v2))
    cos_value = np.clip(cos_value, -0.999, 0.999)
    return math.acos(cos_value)

# Generate AR trajectory
def tracking(direction, NNratio, ar_pathway, ivt_east, ivt_north, IVT_lat, IVT_long, resolution_long, resolution_lat):
    # print(f"Starting {direction} tracking, NNratio: {NNratio}")
    x_trajectory = []
    y_trajectory = []

    # Start from the point with the maximum IVT intensity
    ivt_intensity_max = np.nanmax(ar_pathway)
    index_max = np.where(ar_pathway == ivt_intensity_max)
    x_geo_new = IVT_long[index_max[1][0]]
    y_geo_new = IVT_lat[index_max[0][0]]
    Turning_Angle = 0
    xstart_center = x_geo_new
    ystart_center = y_geo_new

    for loop in range(0, 500):
        if loop > 0:
            # Check if the trajectory exceeds the polar regions
            if y_centroid > 80 or y_centroid < -80:
                print("Tracking exceeded the extreme regions, exiting loop")
                break
            xstart_center, ystart_center = move100km(x_centroid, y_centroid, angle_centroid, direction)
        
        if xstart_center > 180 - resolution_long * 0.5:
            xstart_center = xstart_center - 360
        elif xstart_center < -180 + resolution_long * 0.5:
            xstart_center = xstart_center + 360

        long_NN, lat_NN, ivt_intensity_NN, ivteast_NN, ivtnorth_NN, d_NN = \
            find_nearest_neighbors(xstart_center, ystart_center, NNratio, ar_pathway,
                                   ivt_east, ivt_north, IVT_lat, IVT_long, resolution_long, resolution_lat)
        
        d_NN = np.array(d_NN)
        if len(d_NN) == 0:
            print("No nearest neighbors found, exiting tracking")
            break
        d_gap = np.max(d_NN) - np.min(d_NN)
        w_d = np.ones(len(d_NN)) * 0.5 if d_gap == 0 else (np.max(d_NN) - d_NN) / d_gap
        IVT_east_NN_mean = np.sum(w_d * ivteast_NN) / np.sum(w_d)
        IVT_north_NN_mean = np.sum(w_d * ivtnorth_NN) / np.sum(w_d)
        angle_refer = math.atan2(IVT_north_NN_mean, IVT_east_NN_mean)

        long_NN_arr = np.array(long_NN)
        lat_NN_arr = np.array(lat_NN)
        if xstart_center > 0:
            long_NNlist_new = np.where(long_NN_arr < (xstart_center - 180),
                                       long_NN_arr + 360, long_NN_arr)
        else:
            long_NNlist_new = np.where(long_NN_arr > (xstart_center + 180 - resolution_long),
                                       long_NN_arr - 360, long_NN_arr)
        x_rotate, y_rotate = shift(xstart_center, ystart_center, long_NNlist_new, lat_NN_arr, angle_refer)
        count_minus = np.sum(x_rotate < 0)
        if direction == 'forward' and len(long_NN) * 0.9 < count_minus:
            # print("Forward tracking: More than 90% of the points are behind the section, exiting loop.")
            break
        if direction == 'backward' and len(long_NN) * 0.1 > count_minus:
            # print("Backward tracking: Fewer than 10% of the points are behind the section, exiting loop.")
            break      
        
        ivt_intensity_NN = np.array(ivt_intensity_NN)
        ivt_intensity_gap = np.max(ivt_intensity_NN) - np.min(ivt_intensity_NN)
        w_ivt = np.ones(len(ivt_intensity_NN)) * 0.5 if ivt_intensity_gap == 0 else (np.max(ivt_intensity_NN) - ivt_intensity_NN) / ivt_intensity_gap
        w_both = np.sqrt(w_ivt**2 + w_d**2)
        y_pre = np.sum(y_rotate * w_both) / np.sum(w_both)
        x_centroid, y_centroid = shift_back(xstart_center, ystart_center, y_pre, angle_refer)
        
        long_NN, lat_NN, ivt_intensity_NN, ivteast_NN, ivtnorth_NN, d_NN = \
            find_nearest_neighbors(x_centroid, y_centroid, NNratio, ar_pathway,
                                   ivt_east, ivt_north, IVT_lat, IVT_long, resolution_long, resolution_lat)
        ivt_intensity_gap = np.max(ivt_intensity_NN) - np.min(ivt_intensity_NN)
        w_ivt = np.ones(len(ivt_intensity_NN)) * 0.5 if ivt_intensity_gap == 0 else (np.max(ivt_intensity_NN) - ivt_intensity_NN) / ivt_intensity_gap
        IVT_east_NN_mean = np.sum(w_d * ivteast_NN) / np.sum(w_d)
        IVT_north_NN_mean = np.sum(w_d * ivtnorth_NN) / np.sum(w_d)
        angle_centroid = math.atan2(IVT_north_NN_mean, IVT_east_NN_mean)
        
        x_trajectory.append(x_centroid)
        y_trajectory.append(y_centroid)
    # print(f"{direction} tracking completed, obtained {len(x_trajectory)} trajectory points.")
    return x_trajectory, y_trajectory

def extract_IVT(timestep, step):
    # print(f"Starting to extract IVT data and thresholds for time {timestep}, step {step}...")
    real_time = timestep.strftime("%Y%m%d")
    filenames_total = "FGOALS_IVT_" + real_time + ".nc"
    file_path = os.path.join(location_read, str(timestep.year), str(timestep.month), filenames_total)
    # print(f"Reading file: {file_path}")
    IVT_file = xr.open_dataset(file_path)
    IVT_wind = IVT_file['IVT']
    IVT_fr_one = IVT_wind[step, :, :] 

    IVT_fr_one_reverse = np.zeros(IVT_fr_one.shape)
    lon_idx = len(IVT_wind.lon)
    IVT_fr_one_reverse[:, :int(lon_idx/2)] = IVT_fr_one[:, int(lon_idx/2):]
    IVT_fr_one_reverse[:, int(lon_idx/2):] = IVT_fr_one[:, :int(lon_idx/2)]
    IVT_long = IVT_wind.coords['lon'].values - 180
    IVT_lat = IVT_wind.coords['lat'].values
    ivt_total = IVT_fr_one_reverse

    IVT_u = IVT_file['IVT_u']
    IVT_v = IVT_file['IVT_v']
    IVT_u_fr_one = IVT_u[step, :, :]
    IVT_v_fr_one = IVT_v[step, :, :]

    IVT_u_fr_one_reverse = np.zeros(IVT_u_fr_one.shape)
    IVT_u_fr_one_reverse[:, :int(lon_idx/2)] = IVT_u_fr_one[:, int(lon_idx/2):]
    IVT_u_fr_one_reverse[:, int(lon_idx/2):] = IVT_u_fr_one[:, :int(lon_idx/2)]

    IVT_v_fr_one_reverse = np.zeros(IVT_v_fr_one.shape)
    IVT_v_fr_one_reverse[:, :int(lon_idx/2)] = IVT_v_fr_one[:, int(lon_idx/2):]
    IVT_v_fr_one_reverse[:, int(lon_idx/2):] = IVT_v_fr_one[:, :int(lon_idx/2)]

    ivt_east = IVT_u_fr_one_reverse
    ivt_north = IVT_v_fr_one_reverse
    IVT_file.close()

    step_str = "%02d" % (step+1)
    thres_file = os.path.join(location_thres, str_dual_thres + real_time[4:6] + '_step-' + step_str + '.nc')
    dual_threshold_xr = xr.open_dataset(thres_file)["IVT_dual_thres"]
    dual_threshold = np.array(dual_threshold_xr.values)
    dual_threshold_xr.close()
    return ivt_total, ivt_east, ivt_north, IVT_long, IVT_lat, dual_threshold

# AR identification main function: without ensemble dimension, processing only by timestep and step
def AR_identification(timestep, step):
    start = time.process_time()    
    timestep_str = str(timestep)
    year1 = int(timestep_str[0:4])
    month1 = int(timestep_str[5:7])
    day1 = int(timestep_str[8:10])
    
    mypath_EA = os.path.join(location_save, str(year1), str(month1), str(day1))
    if not os.path.exists(mypath_EA):
        os.makedirs(mypath_EA)

    onlyfiles_EA = [f for f in listdir(mypath_EA) if isfile(join(mypath_EA, f))]
    str_step = "%02d" % (step+1)    
    check_file = 'AR_traj_global_' + str(timestep)[0:10] + '_' + str_step + '.nc'
    
    if check_file not in onlyfiles_EA:
        ivt_total, ivt_east, ivt_north, IVT_long, IVT_lat, dual_threshold = extract_IVT(timestep, step)
        if not (ivt_total.all() == 0 and ivt_east.all() == 0 and ivt_north.all() == 0):
            ivt_minus = ivt_total - dual_threshold
            area_matrix = Area_matrix_calculation(IVT_lat, IVT_long)
            step_timestep = timestep + datetime.timedelta(days=step)
            parameters = ["Length0.1","Width0.1","LWratio0.1","Turning_Angle0.1", 
                          "Length0.2","Width0.2","LWratio0.2","Turning_Angle0.2", 
                          "Length0.3","Width0.3","LWratio0.3","Turning_Angle0.3", 
                          "Length0.4","Width0.4","LWratio0.4","Turning_Angle0.4", 
                          "Length0.5","Width0.5","LWratio0.5","Turning_Angle0.5", 
                          "key","timestep","Area_total","IVT_mean","IVT_mean_east","IVT_mean_north", 
                          "IVT_sum","IVT_direction","percentage_tropics",'percentage_ivtdirection15']        
    
            AR_Para_total = pd.DataFrame(columns=parameters)
            AR_pathway_list = []
            AR_traj_list = []
            AR_key_list = []
            jj = 0

            # Detect up to 200 AR pathways
            for j in range(200):
                exist, ar_pathway = AR_pathway_detection(ivt_total, ivt_minus, IVT_lat, IVT_long)
                ar_pathway_index = np.where(~np.isnan(ar_pathway))
                if np.nanmin(ar_pathway) < np.nanmin(dual_threshold):
                    loc = np.where(ar_pathway == np.nanmin(ar_pathway))
                    # print("Threshold comparison:")
                    # print(dual_threshold[loc[0][0], loc[1][0]])
                    # print(ivt_total[loc[0][0], loc[1][0]])
                    # print(ivt_minus[loc[0][0], loc[1][0]])
                if exist == 0:
                    print("No valid AR pathway detected; exiting loop.")
                    break
                ivt_minus[ar_pathway_index] = -999
        
                if len(ar_pathway_index[0]) < len_thres:
                    # print("Detected grid points are less than the threshold, skipping current pathway.")
                    continue

                pos_thres_tro = IVT_lat[len(IVT_lat) - int(round((max(IVT_lat) - 20) / resolution_lat))]
                neg_thres_tro = IVT_lat[-int(round((min(IVT_lat) + 20) / resolution_lat))]
                lat_tropic_small_index = min(np.where(IVT_lat == neg_thres_tro)[0][0],
                                              np.where(IVT_lat == pos_thres_tro)[0][0])
                lat_tropic_large_index = max(np.where(IVT_lat == neg_thres_tro)[0][0],
                                              np.where(IVT_lat == pos_thres_tro)[0][0])
                pathway_numgrid = len(ar_pathway[ar_pathway_index])
                pathway_tropics = ar_pathway[lat_tropic_small_index:lat_tropic_large_index, :]
                pathway_tropics_numgrid = len(pathway_tropics[~np.isnan(pathway_tropics)])
                percentage_tropics = pathway_tropics_numgrid / pathway_numgrid
                if percentage_tropics > 0.95:
                    # print("The proportion in the tropical region is too high, skipping this pathway.")
                    continue
                
                ivt_intensity = np.array(ar_pathway[ar_pathway_index])
                index_lat = ar_pathway_index[0]
                y_geo = IVT_lat[index_lat]
                index_long = ar_pathway_index[1]
                x_geo = IVT_long[index_long]
                ivtnorth_ar = np.array(ivt_north[ar_pathway_index])
                ivteast_ar = np.array(ivt_east[ar_pathway_index])
                Area_total = np.sum(area_matrix[ar_pathway_index])
                count_15 = 0
                for l in range(len(y_geo)):                
                    ivt_direction_grid = math.atan2(ivtnorth_ar[l], ivteast_ar[l]) * 180 / np.pi
                    if abs(ivt_direction_grid) < 15 or abs(ivt_direction_grid) > 180 - 15:
                        count_15 += 1   
                percentage_ivtdirection15 = count_15 / len(ivteast_ar)
                if percentage_tropics > 0.5 and percentage_ivtdirection15 > 0.5:
                    # print("High IVT direction consistency, skipping this pathway.")
                    continue
         
                NNratio_list = [0.3, 0.1, 0.2, 0.4, 0.5]     
                ar_traj5 = np.full((5, 1000, 3), np.nan)
                length_lwratio_break = 0
                para = np.zeros(20)
                for NNratio_index in range(5):
                    NNratio = NNratio_list[NNratio_index]
                    # print(f"Starting {NNratio*100:.0f}% nearest neighbor tracking, direction forward")
                    forward_tracking_x, forward_tracking_y = tracking('forward', NNratio, ar_pathway, ivt_east, ivt_north, IVT_lat, IVT_long, resolution_long, resolution_lat)
                    # print(f"Starting {NNratio*100:.0f}% nearest neighbor tracking, direction backward")
                    backward_tracking_x, backward_tracking_y = tracking('backward', NNratio, ar_pathway, ivt_east, ivt_north, IVT_lat, IVT_long, resolution_long, resolution_lat)
                    backward_tracking_x = backward_tracking_x[1:][::-1]
                    backward_tracking_y = backward_tracking_y[1:][::-1]
                    
                    trajectory_x = np.concatenate([np.array(backward_tracking_x), np.array(forward_tracking_x)])
                    trajectory_y = np.concatenate([np.array(backward_tracking_y), np.array(forward_tracking_y)])
                    
                    if len(trajectory_x) <= 2:
                        Length = 0
                        Turning_Angle = 0                
                        Width = 0
                        LWratio = 0
                    else:
                        Length = 0
                        Turning_Angle = 0
                        turning_angle_list = [0]
                        trajectory_xlist_new = np.zeros(len(trajectory_x))
                        x_median = trajectory_x[int(len(trajectory_x) / 2)]
                        if x_median > 0:
                            trajectory_xlist_new = np.where(trajectory_x < (x_median - 180),
                                                            trajectory_x + 360,
                                                            trajectory_x)
                        else:
                            trajectory_xlist_new = np.where(trajectory_x > (x_median + 180 - resolution_long),
                                                            trajectory_x - 360,
                                                            trajectory_x)
                        for xi in range(1, len(trajectory_xlist_new)):
                            length = distance((trajectory_y[xi], trajectory_xlist_new[xi]),
                                              (trajectory_y[xi-1], trajectory_xlist_new[xi-1])).km
                            Length += length
                            if xi < len(trajectory_xlist_new) - 1:
                                angle_turn = angle_vector(
                                    [trajectory_xlist_new[xi] - trajectory_xlist_new[xi-1],
                                     trajectory_y[xi] - trajectory_y[xi-1]],
                                    [trajectory_xlist_new[xi+1] - trajectory_xlist_new[xi],
                                     trajectory_y[xi+1] - trajectory_y[xi]]
                                )
                                direction_turn = np.cross(
                                    [trajectory_xlist_new[xi] - trajectory_xlist_new[xi-1],
                                     trajectory_y[xi] - trajectory_y[xi-1]],
                                    [trajectory_xlist_new[xi+1] - trajectory_xlist_new[xi],
                                     trajectory_y[xi+1] - trajectory_y[xi]]
                                )
                                if direction_turn < 0:
                                    angle_turn = -angle_turn * 180 / math.pi
                                else:
                                    angle_turn = angle_turn * 180 / math.pi
                                turning_angle_list.append(angle_turn)
                                Turning_Angle += angle_turn
                        turning_angle_list.append(0)
                    if Length == 0:
                        Width = 0
                        LWratio = 0
                    else:
                        Width = Area_total / Length
                        LWratio = Length / Width
                    
                    if NNratio_index == 0 and (Length < 2000 or LWratio < 2):
                        length_lwratio_break = 1
                        break
                    if abs(Turning_Angle) > 360:
                        length_lwratio_break = 1
                        break                    
                    idx_start = int(NNratio * 10 - 1) * 4
                    para[idx_start: idx_start + 4] = np.array([Length, Width, LWratio, Turning_Angle])
                    ar_traj5[int(NNratio * 10 - 1), 0:len(trajectory_y), 0] = trajectory_y
                    ar_traj5[int(NNratio * 10 - 1), 0:len(trajectory_x), 1] = trajectory_x
                    ar_traj5[int(NNratio * 10 - 1), 0:len(turning_angle_list), 2] = turning_angle_list        
            
                if length_lwratio_break == 1:
                    # print("Pathway parameters do not meet the requirements, skipping current AR pathway.")
                    continue
        
                IVT_sum = np.nansum(ivt_intensity)
                IVT_mean = np.nanmean(ivt_intensity)
                IVT_mean_east = np.nanmean(ivteast_ar)
                IVT_mean_north = np.nanmean(ivtnorth_ar)
                IVT_direction = math.atan2(IVT_mean_north, IVT_mean_east) * 180 / np.pi                
                key = str(step_timestep) + '_' + str(jj)
                jj += 1
                para2_list = [key, step_timestep, Area_total, IVT_mean, IVT_mean_east, IVT_mean_north, IVT_sum, IVT_direction, percentage_tropics, percentage_ivtdirection15]
                para_array = np.concatenate([para, np.array(para2_list)], axis=0)
                para_pd = pd.DataFrame(para_array.reshape([1, len(parameters)]), columns=parameters, index=[key])  
                AR_Para_total = AR_Para_total._append(para_pd, ignore_index=False)
                AR_traj_list.append(ar_traj5) 
                AR_pathway_list.append(ar_pathway)
                AR_key_list.append(key)
                # print(f"Extraction of AR pathway {jj} completed.")
            
            str_step = "%02d" % (step+1)
            out_para = os.path.join(mypath_EA, 'AR_Para_total_global_' + str(timestep)[0:10] + '_' + str_step + '.pkl')
            AR_Para_total.to_pickle(out_para)
            # print(f"Saved AR parameter file: {out_para}")
            
            if len(AR_traj_list) == 0:
                AR_pathway_ds = xr.Dataset({"AR_pathway": (['AR_key', 'latitude', 'longitude'], np.array(AR_pathway_list))},
                                           coords={'AR_key': AR_key_list, 'latitude': IVT_lat, 'longitude': IVT_long})
                out_path = os.path.join(mypath_EA, 'AR_pathway_global_' + str(timestep)[0:10] + '_' + str_step + '.nc')
                AR_pathway_ds.to_netcdf(path=out_path, mode='w')
                # print(f"Saved AR pathway file: {out_path}")
                xr.Dataset().to_netcdf(path=os.path.join(mypath_EA, 'AR_traj_global_' + str(timestep)[0:10] + '_' + str_step + '.nc'), mode='w')
                # print("No AR trajectory extracted; saved empty trajectory file.")
            else:
                AR_pathway_ds = xr.Dataset({"AR_pathway": (['AR_key', 'latitude', 'longitude'], np.array(AR_pathway_list))},
                                           coords={'AR_key': AR_key_list, 'latitude': IVT_lat, 'longitude': IVT_long})
                AR_traj_ds = xr.Dataset({"AR_traj": (['AR_key', 'NNratio', 'point', 'lat_long'], np.array(AR_traj_list))},
                                        coords={'AR_key': AR_key_list,
                                                'NNratio': np.arange(0.1, 0.6, 0.1),
                                                'point': np.arange(0, 1000),
                                                'lat_long': ['lat', 'long', 'angle']})
                out_path1 = os.path.join(mypath_EA, 'AR_pathway_global_' + str(timestep)[0:10] + '_' + str_step + '.nc')
                out_path2 = os.path.join(mypath_EA, 'AR_traj_global_' + str(timestep)[0:10] + '_' + str_step + '.nc')
                AR_pathway_ds.to_netcdf(path=out_path1, mode='w', encoding={'AR_pathway': {'zlib': True, 'complevel': 9}})
                AR_traj_ds.to_netcdf(path=out_path2, mode='w', encoding={'AR_traj': {'zlib': True, 'complevel': 9}})
                # print(f"Saved AR pathway file: {out_path1}")
                # print(f"Saved AR trajectory file: {out_path2}")
    else:
        print(f"File {check_file} already exists, skipping processing.")
    elapsed = (time.process_time() - start)
    # print("cal pathway and traj: Time used: %.1fs:" % elapsed)
    # print(f"Completed processing time {timestep}")
    return timestep, elapsed

def process_step(args):
    timestep, step = args
    try:
        AR_identification(timestep, step)
    except Exception as e:
        print(f"Error encountered for time {timestep}, step {step}: {e}")



# ================ Execute =================

if __name__ == "__main__":
    main()