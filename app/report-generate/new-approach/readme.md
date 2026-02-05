# Main Workflow: Generating Results from a Prompt

To run the full climate-report workflow and generate results (including code, data, and reports) from a user-defined prompt, use the main workflow script `main.py`.

## How to Run

1. **Prepare your prompt file**
	- Write your task description in a text file (e.g., `./prompts/ar/task1.txt`).

2. **Run the main workflow script:**

	```bash
    cd app/report-generate/new-approach
	python main.py --prompt ./baselines/prompts/SST/task1.txt
    python main.py --prompt ./baselines/prompts/DR/task1.txt
	```

	- This will start the OrchestratingAgent, which will plan, generate code, download data, analyze, and produce a final report for the given task.
	- By default, the workflow starts from the first subtask. To resume from a specific subtask or an existing task directory, use:

	```bash
	python main.py --prompt ./baselines/prompts/SST/task1.txt --start_from_idx 2 --task_dir ./experiments/task_AR_1
	```
	- `--start_from_idx`: (optional) Subtask index to start from (default: 0)
	- `--task_dir`: (optional) Resume from an existing task directory

3. **Output**
	- The script will print the path to the final generated report (if successful).
	- All intermediate files, logs, and outputs will be saved in a new or specified task directory under `experiments/`.

## Reference Answers: `experiments_reference`

The `experiments_reference` directory contains the golden answers for each evaluation task. For every task (e.g., `task_AR_1`, `task_TC_5`), you will find a `report.md` file (and, if applicable, relevant figures) that represent the reference solution or expected output for that task. These can be used for benchmarking, evaluation, or comparison with generated reports.
---

