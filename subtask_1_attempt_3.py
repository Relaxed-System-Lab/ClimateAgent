# Dataset: S2S, ECMWF, Real time, Instantaneous and accumulation
# Source: ecmf for ECMWF
# Level: sfc (Surface Level)
# Type: cf (control forecast)
# Period: Week 2 of March 2025 (8 March 2025 - 14 March 2025)
# Variables:
#   - Total precipitation (parameter=228228)
#   - 2 metre temperature (parameter=167)

import os
import xarray as xr
import numpy as np
import pandas as pd

from ecmwfapi import ECMWFDataServer

def download_era5_s2s_ecmwf(variables, start_date, steps, target, expver='prod'):
    """
    Download ERA5 S2S ECMWF control forecast fields.
    Args:
        variables (str): Parameter string (e.g., "228228" for tp, "167" for t2m).
        start_date (str): Forecast initialization date in 'YYYY-MM-DD'.
        steps (str): Steps as string (e.g. '24/48/72/.../168').
        target (str): Output file name.
        expver (str): Experiment version (default 'prod').
    """
    server = ECMWFDataServer()
    server.retrieve({
        "class": "s2",
        "dataset": "s2s",
        "date": start_date + "/to/" + start_date,  # Specify as a range, even if single date
        "expver": expver,
        "levtype": "sfc",
        "model": "glob",
        "origin": "ecmf",
        "param": variables,
        "step": steps,
        "stream": "enfo",
        "time": "00:00:00",
        "type": "cf",
        "target": target,
    })

if not os.path.exists("s2s_tp_week2.grib"):
    download_era5_s2s_ecmwf(
        variables="228228",  # total precipitation
        start_date="2025-03-08",   # ONLY ONE initialization date, as a range for MARS API
        steps="/".join(str(x) for x in range(24, 169, 24)),  # "24/48/72/96/120/144/168"
        target="s2s_tp_week2.grib"
    )
if not os.path.exists("s2s_t2m_week2.grib"):
    download_era5_s2s_ecmwf(
        variables="167",  # 2m temperature
        start_date="2025-03-08",   # ONLY ONE initialization date, as a range for MARS API
        steps="/".join(str(x) for x in range(24, 169, 24)),  # "24/48/72/96/120/144/168"
        target="s2s_t2m_week2.grib"
    )

def load_s2s_field(filename, var_name_cfgrib, area_lat=(15, 75), area_lon=(-160, -45)):
    ds = xr.open_dataset(filename, engine="cfgrib")
    steps = ds["step"].values
    init_time = pd.to_datetime(ds["time"].values[0])
    forecast_times = [init_time + pd.Timedelta(hours=int(s / np.timedelta64(1, 'h'))) for s in steps]
    data = ds[var_name_cfgrib]
    data = data.assign_coords(time=("step", pd.to_datetime(forecast_times)))
    data = data.swap_dims({"step": "time"}).drop_vars("step")
    if data.lon.max() > 180:  # 0-360
        lon_min = area_lon[0] % 360
        lon_max = area_lon[1] % 360
        if lon_min < lon_max:
            data = data.sel(lat=slice(area_lat[1], area_lat[0]),
                            lon=slice(lon_min, lon_max))
        else:
            data1 = data.sel(lat=slice(area_lat[1], area_lat[0]),
                             lon=slice(lon_min, 360))
            data2 = data.sel(lat=slice(area_lat[1], area_lat[0]),
                             lon=slice(0, lon_max))
            data = xr.concat([data1, data2], dim='lon')
    else:  # -180 to 180
        data = data.sel(lat=slice(area_lat[1], area_lat[0]),
                        lon=slice(area_lon[0], area_lon[1]))
    return data

tp = load_s2s_field("s2s_tp_week2.grib", "tp", area_lat=(15,75), area_lon=(-160, -45))  # mm
t2m = load_s2s_field("s2s_t2m_week2.grib", "t2m", area_lat=(15,75), area_lon=(-160, -45))  # K
tp = tp * 1000  # convert m to mm

weather_regime_labels = np.array([0, 1, 0, 2, 2, 1, 0])  # Replace with real data if available

def compute_weekly_mean(data, time_dim='time'):
    return data.mean(dim=time_dim)

tp_weekly_mean = compute_weekly_mean(tp)
t2m_weekly_mean = compute_weekly_mean(t2m)

print("TP shape (time, lat, lon):", tp.shape)
print("2mT shape (time, lat, lon):", t2m.shape)
print("Weather regime labels (Week 2):", weather_regime_labels)
print("Weekly mean TP shape:", tp_weekly_mean.shape)
print("Weekly mean 2mT shape:", t2m_weekly_mean.shape)
