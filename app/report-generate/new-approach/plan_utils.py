"""
Utility functions for handling plan generation and extraction
"""
import re
import os
import json
import datetime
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

def log_llm_interaction(task_dir, stage, interaction_type, prompt, response, metadata=None):
    """
    Log LLM interaction to a file
    
    Args:
        task_dir (str): Directory to store the log
        stage (str): Stage of the process (e.g., 'plan_generation', 'code_generation')
        interaction_type (str): Type of interaction (e.g., 'generate_questions', 'generate_plan')
        prompt (str): The prompt sent to the LLM
        response (str): The response from the LLM
        metadata (dict, optional): Additional metadata to log
    """
    # Create logs directory if it doesn't exist
    logs_dir = os.path.join(task_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)
    
    # Create a log entry
    log_entry = {
        "timestamp": datetime.datetime.now().isoformat(),
        "stage": stage,
        "interaction_type": interaction_type,
        "prompt": prompt,
        "response": response
    }
    
    # Add metadata if provided
    if metadata:
        log_entry["metadata"] = metadata
    
    # Create a filename based on the stage and interaction type
    filename = f"{stage}_{interaction_type}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    log_path = os.path.join(logs_dir, filename)
    
    # Write the log to a file
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(log_entry, f, indent=2)
    
    return log_path

def generate_questions(client, task, task_dir=None):
    """
    Generate contextual questions for the given task
    
    Args:
        client (OpenAI): OpenAI client
        task (str): The task description
        task_dir (str, optional): Directory to store logs
        
    Returns:
        str: Generated questions
    """
    prompt = f"""
Task: {task}
             
Based on the given task, write a couple of questions to refresh and contextualize the large language model. Refer to the following example for your reference.
**************************
Example
             
Task: Generate a scientific summary report comparing ridging forecasts for Weeks 1-2 (10-24 Mar) over California using outputs from NCEP and ECMWF subseasonal models.
             
Questions: Do you know about the ridging forecasts in climatology? What kind of raw data are required for generating the forecast?"""
    
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": ""},
            {"role": "user", "content": prompt}
        ]
    )
    
    result = response.choices[0].message.content
    
    # Log the interaction if task_dir is provided
    if task_dir:
        log_llm_interaction(
            task_dir=task_dir,
            stage="plan_generation",
            interaction_type="generate_questions",
            prompt=prompt,
            response=result
        )
    
    return result

def generate_plan(client, task, questions, task_dir=None):
    """
    Generate a plan for the given task using the contextual questions
    
    Args:
        client (OpenAI): OpenAI client
        task (str): The task description
        questions (str): Contextual questions
        task_dir (str, optional): Directory to store logs
        
    Returns:
        str: Generated plan text
    """
    system_prompt = """
You are an expert in climate prediction and writing a python program to do required data processing and visualization.
             
When decomposing tasks, ALWAYS ensure that for any data download or acquisition step, you:
    - Explicitly specify: (a) the variable(s)/parameter(s) (e.g. '10 metre U wind component'), 
      (b) the level type (e.g. 'surface', '500 hPa'), 
      (c) the model/source (e.g. 'ECMWF S2S').
    - Use only parameters and sources listed below unless otherwise requested.
    - If the variable or source is ambiguous, make a clear, justified choice and document it.
"""
    
    user_prompt = f"""
Task: {task}
             
Here are some questions to refresh your memory.
{questions}
             
Answer those questions first and then decompose the given tasks into smaller subtasks as in the given example.
             
[Note for downloading the data]
Prioritize the data from the ECMWF S2S database. 
The followings are available parameters (param code) from the datasource:
    (1) Type of level = Pressure levels
    - Geopotential height (156), Specific humidity (133), Temperature (130), U component of wind (131), V component of wind (132), Vertical velocity (135)
    
    (2) Type of level = Surface
    - 10 metre U wind component (165), 10 metre V wind component (166), Convective precipitation (228143), Land-sea mask (172), Maximum temperature at 2 metres in the last 6 hours (121), Mean sea level pressure (151), Minimum temperature at 2 metres in the last 6 hours (122), Orography (228002), Snowfall water equivalent (228144), Soil type (43), Surface long-wave (thermal) radiation downwards (175), Surface net long-wave (thermal) radiation (177), Surface net short-wave (solar) radiation (176), Surface pressure (134), Surface runoff (174008), Surface short-wave (solar) radiation downwards (169), Time-integrated eastward turbulent surface stress (180), Time-integrated northward turbulent surface stress (181), Time-integrated surface latent heat net flux (147), Time-integrated surface sensible heat net flux (146), Top net long-wave (thermal) radiation (179), Total Precipitation (228228), Water runoff and drainage (228205)
    
...
             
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
"""
    
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
    )
    
    result = response.choices[0].message.content
    
    # Log the interaction if task_dir is provided
    if task_dir:
        log_llm_interaction(
            task_dir=task_dir,
            stage="plan_generation",
            interaction_type="generate_plan",
            prompt={"system": system_prompt, "user": user_prompt},
            response=result
        )
    
    return result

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
