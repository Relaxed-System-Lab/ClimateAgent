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
import logging
import traceback

# Dynamically import extract_ecmwf_metadata.py
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
METADATA_PATH = os.path.join(SCRIPT_DIR, "extract_ecmwf_metadata.py")
spec = importlib.util.spec_from_file_location("extract_ecmwf_metadata", METADATA_PATH)
extract_ecmwf_metadata = importlib.util.module_from_spec(spec)
sys.modules["extract_ecmwf_metadata"] = extract_ecmwf_metadata
spec.loader.exec_module(extract_ecmwf_metadata)

class ECMWFDownloadAgent:
    def __init__(self, output_dir="./ecmwf_downloads", log_file="agent.log"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.log_path = os.path.join(self.output_dir, log_file)
        logging.basicConfig(filename=self.log_path, level=logging.INFO, 
                            format='%(asctime)s %(levelname)s %(message)s')
        load_dotenv()
        openai.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "gpt-4.1"

    def log(self, msg):
        print(msg)
        logging.info(msg)

    def generate_download_code(self, task_description: str) -> dict:
        try:
            self.log("Step 1: Parsing task description with LLM...")
            param_info = self._extract_param_info(task_description)
            self.log(f"Extracted param info: {param_info}")

            self.log("Step 2: Extracting ECMWF metadata...")
            meta_jsons = self._extract_metadata(param_info, task_description)
            self.log(f"Saved metadata: {meta_jsons}")

            self.log("Step 3: Generating download code with LLM...")
            code = self._generate_code_with_llm(task_description, param_info, meta_jsons)
            code_path = os.path.join(self.output_dir, f"download_{datetime.now().strftime('%Y%m%d_%H%M%S')}.py")
            with open(code_path, "w", encoding="utf-8") as f:
                f.write(code)
            self.log(f"Download code saved to {code_path}")

            # Optional: Validate code (static check)
            self.log("Step 4: Validating generated code (syntax check)...")
            compile(code, code_path, 'exec')
            self.log("Code validation passed.")

            return {"status": "OK", "content": code}
        except Exception as e:
            tb = traceback.format_exc()
            self.log(f"ERROR: {str(e)}\n{tb}")
            return {"status": "error", "content": f"{str(e)}\n{tb}"}

    def _extract_param_info(self, task_description: str) -> dict:
        """
        Use LLM to extract parameter, model, type, and date info from the task description.
        """
        # Provide the parameter dictionary to the LLM to reduce mistakes
        param_dict = extract_ecmwf_metadata.PARAMS
        prompt = f"""
You are an expert in ECMWF S2S data. Given the following download task description and the available ECMWF parameter dictionary, extract the required download parameters in this JSON format:
{{
  "parameter": <int>,
  "origin": <[4-digit origin code, e.g., 'ecmf']>,
  "type": <'cf'|'pf'>,
  "mode": <'real_time'|'reforecasts'>,
  "date": <[YYYYMMDD or null]>
}}
If both forecast and reforecast are needed, return a list of such dicts (one for each). If any field is not available, set it to null.

Available ECMWF parameters (use only codes from this dictionary):
{json.dumps(param_dict, indent=2)}

Task description:
{task_description}
"""
        response = openai.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
        )
        content = response.choices[0].message.content
        # Try to parse JSON from LLM output
        try:
            if content.strip().startswith('```json'):
                content = content.strip().split('```json')[1].split('```')[0]
            param_info = json.loads(content)
        except Exception:
            # fallback: try to eval
            param_info = eval(content)
        return param_info

    def _extract_metadata(self, param_info, task_description=None) -> dict:
        """
        For each param dict, call extract_ecmwf_metadata.py functions and save metadata JSONs.
        """
        if not isinstance(param_info, list):
            param_info = [param_info]
        meta_jsons = []
        for i, info in enumerate(param_info):
            param = info["parameter"]
            origin = info["origin"]
            type_ = info["type"]
            mode = info["mode"]
            # Instead of using info["level_type"], infer level_type from param code
            level_type = extract_ecmwf_metadata.get_param_type(param)
            date = info["date"]
            meta_path = os.path.join(self.output_dir, f"meta_{origin}_{param}_{type_}_{mode}.json")
            try:
                if mode == "reforecasts":
                    # Step 1: Get available model version dates
                    if level_type == "pressure_level":
                        # For pressure level, need to get available levels first
                        levels = extract_ecmwf_metadata.extract_available_levels_for_param(origin, param, type_, mode=mode)
                        level = levels[0] if levels else None
                        model_version_dates = extract_ecmwf_metadata.extract_model_version_dates(origin, param, type_, level=level)
                    else:
                        level = None
                        model_version_dates = extract_ecmwf_metadata.extract_model_version_dates(origin, param, type_)
                    if not model_version_dates:
                        raise RuntimeError(f"No model version dates found for param {param} (level: {level})")

                    # Step 2: Use LLM to select the best model version date
                    llm_prompt = f"""
Given the following ECMWF S2S reforecast download task and the available model version dates, select the best model version date to use for this download. Return only the date string (YYYY-MM-DD or YYYYMMDD), no explanation.

Task description:
{task_description}

Available model version dates:
{model_version_dates}
"""
                    response = openai.chat.completions.create(
                        model=self.model,
                        messages=[{"role": "user", "content": llm_prompt}]
                    )
                    selected_model_version_date = response.choices[0].message.content.strip().split("\n")[0]
                    # Validate selection
                    if selected_model_version_date not in model_version_dates:
                        selected_model_version_date = model_version_dates[0]
                    # Step 3: Extract hindcast dates using the selected model version date
                    meta = extract_ecmwf_metadata.extract_reforecast_metadata_for_model_version(
                        origin, param, type_, model_version_date=selected_model_version_date, level=level, outpath=meta_path)
                    # Save hindcast dates as a separate JSON file if present
                    hindcast_dates = meta.get("hindcast_dates") or meta.get("hdate")
                    if hindcast_dates:
                        hindcast_path = os.path.join(self.output_dir, f"hindcast_dates_{origin}_{param}_{type_}_{mode}.json")
                        with open(hindcast_path, "w", encoding="utf-8") as f:
                            json.dump(hindcast_dates, f, indent=2)
                        self.log(f"Saved hindcast dates to {hindcast_path}")
                else:
                    # For surface or pressure_level variables, identify available levels and use one for metadata extraction
                    if level_type == "pressure_level":
                        levels = extract_ecmwf_metadata.extract_available_levels_for_param(origin, param, type_, mode=mode)
                        level = levels[0] if levels else None
                        meta = extract_ecmwf_metadata.extract_realtime_metadata_for_model_version(
                            origin, param, type_, level=level, outpath=meta_path)
                    else:
                        # For surface, do not check or use levels; just extract metadata
                        meta = extract_ecmwf_metadata.extract_realtime_metadata_for_model_version(
                            origin, param, type_, level=None, outpath=meta_path)
                meta_jsons.append(meta_path)
            except Exception as e:
                raise RuntimeError(f"Metadata extraction failed for {info}: {e}")
        return meta_jsons

    def _generate_code_with_llm(self, task_description, param_info, meta_jsons):
        """
        Use LLM to generate the download code, providing the task, param info, and metadata paths.
        Each metadata JSON is described with its file name and a summary of its content to help the LLM reduce API call errors.
        """
        def get_common_prompt_instructions():
            """
            Get common instructions used in multiple prompts
            Returns:
                str: Common prompt instructions
            """
            available_params = """
Available Parameters:
The followings are available parameters (param code) from the datasource:
    (1) Type of level = Pressure levels
    - Geopotential height (156), Specific humidity (133), Temperature (130), U component of wind (131), V component of wind (132), Vertical velocity (135)
    (2) Type of level = Surface
    - 10 metre U wind component (165), 10 metre V wind component (166), Convective precipitation (228143), Land-sea mask (172), Maximum temperature at 2 metres in the last 6 hours (121), Mean sea level pressure (151), Minimum temperature at 2 metres in the last 6 hours (122), Orography (228002), Snowfall water equivalent (228144), Soil type (43), Surface long-wave (thermal) radiation downwards (175), Surface net long-wave (thermal) radiation (177), Surface net short-wave (solar) radiation (176), Surface pressure (134), Surface runoff (174008), Surface short-wave (solar) radiation downwards (169), Time-integrated eastward turbulent surface stress (180), Time-integrated northward turbulent surface stress (181), Time-integrated surface latent heat net flux (147), Time-integrated surface sensible heat net flux (146), Top net long-wave (thermal) radiation (179), Total Precipitation (228228), Water runoff and drainage (228205)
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

Special Instructions for Data Downloading:
- If the subtask involves data download, you must use the `ecmwf-api-client` library or the provided download tool.
- Only include the required fields below in the API call (do not add any others, especially 'area'):
    - class: s2
    - dataset: s2s
    - date: <date range for real-time/model init date for hindcast> (If error occurs, try with different date within the target period; For sub-seasonal forecasts are typically initialized 2 weeks before the target period.)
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
    - hdate: <yyyy-mm-dd> (only for hindcast, specify a list of dates in previous years that match the time of year and structure of your real-time forecast)
    - number: <number of ensemble members> (only for perturbed hindcast, use '/'-separated list for multiple members)
- For hindcast data, ensure the hdate field is before the date.
- Do not include any other fields.

Guideline for Setting 'date' and 'hdate' Fields in Requests:
 1. date field
  - Purpose: Specifies the initialization date of your real-time (current) forecast.
  - How to Set: Set date to the date when you wish to issue the actual forecast.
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
    - Generate a README.md file in the `data` directory (same as a directory for downloaded files).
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
        common_instructions = get_common_prompt_instructions()
        meta_summaries = []
        for meta_path, info in zip(meta_jsons, param_info if isinstance(param_info, list) else [param_info]):
            try:
                with open(meta_path, 'r', encoding='utf-8') as f:
                    meta_content = json.load(f)
                meta_json_str = json.dumps(meta_content)
                desc = f"File: {os.path.basename(meta_path)}\nDescription: Metadata for parameter {info['parameter']} (type: {info['level_type']}), origin: {info['origin']}, mode: {info['mode']}, type: {info['type']}. Contains available options for API call (e.g., steps, ensemble members, valid dates, etc.).\nContent: {meta_json_str[:20000]}{'... (truncated)' if len(meta_json_str) > 20000 else ''}"
            except Exception as e:
                desc = f"File: {os.path.basename(meta_path)}\nDescription: [Could not load metadata: {e}]"
            meta_summaries.append(desc)
        meta_block = '\n\n'.join(meta_summaries)
        prompt = f"""
You are an expert in ECMWF S2S data download. Given the following task, parameter info, and metadata JSONs, write a Python script that downloads the required data using the ecmwf-api-client library. 
- Use only the available options in the metadata JSONs (see file names and their content summaries below).
- The purpose of these metadata JSONs is to reduce errors in the API calls of the generated Python code.

{common_instructions}

Task description:
{task_description}

Metadata JSONs (file name, description, and content preview):
{meta_block}

Return only the Python code, with all explanations and context provided through code comments. Do not include any narrative or markdown outside the code block.
"""
        response = openai.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
        )
        code = response.choices[0].message.content
        # Remove markdown if present
        if code.strip().startswith('```python'):
            code = code.strip().split('```python')[1].split('```')[0]
        return code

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

    agent = ECMWFDownloadAgent(output_dir=outdir)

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
