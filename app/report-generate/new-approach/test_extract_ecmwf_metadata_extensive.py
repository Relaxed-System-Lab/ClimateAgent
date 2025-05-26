import os
import sys
import traceback
from extract_ecmwf_metadata import (
    extract_available_levels_for_param,
    extract_model_version_dates,
    extract_reforecast_metadata_for_model_version,
    extract_realtime_metadata_for_model_version,
    get_param_type,
    PARAMS
)

def print_section(title):
    print("\n" + "="*40)
    print(title)
    print("="*40)

def test_pressure_level(origin, param, type_):
    print_section(f"Testing pressure-level param {param} ({PARAMS['pressure_level'][param]})")
    outdir = "test_outputs"
    os.makedirs(outdir, exist_ok=True)
    try:
        # 1. Extract available levels
        levels = extract_available_levels_for_param(origin, param, type_)
        print(f"Available levels: {levels}")
        # Save levels
        with open(os.path.join(outdir, f"levels_{param}.json"), "w") as f:
            import json
            json.dump(levels, f, indent=2)
        # 2. Extract model version dates
        model_versions = extract_model_version_dates(origin, param, type_, level=levels[0])
        print(f"Model version dates: {model_versions}")
        with open(os.path.join(outdir, f"model_versions_{param}.json"), "w") as f:
            json.dump(model_versions, f, indent=2)
        # 3. For each model version, extract reforecast and real-time metadata
        for mv in model_versions:
            # Reforecast
            try:
                reforecast_meta = extract_reforecast_metadata_for_model_version(
                    origin, param, type_, level=levels[0], model_version_date=mv,
                    outpath=os.path.join(outdir, f"reforecast_{param}_{mv}.json")
                )
                print(f"Reforecast metadata for {mv}: {reforecast_meta}")
            except Exception as e:
                print(f"[ERROR] Reforecast metadata extraction failed for {mv}: {e}")
                traceback.print_exc()
            # Real-time
            try:
                realtime_meta = extract_realtime_metadata_for_model_version(
                    origin, param, type_, level=levels[0], model_version_date=mv,
                    outpath=os.path.join(outdir, f"realtime_{param}_{mv}.json")
                )
                print(f"Real-time metadata for {mv}: {realtime_meta}")
            except Exception as e:
                print(f"[ERROR] Real-time metadata extraction failed for {mv}: {e}")
                traceback.print_exc()
    except Exception as e:
        print(f"[ERROR] test_pressure_level failed: {e}")
        traceback.print_exc()

def test_surface_or_daily(param_type, origin, param, type_):
    print_section(f"Testing {param_type} param {param} ({PARAMS[param_type][param]})")
    outdir = "test_outputs"
    os.makedirs(outdir, exist_ok=True)
    try:
        # 1. Extract model version dates
        model_versions = extract_model_version_dates(origin, param, type_)
        print(f"Model version dates: {model_versions}")
        with open(os.path.join(outdir, f"model_versions_{param}.json"), "w") as f:
            import json
            json.dump(model_versions, f, indent=2)
        # 2. For each model version, extract reforecast and real-time metadata
        for mv in model_versions:
            # Reforecast
            try:
                reforecast_meta = extract_reforecast_metadata_for_model_version(
                    origin, param, type_, model_version_date=mv,
                    outpath=os.path.join(outdir, f"reforecast_{param}_{mv}.json")
                )
                print(f"Reforecast metadata for {mv}: {reforecast_meta}")
            except Exception as e:
                print(f"[ERROR] Reforecast metadata extraction failed for {mv}: {e}")
                traceback.print_exc()
            # Real-time
            try:
                realtime_meta = extract_realtime_metadata_for_model_version(
                    origin, param, type_, model_version_date=mv,
                    outpath=os.path.join(outdir, f"realtime_{param}_{mv}.json")
                )
                print(f"Real-time metadata for {mv}: {realtime_meta}")
            except Exception as e:
                print(f"[ERROR] Real-time metadata extraction failed for {mv}: {e}")
                traceback.print_exc()
    except Exception as e:
        print(f"[ERROR] test_surface_or_daily failed: {e}")
        traceback.print_exc()

def test_pressure_level_reforecast(origin, param, type_):
    print_section(f"Testing pressure-level param {param} ({PARAMS['pressure_level'][param]}) [reforecast, limited]")
    outdir = "test_outputs"
    os.makedirs(outdir, exist_ok=True)
    try:
        levels = extract_available_levels_for_param(origin, param, type_)
        print(f"Available levels: {levels}")
        with open(os.path.join(outdir, f"levels_{param}.json"), "w") as f:
            import json
            json.dump(levels, f, indent=2)
        model_versions = extract_model_version_dates(origin, param, type_, level=levels[0])
        print(f"Model version dates: {model_versions}")
        with open(os.path.join(outdir, f"model_versions_{param}.json"), "w") as f:
            json.dump(model_versions, f, indent=2)
        for mv in model_versions[:2]:  # Only first two model versions
            try:
                reforecast_meta = extract_reforecast_metadata_for_model_version(
                    origin, param, type_, level=levels[0], model_version_date=mv,
                    outpath=os.path.join(outdir, f"reforecast_{param}_{mv}.json")
                )
                print(f"Reforecast metadata for {mv}: {reforecast_meta}")
            except Exception as e:
                print(f"[ERROR] Reforecast metadata extraction failed for {mv}: {e}")
                traceback.print_exc()
    except Exception as e:
        print(f"[ERROR] test_pressure_level_reforecast failed: {e}")
        traceback.print_exc()

def test_surface_reforecast(param_type, origin, param, type_):
    print_section(f"Testing {param_type} param {param} ({PARAMS[param_type][param]}) [reforecast, limited]")
    outdir = "test_outputs"
    os.makedirs(outdir, exist_ok=True)
    try:
        model_versions = extract_model_version_dates(origin, param, type_)
        print(f"Model version dates: {model_versions}")
        with open(os.path.join(outdir, f"model_versions_{param}.json"), "w") as f:
            import json
            json.dump(model_versions, f, indent=2)
        for mv in model_versions[:2]:  # Only first two model versions
            try:
                reforecast_meta = extract_reforecast_metadata_for_model_version(
                    origin, param, type_, model_version_date=mv,
                    outpath=os.path.join(outdir, f"reforecast_{param}_{mv}.json")
                )
                print(f"Reforecast metadata for {mv}: {reforecast_meta}")
            except Exception as e:
                print(f"[ERROR] Reforecast metadata extraction failed for {mv}: {e}")
                traceback.print_exc()
    except Exception as e:
        print(f"[ERROR] test_surface_reforecast failed: {e}")
        traceback.print_exc()

def main():
    origin = 'ecmf'
    type_ = 'cf'
    # Test a couple of pressure-level params (e.g., 131, 132)
    for param in [131, 132]:
        test_pressure_level_reforecast(origin, param, type_)
    # Test a couple of surface params (e.g., 165, 166)
    for param in [165, 166]:
        test_surface_reforecast('surface', origin, param, type_)
    # You can add daily-averaged or other types similarly if needed

if __name__ == "__main__":
    main()
