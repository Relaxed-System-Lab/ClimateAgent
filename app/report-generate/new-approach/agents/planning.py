"""
PlanningAgent: Decomposes high-level tasks into subtasks and assigns agents.
"""
import os
import json
import re
import time
from dotenv import load_dotenv
import openai
from typing import List, Dict, Optional
from data_download_agent.extract_ecmwf_metadata import PARAMS
from .utils import format_available_params
from .base import BaseAgent
from .token_usage import chat_completions_create

AVAILABLE_PARAMS_TEXT = format_available_params(PARAMS)

# Load available CDS datasets for prompt context
CDS_DATASETS_PATH = os.path.join(os.path.dirname(__file__), 'cds_datasets.json')
with open(CDS_DATASETS_PATH, 'r', encoding='utf-8') as f:
    CDS_DATASETS = json.load(f)
CDS_DATASETS_TEXT = '\n'.join([f"- {d['dataset']} (URL: {d['url']})" for d in CDS_DATASETS])

class PlanningAgent(BaseAgent):
    # def __init__(self, client=None, model="o4-mini"):
    def __init__(self, client=None, model="gpt-5", token_usage_tracker=None):
        """
        Initialize the PlanningAgent.
        Args:
            client: Optional OpenAI client instance.
            model (str): OpenAI model name.
        """
        load_dotenv()
        self.model = model
        self.token_usage_tracker = token_usage_tracker
        if client is not None:
            self.client = client
        else:
            openai.api_key = os.getenv("OPENAI_API_KEY")
            self.client = openai

    def resolve_user_data_path(self, relative_path):
        base_dir = os.path.join(os.path.dirname(__file__), "..", "experiments")
        user_data_dir = os.path.join(base_dir, "user_provided_data")
        return os.path.abspath(os.path.join(user_data_dir, os.path.normpath(relative_path)))

    def generate_plan(self, task: str) -> List[Dict]:
        """
        Use LLM to decompose the task into subtasks, assigning each to the appropriate agent.
        Args:
            task (str): High-level user task description.
        Returns:
            List[Dict]: List of subtasks with agent assignments and descriptions.
        """
        prompt = f"""
You are a planning agent for a modular climate forecasting/reporting system. The system has four main agents:
- cdsapi_download_agent: downloads climate data only using the cdsapi library (for Copernicus Data Store datasets).
- data_download_agent: downloads climate data only using ecmwf-api-client library (IMPORTANT: for ECMWF S2S dataset only).
- programming_agent: processes, analyzes, and computes on climate data (but does not download data). It should generate plots/graphs that will be used in the final report.
- visualization_agent: generates the final report in Markdown format, including all requested plots, visualizations, and human-friendly interpretation. The final report generation should always be handled by the visualization_agent.

# FILE SYSTEM & DATA CONVENTIONS
- Only download agents may write files to 'data/'.
- Programming agents must write all outputs (processed data, intermediate results, analysis outputs, figures, etc.) to 'code_output/'.
- Visualization agents should read from 'code_output/'.
- All user-provided data must be referenced under '../user_provided_data/' (relative to the task root).

# CRITICAL: When generating subtasks, you MUST preserve as much detail as possible from the original user task prompt. For each subtask, explicitly include all relevant parameters, file paths, scientific logic, and requirements from the original prompt. Do not summarize or omit details. If the original prompt specifies variables, thresholds, file formats, coordinate conventions, or workflow steps, these MUST be included in the subtask description. The goal is for each subtask to be as actionable and unambiguous as possible for downstream agents.

# When generating subtasks, ensure that output paths for programming_agent subtasks are always under 'code_output/'. For download agents, always under 'data/'.

# PLANNING GUIDELINES
- Break down the main task into small, logical, and chronologically ordered steps.
- For each subtask, specify the agent, the action, and all required details (parameters, files, scientific logic, etc.).
- Be specific and unambiguous: name required data sources, variables, parameters, and outputs precisely.
- If a subtask involves generating a plot/graph, specify the type of plot and the data to be used.
- If a subtask is for the visualization_agent, make sure the description clearly states that it is for the final report and should include all required plots and interpretation.
- Only include agent types relevant to the task (do not include unused agent types).

Important note:
 1. The data_download_agent must download all necessary ECMWF S2S data using ecmwf-api-client before the programming agent can process it. The cdsapi_download_agent must download all necessary CDS data using cdsapi before the programming agent can process it. The programming agent must complete its tasks before the visualization agent can generate the final report.
 2. In a single subtask, the data_download_agent and cdsapi_download_agent can only download data from a **SINGLE** model version / initialization date.
 3. In a single subtask, the cdsapi_download_agent can only download data from a single dataset or request.
 4. It is not a must to use both cdsapi_download_agent and data_download_agent in a single task. If the task requires only one of them, use only that agent.

Available Copernicus Data Store (CDS) datasets for cdsapi_download_agent:
{CDS_DATASETS_TEXT}

Available datasets for data_download_agent:
 - Sub-seasonal to seasonal (S2S) prediction (forecasting 2-60 days ahead)

Note. For seasonal dataset (forecasting 60+ days ahead), prioritize the datasets for cdsapi_download_agent.

# For the data_download_agent (ecmwf-api-client), you MUST use only the parameters listed below. These are the ONLY parameters supported by the ecmwf-api-client. Do NOT use any other parameters or invent new ones. If a user requests a variable not in this list, you must explain it is not available.

Available parameters (with codes):
{AVAILABLE_PARAMS_TEXT}

Given the following user task, decompose the task into a sequence of subtasks. For each subtask, assign the appropriate agent (data_download_agent, cdsapi_download_agent, programming_agent, or visualization_agent), and provide a brief description. Output a JSON list of subtasks, each as an object with keys: subtask, agent, description. Only include agent types relevant to the task.

User task:
{task}

Output format:
[
  {{"subtask": "...", "agent": "data_download_agent", "description": "..."}},
  {{"subtask": "...", "agent": "cdsapi_download_agent", "description": "..."}},
  {{"subtask": "...", "agent": "programming_agent", "description": "..."}},
  {{"subtask": "...", "agent": "visualization_agent", "description": "..."}}  # Final report generation
]
"""
        # Save the prompt to the log folder for debugging
        debug_log_dir = os.path.join(os.getcwd(), 'log')
        os.makedirs(debug_log_dir, exist_ok=True)
        debug_log_path = os.path.join(debug_log_dir, f'planning_prompt_{int(time.time())}.txt')
        with open(debug_log_path, 'w', encoding='utf-8') as f:
            f.write(prompt)
        
        response = chat_completions_create(
            self.client,
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            token_usage_tracker=self.token_usage_tracker,
            token_usage_context={
                "agent": "planning_agent",
                "subtask_idx": 0,
                "attempt": 1,
                "stage": "generate_plan",
            },
        )
        content = response.choices[0].message.content
        match = re.search(r'\[.*\]', content, re.DOTALL)
        if match:
            try:
                plan = json.loads(match.group(0))
            except Exception as e:
                print(f"[PlanningAgent] JSON decode error (matched block): {e}\nContent: {match.group(0)}")
                plan = []
        else:
            plan = []
        # After generating plan, normalize any input_path fields
        for subtask in plan:
            if "input_path" in subtask:
                orig_path = subtask["input_path"]
                subtask["input_path"] = self.resolve_user_data_path(orig_path)
        return plan

    def run(self, task):
        try:
            plan = self.generate_plan(task)
            result = {
                "status": "ok",
                "code": None,
                "code_path": None,
                "outputs": [],
                "result": plan,
                "error": None,
                "traceback": None
            }
            return self.enforce_protocol(result)
        except Exception as e:
            import traceback as tb
            result = {
                "status": "error",
                "code": None,
                "code_path": None,
                "outputs": [],
                "result": None,
                "error": str(e),
                "traceback": tb.format_exc()
            }
            return self.enforce_protocol(result)
