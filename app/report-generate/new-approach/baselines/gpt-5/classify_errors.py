# Script to classify errors in aggregated_error.json into categories
# Each task is assigned to a single category (first match in order)
# Warnings/Deprecations are ignored as categories
import json
import os
import re

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
AGGREGATED_FILE = os.path.join(RESULTS_DIR, 'aggregated_error.json')
CLASSIFIED_FILE = os.path.join(RESULTS_DIR, 'classified_errors.json')

# Define error categories and their matching patterns (ordered by priority)
CATEGORIES = [
    ("Syntax/Indentation Error", [
        r"IndentationError", r"SyntaxError"
    ]),
    ("Module/Import Error", [
        r"ModuleNotFoundError", r"ImportError"
    ]),
    ("Data/Array Shape or Key Error", [
        r"ValueError", r"KeyError", r"boolean index did not match indexed array", r"No variable named", r"not a valid dimension or coordinate"
    ]),
    ("Pandas/Datetime/Type Error", [
        r"TypeError", r"can't subtract offset-naive and offset-aware datetimes", r"object has no attribute 'date'"
    ]),
    ("Timeout Error", [
        r"Execution timed out"
    ]),
    ("Data/NetCDF/ERA5 Processing Error", [
        r"Failed to merge", r"Failed to subset", r"Failed to select", r"Merged ERA5 dataset has no time steps", r"No valid tracks could be parsed", r"No simulated track matched", r"No stitched track matched", r"No data available to process", r"FATAL: ", r"ERROR: ERA5 download failed"
    ]),
    ("Plotting/Matplotlib Error", [
        r"matplotlib", r"axhline", r"transform' is not allowed as a keyword"
    ]),
    ("Miscellaneous", [
        r"Fatal: Unhandled exception", r"FATAL: An unexpected error occurred", r"single positional indexer is out-of-bounds", r"UserWarning"
    ]),
]

def classify_error(stderr):
    for category, patterns in CATEGORIES:
        for pat in patterns:
            if re.search(pat, stderr, re.IGNORECASE):
                return category
    # If empty or not matched, assign Miscellaneous
    if not stderr.strip():
        return "Miscellaneous"
    return "Miscellaneous"

with open(AGGREGATED_FILE, 'r', encoding='utf-8') as f:
    error_map = json.load(f)

classified = {}
for task, stderr in error_map.items():
    category = classify_error(stderr)
    classified[task] = category

with open(CLASSIFIED_FILE, 'w', encoding='utf-8') as f:
    json.dump(classified, f, indent=2, ensure_ascii=False)

print(f'Classified errors written to {CLASSIFIED_FILE}')
