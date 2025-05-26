import os
import re
import datetime
import subprocess
from plan_utils import load_openai_client

def validate_subtask_result(subtask_number: int, subtask_desc: str, result_info: dict, task_dir: str) -> dict:
    """
    Validate the output of a subtask using an LLM agent, summarize results, and log errors or scientific inconsistencies.
    Additionally, let the LLM generate a Python test script for validation, execute it, and include the result.
    Args:
        subtask_number (int): Subtask number
        subtask_desc (str): Subtask description
        result_info (dict): Result info from execution (code, output, file_info, etc.)
        task_dir (str): Task directory
    Returns:
        dict: Validation summary (success, summary, errors, warnings, test_script, test_output)
    """
    client = load_openai_client()
    code_excerpt = result_info.get("code", "")[:1000]
    downloaded_files = result_info.get("downloaded_files", [])
    readme_path = os.path.join(task_dir, "README.md")
    readme_content = ""
    if os.path.exists(readme_path):
        with open(readme_path, "r", encoding="utf-8") as f:
            readme_content = f.read()
    # 1. Ask LLM to generate a test script
    test_prompt = f"""
You are a scientific code validation agent. Given the following subtask, code, downloaded files, and README, generate a Python test script (no markdown, just code) that will check the correctness of the outputs. The script should:
- Check that all expected files exist in the data/ directory.
- Optionally, check file format, size, or content if possible.
- Print 'TEST PASSED' if all checks succeed, otherwise print a clear error message and exit with nonzero code.

Subtask description:
{subtask_desc}

Code excerpt (first 1000 chars):
{code_excerpt}

Downloaded files in data/ directory:
{downloaded_files}

README.md content (if present):
{readme_content[:1500]}

Return only the Python code for the test script.
"""
    test_response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": "You are a scientific code validation agent."},
            {"role": "user", "content": test_prompt}
        ]
    )
    test_code = test_response.choices[0].message.content
    test_code = re.sub(r'```python\n', '', test_code)
    test_code = re.sub(r'```\n?', '', test_code)
    
    # 2. Save the test script
    test_script_path = os.path.join(task_dir, f"subtask_{subtask_number}_validation_test.py")
    with open(test_script_path, "w", encoding="utf-8") as f:
        f.write(test_code)
    # 3. Run the test script
    try:
        result = subprocess.run(
            ["python", test_script_path],
            cwd=task_dir,
            capture_output=True,
            text=True,
            check=True
        )
        test_output = result.stdout
        test_success = True
    except subprocess.CalledProcessError as e:
        test_output = e.stdout + "\n" + e.stderr
        test_success = False
        
    # 4. Ask LLM for summary/validation as before
    user_prompt = f"""
You are a scientific code validation agent. Review the following subtask and its results for scientific and technical correctness. Identify any errors, inconsistencies, or missing outputs. Summarize what was done and provide warnings if needed.

Subtask description:
{subtask_desc}

Code excerpt (first 1000 chars):
{code_excerpt}

Downloaded files in data/ directory:
{downloaded_files}

README.md content (if present):
{readme_content[:1500]}

Test script output:
{test_output[:1500]}

Respond in JSON with keys: success (bool), summary (list of str), errors (list of str), warnings (list of str).
"""
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": "You are a scientific code validation agent."},
            {"role": "user", "content": user_prompt}
        ]
    )
    import json as pyjson
    try:
        validation = pyjson.loads(response.choices[0].message.content)
    except Exception:
        validation = {
            "success": False,
            "summary": ["LLM validation failed to parse response."],
            "errors": [response.choices[0].message.content],
            "warnings": []
        }
    # Attach test script and output for traceability
    validation["test_script"] = test_code
    validation["test_output"] = test_output
    # Log to file
    logs_dir = os.path.join(task_dir, "logs")
    os.makedirs(logs_dir, exist_ok=True)
    log_path = os.path.join(logs_dir, f"validation_subtask_{subtask_number}.json")
    with open(log_path, "w", encoding="utf-8") as f:
        pyjson.dump({
            "subtask": subtask_number,
            "description": subtask_desc,
            "validation": validation,
            "timestamp": datetime.datetime.now().isoformat()
        }, f, indent=2)
    return validation
