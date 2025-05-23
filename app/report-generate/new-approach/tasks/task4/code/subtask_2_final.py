# ------------------------------------------------------------------------------------------
# Script to Download ECMWF S2S Total Precipitation Forecast and Reforecast/Hindcast Data
#
# Subtask: Download and Assemble the Necessary Data
#
# Main Objective:
#   Assess the probability of more than 20 mm total precipitation in week 1 of July, 2024,
#   over South Korea, using ECMWF S2S forecasts and hindcasts.
#
# ------------------------------------------------------------------------------------------
#
# Dataset: S2S, ECMWF model (origin=ecmf), Realtime and Hindcast
# Source: ecmf
# Level: sfc (surface)
# Type: Forecast (cf: control, pf: perturbed); Hindcast (cf: control, pf: perturbed)
# Period: Week 1 of July 2024 (2024-07-01 to 2024-07-07)
# Variables:
#   - Total Precipitation (param: 228228)
#
# Comments:
# - Download both real-time forecast and corresponding calibrated hindcast (reforecast) sets.
# - Domain: South Korea (Lat: 33°N–39°N; Lon: 124°E–132°E) (*Area restriction not sent to API per instructions*)
# - See inline notes for API request structure and hindcast `hdate` handling.
# - Output: Each file is named by function, level, date, and type.
#
# ------------------------------------------------------------------------------------------

import os
import datetime
from ecmwfapi import ECMWFDataServer

# ------------- USER CONFIGURATION ---------------------------------------------------------

# Output directory for data
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

# S2S forecast parameter for total precipitation (surface, code 228228)
PARAM_TOTAL_PRCP = "228228"

# Forecast origin code
ORIGIN = "ecmf"
MODEL = "glob"
EXPVER = "prod"
DATASET = "s2s"
CLASS = "s2"
LEVTYPE = "sfc"      # surface
PARAM = PARAM_TOTAL_PRCP

# Ensemble members: ECMWF S2S typically has 1 control + 50 perturbed (pf) = 51 members (sometimes more/less)
CONTROL_NUMBER = "0"
PERTURBED_NUMBERS = [str(i) for i in range(1, 11)]  # Download only first 10 per pf/hindcast, adjust as needed

# Target region info (for documentation; not used in API call)
REGION_INFO = {
    "name": "South Korea",
    "latitude_min": 33.0,
    "latitude_max": 39.0,
    "longitude_min": 124.0,
    "longitude_max": 132.0
}

# ------------- FUNCTION DEFINITIONS -------------------------------------------------------

def find_most_recent_forecast_init(target_start: datetime.date):
    """
    Find the most recent ECMWF-S2S forecast initialization prior to the target period.
    ECMWF S2S main schedules: mondays + thursdays (00Z).
    For July 2024, select last available run before July 1 (generally last Monday or Thursday of June).

    Returns:
    - forecast_init_date (YYYY-MM-DD str)
    - valid_week_start (YYYY-MM-DD str)
    - valid_week_end (YYYY-MM-DD str)
    """
    # List last Monday and Thursday in June preceeding July 1, 2024
    june = [datetime.date(2024, 6, d) for d in range(24, 31)]
    inits = [d for d in june if d.weekday() in [0, 3]]  # Monday=0, Thursday=3
    inits.sort()
    if not inits:
        raise ValueError("No forecast initializations found in June 2024. Check ECMWF S2S schedule.")

    # Pick the latest
    forecast_init = inits[-1]
    # Typical S2S valid "weeks" start on forecast init + 7 days and last 7 days
    valid_week_start = forecast_init + datetime.timedelta(days=7)
    valid_week_end = valid_week_start + datetime.timedelta(days=6)
    # If valid_week_start > target_start, take the previous init
    if valid_week_start > target_start:
        forecast_init = inits[-2]
        valid_week_start = forecast_init + datetime.timedelta(days=7)
        valid_week_end = valid_week_start + datetime.timedelta(days=6)
    # Output
    return forecast_init.strftime("%Y-%m-%d"), valid_week_start.strftime("%Y-%m-%d"), valid_week_end.strftime("%Y-%m-%d")

def get_ecmwf_s2s_steps(init_date, week_start_date, week_end_date):
    """
    For ECMWF S2S, the forecast step is given in hours from initialization.
    For example, step=168 to step=336 means week 1 (days 7-14 after init).
    Returns a string with '/'-separated steps for the given week.

    Args:
        init_date: Initialization date (YYYY-MM-DD)
        week_start_date: Start of valid week (YYYY-MM-DD)
        week_end_date: End of valid week (YYYY-MM-DD)
    Returns:
        steps_str: step string for the API ('168/180/192.../336')
    """
    dt0 = datetime.datetime.strptime(init_date, "%Y-%m-%d")
    dt1 = datetime.datetime.strptime(week_start_date, "%Y-%m-%d")
    dt2 = datetime.datetime.strptime(week_end_date, "%Y-%m-%d")

    hour0 = 0
    hour1 = int((dt1 - dt0).total_seconds() // 3600)
    hour2 = int((dt2 - dt0).total_seconds() // 3600)
    # ECMWF S2S is usually 24-hourly steps: step = [hour1, hour1+24, ..., hour2]
    steps = list(range(hour1, hour2+1, 24))
    # Some datasets may only provide every 24h accumulation: so use 24-hourly accumulations only
    step_str = "/".join(str(s) for s in steps)
    return step_str

def generate_hindcast_dates(forecast_init, start_year=2005, end_year=2023):
    """
    Generate a list of hdate strings (YYYY-MM-DD) matching the initialization date
    for prior years for the model's hindcast archive.
    Args:
        forecast_init: "YYYY-MM-DD" (e.g. "2024-06-27")
        start_year: first year for hindcasts (ECMWF S2S: 2005)
        end_year: last year with data; generally most recent complete year before forecast
    Returns:
        List of YYYY-MM-DD strings for hdate field
    """
    init_month_day = forecast_init[5:]  # "06-27"
    hdts = [f"{y}-{init_month_day}" for y in range(start_year, end_year+1)]
    return hdts

def prepare_api_output_filename(var, levtype, type_str, date_str, number, is_hindcast=False, hdate=None):
    """
    Build output NetCDF file name.
    """
    out = f"{var}_ecmf_{'hindcast' if is_hindcast else 'forecast'}_{levtype}_{type_str}_date-{date_str}"
    if number is not None:
        out += f"_mem{number}"
    if is_hindcast and hdate:
        out += f"_hdate-{hdate}"
    out += ".grib"
    return os.path.join(DATA_DIR, out)

def download_s2s_data_forecast(
    server, init_date, var=PARAM_TOTAL_PRCP, level=LEVTYPE, 
    type_str="cf", number=None, steps=None
):
    """
    Download ECMWF S2S real-time forecast (forecast) for given initialization date.
    """
    output_path = prepare_api_output_filename(var, level, type_str, init_date, number)
    if os.path.exists(output_path):
        print(f"[SKIP] {output_path} already exists.")
        return output_path
    print(f" --> Downloading forecast: {type_str}, {init_date}, member={number}")
    req = {
        "class": CLASS,
        "dataset": DATASET,
        "date": init_date,
        "expver": EXPVER,
        "levtype": level,
        "model": MODEL,
        "origin": ORIGIN,
        "param": var,
        "step": steps,
        "stream": "enfo",
        "time": "00:00:00",
        "type": type_str,
        "target": output_path
    }
    if type_str == "pf":
        req["number"] = number
    server.retrieve(req)
    print(f"[OK] Saved to {output_path}")
    return output_path

def download_s2s_data_hindcast(
    server, init_date, hdate, var=PARAM_TOTAL_PRCP, level=LEVTYPE,
    type_str="cf", number=None, steps=None
):
    """
    Download ECMWF S2S reforecast/hindcast for one hdate (matching calendar day),
    given initialization matching the real-time forecast.
    - Hindcast requests are single hdate only per request.
    """
    output_path = prepare_api_output_filename(
        var, level, type_str, init_date, number, is_hindcast=True, hdate=hdate
    )
    if os.path.exists(output_path):
        print(f"[SKIP] {output_path} already exists.")
        return output_path
    print(f" --> Downloading hindcast: {type_str}, init-date={init_date}, hindcast-date={hdate}, member={number}")
    req = {
        "class": CLASS,
        "dataset": DATASET,
        "date": init_date,
        "expver": EXPVER,
        "levtype": level,
        "model": MODEL,
        "origin": ORIGIN,
        "param": var,
        "step": steps,
        "stream": "enfh",
        "time": "00:00:00",
        "type": type_str,
        "hdate": hdate,
        "target": output_path
    }
    if type_str == "pf":
        req["number"] = number
    server.retrieve(req)
    print(f"[OK] Saved to {output_path}")
    return output_path

# ------------- MAIN ROUTINE --------------------------------------------------------------

if __name__ == "__main__":
    # Prepare ECMWF API server object
    server = ECMWFDataServer()

    # Define the target evaluation period: Week 1 of July 2024
    TARGET_PERIOD_START = datetime.date(2024, 7, 1)

    # -- 1. Find the latest available forecast initialization before July 1, 2024
    forecast_init, valid_week_start, valid_week_end = find_most_recent_forecast_init(TARGET_PERIOD_START)
    # For documentation
    print(f"Selected ECMWF init date: {forecast_init} for target week: {valid_week_start} to {valid_week_end}")

    # -- 2. Determine forecast step values for the required week
    steps_str = get_ecmwf_s2s_steps(forecast_init, valid_week_start, valid_week_end)
    print(f"Forecast steps (hours): {steps_str}")

    # -- 3. Download real-time forecast (all available ensembles: control and select pf members)
    # Download CF (control)
    download_s2s_data_forecast(
        server, forecast_init, type_str="cf", number=None, steps=steps_str
    )
    # Download PF (perturbed), a subset of members for demo (extend as needed)
    for pf_number in PERTURBED_NUMBERS:
        download_s2s_data_forecast(
            server, forecast_init, type_str="pf", number=pf_number, steps=steps_str
        )
    print("Real-time forecast download complete.")

    # -- 4. Download hindcast/reforecast for the same initialization day-of-year, for past years 2005-2023
    hindcast_year_start = 2005
    hindcast_year_end = 2023
    hindcast_dates = generate_hindcast_dates(forecast_init, start_year=hindcast_year_start, end_year=hindcast_year_end)
    print(f"# Hindcast initialization dates: {hindcast_dates}")

    # Download hindcast for each year:
    for hdate in hindcast_dates:
        # Download control (cf)
        download_s2s_data_hindcast(
            server, forecast_init, hdate, type_str="cf", number=None, steps=steps_str
        )
        # Download selected PF members
        for pf_number in PERTURBED_NUMBERS:
            download_s2s_data_hindcast(
                server, forecast_init, hdate, type_str="pf", number=pf_number, steps=steps_str
            )
    print("Reforecast/hindcast download complete.")

    # -- 5. Write/update README.md documenting all downloads
    readme_path = "README.md"
    with open(readme_path, "a", encoding="utf-8") as f:
        f.write("\n\n# ECMWF S2S Total Precipitation Downloaded Files\n")
        f.write(f"**Data directory:** {os.path.abspath(DATA_DIR)}\n\n")
        f.write("## Directory Structure and Data Files\n\n")
        # List all created files
        all_files = sorted(os.listdir(DATA_DIR))
        for fname in all_files:
            desc = ""
            if "forecast" in fname and "hindcast" not in fname:
                desc = "Realtime forecast; " + ("control" if "_cf_" in fname else "perturbed ensemble")
            elif "hindcast" in fname:
                desc = "Historical hindcast/reforecast; " + ("control" if "_cf_" in fname else "perturbed ensemble")
            else:
                desc = ""
            f.write(f"- `{os.path.join(DATA_DIR, fname)}`\n")
            f.write(f"    - {desc}\n")
        f.write("\n## Variable and Parameter Descriptions\n")
        f.write(" - Total precipitation (surface), ECMWF param code: 228228; units: mm\n")
        f.write("\n## Target period:\n")
        f.write(f" - Week 1 of July 2024 (2024-07-01 to 2024-07-07)\n")
        f.write(" - Reforecast years: 2005-2023; All files named with forecast/hindcast date, member, type.\n")
        f.write(" - All files are in GRIB format.\n\n")
        f.write("**NOTE:** Files may be large. Data is required for generating calibrated probabilities and forecast verification for the main analysis task.\n")

    print(f"README.md updated with downloaded data information.")
