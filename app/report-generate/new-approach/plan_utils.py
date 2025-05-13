"""
Utility functions for handling plan generation and extraction
"""
import re
import os
from dotenv import load_dotenv
from openai import OpenAI

def load_openai_client():
    """
    Initialize and return the OpenAI client
    
    Returns:
        OpenAI: Initialized OpenAI client
    """
    load_dotenv()
    return OpenAI(api_key=os.getenv("openaikey"))

def generate_questions(client, task):
    """
    Generate contextual questions for the given task
    
    Args:
        client (OpenAI): OpenAI client
        task (str): The task description
        
    Returns:
        str: Generated questions
    """
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": ""},
            {"role": "user", "content": f"""
             Task: {task}
             
             Based on the given task, write a couple of questions to refresh and contextualize the large language model. Refer to the following example for your reference.
             **************************
             Example
             
             Task: Generate a scientific summary report comparing ridging forecasts for Weeks 1-2 (10-24 Mar) over California using outputs from NCEP and ECMWF subseasonal models.
             
             Questions: Do you know about the ridging forecasts in climatology? What kind of raw data are required for generating the forecast?"""}
        ]
    )
    
    return response.choices[0].message.content

def generate_plan(client, task, questions):
    """
    Generate a plan for the given task using the contextual questions
    
    Args:
        client (OpenAI): OpenAI client
        task (str): The task description
        questions (str): Contextual questions
        
    Returns:
        str: Generated plan text
    """
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": """
             You are an expert in climate prediction and writing a python program to do required data processing and visualization.
             """},
            {"role": "user", "content": f"""
             Task: {task}
             
             Here are some questions to refresh your memory.
             {questions}
             
             Answer those questions first and then decompose the given tasks into smaller subtasks as in the given example.
             **************************
             Example
             
             Task: Generate a scientific summary report comparing ridging forecasts for Weeks 1-2 (10-24 Mar) over California using outputs from NCEP and ECMWF subseasonal models.
             
            Example of Task Breakdown

            ##### PLAN START #####
            **Main Task:** Generate a scientific summary report comparing ridging forecasts for Weeks 1-2 (10-24 Mar) over California using outputs from NCEP and ECMWF subseasonal models.

            ---

            **Sub-task 1:** Collect and preprocess week 1-2 (10-24 Mar) 500-hPa geopotential height forecast data for California from both NCEP (GEFS, CFSv2) and ECMWF S2S models.
            - Include both raw forecast and model climatology for bias correction.
            - Extract data for a spatial box over California (e.g., 32°-42°N, 120°-125°W).

            **Sub-task 2:** Calculate 500-hPa geopotential height anomalies (forecast minus model climatology) for each model.
            - Compute ensemble mean and spread for each model.

            **Sub-task 3:** Visualize the spatial patterns of mean 500-hPa height anomalies for each model over California and adjacent regions.
            - Generate side-by-side or overlayed anomaly maps for NCEP and ECMWF.
            - Optionally show ensemble spread/uncertainty.

            **Sub-task 4:** Quantitatively compare the models.
            - Calculate area-averaged anomaly for California.
            - If observations/reanalysis are available, assess forecast bias and skill (e.g., correlation, RMS error).
            
            **Sub-task 5:** Write a concise scientific summary.
            - Generate side-by-side or overlayed anomaly maps for NCEP and ECMWF.
            - Optionally show ensemble spread/uncertainty.
            
            ##### PLAN END #####
            """}
        ]
    )
    
    return response.choices[0].message.content

def extract_plan(text):
    """
    Extract the plan part between ##### PLAN START ##### and ##### PLAN END #####
    
    Args:
        text (str): The text containing the plan
        
    Returns:
        str: The extracted plan or empty string if not found
    """
    pattern = r'##### PLAN START #####(.*?)##### PLAN END #####'
    match = re.search(pattern, text, re.DOTALL)
    
    if match:
        return match.group(1).strip()
    else:
        return ""