"""
PlanningAgent: Modular class for decomposing high-level forecasting/reporting tasks into subtasks, with agent classification and clarification question generation.
- Accepts a high-level task string.
- Optionally generates clarification questions if the task is ambiguous.
- Decomposes the task into subtasks, assigning each to the appropriate agent (data_download_agent, programming_agent, visualization_agent).
- Returns a structured plan as a list of subtasks with agent assignments.
"""
import os
import json
from typing import List, Dict, Optional
from dotenv import load_dotenv
import openai
import re
from data_download_agent.extract_ecmwf_metadata import PARAMS

def format_available_params(params_dict):
    """
    Format the available parameters for inclusion in the LLM prompt.
    """
    lines = []
    for main_group, subdict in params_dict.items():
        lines.append(f"- {main_group}:")
        for sub_group, params in subdict.items():
            lines.append(f"    {sub_group}:")
            for code, name in params.items():
                lines.append(f"        {code}: {name}")
    return "\n".join(lines)

AVAILABLE_PARAMS_TEXT = format_available_params(PARAMS)

class PlanningAgent:
    def __init__(self, client=None, model="gpt-4.1"):
        load_dotenv()
        self.model = model
        if client is not None:
            self.client = client
        else:
            openai.api_key = os.getenv("OPENAI_API_KEY")
            self.client = openai

    def generate_plan(self, task: str) -> List[Dict]:
        """
        Use LLM to decompose the task into subtasks, and classify each subtask for the appropriate agent.
        Returns a list of dicts: [{"subtask": ..., "agent": ..., "description": ...}]
        """
        prompt = f"""
You are a planning agent for a modular climate forecasting/reporting system. The system has three main agents:
- data_download_agent: downloads climate data from external sources (e.g., ECMWF S2S dataset).
- programming_agent: processes, analyzes, and computes on climate data (but does not download data).
- visualization_agent: generates plots, visualizations, and human-friendly reports with interpretation.

Available parameters (with codes):
{AVAILABLE_PARAMS_TEXT}

Given the following user task, decompose the task into a sequence of subtasks. For each subtask, assign the appropriate agent (data_download_agent, programming_agent, or visualization_agent), and provide a brief description. Output a JSON list of subtasks, each as an object with keys: subtask, agent, description.

User task:
{task}

Output format:
[
  {{"subtask": "...", "agent": "data_download_agent", "description": "..."}},
  {{"subtask": "...", "agent": "programming_agent", "description": "..."}},
  ...
]
"""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
        )
        content = response.choices[0].message.content
        match = re.search(r'\[.*\]', content, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                pass
        try:
            return json.loads(content)
        except Exception:
            return []

    def plan_task(self, task: str) -> Dict:
        """
        High-level method: generate plan only (no clarification questions).
        Returns dict with 'plan'.
        """
        plan = self.generate_plan(task)
        return {
            "plan": plan
        }
