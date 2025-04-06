#!/opt/anaconda3/bin/python
# -*- coding: utf-8 -*-

import numpy as np
import xarray as xr
import metpy.constants as constants  
import tempfile
import os
from argparse import ArgumentParser
from datetime import date, timedelta
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures import ThreadPoolExecutor


# =========== Global Parameters ============

predict_step = 21
IVT_path = "AR/IAP_IVT_2025/"
Original_path = "data/"


parser = ArgumentParser()

parser.add_argument('--year', type=str, required=True, help='The year in 4-digit format (e.g., 2023)')
parser.add_argument('--month', type=str, required=True, help='The month in 2-digit format (e.g., 04)')

args = parser.parse_args()

year = args.year
month = args.month

# ============= Main Function ==============

def main():
    
    file = f"data/IAP{year}{month}.grib"


    with tempfile.TemporaryDirectory() as temp_dir:
        data = xr.open_dataset(file, engine='cfgrib', backend_kwargs={
            'indexpath': os.path.join(temp_dir, f'index_q.idx')})

    in_lon = data['longitude'].values
    in_lat = data['latitude'].values
    in_step = data['step'].values

    layers = ['1000', '0925', '0850', '0700', '0500', '0300', '0200']

    # TODO - is end_date really 2025-01-02?
    start_date = date(2025, 1, 1)  # Calculation start date
    end_date = date(2025, 2, 1)

    date_tuples = [(current_date, layers, in_lon, in_lat, in_step) 
                for current_date in (start_date + timedelta(days=n) for n in range((end_date - start_date).days + 1))]

    max_workers = 10 
    print("Starting parallel processing for all time point data...")

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(process_date_safe, task): task for task in date_tuples}
        for future in as_completed(futures):
            try:
                print("Task completed")
            except Exception as e:
                print(f"Task failed, error: {e}")
    print("Processing for all time points completed.")


# =========== Process Functions ============

def process_date(date_tuple):
    date_timestep, date_layers, date_lon, date_lat, date_step = date_tuple
    date_str = date_timestep.strftime('%Y%m%d')
    
    output_dir = f"AR/IAP_IVT_2025/{date_str[:4]}-{date_str[4:6]}"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    output_file = os.path.join(output_dir, f"FGOALS_IVT_{date_str}.nc")
    if os.path.exists(output_file):
        print(f"IVT data for {date_str} already exists at {output_file}")
        return

    IVT_u, IVT_v, IVT = calculate_ivt(date_layers, date_timestep)

    # Create an xarray dataset
    ivt_dataset = xr.Dataset(
        {
            "IVT": (["step", "lat", "lon"], IVT),
            "IVT_u": (["step", "lat", "lon"], IVT_u),
            "IVT_v": (["step", "lat", "lon"], IVT_v)
        },
        coords={
            "step": date_step,
            "lat": date_lat,
            "lon": date_lon
        }
    )

    # Save as a NetCDF file
    ivt_dataset.to_netcdf(output_file)
    print(f"Saved IVT data for {date_str} to {output_file}")

def calculate_ivt(layers, timestep):

    date_str = timestep.strftime('%Y-%m-%d')
    date_str = np.datetime64(date_str, 'ns')
    shape = (7, predict_step, 121, 240)        # modify according to the region and domain
    qv_u = np.zeros(shape)
    qv_v = np.zeros(shape)
    
    p_levels = []
    # grib_file = "data/IAP202501.grib"
    grib_file = f"data/IAP{year}{month}.grib"

    # Use a temporary directory to store the GRIB index file
    with tempfile.TemporaryDirectory() as temp_dir:
        data = xr.open_dataset(
            grib_file,
            engine="cfgrib",
            backend_kwargs={'indexpath': os.path.join(temp_dir, 'index_combined.idx')}
        )

    # print("GRIB file reading completed.")
    print(date_str)

    q = data['q'].sel(time=date_str).values
    u = data['u'].sel(time=date_str).values
    v = data['v'].sel(time=date_str).values
    # print(f"Data shapes: q {q.shape}, u {u.shape}, v {v.shape}")

    # Extract the list of pressure levels and convert them to float (unit: hPa)
    p_levels = np.array([float(lev) for lev in layers])
    # print(f"Using pressure levels: {p_levels} (hPa)")
    
    # Calculate the water vapor flux for each layer, note the division by gravitational acceleration
    # Here it is assumed that the second dimension in u, v, q corresponds to the pressure levels and 
    # that they are in the same order as in the layers list
    qv_u = u * q / constants.g  
    qv_v = v * q / constants.g
    # print("Single-layer water vapor flux calculation completed.")

    # Vertical integration: use trapezoidal integration along the pressure levels (axis=1)
    total_q_u = np.trapz(qv_u, p_levels * 100, axis=1)  
    total_q_v = np.trapz(qv_v, p_levels * 100, axis=1)  
    # print("Vertical integration completed.")
    
    # Calculate IVT (Integrated Vapor Transport)
    IVT = np.sqrt(total_q_u**2 + total_q_v**2)
    # print("IVT calculation completed.")
    
    return total_q_u, total_q_v, IVT

def process_date_safe(task):
    try:
        return process_date(task)
    except Exception as e:
        print(f"Task failed, error: {e}")
        return None



# ================ Execute =================

if __name__ == "__main__":
    main()