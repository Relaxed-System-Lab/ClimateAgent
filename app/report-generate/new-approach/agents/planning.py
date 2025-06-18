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

AVAILABLE_PARAMS_TEXT = format_available_params(PARAMS)

# Load available CDS datasets for prompt context
CDS_DATASETS_PATH = os.path.join(os.path.dirname(__file__), 'cds_datasets.json')
with open(CDS_DATASETS_PATH, 'r', encoding='utf-8') as f:
    CDS_DATASETS = json.load(f)
CDS_DATASETS_TEXT = '\n'.join([f"- {d['dataset']} (URL: {d['url']})" for d in CDS_DATASETS])

class PlanningAgent(BaseAgent):
    def __init__(self, client=None, model="o4-mini"):
        """
        Initialize the PlanningAgent.
        Args:
            client: Optional OpenAI client instance.
            model (str): OpenAI model name.
        """
        load_dotenv()
        self.model = model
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
- programming_agent: processes, analyzes, and computes on climate data (but does not download data). It can also generate intermediate plots/graphs as part of data analysis, but does not generate the final report.
- visualization_agent: generates the final report in Markdown format, including all requested plots, visualizations, and human-friendly interpretation. The final report generation should always be handled by the visualization_agent.

# IMPORTANT: All user-provided data (files or directories) must be referenced under the directory '../user_provided_data/' (relative to the task root). If the user specifies a file or directory, always assume it is located under '../user_provided_data/' and use the relative path from the task root. Do NOT use 'experiments/user_provided_data/'.
# IMPORTANT: All data downloaded by agents (data_download_agent, cdsapi_download_agent) must be saved in the 'data/' directory under the current task root (e.g., 'data/'). Do NOT save downloaded data in '../user_provided_data/' or any other directory.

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

# IMPORTANT: For the data_download_agent (ecmwf-api-client), you MUST use only the parameters listed below. These are the ONLY parameters supported by the ecmwf-api-client. Do NOT use any other parameters or invent new ones. If a user requests a variable not in this list, you must explain it is not available.

Available parameters (with codes):
{AVAILABLE_PARAMS_TEXT}

Guidelines for Writing Detailed, Agent-friendly Plans:
 1. Start With the Big Picture
  - Briefly state the goal of the task and its context (e.g., “Reproduce Figure 1 showing SST bias maps for two different seasons”).
  - Explain the scientific / technical purpose so the agent knows why the steps matter.
 2. Break Down the Task Into Small, Logical Steps
  - Divide the process into bite-sized actions (each step should be a single, manageable task).
  - Use chronological ordering—list steps in the order they should be performed.
 3. Be Specific and Unambiguous
  - Name required data sources, variables, or parameters precisely (e.g., “ECMWF hindcasts, initialized May 1st, 1981-2005”).
  - State exactly what needs to be extracted, calculated, or plotted.
 4. Include Software and Tools
  - Mention any packages or functions that are particularly useful.
 5. Explicitly Note Critical Details
  - Highlight important settings (e.g., “colorbar intervals must be 0.4°C”).
  - Mention common pitfalls (e.g., “Make sure you mask land areas to avoid plotting errors”).
 6. Encourage Verification and Quality Control
  - Add checkpoints or verification steps (e.g., “Check that the color scale matches the figure”).
 7. Use Clear Formatting
 8. Provide Context For Each Step
  - Explain why a step is needed if it might not be obvious (e.g., “Temporal averaging ensures you're comparing seasonal means, not monthly anomalies”).
 9. Offer Troubleshooting Guidance
  - Anticipate where confusion might arise and clarify (“If you see blank maps, check your data masks and file paths”).
  
# IMPORTANT: When assigning the programming_agent, if the subtask involves generating a plot/graph, specify the type of plot and the data to be used in the description. If the subtask is for the visualization_agent, make sure the description clearly states that it is for the final report and should include all required plots and interpretation.

Given the following user task, decompose the task into a sequence of subtasks. For each subtask, assign the appropriate agent (data_download_agent, cdsapi_download_agent, programming_agent, or visualization_agent), and provide a brief description. Output a JSON list of subtasks, each as an object with keys: subtask, agent, description.

User task:
{task}

Output format:
[
  {{"subtask": "...", "agent": "data_download_agent", "description": "..."}},
  {{"subtask": "...", "agent": "cdsapi_download_agent", "description": "..."}},
  {{"subtask": "...", "agent": "programming_agent", "description": "..."}}
  {{"subtask": "...", "agent": "visualization_agent", "description": "..."}}  # Final report generation
]
"""
        # Save the prompt to the log folder for debugging
        debug_log_dir = os.path.join(os.getcwd(), 'log')
        os.makedirs(debug_log_dir, exist_ok=True)
        debug_log_path = os.path.join(debug_log_dir, f'planning_prompt_{int(time.time())}.txt')
        with open(debug_log_path, 'w', encoding='utf-8') as f:
            f.write(prompt)
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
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
