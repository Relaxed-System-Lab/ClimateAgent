# ------------------------------------------------------------
# ECMWF S2S Subseasonal Forecast and Hindcast Data Download
# Data Acquisition Script for "Heatwave" Maximum Temperature Analysis
#
# Dataset: ECMWF S2S (Subseasonal to Seasonal Prediction Project)
# Model: ECMWF (origin='ecmf'), Global
# S2S sets: Real-time forecasts (stream=enfo), Hindcasts (stream=enfh)
# Statistical Process: Download raw maximum temperature (2m) at surface
#
# Source: ecmf
# Level: Surface (levtype='sfc')
# Type: cf (control), pf (perturbed, use numbers 1-3)
# Period:
#   - Forecast: Week 2 of March 2025 (10 March 2025 to 16 March 2025)
#   - Hindcast: Week 2 of March for years 2005-2022 (initialize around 8-9 March)
# Variables:
#   - Maximum temperature at 2 metres in the last 6 hours (param=121)
#
# Output files: See README.md for a description of downloaded data files.
#
# Instructions:
#   1. Install ecmwf-api-client (`pip install ecmwf-api-client`)
#   2. Set your ECMWF API key in ~/.ecmwfapirc, or supply as `ECMWF_API_KEY` env variable.
#   3. Run this script directly (Python 3.7+ required).
#   4. After download, a README.md will be created/updated in the root directory.
# ------------------------------------------------------------

import os
import sys
import datetime
from ecmwfapi import ECMWFDataServer

# --------------------
# User Parameters
# --------------------
# See ECMWF S2S data docs for step definitions:
#   https://apps.ecmwf.int/datasets/data/s2s-realtime-instantaneous-accum-ecmf/levtype=sfc/type=cf/
#
# For 'Maximum temperature at 2m in last 6h' (param=121, sfc):
#   Available steps: 6, 12, ..., up to 720 (30 days); step unit = hours from forecast start (00 UTC)
#   To target Week 2 (days 8-14), use steps: 186,192,...,240 (i.e., 186 = 7*24 + 18)
#   Full week: steps 186,192,198,204,210,216,222,228,234,240
#   For simplicity, use every-6h steps spanning March 10–16 (2025-03-10 to 2025-03-16)
#
# ECMWF origin hindcasts are available from 2005-01-01 onwards.
#
# Hong Kong grid cell nearest: (lat, lon) ≈ (22.3, 114.2) [Small grid will be subset after download]
#
# Paths
OUTPUT_DIR = "data"
PLOTS_DIR = "plots"
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(PLOTS_DIR, exist_ok=True)

# Forecast (real-time) target week: March 10–16, 2025
fcst_init_date = "2025-02-27"  # ECMWF S2S is initialized Thu and Mon; pick about 2 weeks prior (2025-02-27 is a Thu)
fcst_start_dt = datetime.date(2025, 3, 10)
fcst_end_dt = datetime.date(2025, 3, 16)

# For hindcast: use same month/day as fcst_init_date, over as many years as possible (2005-2022)
hindcast_years = range(2005, 2023)
hindcast_init_month = 2
hindcast_init_day = 27  # Note: In real S2S ECMWF, hindcast initialization is the same "day-of-month" as fcst

# Parameter and model fields
variable_param = "121"       # Max temp at 2m last 6hr
levtype = "sfc"
model = "glob"
origin = "ecmf"
number_pf = [1, 2, 3]        # Only 1-3 for perturbed member hindcasts

# Forecast steps: steps for days 8-14 after model initialization (6-hourly intervals)
# S2S forecast steps in hours: 0,6,12,...,720
# FCST_INIT + step(hours) = valid time
# Week 2 (Mar 10-16, 2025): For init on Feb 27, step = hours since 2025-02-27 00Z to each 6hr throughout Mar 10-16.
# Let's compute needed steps:
def generate_steps_for_week(init_date, target_start, target_end):
    """Generate step values (6-hourly) needed to cover target week, given an initialization date."""
    step_hours = []
    dt_fmt = "%Y-%m-%d"
    init_dt = datetime.datetime.strptime(init_date, dt_fmt)
    start_dt = datetime.datetime.combine(target_start, datetime.time(0, 0))
    end_dt = datetime.datetime.combine(target_end, datetime.time(23, 59))
    # Every 6 hours
    cur_dt = start_dt
    while cur_dt <= end_dt:
        delta = cur_dt - init_dt
        step = int(round(delta.total_seconds() / 3600))
        if step % 6 == 0 and step > 0 and step <= 720:
            step_hours.append(str(step))
        cur_dt += datetime.timedelta(hours=6)
    return "/".join(step_hours)

fcst_steps = generate_steps_for_week(fcst_init_date, fcst_start_dt, fcst_end_dt)
# Example: '264/270/276/.../432'

# Hindcast steps: identical, since hindcast init date will be same month/day each year
hind_steps = fcst_steps

# ----------------------------
# Data Download Functions
# ----------------------------

def download_forecast(filename, param, levtype, steps, origin, init_date):
    """
    Download ECMWF S2S realtime forecast for Hong Kong region, for specified variable and steps.
    """
    print(f"Downloading realtime forecast: {filename}")
    server = ECMWFDataServer()
    # Target: subset Hong Kong grid later, so get full global sfc for now.
    req = {
        "class": "s2",
        "dataset": "s2s",
        "date": init_date,
        "expver": "prod",
        "levtype": levtype,
        "model": model,
        "origin": origin,
        "param": param,
        "step": steps,
        "stream": "enfo",  # real-time forecast
        "time": "00:00:00",
        "type": "cf",      # Control forecast only (ensemble members are "pf")
        "target": filename,
    }
    server.retrieve(req)

def download_hindcast(filename, param, levtype, steps, origin, fcst_date, hdate, stream, type_, number=None):
    """
    Download ECMWF S2S hindcast for specified year ("hdate"), Hong Kong region.
    For pf: must specify 'number' (ensemble member, e.g. 1..3 only).
    """
    print(f"Downloading hindcast: {filename} (hdate={hdate}, type={type_}, number={number})")
    server = ECMWFDataServer()
    req = {
        "class": "s2",
        "dataset": "s2s",
        "date": fcst_date,         # must be same as forecast, e.g., 2025-02-27
        "expver": "prod",
        "levtype": levtype,
        "model": model,
        "origin": origin,
        "param": param,
        "step": steps,
        "stream": stream,         # "enfh" = hindcast
        "time": "00:00:00",
        "type": type_,            # "cf" or "pf"
        "hdate": hdate,
        "target": filename,
    }
    if type_ == "pf":
        req["number"] = str(number)
    server.retrieve(req)

# ----------------------------
# Main Download Block
# ----------------------------

def main():
    # Download forecast for Week 2 of March 2025 (init: 2025-02-27)
    fcst_file = os.path.join(OUTPUT_DIR, "ecmwf_s2s_forecast_tmax2m_hongkong_20250227.grib")
    if not os.path.exists(fcst_file):
        download_forecast(
            filename=fcst_file,
            param=variable_param,
            levtype=levtype,
            steps=fcst_steps,
            origin=origin,
            init_date=fcst_init_date
        )

    # Download hindcasts for all years (cf + pf1/2/3)
    for year in hindcast_years:
        # Hindcast initialization matching forecast by month & day
        hdate_dt = datetime.date(year, hindcast_init_month, hindcast_init_day)
        hdate_str = hdate_dt.strftime("%Y-%m-%d")
        hind_cf_file = os.path.join(OUTPUT_DIR, f"ecmwf_s2s_hindcast_cf_tmax2m_hongkong_{hdate_str}.grib")
        if not os.path.exists(hind_cf_file):
            download_hindcast(
                filename=hind_cf_file,
                param=variable_param,
                levtype=levtype,
                steps=hind_steps,
                origin=origin,
                fcst_date=fcst_init_date,
                hdate=hdate_str,
                stream="enfh",
                type_="cf",
            )
        # Three ensemble members (pf, #1-3)
        for n in number_pf:
            hind_pf_file = os.path.join(OUTPUT_DIR, f"ecmwf_s2s_hindcast_pf{n}_tmax2m_hongkong_{hdate_str}.grib")
            if not os.path.exists(hind_pf_file):
                download_hindcast(
                    filename=hind_pf_file,
                    param=variable_param,
                    levtype=levtype,
                    steps=hind_steps,
                    origin=origin,
                    fcst_date=fcst_init_date,
                    hdate=hdate_str,
                    stream="enfh",
                    type_="pf",
                    number=n
                )

    # After all downloads, update the README
    update_readme()

# ----------------------------
# README Update Utility
# ----------------------------

def update_readme():
    """
    Write or update the project README.md file, listing downloaded data.
    """
    readme_path = "README.md"
    lines = []
    # Header section
    lines.append("# Hong Kong S2S Tmax: Data Download Summary\n")
    lines.append("## Directory Structure\n")
    lines.append("All files are in the following folders:\n")
    # List DATA FILES
    lines.append("### Data directory\n")
    lines.append(f"`{OUTPUT_DIR}/` contains:")
    for fname in sorted(os.listdir(OUTPUT_DIR)):
        if fname.endswith(".grib"):
            lines.append(f"- `{OUTPUT_DIR}/{fname}`")
    lines.append("\n### Plots directory\n")
    lines.append(f"`{PLOTS_DIR}/` is intended for generated plots (none yet).")

    # File descriptions
    lines.append("\n## File Descriptions\n")
    lines.append("### Forecast File")
    lines.append(f"- `ecmwf_s2s_forecast_tmax2m_hongkong_20250227.grib`: ECMWF S2S real-time forecast,")
    lines.append(f"  initialized 2025-02-27, max 2m temperature (param=121) for steps covering March 10–16, 2025, global grid. Needs subsetting to Hong Kong grid cells.")

    lines.append("\n### Hindcast Files")
    lines.append("- `ecmwf_s2s_hindcast_cf_tmax2m_hongkong_<YYYY-MM-DD>.grib`: ECMWF S2S hindcast control forecast for initialization on <YYYY-MM-DD>, max 2m temp, steps matching main forecast week.")
    lines.append("- `ecmwf_s2s_hindcast_pfN_tmax2m_hongkong_<YYYY-MM-DD>.grib`: ECMWF S2S hindcast ensemble member N (N=1-3), same as above.")

    # Write to README with utf-8 encoding
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"README.md updated with data file summaries.")

# ----------------------------
# Run Main
# ----------------------------
if __name__ == "__main__":
    main()
