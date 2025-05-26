# ECMWF S2S Dataset Metadata Extractor

This tool extracts available options for each parameter of each model in the ECMWF S2S dataset (real time and reforecasts).

## Output Structure

- All metadata is saved as JSON files in the following structure:
  - `ecmwf-metadata/[origin_code]/[real_time|reforecasts]/[param_code].json`
- Each JSON file contains the available features for that parameter/model, such as:
  - For real time: available months, steps, (levels for pressure levels, ensemble numbers for perturbed forecasts)
  - For reforecasts: model version dates, hindcast dates, steps, (levels for potential temperature/pressure levels, ensemble numbers for perturbed forecasts)

## How to Use

1. Use the JSON files to programmatically check which options are available for a given parameter/model.
2. The JSON structure is self-explanatory, with keys for each feature (e.g., `months`, `steps`, `levels`, `ensemble_numbers`, etc.).
3. Example usage in Python:

```python
import json
with open('ecmwf-metadata/ecmf/real_time/179.json', 'r', encoding='utf-8') as f:
    metadata = json.load(f)
print(metadata)
```

## Notes

- The metadata is extracted by crawling the ECMWF S2S dataset web interface for each parameter and model.
- If you need to update the metadata, rerun the extraction script.
- For more details on parameter codes and model origins, see the ECMWF S2S documentation.
