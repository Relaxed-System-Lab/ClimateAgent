"""
download_code_validate_agent.py

Agent to validate ECMWF S2S download scripts by comparing script parameters with actual available metadata.
"""
import os
import sys
import json
import subprocess
import tempfile
from typing import Dict, Any
from dotenv import load_dotenv
import openai

# --- LLM interaction using OpenAI API ---
def call_llm(prompt: str, isCode: bool = False) -> str:
    """Call OpenAI LLM with a prompt and return the response as a string. If isCode is True, return only the code part."""
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("openaikey")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY or openaikey environment variable not set.")
    client = openai.OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model="gpt-4-turbo",
        messages=[{"role": "system", "content": "You are a helpful Python assistant."}, {"role": "user", "content": prompt}],
        max_tokens=1800,
        temperature=0.2,
    )
    content = response.choices[0].message.content.strip()
    if isCode:
        import re
        # Extract code block (```python ... ``` or ``` ... ```
        code_match = re.search(r"```(?:python)?\n([\s\S]+?)```", content)
        if code_match:
            return code_match.group(1).strip()
        return content  # fallback: return all if no code block
    return content

# --- Step 1: Accept download script input ---
def read_download_script(script_path: str) -> str:
    with open(script_path, 'r', encoding='utf-8') as f:
        return f.read()

# --- Step 2: LLM generates metadata extraction code ---
def generate_metadata_code(download_script: str) -> str:
    # Load ECMWF metadata extraction usage guide
    usage_guide_path = os.path.join(os.path.dirname(__file__), "data_download_agent", "extract_ecmwf_metadata_usage.md")
    with open(usage_guide_path, "r", encoding="utf-8") as f:
        usage_guide = f.read()
    # Add additional download script rules from execute_plan.py (only prompt info, not the whole code)
    # Copy the get_common_prompt_instructions() return string and available_params string directly here for prompt context
    available_params = """
Available Parameters:
The followings are available parameters (param code) from the datasource:
    (1) Type of level = Pressure levels
    - Geopotential height (156), Specific humidity (133), Temperature (130), U component of wind (131), V component of wind (132), Vertical velocity (135)
    (2) Type of level = Surface
    - 10 metre U wind component (165), 10 metre V wind component (166), Convective precipitation (228143), Land-sea mask (172), Maximum temperature at 2 metres in the last 6 hours (121), Mean sea level pressure (151), Minimum temperature at 2 metres in the last 6 hours (122), Orography (228002), Snowfall water equivalent (228144), Soil type (43), Surface long-wave (thermal) radiation downwards (175), Surface net long-wave (thermal) radiation (177), Surface net short-wave (solar) radiation (176), Surface pressure (134), Surface runoff (174008), Surface short-wave (solar) radiation downwards (169), Time-integrated eastward turbulent surface stress (180), Time-integrated northward turbulent surface stress (181), Time-integrated surface latent heat net flux (147), Time-integrated surface sensible heat net flux (146), Top net long-wave (thermal) radiation (179), Total Precipitation (228228), Water runoff and drainage (228205)
"""
    extra_rules = """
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
"""
    prompt = f"""
Given the following ECMWF S2S download script:

{download_script}

Here is the usage guide for the ECMWF metadata extraction utilities:
{usage_guide}

Here are additional rules and requirements for download scripts:
{extra_rules}

Write Python code that uses functions from extract_ecmwf_metadata.py to extract all relevant metadata (ensemble numbers, steps, dates, etc.) for every data retrieval call (there may be multiple) in the script. The code should print the metadata as a JSON object, with one entry per retrieval call.

In order to reduce unnecessary API calls to ecmwf, the code should:
 - Only extract metadata for the model version date closest to (but not after) the real-time forecast date for reforecast data.
 - For surface parameters, only extract metadata for one possible combination of parameters and levels.
"""
    return call_llm(prompt, isCode=True)

# --- Step 3: Run generated code to obtain metadata ---
def run_generated_code(code: str) -> Dict[str, Any]:
    with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False) as tmp:
        tmp.write(code)
        tmp_path = tmp.name
    try:
        result = subprocess.run([sys.executable, tmp_path], capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            raise RuntimeError(f"Generated code failed: {result.stderr}")
        # Expect the code to print a JSON object
        return json.loads(result.stdout)
    finally:
        os.remove(tmp_path)

# --- Step 4: LLM validates script parameters vs metadata ---
def validate_script_with_metadata(download_script: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
    prompt = f"""
Given the following ECMWF S2S download script:

{download_script}

And the following available metadata (as JSON):
{json.dumps(metadata, indent=2)}

Compare the script's parameters (ensemble numbers, steps, dates, etc.) with the available metadata. If all parameters are valid, output a JSON: {{"status": "OK"}}. If there are errors, output a JSON: {{"status": "Error", "details": "[Error details and suggestions]"}}.
"""
    response = call_llm(prompt)
    try:
        return json.loads(response)
    except Exception:
        return {"status": "Error", "details": "LLM response could not be parsed as JSON."}

# --- Main orchestration ---
def validate_download_script(script_path: str) -> Dict[str, Any]:
    script = read_download_script(script_path)
    metadata_code = generate_metadata_code(script)
    metadata = run_generated_code(metadata_code)
    validation = validate_script_with_metadata(script, metadata)
    return validation

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Validate ECMWF S2S download script.")
    parser.add_argument("script_path", help="Path to the download script to validate.")
    args = parser.parse_args()
    result = validate_download_script(args.script_path)
    print(json.dumps(result, indent=2))
    # print(result)
