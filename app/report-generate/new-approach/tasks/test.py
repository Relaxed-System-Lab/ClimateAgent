import datetime
from ecmwfapi import ECMWFDataServer
import numpy as np
import xarray as xr

# ---- 1. Download ERA5 Data using ECMWF API ---- #

def download_era5_mjo(start_date, end_date, target_region, outfile):
    server = ECMWFDataServer()
    server.retrieve({
        "class": "ea",
        "dataset": "era5",
        "date": f"{start_date}/to/{end_date}",
        "expver": "1",
        "levtype": "pl",
        "levelist": "200/850",
        "param": "131.128",  # U wind
        "area": target_region,  # North/West/South/East in degrees
        "grid": "1.0/1.0",
        "step": "0",
        "stream": "oper",
        "time": "00/12",
        "type": "an",
        "format": "netcdf",
        "target": outfile,
    })

def download_era5_olr(start_date, end_date, target_region, outfile):
    # OLR is not directly available in ERA5, but we can use "top net thermal radiation" (param=212)
    server = ECMWFDataServer()
    server.retrieve({
        "class": "ea",
        "dataset": "era5",
        "date": f"{start_date}/to/{end_date}",
        "expver": "1",
        "levtype": "sfc",
        "param": "212.128",
        "area": target_region,
        "grid": "1.0/1.0",
        "step": "0",
        "stream": "oper",
        "time": "00/12",
        "type": "an",
        "format": "netcdf",
        "target": outfile,
    })

# ---- 2. Preprocess and Project Data onto MJO EOFs ---- #

def compute_mjo_index(u850, u200, olr):
    # Load pre-computed EOFs (for demonstration, use dummy EOFs)
    # In practice, use the Wheeler & Hendon (2004) EOFs for u850, u200, OLR
    eof1 = np.random.randn(3, u850.shape[1])  # Dummy EOF
    eof2 = np.random.randn(3, u850.shape[1])
    
    # Standardize anomalies
    u850_anom = (u850 - np.mean(u850, axis=0)) / np.std(u850, axis=0)
    u200_anom = (u200 - np.mean(u200, axis=0)) / np.std(u200, axis=0)
    olr_anom = (olr - np.mean(olr, axis=0)) / np.std(olr, axis=0)
    
    # Stack variables for projection
    X = np.stack([olr_anom, u850_anom, u200_anom], axis=0)
    rmm1 = np.tensordot(eof1, X, axes=([1],[1]))
    rmm2 = np.tensordot(eof2, X, axes=([1],[1]))
    return rmm1, rmm2

# ---- 3. Main script to run everything ---- #

if __name__ == "__main__":
    # Define target region (South Guangdong/Hong Kong)
    # area: North/West/South/East (deg)
    area = "24/112/20/116"
    week2_start = "2018-09-08"
    week2_end = "2018-09-14"
    
    # Download data
    download_era5_mjo(week2_start, week2_end, area, "era5_mjo_wind.nc")
    download_era5_olr(week2_start, week2_end, area, "era5_mjo_olr.nc")
    
    # Load data (simplified for demonstration)
    ds_wind = xr.open_dataset("era5_mjo_wind.nc")
    ds_olr = xr.open_dataset("era5_mjo_olr.nc")
    
    # Extract time series averaged over region
    u850 = ds_wind['u'].sel(level=850).mean(dim=["latitude", "longitude"]).values
    u200 = ds_wind['u'].sel(level=200).mean(dim=["latitude", "longitude"]).values
    olr = ds_olr['ttr'].mean(dim=["latitude", "longitude"]).values  # 'ttr' is top net thermal radiation, minus sign for OLR
    
    # OLR anomaly: OLR = -TTR
    olr = -olr
    
    # Compute MJO index (RMM1, RMM2)
    rmm1, rmm2 = compute_mjo_index(u850, u200, olr)
    
    # Compute phase & amplitude
    amp = np.sqrt(rmm1**2 + rmm2**2)
    phase = np.arctan2(rmm2, rmm1) * 180/np.pi
    phase = (phase + 360) % 360  # 0-360 deg
    
    # Print results
    for t in range(len(amp)):
        print(f"Day {t+1}: Amplitude={amp[t]:.2f}, Phase={phase[t]:.1f} deg")