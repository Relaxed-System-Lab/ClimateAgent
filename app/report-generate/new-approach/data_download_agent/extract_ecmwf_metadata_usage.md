# ECMWF S2S Metadata Extraction Utilities

This module provides robust, fine-grained functions for extracting metadata from the ECMWF S2S (Subseasonal to Seasonal) forecast web interface using Selenium. It is designed to automate the process of discovering available parameters, levels, model version dates, and other options for both reforecast and real-time datasets.

## General Flow

1. **Parameter Type Check**

   - Use the provided parameter code to determine its type: pressure level, surface, or daily-averaged.
   - If the parameter is a pressure level parameter, you must first extract the available levels for that parameter.

2. **Level Extraction (for pressure-level params)**

   - Use `extract_available_levels_for_param(origin, param_code, type_, mode)` to get all available levels for a pressure-level parameter.
   - `mode` can be `'real_time'` or `'reforecasts'`.

3. **Metadata Extraction**

   - For reforecast data, use `extract_reforecast_metadata_for_model_version` with the correct (param, level) pair (for pressure-level) or just param (for others). You must also provide a model version date (see below).
   - For real-time data, use `extract_realtime_metadata_for_model_version` with the correct (param, level) pair or just param.

4. **Model Version Dates (for reforecast)**

   - Use `extract_model_version_dates(origin, param_code, type_, level)` to get available model version dates for a given parameter (and level, if pressure-level).

5. **Input Validation**
   - The functions will raise errors if you provide a level for a non-pressure-level parameter, or omit a level for a pressure-level parameter.

## Main Functions

- `extract_available_levels_for_param(origin, param_code, type_, mode='reforecasts')`
  - Returns a list of available levels for a pressure-level parameter.
- `extract_model_version_dates(origin, param_code, type_, level=None)`
  - Returns a list of model version dates for a parameter (and level, if needed).
- `extract_reforecast_metadata_for_model_version(origin, param_code, type_, model_version_date, level=None, outpath=None)`
  - Extracts all available metadata fields for a reforecast dataset. Saves to `outpath` if provided.
- `extract_realtime_metadata_for_model_version(origin, param_code, type_, level=None, outpath=None)`
  - Extracts all available metadata fields for a real-time dataset. Saves to `outpath` if provided.

## Example Usage

```python
# For a pressure-level parameter:
levels = extract_available_levels_for_param('ecmf', 130, 'cf', mode='reforecasts')
model_dates = extract_model_version_dates('ecmf', 130, 'cf', level=levels[0])
meta = extract_reforecast_metadata_for_model_version('ecmf', 130, 'cf', model_dates[0], level=levels[0], outpath='meta.json')

# For a surface parameter:
meta = extract_realtime_metadata_for_model_version('ecmf', 165, 'cf', outpath='meta.json')
```

## Notes

- All functions use Selenium and require ChromeDriver installed and available in your PATH.
- The deprecated `extract_ecmwf_metadata` function is kept for reference but should not be used in new code.
- Input validation is enforced for parameter/level combinations.

## File Structure

- `extract_ecmwf_metadata.py`: Main module with all extraction functions.
- `extract_ecmwf_metadata_usage.md`: This usage and documentation file.

---

For further details, see the docstrings in the code or contact the maintainer.
