"""
ECMWF S2S Data Download Agent

This agent accepts a download task description and an output directory, uses extract_ecmwf_metadata.py to check available features, and generates Python code to download the requested data using the ecmwf-api-client. It also generates/updates a README.md with file info.

Usage:
    python ecmwf_download_agent.py --task "<task description>" --outdir <output_directory>
"""
import argparse
import os
import sys
import importlib.util
import subprocess
from datetime import datetime
from dotenv import load_dotenv
import openai
import re
import json

# Dynamically import extract_ecmwf_metadata.py
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
METADATA_PATH = os.path.join(SCRIPT_DIR, "extract_ecmwf_metadata.py")
spec = importlib.util.spec_from_file_location("extract_ecmwf_metadata", METADATA_PATH)
extract_ecmwf_metadata = importlib.util.module_from_spec(spec)
sys.modules["extract_ecmwf_metadata"] = extract_ecmwf_metadata
spec.loader.exec_module(extract_ecmwf_metadata)

# Helper: Write README.md
def update_readme(outdir, downloaded_files):
    readme_path = os.path.join(outdir, "README.md")
    lines = []
    if os.path.exists(readme_path):
        with open(readme_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    lines.append(f"\n## Downloaded files ({datetime.now().strftime('%Y-%m-%d %H:%M')})\n")
    for f, desc in downloaded_files:
        lines.append(f"- {f}: {desc}\n")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

# Helper: Actually run the generated download script
def run_script(script_path):
    result = subprocess.run([sys.executable, script_path], capture_output=True, text=True)
    print(result.stdout)
    if result.returncode != 0:
        print(result.stderr)
        raise RuntimeError(f"Script failed: {script_path}")

def get_openai_client():
    # You may want to load your API key from env or config
    load_dotenv()
    return openai.OpenAI(api_key=os.getenv("openaikey"))

def get_available_metadata():
    """Query extract_ecmwf_metadata.py for available params, levels, etc."""
    meta = {}
    meta['params'] = extract_ecmwf_metadata.PARAMS
    # For demo, just get levels for a couple of params
    meta['levels'] = {}
    for group, params in extract_ecmwf_metadata.PARAMS.items():
        for param in list(params.keys())[:2]:
            if group == 'pressure_level':
                try:
                    levels = extract_ecmwf_metadata.extract_available_levels_for_param('ecmf', param, 'cf', mode='reforecasts')
                    meta['levels'][param] = levels
                except Exception:
                    meta['levels'][param] = []
    return meta

def parse_variable_code(task):
    """Extract the ECMWF param code from the task text (e.g., 228228 for total precipitation)."""
    # Look for (code NNNNN) or (code NNN)
    match = re.search(r'code\s*(\d{3,6})', task)
    if match:
        return int(match.group(1))
    # Fallback: look for common variable names
    if 'total precipitation' in task.lower():
        # ECMWF S2S uses 228228 for total precipitation (surface)
        return 228228
    return None

def get_metadata_for_param(param_code, origin='ecmf', type_='cf'):
    """Get all relevant metadata for a given param code using extract_ecmwf_metadata.py."""
    meta = {}
    param_type = extract_ecmwf_metadata.get_param_type(param_code)
    meta['param_type'] = param_type
    meta['param_code'] = param_code
    meta['origin'] = origin
    meta['type'] = type_
    if param_type == 'pressure_level':
        levels = extract_ecmwf_metadata.extract_available_levels_for_param(origin, param_code, type_, mode='reforecasts')
        meta['levels'] = levels
        if levels:
            model_versions = extract_ecmwf_metadata.extract_model_version_dates(origin, param_code, type_, level=levels[0])
            meta['model_versions'] = model_versions
            if model_versions:
                meta['reforecast_metadata'] = extract_ecmwf_metadata.extract_reforecast_metadata_for_model_version(
                    origin, param_code, type_, model_versions[0], level=levels[0])
    else:
        model_versions = extract_ecmwf_metadata.extract_model_version_dates(origin, param_code, type_)
        meta['model_versions'] = model_versions
        if model_versions:
            meta['reforecast_metadata'] = extract_ecmwf_metadata.extract_reforecast_metadata_for_model_version(
                origin, param_code, type_, model_versions[0])
    return meta

def extract_parameters_from_task(task, param_dict):
    """
    Use LLM to extract all relevant ECMWF parameter codes, names, and types from the task text.
    Returns a list of dicts: [{code, name, type}]
    """
    system_prompt = (
        "You are an expert in ECMWF S2S data. "
        "Given a user task and a dictionary of available parameters, extract all relevant parameter codes, names, and types mentioned in the task. "
        "Output as a JSON list of objects with keys: code, name, type. "
        "If a parameter is mentioned by name, map it to the correct code and type using the dictionary. "
        "If multiple parameters are mentioned, include them all. "
        "If none are found, return an empty list."
    )
    user_prompt = f"""
Task: {task}

Available parameters:
{json.dumps(param_dict, indent=2)}
"""
    client = get_openai_client()
    response = client.chat.completions.create(
        model="gpt-4.1",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
    )
    # Extract JSON from the response
    import ast
    import re
    content = response.choices[0].message.content
    # Try to extract the first JSON list in the response
    match = re.search(r'\[.*\]', content, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            try:
                return ast.literal_eval(match.group(0))
            except Exception:
                return []
    return []

def get_metadata_for_params(param_list, origin='ecmf', type_='cf'):
    """
    For each parameter in param_list, gather metadata using extract_ecmwf_metadata.py.
    Returns a list of dicts with metadata for each parameter.
    """
    results = []
    for param in param_list:
        code = param['code']
        meta = {}
        param_type = extract_ecmwf_metadata.get_param_type(code)
        meta['param_type'] = param_type
        meta['param_code'] = code
        meta['param_name'] = param['name']
        meta['origin'] = origin
        meta['type'] = type_
        if param_type == 'pressure_level':
            levels = extract_ecmwf_metadata.extract_available_levels_for_param(origin, code, type_, mode='reforecasts')
            meta['levels'] = levels
            if levels:
                model_versions = extract_ecmwf_metadata.extract_model_version_dates(origin, code, type_, level=levels[0])
                meta['model_versions'] = model_versions
                if model_versions:
                    meta['reforecast_metadata'] = extract_ecmwf_metadata.extract_reforecast_metadata_for_model_version(
                        origin, code, type_, model_versions[0], level=levels[0])
        else:
            model_versions = extract_ecmwf_metadata.extract_model_version_dates(origin, code, type_)
            meta['model_versions'] = model_versions
            if model_versions:
                meta['reforecast_metadata'] = extract_ecmwf_metadata.extract_reforecast_metadata_for_model_version(
                    origin, code, type_, model_versions[0])
        results.append(meta)
    return results

def generate_download_code(task, meta, outdir):
    """Use OpenAI API to generate a download script based on the task and metadata."""
    system_prompt = (
        "You are an expert in ECMWF S2S data and Python programming. "
        "Given a user task and available metadata, generate a Python script using the ecmwf-api-client to download the requested data. "
        "Use only the available parameters/levels/timesteps. Save all files to the provided output directory. "
        "After downloading, update or create a README.md listing the files and their descriptions. "
        "Return only the Python code, with all explanations in comments."
    )
    user_prompt = f"""
Task: {task}

Available parameters and levels:
{json.dumps(meta, indent=2)}

Output directory: {outdir}
"""
    client = get_openai_client()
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
    return code

def generate_validation_code(task, candidate_code, meta, outdir):
    """Use OpenAI API to generate a validation script for the candidate download script."""
    system_prompt = (
        "You are an expert in ECMWF S2S data and Python programming. "
        "Given a user task, a candidate download script, and available metadata, generate a Python script that validates whether the candidate script uses only available parameters, levels, timesteps, and dates. "
        "Use the extract_ecmwf_metadata.py functions to check availability. "
        "Output a JSON or clear print summary of any issues or confirmations. "
        "Return only the Python code, with all explanations in comments."
    )
    user_prompt = f"""
Task: {task}

Candidate download script:
{candidate_code}

Available parameters and levels:
{json.dumps(meta, indent=2)}

Output directory: {outdir}
"""
    client = get_openai_client()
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
    return code

def generate_fixed_download_code(task, candidate_code, validation_output, meta, outdir):
    """Use OpenAI API to fix the candidate download script based on validation output."""
    system_prompt = (
        "You are an expert in ECMWF S2S data and Python programming. "
        "Given a user task, a candidate download script, validation output, and available metadata, fix the download script so it uses only available parameters, levels, timesteps, and dates. "
        "Return only the fixed Python code, with all explanations in comments."
    )
    user_prompt = f"""
Task: {task}

Candidate download script:
{candidate_code}

Validation output:
{validation_output}

Available parameters and levels:
{json.dumps(meta, indent=2)}

Output directory: {outdir}
"""
    client = get_openai_client()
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
    return code

# Main agent logic
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ECMWF S2S Download LLM Agent")
    parser.add_argument("--task", type=str, required=True, help="Task description for the download agent")
    parser.add_argument("--outdir", type=str, required=True, help="Output directory for downloaded files")
    args = parser.parse_args()

    task = args.task
    outdir = args.outdir
    os.makedirs(outdir, exist_ok=True)

    # 1. Use LLM to extract all relevant parameters from the task
    param_list = extract_parameters_from_task(task, extract_ecmwf_metadata.PARAMS)
    if not param_list:
        print("Could not determine any ECMWF parameters from the task. Please specify the parameter(s) in the task text.")
        sys.exit(1)
    print(f"Parameters found in task: {param_list}")

    # 2. Gather metadata for all requested parameters
    meta = get_metadata_for_params(param_list)

    # 3. Use LLM to generate candidate download code (now supports multiple params)
    candidate_code = generate_download_code(task, meta, outdir)
    candidate_script_path = os.path.join(outdir, "candidate_download_data.py")
    with open(candidate_script_path, "w", encoding="utf-8") as f:
        f.write(candidate_code)
    print(f"Generated candidate download script at {candidate_script_path}")

    # 4. Use LLM to generate a validation script
    validation_code = generate_validation_code(task, candidate_code, meta, outdir)
    validation_script_path = os.path.join(outdir, "validate_download_script.py")
    with open(validation_script_path, "w", encoding="utf-8") as f:
        f.write(validation_code)
    print(f"Generated validation script at {validation_script_path}")

    # 5. Run the validation script and capture output
    try:
        result = subprocess.run([sys.executable, validation_script_path], capture_output=True, text=True)
        validation_output = result.stdout + '\n' + result.stderr
        print("Validation output:\n", validation_output)
    except Exception as e:
        print(f"Validation script failed: {e}")
        sys.exit(1)

    # 6. If validation output indicates issues, use LLM to fix the candidate script
    if 'error' in validation_output.lower() or 'not available' in validation_output.lower() or 'invalid' in validation_output.lower():
        print("Validation found issues. Asking LLM to fix the download script...")
        fixed_code = generate_fixed_download_code(task, candidate_code, validation_output, meta, outdir)
        script_path = os.path.join(outdir, "download_data.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(fixed_code)
        print(f"Generated fixed download script at {script_path}")
    else:
        # If no issues, use the candidate script
        script_path = candidate_script_path
        print("Validation passed. Using candidate download script.")

    # 7. Run the final download script
    try:
        run_script(script_path)
        print("Download script executed successfully.")
    except Exception as e:
        print(f"Download failed: {e}")
        sys.exit(1)

    # 8. README update is handled by the generated script (as instructed in the prompt)
