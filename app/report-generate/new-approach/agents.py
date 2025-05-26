"""
Agent classes for the report generation pipeline: Planner
"""
from plan_utils import (
    generate_questions, generate_plan, extract_plan, load_openai_client
)

class Planner:
    def __init__(self, client):
        self.client = client

    def generate_questions(self, task, task_dir=None):
        return generate_questions(self.client, task, task_dir)

    def generate_plan(self, task, questions, task_dir=None):
        return generate_plan(self.client, task, questions, task_dir)

    def extract_plan(self, text):
        return extract_plan(text)
