# Agents Directory

This directory contains modular agent classes and utilities for the climate forecasting/reporting system. Each agent is responsible for a specific aspect of the workflow, and all agents share a consistent interface and robust error handling. Below is a description of each file and usage examples:

---

## base.py

Defines the `BaseAgent` class, which provides a common interface and shared functionality for all agent classes. All other agents inherit from this base class to ensure consistency and reusability.

---

## planning.py

Implements the `PlanningAgent`, responsible for decomposing the main user task into actionable subtasks. It uses LLM-driven logic to generate a structured plan, ensuring that each subtask is well-defined and context-aware.

**Usage:**

```python
from agents.planning import PlanningAgent
agent = PlanningAgent(llm=your_llm_instance)
plan = agent.run(user_task="Forecast AR activity for California in week 3")
print(plan)
```

---

## programming.py

Implements the `LLMProgrammingAgent`, which generates Python code for analysis or processing subtasks. It leverages LLMs to produce modular, well-documented scripts, manages code context/history, and supports debug-driven code regeneration. It also updates a code-level README with descriptions of generated scripts.

**Usage:**

```python
from agents.programming import LLMProgrammingAgent
agent = LLMProgrammingAgent(llm=your_llm_instance)
code = agent.run(subtask="Download and preprocess ECMWF data", context=plan)
print(code)
```

---

## ecmwf_download.py

Implements the `ECMWFDownloadAgent`, which handles robust, multi-step downloading of ECMWF climate data. This agent extracts required parameters, generates download scripts, and manages metadata, ensuring reliable and reproducible data acquisition workflows.

**Usage:**

```python
from agents.ecmwf_download import ECMWFDownloadAgent
agent = ECMWFDownloadAgent(llm=your_llm_instance)
download_script = agent.run(request="Download S2S IVT for California, March 2025")
print(download_script)
```

---

## utils.py

Contains shared utility functions used by multiple agents, such as directory tree generation, README summarization, and other helper routines that support agent operations.

**Usage:**

```python
from agents.utils import summarize_readme
summary = summarize_readme("path/to/readme.md")
print(summary)
```

---

## visualization.py

Implements the `LLMVisualizationAgent`, which generates Python code to create Markdown reports with requested plots/visualizations for a given subtask. It uses LLMs to analyze the main task, subtask, previous subtasks, relevant code, and data/README context, producing a script that outputs a Markdown report with embedded images.

**Usage:**

```python
from agents.visualization import LLMVisualizationAgent
agent = LLMVisualizationAgent(llm=your_llm_instance)
code = agent.run(
    main_task="Forecast AR activity for California in week 3",
    subtask="Visualize IVT anomalies for California",
    previous_subtasks=["Download S2S IVT data", "Preprocess IVT data"],
    relevant_codes=["path/to/download_script.py", "path/to/preprocess_script.py"],
    output_dir="/path/to/output"
)
print(code)
```

---

## orchestrating.py

Implements the `OrchestratingAgent`, which coordinates the entire workflow to achieve a main scientific task. It creates a unique experiment folder, tracks all context in context.json, uses the PlanningAgent to generate subtasks, calls the appropriate agent for each subtask, runs generated code with error handling and retrials, and assembles the final multimodal report as report.md.

## deep_agent/

`new-approach/deep_agent/` contains `DeepOrchestratingAgent`, a deep-agent based orchestrator (LangGraph Deep Agents) that runs an experimental pipeline while keeping the same output structure under `new-approach/experiments/` (run via `deep_main.py`).

**Usage:**

```python
from agents.orchestrating import OrchestratingAgent
agent = OrchestratingAgent(llm=your_llm_instance)
report_path = agent.run(main_task="Forecast AR activity for California in week 3")
print(f"Final report generated at: {report_path}")
```

---

## **init**.py

Marks the directory as a Python package and may optionally expose agent classes for easier imports.

---

## System Testing and Troubleshooting

To test the full agent system with example tasks, use the provided test script:

**Usage:**

```bash
python test_agents_system.py
```

This will run the orchestrating agent on all example tasks in `prompts/*.txt` and print the location of each generated report.

**Troubleshooting:**

- If you encounter JSON decode errors in the planning agent, check the printed error trace for details. The system will print the problematic LLM output to help you debug prompt or model issues.
- If a generated code block fails to execute, the orchestrating agent will retry up to the configured maximum and log the error trace in `context.json`.
- For debugging LLM output or agent logic, inspect the `context.json` file in each experiment folder for a full record of subtasks, code, and results.

## Example Tasks

Example main tasks for testing can be found in the `prompts/` directory. Each `.txt` file contains a sample scientific task for the agent system to process end-to-end.

---

Each agent is designed to be robust, modular, and context-aware, supporting the overall goal of automated, LLM-driven climate forecasting and reporting.
