# Script to count the number of tasks in each error category
import json
import os
from collections import Counter

RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
CLASSIFIED_FILE = os.path.join(RESULTS_DIR, 'classified_errors.json')
COUNTS_FILE = os.path.join(RESULTS_DIR, 'error_category_counts.json')

with open(CLASSIFIED_FILE, 'r', encoding='utf-8') as f:
    classified = json.load(f)

counter = Counter(classified.values())

with open(COUNTS_FILE, 'w', encoding='utf-8') as f:
    json.dump(counter, f, indent=2, ensure_ascii=False)

print(f'Error category counts written to {COUNTS_FILE}')
