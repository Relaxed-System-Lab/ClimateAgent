
# Script for downloading ECMWF S2S (real-time) control and perturbed forecast data
# for 2m temperature and total precipitation, Hong Kong, week 2 of April 2025.
# Uses only available options listed in metadata JSONs to minimize API errors.
# Requires: ecmwf-api-client

import json
from ecmwfapi import ECMWFDataServer

# Load model_versions from relevant metadata files for April 2025
def load_model_versions(meta_file):
    with open(meta_file, "r") as f:
        meta = json.load(f)
    return meta["model_versions"]

# Get the latest available forecast initialization date before or on 2025-04-07 (Monday of week 2)
def get_forecast_date_for_week2(model_versions):
    # week2: 2025-04-07 to 2025-04-13; select the most recent initialization on/before 2025-04-07
    # model_versions assumed sorted in descending order, but we ensure sorting for safety
    forecast_dates = sorted([d for d in model_versions if d <= "2025-04-07"], reverse=True)
    if forecast_dates:
        return forecast_dates[0]  # latest before/on 2025-04-07
    else:
        raise ValueError("No suitable forecast date found for week 2 (<=2025-04-07)")

# Define parameter codes for ECMWF S2S:
PARAMETERS = {
    "2t": "167",   # 2 metre temperature
    "tp": "228228" # total precipitation (S2S param)
}

# Hong Kong (roughly): 22.17-22.57N, 113.82-114.45E. We'll use 22-23N, 113.8-114.5E for grid box.
AREA = "23/113.8/22/114.5"  # North/West/South/East

# S2S "step" for week 2: steps (hourly lead time) corresponding to 7-13 days after initialization.
# For S2S, steps are generally in hours, e.g.: 168,192,...,312 (i.e., 7*24,...,13*24)
# We'll request all steps covering 7-13 days inclusive.

def week2_steps():
    # ECMWF S2S: weekly-mean format typically available; some datasets use daily or fixed steps.
    # We'll submit the steps for each day in week 2.
    hours = [str(hr) for hr in range(168, 312+1, 24)]  # 7d (168h) to 13d (312h) inclusive, 24-hour steps
    return "/".join(hours)

server = ECMWFDataServer()

# Load available model_versions from metadata (cf and pf both for safety)
meta_cf = "meta_ecmf_167_cf_real_time.json"
meta_pf = "meta_ecmf_167_pf_real_time.json"
meta_cf_228 = "meta_ecmf_228228_cf_real_time.json"
meta_pf_228 = "meta_ecmf_228228_pf_real_time.json"

model_versions_cf = load_model_versions(meta_cf)
model_versions_pf = load_model_versions(meta_pf)
model_versions_cf_228 = load_model_versions(meta_cf_228)
model_versions_pf_228 = load_model_versions(meta_pf_228)

# Find common available model_versions (initialization dates) for both cf/pf and both parameters
cf_available = set(model_versions_cf).intersection(model_versions_cf_228)
pf_available = set(model_versions_pf).intersection(model_versions_pf_228)
common_dates = sorted(list(set(cf_available).intersection(pf_available)))

forecast_date = get_forecast_date_for_week2(common_dates)

# Download definition:
# - S2S real-time dataset, "format": "grib"
# - "class": "s2"
# - "expver": "prod"
# - "model": "glob"
# - "levtype": "sfc"
# - "origin": "ecmf"
# - "system": "51" (ECMWF)
# - "number": "all" (for perturbed; for control, omit or "0"? API doc: control is "0", pf are "1/2/...")

# For both cf and pf, for both parameters.
# For cf (control forecast): "type": "cf", "number": "0"
# For pf (perturbed forecast): "type": "pf", "number": "1/to N" (API will select by default all if not specified; we'll use "all")

# Output files
output_templates = {
    ("cf", "2t"): "ecmwf_s2s_cf_2t_week2_20250407_hk.grib",
    ("cf", "tp"): "ecmwf_s2s_cf_tp_week2_20250407_hk.grib",
    ("pf", "2t"): "ecmwf_s2s_pf_2t_week2_20250407_hk.grib",
    ("pf", "tp"): "ecmwf_s2s_pf_tp_week2_20250407_hk.grib",
}

# API requests
for forecast_type in ["cf", "pf"]:
    for varname, paramcode in PARAMETERS.items():
        request_dict = {
            "dataset": "s2s",
            "stream": "enfh",
            "type": forecast_type,
            "origin": "ecmf",
            "system": "51",
            "hdate": "",
            "date": forecast_date,
            "expver": "prod",
            "model": "glob",
            "format": "grib",
            "class": "s2",
            "levtype": "sfc",
            "param": paramcode,
            "step": week2_steps(),
            "area": AREA,
            # "grid": "0.5/0.5",  # 0.5 degree grid, optional
        }
        if forecast_type == "pf":
            request_dict["number"] = "all"
        else:
            request_dict["number"] = "0"
        outfile = output_templates[(forecast_type, varname)]
        request_dict["target"] = outfile

        # Submit request
        print(f"Requesting {forecast_type} {varname} for week 2, init {forecast_date} to {outfile}")
        server.retrieve(request_dict)
