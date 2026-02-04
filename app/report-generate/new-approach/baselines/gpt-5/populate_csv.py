#!/usr/bin/env python3
"""
Script to populate raw_details.csv with evaluation scores from evaluation_results.json files.

This script scans all task directories in the results folder, extracts evaluation scores,
and populates the raw_details.csv file with the corresponding values.
"""

import os
import json
import csv
import re
from pathlib import Path
from typing import Dict, Optional, List
import warnings


def extract_task_id(directory_name: str) -> str:
    """Extract task ID from directory name (e.g., 'AR_task1_20250824_074912' -> 'AR1')."""
    # Match pattern like 'AR_task1' or 'EP_task15' etc.
    match = re.match(r'([A-Z]+)_task(\d+)_', directory_name)
    if match:
        category = match.group(1)
        task_num = match.group(2)
        return f"{category}{task_num}"
    else:
        # Fallback for unexpected formats
        return directory_name.split('_')[0] + directory_name.split('_')[1].replace('task', '')


def load_evaluation_data(task_dir: Path) -> Optional[Dict]:
    """Load evaluation data from evaluation_results.json in task directory."""
    eval_file = task_dir / "evaluation_results.json"
    
    if not eval_file.exists():
        return None
    
    try:
        with open(eval_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Warning: Could not load {eval_file}: {e}")
        return None


def extract_scores(eval_data: Dict) -> Dict:
    """Extract all required scores from evaluation data."""
    scores = {
        'Readability': '',
        'Scientific Rigor': '',
        'Completeness': '',
        'Visual Quality': '',
        'Report Score': '',
        'correctness': '',
        'code_quality': '',
        'robustness': '',
        'completeness': '',
        'efficiency': '',
        'Code Score': ''
    }
    
    # Extract report quality scores
    if 'report_quality' in eval_data:
        report_quality = eval_data['report_quality']
        overall_report_score = report_quality.get('overall_score', 0)
        
        if overall_report_score == 0:
            # If report score is 0, set all report fields to 0
            scores['Readability'] = '0'
            scores['Scientific Rigor'] = '0'
            scores['Completeness'] = '0'
            scores['Visual Quality'] = '0'
            scores['Report Score'] = '0'
        else:
            # Extract detailed scores
            detailed_scores = report_quality.get('detailed_scores', {})
            scores['Readability'] = str(detailed_scores.get('readability', ''))
            scores['Scientific Rigor'] = str(detailed_scores.get('scientific_rigor', ''))
            scores['Completeness'] = str(detailed_scores.get('completeness', ''))
            scores['Visual Quality'] = str(detailed_scores.get('visual_quality', ''))
            
            # Calculate Report Score as average of 1-4
            report_values = [
                detailed_scores.get('readability', 0),
                detailed_scores.get('scientific_rigor', 0),
                detailed_scores.get('completeness', 0),
                detailed_scores.get('visual_quality', 0)
            ]
            # Filter out any non-numeric values
            numeric_values = [v for v in report_values if isinstance(v, (int, float)) and v > 0]
            if numeric_values:
                scores['Report Score'] = str(round(sum(numeric_values) / len(numeric_values), 1))
            else:
                scores['Report Score'] = '0'
    
    # Extract code quality scores
    if 'code_quality' in eval_data:
        code_quality = eval_data['code_quality']
        overall_code_score = code_quality.get('overall_score', 0)
        
        if overall_code_score == 0:
            # This would be weird, raise warning
            warnings.warn(f"Code score is 0 for task, this is unusual!")
            scores['correctness'] = '0'
            scores['code_quality'] = '0'
            scores['robustness'] = '0'
            scores['completeness'] = '0'
            scores['efficiency'] = '0'
            scores['Code Score'] = '0'
        else:
            # Extract detailed scores
            detailed_scores = code_quality.get('detailed_scores', {})
            scores['correctness'] = str(detailed_scores.get('correctness', ''))
            scores['code_quality'] = str(detailed_scores.get('code_quality', ''))
            scores['robustness'] = str(detailed_scores.get('robustness', ''))
            scores['completeness'] = str(detailed_scores.get('completeness', ''))
            scores['efficiency'] = str(detailed_scores.get('efficiency', ''))
            
            # Calculate Code Score as average of 6-10
            code_values = [
                detailed_scores.get('correctness', 0),
                detailed_scores.get('code_quality', 0),
                detailed_scores.get('robustness', 0),
                detailed_scores.get('completeness', 0),
                detailed_scores.get('efficiency', 0)
            ]
            # Filter out any non-numeric values
            numeric_values = [v for v in code_values if isinstance(v, (int, float)) and v > 0]
            if numeric_values:
                scores['Code Score'] = str(round(sum(numeric_values) / len(numeric_values), 1))
            else:
                scores['Code Score'] = '0'
    
    return scores


def find_latest_task_dir(results_dir: Path, task_id: str) -> Optional[Path]:
    """Find the latest directory for a given task ID (in case of multiple runs)."""
    # Look for directories matching the pattern
    pattern = f"{task_id.replace(task_id[-1], '')}_task{task_id[-1]}_*"  # e.g., AR_task1_*
    
    matching_dirs = []
    for dir_path in results_dir.iterdir():
        if dir_path.is_dir():
            extracted_id = extract_task_id(dir_path.name)
            if extracted_id == task_id:
                matching_dirs.append(dir_path)
    
    if not matching_dirs:
        return None
    
    # Return the most recent one (based on timestamp in directory name)
    return sorted(matching_dirs, key=lambda x: x.name)[-1]


def populate_csv(csv_file: Path, results_dir: Path):
    """Populate the CSV file with evaluation scores."""
    # Read existing CSV
    rows = []
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)
    
    print(f"Found {len(rows)} tasks in CSV file")
    
    # Process each row
    updated_count = 0
    missing_count = 0
    
    for row in rows:
        task_id = row['Task ID']
        category = row['Category']
        
        print(f"\nProcessing {task_id} ({category})...")
        
        # Find the latest task directory
        task_dir = find_latest_task_dir(results_dir, task_id)
        
        if not task_dir:
            print(f"  Warning: No directory found for {task_id}")
            missing_count += 1
            continue
        
        print(f"  Found directory: {task_dir.name}")
        
        # Load evaluation data
        eval_data = load_evaluation_data(task_dir)
        
        if not eval_data:
            print(f"  Warning: No evaluation_results.json found for {task_id}")
            missing_count += 1
            continue
        
        # Extract scores
        scores = extract_scores(eval_data)
        
        # Update row with scores
        for field, value in scores.items():
            if value != '':  # Only update if we have a value
                row[field] = value
        
        print(f"  Updated scores: Report={scores['Report Score']}, Code={scores['Code Score']}")
        updated_count += 1
    
    # Write updated CSV
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        if fieldnames:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    
    print(f"\n{'='*60}")
    print("CSV POPULATION SUMMARY")
    print(f"{'='*60}")
    print(f"Total tasks in CSV: {len(rows)}")
    print(f"Successfully updated: {updated_count}")
    print(f"Missing evaluations: {missing_count}")
    print(f"Success rate: {100*updated_count/len(rows):.1f}%")
    print(f"\nUpdated CSV saved to: {csv_file}")


def main():
    # Set up paths
    script_dir = Path(__file__).parent
    results_dir = script_dir / "results"
    csv_file = script_dir / "results" / "raw_details.csv"
    
    if not csv_file.exists():
        print(f"Error: CSV file not found at {csv_file}")
        return
    
    if not results_dir.exists():
        print(f"Error: Results directory not found at {results_dir}")
        return
    
    print("GPT-5 Baseline CSV Population Script")
    print("=" * 50)
    print(f"CSV file: {csv_file}")
    print(f"Results directory: {results_dir}")
    
    # Ask for confirmation
    print(f"\nDo you want to populate the CSV with evaluation scores? (y/N): ", end="")
    response = input().strip().lower()
    
    if response not in ['y', 'yes']:
        print("Operation cancelled.")
        return
    
    # Populate CSV
    populate_csv(csv_file, results_dir)


if __name__ == "__main__":
    main()
