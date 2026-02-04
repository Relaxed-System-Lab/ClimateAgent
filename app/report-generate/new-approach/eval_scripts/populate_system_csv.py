#!/usr/bin/env python3
"""
Script to populate raw_details.csv with evaluation scores from evaluation_results.json files
in the experiments directory.

This script scans all task directories in the experiments folder, extracts evaluation scores,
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
    """Extract task ID from directory name (e.g., 'task_AR_1' -> 'AR1')."""
    # Match pattern like 'task_AR_1' or 'task_EP_15' etc.
    match = re.match(r'task_([A-Z]+)_(\d+)', directory_name)
    if match:
        category = match.group(1)
        task_num = match.group(2)
        return f"{category}{task_num}"
    else:
        # Fallback for unexpected formats
        return directory_name.replace('task_', '').replace('_', '')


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
            
            # Use overall_score for Report Score
            scores['Report Score'] = str(overall_report_score)
    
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
            
            # Use overall_score for Code Score
            scores['Code Score'] = str(overall_code_score)
    
    return scores


def find_task_dir(experiments_dir: Path, task_id: str) -> Optional[Path]:
    """Find the task directory for a given task ID."""
    # Convert task_id like 'AR1' or 'AR10' to directory name like 'task_AR_1' or 'task_AR_10'
    # Use regex to properly split category and number
    match = re.match(r'([A-Z]+)(\d+)', task_id)
    if match:
        category = match.group(1)
        number = match.group(2)
        dir_name = f"task_{category}_{number}"
    else:
        # Handle edge cases
        return None
    
    task_dir = experiments_dir / dir_name
    
    if task_dir.exists() and task_dir.is_dir():
        return task_dir
    else:
        return None


def populate_csv(csv_file: Path, experiments_dir: Path):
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
        
        # Find the task directory
        task_dir = find_task_dir(experiments_dir, task_id)
        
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
    print("SYSTEM CSV POPULATION SUMMARY")
    print(f"{'='*60}")
    print(f"Total tasks in CSV: {len(rows)}")
    print(f"Successfully updated: {updated_count}")
    print(f"Missing evaluations: {missing_count}")
    print(f"Success rate: {100*updated_count/len(rows):.1f}%")
    print(f"\nUpdated CSV saved to: {csv_file}")


def main():
    # Set up paths
    script_dir = Path(__file__).parent
    experiments_dir = script_dir / "experiments"
    csv_file = experiments_dir / "raw_details.csv"
    
    if not csv_file.exists():
        print(f"Error: CSV file not found at {csv_file}")
        return
    
    if not experiments_dir.exists():
        print(f"Error: Experiments directory not found at {experiments_dir}")
        return
    
    print("System Evaluation CSV Population Script")
    print("=" * 50)
    print(f"CSV file: {csv_file}")
    print(f"Experiments directory: {experiments_dir}")
    
    # Ask for confirmation
    print(f"\nDo you want to populate the CSV with evaluation scores? (y/N): ", end="")
    response = input().strip().lower()
    
    if response not in ['y', 'yes']:
        print("Operation cancelled.")
        return
    
    # Populate CSV
    populate_csv(csv_file, experiments_dir)


if __name__ == "__main__":
    main()
