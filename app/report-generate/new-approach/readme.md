# Climate Report Generation Pipeline (New Approach)

This directory contains the modular, agent-based Python code for planning, generating, executing, and validating climate data analysis workflows. The system is designed for extensibility, clarity, and robust automation.

## Key Python Files

### 1. `generate_plan.py`
- **Purpose:** Generates a stepwise plan for a user-specified climate analysis task using an LLM.
- **How it works:**
  - Reads a task description from a file.
  - Uses the `Planner` agent (see `agents.py`) to generate contextual questions and a detailed plan.
  - Saves the plan and task to the output directory.
- **Usage:**
  ```sh
  python generate_plan.py --task_file <task_description.txt> [--output_dir <output_dir>]
  ```

### 2. `execute_plan.py`
- **Purpose:** Incrementally generates, executes, and validates Python code for each subtask in the plan.
- **How it works:**
  - Reads the generated plan and task.
  - For each subtask, generates code using an LLM, executes it, and validates the results.
  - Handles retries and error correction if code execution fails.
  - Updates persistent memory and logs for reproducibility and debugging.
- **Usage:**
  ```sh
  python execute_plan.py --task_dir <output_dir> [--start_from N] [--resume]
  ```

### 3. `plan_utils.py`
- **Purpose:** Provides utility functions for LLM interaction, file I/O, plan extraction, memory management, and code execution.
- **Key functions:**
  - `load_openai_client`, `log_llm_interaction`, `generate_questions`, `generate_plan`, `extract_plan`, `read_memory`, `write_memory`, `update_memory`, `extract_subtasks`, `save_code_file`, `run_python_code`.
- **Note:** Agent classes are not defined here; see `agents.py`.

### 4. `agents.py`
- **Purpose:** Defines the `Planner` agent class for planning-related LLM interactions.
- **Note:** Execution and validation agents are not included here (see `execute_plan.py`).

### 5. `tools.py`
- **Purpose:** Provides stubs and examples for tool functions (e.g., data download, plotting, summarization, NetCDF validation) that can be called by generated code or agents.
- **How to extend:**
  - Implement real data download logic, add more scientific tools as needed for your workflow.

---

## Directory Structure
- `tasks/` — Output directories for each planned task.
- `code/` — Generated and executed Python scripts for each subtask.
- `logs/` — LLM interaction and validation logs.
- `memory.json` — Persistent memory for subtask results and state.

## Workflow
1. **Plan Generation:** Use `generate_plan.py` to create a plan for your task.
2. **Execution:** Use `execute_plan.py` to run each subtask, generate code, and validate results.
3. **Extend:** Add new tools to `tools.py` or new agent logic as your workflow evolves.

---

## Requirements
- Python 3.8+
- OpenAI Python SDK
- (Optional) ecmwf-api-client, pandas, matplotlib, xarray, etc. for scientific tasks

---

For more details, see docstrings in each file or contact the project maintainer.
