"""
Test script for extract_realtime_metadata_for_model_version
Calls the function for mean sea level pressure (param 151) with type 'cf'.
"""
import sys
import os
import json

# Import the function from the correct path
sys.path.insert(0, os.path.dirname(__file__))
from data_download_agent.extract_ecmwf_metadata import extract_realtime_metadata_for_model_version

def main():
    origin_code = 'ecmf'  # ECMWF
    param_code = 151      # Mean sea level pressure
    type_ = 'cf'          # Control forecast
    outpath = 'test_metadata_mslp_cf.json'

    print(f"Extracting real-time metadata for param {param_code} (mean sea level pressure), type '{type_}'...")
    metadata = extract_realtime_metadata_for_model_version(origin_code, param_code, type_, outpath=outpath)
    print("Extraction complete. Metadata:")
    print(json.dumps(metadata, indent=2))
    if os.path.exists(outpath):
        print(f"\nSaved metadata to {outpath}")

if __name__ == "__main__":
    main()
