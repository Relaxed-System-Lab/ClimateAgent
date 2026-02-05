# Evaluation Scripts: Workflow and Usage

This project provides a set of evaluation scripts to assess the quality of system-generated reports and code. The evaluation workflow is modular and supports both single-task and batch evaluation, as well as comparison with baseline systems. Below is an overview of the main evaluation scripts and their flow:

## 1. Evaluation Workflow Overview

1. **Our system generates experiment results** (reports, code, etc.) in the `experiments/` directory.
2. **Evaluation scripts** process these results to compute quality metrics (readability, scientific rigor, completeness, visual quality, code quality, etc.).
3. **Batch scripts** aggregate results across multiple tasks and output summary statistics and CSVs.
4. **Comparison scripts** compare system results to a baseline (e.g., GPT-5, Copilot) and generate visualizations and reports.

## 2. Main Evaluation Scripts

### `evaluate_system.py`
- **Purpose:** Core evaluation engine. Evaluates both code and report quality for a single task or a batch of tasks.
- **Usage:**
	- cd: `cd app/report-generate/new-approach/eval_scripts`
	- Single task: `python evaluate_system.py --task_dir experiments/task_XYZ`
	- Batch: `python evaluate_system.py --task_dirs experiments/task_1 experiments/task_2 ...`
- **Outputs:** JSON and summary text files with detailed scores and metrics.

### `batch_evaluate_system.py`
- **Purpose:** Automates batch evaluation of all (or filtered) experiment tasks.
- **Usage:**
	- `python batch_evaluate_system.py --experiments_dir experiments --output_file system_batch_evaluation.json --summary_file system_batch_summary.txt`
- **Flow:**
	1. Finds all relevant experiment task directories.
	2. Calls `evaluate_system.py` for each task.
	3. Aggregates results and writes summary files.

### `aggregate_report_scores.py`
- **Purpose:** Aggregates report evaluation scores from all `evaluation_results.json` files into a single CSV for analysis.
- **Usage:**
	- `python aggregate_report_scores.py --root experiments --output report_scores.csv`
- **Flow:**
	1. Recursively finds all `evaluation_results.json` files.
	2. Extracts key metrics and writes a summary CSV.

### `evaluate_from_pairs.py`
- **Purpose:** Evaluates a set of tasks defined in an `evaluation_pair.json` file (system vs. golden/reference answers).
- **Usage:**
	- `python evaluate_from_pairs.py --pairs evaluation_pair.json --output_file results.json --summary_file summary.txt`
- **Flow:**
	1. Loads pairs of system and reference answers.
	2. Locates corresponding experiment directories.
	3. Runs evaluation for each pair and summarizes results.

### `evaluate_reports.py`
- **Purpose:** Compares system-generated and golden reports (Markdown) for each pair, using LLMs to score on multiple criteria.
- **Usage:**
	- `python evaluate_reports.py`
- **Flow:**
	1. Loads report pairs from `evaluation_pair.json`.
	2. Extracts text and images from both reports.
	3. Sends both to an LLM for scoring and justification.
	4. Outputs per-task results and summary statistics.

## 3. Typical Evaluation Flow

1. **Run experiments** to generate system outputs in `experiments/`.
2. **Evaluate results** using `evaluate_system.py` (single or batch) or `batch_evaluate_system.py`.
3. **Aggregate scores** with `aggregate_report_scores.py` for CSV analysis.
4. **(Optional) Evaluate from pairs** using `evaluate_from_pairs.py` for paired system/reference tasks.
5. **Review outputs**: JSON, summary text, and CSV files for reporting and publication.

