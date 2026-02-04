# This script aggregates stderr from failed GPT-5 task runs.
# Usage: python aggregate_errors.py
import os
import json

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
AGGREGATED_FILE = os.path.join(RESULTS_DIR, 'aggregated_error.json')

error_map = {}

for task_dir in os.listdir(RESULTS_DIR):
    task_path = os.path.join(RESULTS_DIR, task_dir)
    if not os.path.isdir(task_path):
        continue
    candidate_path = os.path.join(task_path, 'candidate_0', 'execution_results.json')
    if not os.path.isfile(candidate_path):
        continue
    try:
        with open(candidate_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not data.get('report_generated', False):
            error_map[task_dir] = data.get('stderr', '')
    except Exception as e:
        error_map[task_dir] = f'Error reading/parsing: {e}'

with open(AGGREGATED_FILE, 'w', encoding='utf-8') as f:
    json.dump(error_map, f, indent=2, ensure_ascii=False)

print(f'Aggregated errors written to {AGGREGATED_FILE}')
