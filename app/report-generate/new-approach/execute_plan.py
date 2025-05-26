"""
Script to incrementally generate and execute Python code for each subtask in the plan
"""
import os
import re
import subprocess
import tempfile
import argparse
import json
import datetime
from plan_utils import (
    load_openai_client,
    log_llm_interaction,
    read_memory,
    read_plan,
    read_task,
    extract_subtasks,
    save_code_file,
    run_python_code,
)
from validation_utils import validate_subtask_result

available_params = """
Available Parameters:
The followings are available parameters (param code) from the datasource:
    (1) Type of level = Pressure levels
    - Geopotential height (156), Specific humidity (133), Temperature (130), U component of wind (131), V component of wind (132), Vertical velocity (135)
    (2) Type of level = Surface
    - 10 metre U wind component (165), 10 metre V wind component (166), Convective precipitation (228143), Land-sea mask (172), Maximum temperature at 2 metres in the last 6 hours (121), Mean sea level pressure (151), Minimum temperature at 2 metres in the last 6 hours (122), Orography (228002), Snowfall water equivalent (228144), Soil type (43), Surface long-wave (thermal) radiation downwards (175), Surface net long-wave (thermal) radiation (177), Surface net short-wave (solar) radiation (176), Surface pressure (134), Surface runoff (174008), Surface short-wave (solar) radiation downwards (169), Time-integrated eastward turbulent surface stress (180), Time-integrated northward turbulent surface stress (181), Time-integrated surface latent heat net flux (147), Time-integrated surface sensible heat net flux (146), Top net long-wave (thermal) radiation (179), Total Precipitation (228228), Water runoff and drainage (228205)
"""

def get_common_prompt_instructions():
    """
    Get common instructions used in multiple prompts
    Returns:
        str: Common prompt instructions
    """
    return f"""
General Requirements for the Code:
- The code must be modular, well-structured, and include clear, descriptive comments explaining each step and function.
- Follow Python best practices for readability, maintainability, and efficiency.
- Use appropriate scientific/data libraries (e.g., numpy, pandas, matplotlib, xarray, etc.).
- All necessary imports must be included at the top of the script.
- All code should be directly executable.
- All downloaded data files must be saved in the 'data' subdirectory of the current task folder. Do not save data files elsewhere.

{available_params}

Special Instructions for Hindcast Data:
- If the origin is 'ecmf', the earliest available hindcast date is 2005-01-01.

Special Instructions for Data Downloading:
- If the subtask involves data download, you must use the `ecmwf-api-client` library or the provided download tool.
- Only include the required fields below in the API call (do not add any others, especially 'area'):
    - class: s2
    - dataset: s2s
    - date: <date range> (If error occurs, try with different date within the target period; For sub-seasonal forecasts are typically initialized 2 weeks before the target period.)
    - expver: prod
    - levelist: <level range> (only for pl, omit for sfc)
    - levtype: <sfc/pl> (if requesting both, call API separately for each)
    - model: glob
    - origin: <origin> (e.g. anso, ecmf, kwbc)
    - param: <parameter> (if requesting multiple parameters, call API separately for each)
    - step: <step range> (use '/'-separated list)
    - stream: <enfo/enfh> (enfo: realtime, enfh: hindcast)
    - time: '00:00:00'
    - type: <cf/pf> (cf: control, pf: perturbed)
    - target: <target file name>
    - hdate: <yyyy-mm-dd> (only for hindcast, month and date must match date, single date only—multiple dates require separate API calls)
    - number: <number of ensemble members> (only for perturbed hindcast, choose from 1-3)
- For hindcast data, ensure the hdate field is before the date.
- Do not include any other fields.

Guideline for Setting 'date' and 'hdate' Fields in Requests:
 1. date field
  - Purpose: Specifies the initialization date of your real-time (current) forecast.
  - How to Set: Set date to the date when you wish to issue the actual forecast.
  - Important Note: Since certain realtime date is unavailable, you might encounter the runtime error (e.g. ecmwfapi.api.APIException: 'ecmwf.API error 1: ERROR 89 (MARS_EXPECTED_FIELDS)')
    In this case, adjust the date field to other date within the target period (e.g. 2025-03-10 to 2025-03-09).
 2. hdate field
  - Purpose: Refers to initialization dates of hindcast (reforecast) runs, which are past dates used to build a model climatology and for calibration/verification.
  - How to Set: Set hdate to a list of dates in previous years that match the time of year and structure of your real-time forecast. 
  - hdate must have the same day/month as your date, but for prior years
 3. Critical Rule
  - Never set date and hdate to the same value in a request.
  - Using the same value defeats the purpose of hindcast calibration, model climatology, and forecast verification.

For Download Tasks, add this information in comments before the code:
- Dataset: <Dataset name, Model name, S2S sets, Statistical Process>
- Source: <Source code (e.g. anso, ecmf, kwbc)>
- Level: <sfc / pl>
- Type: <cf / pf>
- Period: e.g. Week 2 of March 2025 (8 March 2025 to 14 March 2025)
- Variables: List each variable and its parameter code

Step-by-step Downloading Instructions:
1. Determine available forecast steps for each required variable using the ECMWF S2S Realtime Instantaneous and Accumulated dataset interface.
2. Write a Python script using ecmwf-api-client or the provided download tool to download data for both variables for the relevant week, using only the available steps for each variable.
3. The script must be ready to run, with all necessary fields and values filled in.
4. All downloaded data files must be saved in the 'data' subdirectory of the current task folder.

After Downloading the Data / After outputing files (csv, txt, etc.):
 1. Create / Update a README.md File:
    - Generate a README.md file in the root directory of the given task.
    - If there is an existing README.md file, update the new information to it.
 2. Contents of the README:
    - Directory Structure: List all downloaded data (or generated) files and specify the directory path where each file is located.
    - File Descriptions: For each downloaded (or generated) file, provide a brief description of its contents or purpose (e.g., what kind of data it contains, its source, or its intended use).

After Generating Plots:
 1. Don't show the plots but save them to the 'plots' directory.
 2. Update the README.md file with the information about the generated plots.

When Writing the File:
 1. Make sure to set encoding to 'utf-8' when writing the file.
"""

def generate_code_for_subtask(client, main_task, subtask, previous_results=None, max_retries=5, task_dir=None):
    """
    Generate Python code for a subtask
    
    Args:
        client: OpenAI client
        main_task (str): The main task description
        subtask (str): The subtask description
        previous_results (list): List of dictionaries containing previous subtask results
        max_retries (int): Maximum number of retries for code generation
        task_dir (str, optional): Directory to store logs
        
    Returns:
        str: Generated Python code
    """
    # Prepare context from previous subtasks
    previous_context = ""
    if previous_results:
        previous_context = "Previous subtasks completed:\n\n"
        for prev in previous_results:
            previous_context += f"Subtask {prev['number']}: {prev['description']}\n"
            previous_context += f"Code file: {prev['code_file']}\n"
            if prev.get('file_info'):
                previous_context += f"{prev['file_info']}\n"
            if prev.get('code'):
                previous_context += f"Code (excerpt):\n" + prev['code'][:500] + "\n...\n"
            previous_context += "---\n\n"

    # Include README.md content if it exists
    readme_content = ""
    readme_path = os.path.join(task_dir, "README.md")
    if os.path.exists(readme_path):
        with open(readme_path, "r", encoding="utf-8") as f:
            readme_content = f.read()
        if readme_content:
            readme_context = "Project README.md (excerpt):\n" + readme_content[:500] + "\n...\n"
            previous_context = readme_context + previous_context

    # Get common instructions
    common_instructions = get_common_prompt_instructions()

    system_prompt = (
        "You are an expert in climate prediction and Python programming for scientific data processing, analysis, and visualization. "
        "Your responses should demonstrate advanced knowledge of climate datasets, forecast models, and best practices in Python code structure. "
    )

    user_prompt = f"""
Task: Generate a Python script to accomplish the specified subtask, as part of the main objective.

Main Task:
{main_task}

Current Subtask:
{subtask}

{previous_context}

{common_instructions}

Response Format:
- Return only the Python code, with all explanations and context provided through code comments.
- Do not include any narrative or markdown outside the code block.
"""

    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
    )

    code = response.choices[0].message.content
    code = re.sub(r'```python\n', '', code)
    code = re.sub(r'```\n?', '', code)

    # Log the interaction if task_dir is provided
    if task_dir:
        from plan_utils import log_llm_interaction
        metadata = {
            "subtask_number": next((p["number"] for p in previous_results[-1:]), 0) + 1 if previous_results else 1,
            "subtask_description": subtask[:100] + "..." if len(subtask) > 100 else subtask
        }
        log_llm_interaction(
            task_dir=task_dir,
            stage="code_generation",
            interaction_type="generate_code",
            prompt={"system": system_prompt, "user": user_prompt},
            response=code,
            metadata=metadata
        )
    return code

def execute_code(code, subtask_number, task_dir):
    """
    Execute the generated code and handle errors
    
    Args:
        code (str): The Python code to execute
        subtask_number (int): The subtask number
        task_dir (str): Directory containing the task files
        
    Returns:
        tuple: (success, error_message or output, file_info)
    """
    # Create a file for the code in the task directory
    file_path = os.path.join(task_dir, "code", f"subtask_{subtask_number}.py")
    
    # Write the code to the file
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(code)
    
    # Execute the code
    try:
        # Get list of files before execution
        files_before = set()
        for root, dirs, files in os.walk(task_dir):
            for file in files:
                files_before.add(os.path.join(root, file))
        
        # Change to the task directory before executing
        original_dir = os.getcwd()
        os.chdir(task_dir)
        
        # Run the code as a subprocess
        result = subprocess.run(
            ["python", os.path.join("code", f"subtask_{subtask_number}.py")],
            capture_output=True,
            text=True,
            check=True
        )
        
        # Get list of files after execution
        files_after = set()
        for root, dirs, files in os.walk(task_dir):
            for file in files:
                files_after.add(os.path.join(root, file))
        
        # Find new files created by this subtask
        new_files = files_after - files_before
        new_files_rel = [os.path.relpath(f, task_dir) for f in new_files]
        
        # Change back to the original directory
        os.chdir(original_dir)
        
        output = result.stdout
        print(output)
        
        # Create file info summary
        file_info = ""
        if new_files_rel:
            file_info = "Files created by this subtask:\n"
            for f in sorted(new_files_rel):
                file_info += f"- {f}\n"
        
        return True, output, file_info
    except subprocess.CalledProcessError as e:
        # Change back to the original directory
        os.chdir(original_dir)
        
        error_message = f"Error executing code:\n{e.stderr}"
        print(error_message)
        return False, error_message, ""

def fix_code(client, code, error_message, subtask_number=None, task_dir=None):
    """
    Fix the code based on the error message
    
    Args:
        client: OpenAI client
        code (str): The original code
        error_message (str): The error message
        subtask_number (int, optional): The subtask number
        task_dir (str, optional): Directory to store logs
        
    Returns:
        str: Fixed code
    """
    # Include README.md content if it exists
    readme_content = ""
    if task_dir:
        readme_path = os.path.join(task_dir, "README.md")
        if os.path.exists(readme_path):
            with open(readme_path, "r", encoding="utf-8") as f:
                readme_content = f.read()
    
    # Get common instructions
    common_instructions = get_common_prompt_instructions()
    
    system_prompt = "You are an expert Python programmer specializing in fixing code errors."
    
    user_prompt = f"""
The following Python code has an error:

```python
{code}
```

Error message:
```
{error_message}
```

Fix the code to resolve the error. Return ONLY the fixed code without any explanations or markdown formatting.

"""
    
    # Add README content if available
    if readme_content:
        user_prompt += f"""
**Project README.md:**

```markdown
{readme_content}
```

"""
    
    user_prompt += f"""
{common_instructions}

**Response Format:**
- Return *only the Python code*, with all explanations and context provided through code comments.
- Do not include any narrative or markdown outside the code block.
"""
    
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
    )
    
    fixed_code = response.choices[0].message.content
    
    # Remove any markdown code block formatting if present
    fixed_code = re.sub(r'```python\n', '', fixed_code)
    fixed_code = re.sub(r'```\n?', '', fixed_code)
    
    # Log the interaction if task_dir is provided
    if task_dir and subtask_number is not None:
        metadata = {
            "subtask_number": subtask_number,
            "error_message": error_message[:100] + "..." if len(error_message) > 100 else error_message
        }
        
        log_llm_interaction(
            task_dir=task_dir,
            stage="code_fixing",
            interaction_type="fix_code",
            prompt={"system": system_prompt, "user": user_prompt},
            response=fixed_code,
            metadata=metadata
        )
    
    return fixed_code

def process_subtask(client, main_task, subtask, subtask_number, task_dir, previous_results):
    """
    Process a single subtask
    
    Args:
        client: OpenAI client
        main_task (str): The main task description
        subtask (str): The subtask description
        subtask_number (int): The subtask number
        task_dir (str): Directory containing the task files
        previous_results (list): List of dictionaries containing previous subtask results
        
    Returns:
        dict: Result information for the subtask or None if failed
    """
    print(f"\n{'='*50}")
    print(f"Processing Subtask {subtask_number}: {subtask[:50]}...")
    print(f"{'='*50}")
    
    # Generate code for the subtask, including previous results
    code = generate_code_for_subtask(client, main_task, subtask, previous_results, task_dir=task_dir)
    
    # Save the initial code
    initial_code_path = save_code_file(code, task_dir, f"subtask_{subtask_number}_initial.py")
    
    # Try to execute the code with retries
    success = False
    retries = 0
    max_retries = 3
    output = ""
    file_info = ""
    error_message = ""
    
    while not success and retries < max_retries:
        success, result, file_info = execute_code(code, subtask_number, task_dir)
        
        if success:
            # Save the successful code
            final_code_path = save_code_file(code, task_dir, f"subtask_{subtask_number}_final.py")
            output = result
            break
        
        # Fix the code
        retries += 1
        print(f"Attempt {retries}/{max_retries} to fix the code...")
        error_message = result
        code = fix_code(client, code, error_message, subtask_number=subtask_number, task_dir=task_dir)
        attempt_code_path = save_code_file(code, task_dir, f"subtask_{subtask_number}_attempt_{retries}.py")
    
    # Prepare result info
    # List all files in the data folder before and after execution to determine downloaded files
    data_dir = os.path.join(task_dir, "data")
    downloaded_files = []
    if os.path.exists(data_dir):
        downloaded_files = [os.path.relpath(os.path.join(root, file), task_dir)
                            for root, _, files in os.walk(data_dir) for file in files]

    result_info = {
        "number": subtask_number,
        "description": subtask,
        "code_file": f"subtask_{subtask_number}_final.py" if success else f"subtask_{subtask_number}_attempt_{retries}.py",
        "file_info": file_info,
        "success": success,
        "downloaded_files": downloaded_files
    }
    if not success:
        result_info["error_msg"] = error_message
    # Also include the code content for reference
    code_path = os.path.join(task_dir, "code", result_info["code_file"])
    if os.path.exists(code_path):
        with open(code_path, "r", encoding="utf-8") as f:
            result_info["code"] = f.read()
    else:
        result_info["code"] = code
    # --- Persistent memory update ---
    from plan_utils import update_memory
    update_memory(task_dir, subtask_number, result_info)
    # --- End persistent memory update ---

    if not success:
        print(f"Failed to execute subtask {subtask_number} after {max_retries} attempts.")
        return None
    else:
        # TODO - Uncomment when validation agent is available
        # # --- Validation agent integration ---
        # validation = validate_subtask_result(subtask_number, subtask, result_info, task_dir)
        # result_info["validation"] = validation
        # if not validation["success"]:
        #     print(f"Validation failed for subtask {subtask_number}: {validation['errors']}")
        # elif validation["warnings"]:
        #     print(f"Validation warnings for subtask {subtask_number}: {validation['warnings']}")
        # else:
        #     print(f"Validation passed for subtask {subtask_number}.")
        # --- End validation agent ---
        print(f"Subtask {subtask_number} completed successfully after {retries} fixes.")
        return result_info

def find_last_completed_subtask(task_dir):
    """
    Find the last successfully completed subtask by examining the code directory
    
    Args:
        task_dir (str): Directory containing the task files
        
    Returns:
        int: The number of the last completed subtask, or 0 if none found
    """
    code_dir = os.path.join(task_dir, "code")
    if not os.path.exists(code_dir):
        return 0
        
    # Look for final Python files (subtask_X_final.py)
    final_files = []
    for filename in os.listdir(code_dir):
        match = re.match(r'subtask_(\d+)_final\.py', filename)
        if match:
            subtask_num = int(match.group(1))
            final_files.append(subtask_num)
    
    if not final_files:
        return 0
        
    return max(final_files)

def load_previous_results(task_dir, last_subtask):
    """
    Load results of previously completed subtasks
    
    Args:
        task_dir (str): Directory containing the task files
        last_subtask (int): The number of the last completed subtask
        
    Returns:
        list: List of dictionaries containing previous subtask results
    """
    # --- Prefer persistent memory (memory.json) if available ---
    import os
    import json
    memory_path = os.path.join(task_dir, "memory.json")
    previous_results = []
    if os.path.exists(memory_path):
        with open(memory_path, "r", encoding="utf-8") as f:
            memory = json.load(f)
        # memory is expected to be a dict mapping subtask numbers (as str) to result_info dicts
        for i in range(1, last_subtask + 1):
            key = str(i)
            if key in memory:
                previous_results.append(memory[key])
        return previous_results
    # --- Fallback to legacy file-based approach ---
    previous_results = []
    # Read the plan to get subtask descriptions
    plan_text = read_plan(task_dir)
    subtasks = extract_subtasks(plan_text)
    # Load results for each completed subtask
    for i in range(1, last_subtask + 1):
        if i > len(subtasks):
            break
        # Get the subtask description
        subtask = subtasks[i-1]
        # Check if the final code file exists
        code_file = f"subtask_{i}_final.py"
        code_path = os.path.join(task_dir, "code", code_file)
        if not os.path.exists(code_path):
            print(f"Warning: Final code file for subtask {i} not found, skipping")
            continue
        # Read the code content
        with open(code_path, "r", encoding="utf-8") as f:
            code_content = f.read()
        # Try to find file info from logs
        file_info = ""
        log_files = os.listdir(os.path.join(task_dir, "logs")) if os.path.exists(os.path.join(task_dir, "logs")) else []
        for log_file in log_files:
            if log_file.startswith(f"code_generation_generate_code_") and f"subtask_number\": {i}," in open(os.path.join(task_dir, "logs", log_file), "r", encoding="utf-8").read():
                # This is a log file for this subtask
                log_data = json.load(open(os.path.join(task_dir, "logs", log_file), "r", encoding="utf-8"))
                if "file_info" in log_data:
                    file_info = log_data["file_info"]
                break
        # Create result info
        result_info = {
            "number": i,
            "description": subtask,
            "code_file": code_file,
            "code": code_content,
            "file_info": file_info,
            # We don't include output as it's not needed for prompts
        }
        previous_results.append(result_info)
    return previous_results

def extract_subtasks(plan_text: str) -> list:
    """Extract subtasks from the plan text."""
    import re
    pattern = r'(?:^|\n)\*\*Sub-task \d+:\*\*\s*(.*?)(?=(?:\n\*\*Sub-task \d+:\*\*)|$)'
    matches = re.findall(pattern, plan_text, re.DOTALL)
    subtasks = []
    for match in matches:
        cleaned = re.sub(r'^\s*-\s*', '', match, flags=re.MULTILINE)
        cleaned = cleaned.strip()
        subtasks.append(cleaned)
    return subtasks

def save_code_file(code: str, task_dir: str, filename: str) -> str:
    """Save code to a file in the task directory."""
    import os
    code_dir = os.path.join(task_dir, "code")
    os.makedirs(code_dir, exist_ok=True)
    file_path = os.path.join(code_dir, filename)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(code)
    return file_path

def run_python_code(code_path: str, task_dir: str) -> tuple:
    """Execute a Python script and capture its output and errors."""
    import subprocess
    try:
        result = subprocess.run(
            ["python", code_path],
            cwd=task_dir,
            capture_output=True,
            text=True,
            check=True
        )
        return True, result.stdout, ""
    except subprocess.CalledProcessError as e:
        return False, e.stdout, e.stderr

def main():
    """
    Main function to execute the plan
    """
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Execute the plan for a given task")
    parser.add_argument("--task_dir", type=str, required=True, help="Directory containing the task and plan files")
    parser.add_argument("--start_from", type=int, default=1, help="Subtask number to start execution from (default: 1)")
    parser.add_argument("--resume", action="store_true", help="Automatically resume from the last completed subtask")
    args = parser.parse_args()
    
    # Create output directories for code files
    os.makedirs(os.path.join(args.task_dir, "code"), exist_ok=True)
    
    # Read the plan and task
    plan_text = read_plan(args.task_dir)
    main_task = read_task(args.task_dir)
    
    # Extract the main task from the plan if not already available
    if not main_task:
        main_task_match = re.search(r'\*\*Main Task:\*\*\s*(.*?)(?=\n---|\n\*\*Sub-task)', plan_text, re.DOTALL)
        main_task = main_task_match.group(1).strip() if main_task_match else "Generate a scientific report"
    
    # Extract subtasks
    subtasks = extract_subtasks(plan_text)
    
    # Initialize the OpenAI client and agents
    client = load_openai_client()
    
    # Determine the starting subtask
    start_subtask = args.start_from
    
    # If resume flag is set, find the last completed subtask
    if args.resume:
        last_completed = find_last_completed_subtask(args.task_dir)
        if last_completed > 0:
            start_subtask = last_completed + 1
            print(f"Resuming execution from subtask {start_subtask} (after last completed subtask {last_completed})")
    
    # Use persistent memory for previous_results if available
    from plan_utils import read_memory

    # Load persistent memory (if exists)
    memory = read_memory(args.task_dir)
    completed_subtasks = memory.get("subtasks", {})

    previous_results = []
    if start_subtask > 1:
        if completed_subtasks:
            for i in range(1, start_subtask):
                subtask_info = completed_subtasks.get(str(i))
                if subtask_info:
                    previous_results.append(subtask_info)
            print(f"Loaded results from {len(previous_results)} previous subtasks (from memory.json)")
        else:
            previous_results = load_previous_results(args.task_dir, start_subtask - 1)
            print(f"Loaded results from {len(previous_results)} previous subtasks (from code files/logs)")
    # --- END PATCH ---
    
    # Process each subtask
    for i, subtask in enumerate(subtasks, 1):
        # Skip subtasks before the starting point
        if i < start_subtask:
            print(f"Skipping subtask {i} (starting from {start_subtask})")
            continue
        
        result_info = process_subtask(client, main_task, subtask, i, args.task_dir, previous_results)
        
        if result_info is None:
            print("\nTask execution terminated early due to failure in a subtask.")
            break
        
        previous_results.append(result_info)
    
    if len(previous_results) + (start_subtask - 1) == len(subtasks):
        print("\nAll subtasks completed successfully.")
    else:
        completed = len(previous_results) + (start_subtask - 1)
        print(f"\nCompleted {completed} out of {len(subtasks)} subtasks.")

if __name__ == "__main__":
    main()













