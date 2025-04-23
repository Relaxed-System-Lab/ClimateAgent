
from ecmwfapi import ECMWFDataServer
import os
from datetime import datetime, timedelta

# Configuration and parameters

# Path to save the downloaded GRIB file
output_dir = "data"
os.makedirs(output_dir, exist_ok=True)

# Model parameters
model_name = "iap-cas"
origin = "anso"
start_date = datetime(2025, 2, 10)
end_date = datetime(2025, 2, 16)
date_str = start_date.strftime('%Y-%m-%d')

# Variables and levels
param = "131/132/133"  # U wind, V wind, Specific Humidity
levelist = "200/300/500/700/850/925/1000"
levtype = "pl"

# Forecast steps (24-hour interval, for 7 days: 0,24,48,...,144)
step_hours = [str(i*24) for i in range(1, (end_date - start_date).days + 1)]
steps = "/".join(step_hours)

target_file = os.path.join(
    output_dir,
    f"{model_name}_cf_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.grib"
)

# API server (assumes ~/.ecmwfapirc is configured)
server = ECMWFDataServer()

# Data request
server.retrieve({
    "class": "s2",
    "dataset": "s2s",
    "date": f"{start_date.strftime('%Y-%m-%d')}/to/{end_date.strftime('%Y-%m-%d')}",
    "expver": "prod",
    "levelist": levelist,
    "levtype": levtype,
    "model": "glob",
    "origin": origin,
    "param": param,
    "step": steps,
    "stream": "enfo",
    "time": "00:00:00",
    "type": "cf",
    "target": target_file
})

print(f"Data retrieved and saved to {target_file}")
