"""
Script to incrementally generate and execute Python code for each subtask in the plan
"""
import os
import re
import subprocess
import tempfile
from plan_utils import load_openai_client

def read_plan(file_path="generated_plan.txt"):
    """
    Read the plan from the file
    
    Args:
        file_path (str): Path to the plan file
        
    Returns:
        str: The plan text
    """
    with open(file_path, "r") as f:
        return f.read()

def extract_subtasks(plan_text):
    """
    Extract subtasks from the plan
    
    Args:
        plan_text (str): The plan text
        
    Returns:
        list: List of subtask descriptions
    """
    # Pattern to match "Sub-task X:" followed by text
    pattern = r'(?:^|\n)\*\*Sub-task \d+:\*\*\s*(.*?)(?=(?:\n\*\*Sub-task \d+:\*\*)|$)'
    
    # Find all matches
    matches = re.findall(pattern, plan_text, re.DOTALL)
    
    # Clean up the matches (remove bullet points, extra spaces, etc.)
    subtasks = []
    for match in matches:
        # Remove bullet points and clean up
        cleaned = re.sub(r'^\s*-\s*', '', match, flags=re.MULTILINE)
        cleaned = cleaned.strip()
        subtasks.append(cleaned)
    
    return subtasks

def generate_code_for_subtask(client, main_task, subtask, max_retries=5):
    """
    Generate Python code for a subtask
    
    Args:
        client: OpenAI client
        main_task (str): The main task description
        subtask (str): The subtask description
        max_retries (int): Maximum number of retries for code generation
        
    Returns:
        str: Generated Python code
    """
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": "You are an expert in climate prediction and writing Python programs for data processing and visualization."},
            {"role": "user", "content": f"""
            Task: Generate Python code to fulfill the given subtask of the main objective.
            
            Main Objective: {main_task}
            Subtask: {subtask}
            
            The code should be well-structured, modular, and include comments explaining each step.
            Use appropriate libraries and functions to achieve the task efficiently.
            Ensure that the code is executable and adheres to best practices in Python programming.
            
            [Note for Downloading Data]
            If subtask is to download data, use the ecmwf-api-client library.
            Required fields for downloading data:
            - class: s2
            - dataset: s2s
            - date: <date range>
            - expver: prod # Do not change this value
            - levelist: <level range> # seperated by /, ONLY for pl, for sfc, omit this field
            - levtype: <sfc/pl> # if parameters with different levtype are required, call each api seperately
            - model: glob  # Do not change this value
            - origin: <origin> # 4-digit code (e.g. anso for IAP-CAS, ecmf for ECMWF, kwbc for NCEP)
            - param: <parameter> # seperated by / 
            - step: <step range> # seperated by /
            - stream: enfo  # Do not change this value
            - time: "00:00:00"  # Do not change this value
            - type: <cf / pf> # cf for control forecast, pf for perturbed forecast
            - target: <target file name>            
            **Do not include other fields (especially "hdate", "area") that are not required.**
            
            In the comment for downloading data, write the following information before the code:
            Dataset: <Dataset name, Model name, S2S sets, Statiscal Process> (e.g., S2S, IAP-CAS, Real time, Instantaneous and accumulation)
            Source: <Source name> (e.g. anso for IAP-CAS, ecmf for ECMWF, kwbc for NCEP)
            Level: <sfc / pl> (e.g. sfc for Surface Level, pl for Pressure Levels)
            Type: <cf / pf> (e.g. cf for control forecast, pf for perturbed forecast)
            Period: Week 2 of March 2025 (i.e., 8 March 2025 to 14 March 2025)
            Variables: <Variable name (parameter=XXX)> (e.g.,
            - Maximum temperature at 2 metres in the last 6 hours (parameter=121)
            - Minimum temperature at 2 metres in the last 6 hours (parameter=122)
            )
            
            1. Check which forecast steps are available for each of the above variables, 
            using the ECMWF S2S Realtime Instantaneous and Accumulated dataset interface: https://apps.ecmwf.int/datasets/data/s2s-realtime-instantaneous-accum-<origin>/levtype=<levtype>/type=<type>/?<param>=<value>
            (For example, you can refer to https://apps.ecmwf.int/datasets/data/s2s-realtime-instantaneous-accum-anso/levtype=pl/type=cf/
            for IAP-CAS model, pressure levels, and control forecast.)
            2. Write a Python script using the ecmwf-api-client to download both variables for week 2 of March 2025, **using only the available steps for each variable.**
            3. The script should be ready to run, with all necessary fields filled in.
            
            Include all necessary imports at the beginning of the code.
            Return ONLY the Python code with explanations only in **comment**.
            """}
        ]
    )
    
    code = response.choices[0].message.content
    
    # Remove any markdown code block formatting if present
    code = re.sub(r'```python\n', '', code)
    code = re.sub(r'```\n?', '', code)
    
    return code

def execute_code(code, subtask_number):
    """
    Execute the generated code and handle errors
    
    Args:
        code (str): The Python code to execute
        subtask_number (int): The subtask number
        
    Returns:
        tuple: (success, error_message)
    """
    # Create a temporary file for the code
    file_path = f"subtask_{subtask_number}.py"
    
    # Write the code to the file
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(code)
    
    # Execute the code
    try:
        result = subprocess.run(["python", file_path], capture_output=True, text=True, check=True)
        print(f"Subtask {subtask_number} executed successfully.")
        print(result.stdout)
        return True, None
    except subprocess.CalledProcessError as e:
        error_message = e.stderr
        print(f"Error executing subtask {subtask_number}:")
        print(error_message)
        return False, error_message

def fix_code(client, code, error_message):
    """
    Fix the code based on the error message
    
    Args:
        client: OpenAI client
        code (str): The original code
        error_message (str): The error message
        
    Returns:
        str: Fixed code
    """
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": "You are an expert Python programmer specializing in fixing code errors."},
            {"role": "user", "content": f"""
            The following Python code has an error:
            
            ```python
            {code}
            ```
            
            Error message:
            ```
            {error_message}
            ```
            
            Please fix the code to resolve the error. Return ONLY the fixed code without any explanations or markdown formatting.
            
            [Note for Downloading Data]
            If subtask is to download data, use the ecmwf-api-client library.
            Required fields for downloading data:
            - class: s2
            - dataset: s2s
            - date: <date range>
            - expver: prod # Do not change this value
            - levelist: <level range> # seperated by /, ONLY for pl, for sfc, omit this field
            - levtype: <sfc/pl> # if parameters with different levtype are required, call each api seperately
            - model: glob  # Do not change this value
            - origin: <origin> # 4-digit code (e.g. anso for IAP-CAS, ecmf for ECMWF, kwbc for NCEP)
            - param: <parameter> # seperated by / 
            - step: <step range> # seperated by /
            - stream: enfo  # Do not change this value
            - time: "00:00:00"  # Do not change this value
            - type: <cf / pf> # cf for control forecast, pf for perturbed forecast
            - target: <target file name>            
            **Do not include other fields (especially "hdate", "area") that are not required.**
            
            In the comment for downloading data, write the following information before the code:
            Dataset: <Dataset name, Model name, S2S sets, Statiscal Process> (e.g., S2S, IAP-CAS, Real time, Instantaneous and accumulation)
            Source: <Source name> (e.g. anso for IAP-CAS, ecmf for ECMWF, kwbc for NCEP)
            Level: <sfc / pl> (e.g. sfc for Surface Level, pl for Pressure Levels)
            Type: <cf / pf> (e.g. cf for control forecast, pf for perturbed forecast)
            Period: Week 2 of March 2025 (i.e., 8 March 2025 to 14 March 2025)
            Variables: <Variable name (parameter=XXX)> (e.g.,
            - Maximum temperature at 2 metres in the last 6 hours (parameter=121)
            - Minimum temperature at 2 metres in the last 6 hours (parameter=122)
            )
            
            """}
        ]
    )
    
    fixed_code = response.choices[0].message.content
    
    # Remove any markdown code block formatting if present
    fixed_code = re.sub(r'```python\n', '', fixed_code)
    fixed_code = re.sub(r'```\n?', '', fixed_code)
    
    return fixed_code

def main():
    # Read the plan
    plan_text = read_plan()
    
    # Extract the main task
    main_task_match = re.search(r'\*\*Main Task:\*\*\s*(.*?)(?=\n---|\n\*\*Sub-task)', plan_text, re.DOTALL)
    main_task = main_task_match.group(1).strip() if main_task_match else "Generate a scientific report"
    
    # Extract subtasks
    subtasks = extract_subtasks(plan_text)
    # Initialize the OpenAI client
    client = load_openai_client()
    
    # Process each subtask
    for i, subtask in enumerate(subtasks, 1):
        print(f"\n{'='*50}")
        print(f"Processing Subtask {i}: {subtask[:50]}...")
        print(f"{'='*50}")
        
        # Generate code for the subtask
        code = generate_code_for_subtask(client, main_task, subtask)
        
        # Save the initial code
        with open(f"subtask_{i}_initial.py", "w", encoding="utf-8") as f:
            f.write(code)
        
        # Try to execute the code with retries
        success = False
        retries = 0
        max_retries = 3
        
        while not success and retries < max_retries:
            success, error_message = execute_code(code, i)
            
            if success:
                # Save the successful code
                with open(f"subtask_{i}_final.py", "w") as f:
                    f.write(code)
                break
            
            # Fix the code
            retries += 1
            print(f"Attempt {retries}/{max_retries} to fix the code...")
            code = fix_code(client, code, error_message)
            
            # Save the fixed code
            with open(f"subtask_{i}_attempt_{retries}.py", "w", encoding="utf-8") as f:
                f.write(code)
        
        if not success:
            print(f"Failed to execute subtask {i} after {max_retries} attempts.")
            print("Exit the program")
            break
        else:
            print(f"Subtask {i} completed successfully after {retries} fixes.")
    
    

if __name__ == "__main__":
    main()


