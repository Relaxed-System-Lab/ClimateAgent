# ------------------------------------------------------------------------------------------
# Script for Specifying Target Information for ECMWF S2S Total Precipitation Analysis
#
# Main Objective:
#   Calculate the probability of more than 20 mm total precipitation in week 1 of July, 2024
#   over South Korea using ECMWF S2S forecasts.
#
# This script defines and prints all key inputs and metadata needed for subsequent steps:
#   - Target variable(s)
#   - Level type
#   - Data source
#   - Temporal period
#   - Geographic domain
#
# All values should be verified before proceeding to data requests or downstream processing.
#
# ------------------------------------------------------------------------------------------

import datetime

def get_target_specification():
    """
    Returns a dictionary with all required target specification fields for
    ECMWF S2S total precipitation forecasts over South Korea for Week 1 of July 2024.
    """
    # Define target variable details
    target_variable = {
        'long_name': 'Total precipitation',
        'ecmwf_param_code': '228228',
        'units': 'mm',
        'available_param_codes': {
            'ECMWF S2S total precipitation': '228228'
        }
    }
    
    # Level type (surface)
    level_type = 'surface'
    levtype_ecmwf = 'sfc'   # value needed for API requests

    # Model/Source
    model_source = {
        'model_name': 'ECMWF S2S',
        'origin_code': 'ecmf',      # ecmf = ECMWF
        'product': 'S2S'
    }

    # Target spatial domain (South Korea bounding box)
    spatial_domain = {
        'name': 'South Korea',
        'latitude_min': 33.0,
        'latitude_max': 39.0,
        'longitude_min': 124.0,
        'longitude_max': 132.0,
        'description': 'Approximate bounding box covering South Korea region'
    }

    # Target period
    target_period = {
        'description': 'Week 1 of July 2024',
        'start_date': datetime.date(2024, 7, 1),
        'end_date': datetime.date(2024, 7, 7)
    }

    # Return full specification dictionary
    spec = {
        'variable': target_variable,
        'level_type': level_type,
        'levtype_ecmwf': levtype_ecmwf,
        'model_source': model_source,
        'spatial_domain': spatial_domain,
        'target_period': target_period
    }
    return spec

def print_target_specification(spec):
    """
    Prints the target specification dictionary for user reference.
    """
    print("# ---- ECMWF S2S Target Specification ----")
    print("Target Variable      :", spec['variable']['long_name'])
    print("  ECMWF Param Code   :", spec['variable']['ecmwf_param_code'])
    print("  Units              :", spec['variable']['units'])
    print("Level Type           :", spec['level_type'])
    print("  levtype (API)      :", spec['levtype_ecmwf'])
    print("Source Model         :", spec['model_source']['model_name'], f"(Origin: {spec['model_source']['origin_code']})")
    print("Spatial Domain       :", spec['spatial_domain']['name'])
    print("  Lat: {0}-{1}°N, Lon: {2}-{3}°E".format(
        spec['spatial_domain']['latitude_min'],
        spec['spatial_domain']['latitude_max'],
        spec['spatial_domain']['longitude_min'],
        spec['spatial_domain']['longitude_max']
    ))
    print("Period               :", spec['target_period']['description'])
    print("  Start date         :", spec['target_period']['start_date'])
    print("  End date           :", spec['target_period']['end_date'])
    print("\n# ---- End of Target Specification ----\n")

if __name__ == "__main__":
    # Retrieve and print the specification details
    target_spec = get_target_specification()
    print_target_specification(target_spec)
