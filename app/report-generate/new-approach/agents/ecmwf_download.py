"""
ECMWFDownloadAgent: Generates code for ECMWF S2S data download subtasks.
"""
import os
import json
import logging
import traceback
from dotenv import load_dotenv
import openai
from data_download_agent.extract_ecmwf_metadata import PARAMS, get_param_type, extract_available_levels_for_param, extract_realtime_metadata_for_model_version, extract_model_version_dates, extract_reforecast_metadata_for_model_version
import hashlib
import datetime

from .base import BaseAgent
from .utils import format_available_params
from .logger_utils import get_agent_logger
from .token_usage import chat_completions_create

# Model/Database to origin code mapping for S2S data sources
MODEL_ORIGIN_MAPPING = {
    "BoM": "ammc",
    "CMA": "babj",
    "CNRM": "lfpw",
    "CPTEC": "sbbc",
    "ECCC": "cwao",
    "ECMWF": "ecmf",
    "HMCR": "cmcm",
    "IAP-CAS": "anso",
    "ISAC-CNR": "isac",
    "JMA": "rjtd",
    "KMA": "rksl",
    "NCEP": "kwbc",
    "UKMO": "egrr"
}

AVAILABLE_PARAMS_TEXT = format_available_params(PARAMS)

class ECMWFDownloadAgent(BaseAgent):
    def __init__(self, output_dir="./ecmwf_downloads", log_file="ecmwf_download_agent.log", token_usage_tracker=None):
        """
        Initialize the ECMWFDownloadAgent.
        Args:
            output_dir (str): Output directory for downloads and logs.
            log_file (str): Log file name.
        """
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.log_dir = os.path.join(os.path.dirname(os.path.abspath(self.output_dir)), "log")
        os.makedirs(self.log_dir, exist_ok=True)
        self.log_path = os.path.join(self.log_dir, log_file)
        self.logger = get_agent_logger("ECMWFDownloadAgent", self.log_dir, log_file)
        load_dotenv()
        openai.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "o4-mini" # "gpt-4.1"
        self.token_usage_tracker = token_usage_tracker

    def log(self, msg, level="info"):
        """
        Log a message to the agent's log file and print it.
        Args:
            msg (str): Log message.
        """
        print(msg)
        getattr(self.logger, level)(msg)

    def _extract_param_info(self, task_description: str, *, subtask_idx=None, orchestrator_attempt=None) -> dict:
        """
        Use LLM to extract parameter, model, type, and date info from the task description.
        Returns a dict or list of dicts with parameter extraction results.
        """
        param_dict = PARAMS
        mapping_str = """Model/Database to origin code mapping:\n""" + "\n".join([f"- {k}: {v}" for k, v in MODEL_ORIGIN_MAPPING.items()])
        prompt = f"""
You are an expert in ECMWF S2S data. Given the following download task description and the available ECMWF parameter dictionary, extract the required download parameters in this JSON format:
{{
  "parameter": <int>,
  "origin": <4-digit origin code, e.g., 'ecmf'>,
  "type": <'cf'|'pf'> (Note. if the task requires both control and perturbed forecasts, return two dicts with type 'cf' and 'pf'),
  "mode": <'real_time'|'reforecasts'>,
  "date": <YYYYMMDD or null>
}}
If both forecast and reforecast are needed, return a list of such dicts (one for each). You can set null only for the date field.

Available ECMWF parameters (use only codes from this dictionary):
{json.dumps(param_dict, indent=2)}

IMPORTANT: Always use the correct 'origin' code for the requested model/database.
{mapping_str}
(Always use the correct origin code for the requested model/database. For IAP-CAS, use origin="anso". Do NOT use origin="ecmf" unless ECMWF is specifically requested.)

Task description:
{task_description}
"""
        response = chat_completions_create(
            openai,
            model="gpt-4.1",
            messages=[{"role": "user", "content": prompt}],
            token_usage_tracker=self.token_usage_tracker,
            token_usage_context={
                "agent": "data_download_agent",
                "subtask_idx": subtask_idx,
                "attempt": orchestrator_attempt,
                "stage": "extract_param_info",
            },
        )
        content = response.choices[0].message.content
        print(content)
        try:
            if content.strip().startswith('```json'):
                content = content.strip().split('```json')[1].split('```')[0]
            param_info = json.loads(content)
        except Exception as e:
            self.log(f"LLM output could not be parsed as JSON. Output was:\n{content}")
            raise ValueError(f"Failed to parse LLM output as JSON: {e}\nLLM output: {content}")
        return param_info

    def _extract_metadata(self, param_info, task_description=None, parallel=True, *, subtask_idx=None, orchestrator_attempt=None) -> dict:
        """
        For each param dict, call extract_ecmwf_metadata.py functions and save metadata JSONs.
        Returns a list of metadata file paths. Parallelized for I/O-bound operations (Selenium, file I/O).
        Set parallel=False to debug sequentially.
        """
        import concurrent.futures
        import os
        if not isinstance(param_info, list):
            param_info = [param_info]
        meta_jsons = [None] * len(param_info)
        errors = [None] * len(param_info)

        def process_one(i, info):
            try:
                param = info["parameter"]
                origin = info["origin"]
                type_ = info["type"]
                mode = info["mode"]
                level_type = get_param_type(param)
                date = info["date"]
                meta_path = os.path.join(self.output_dir, f"meta_{origin}_{param}_{type_}_{mode}.json")
                meta_path = os.path.abspath(meta_path)
                paths = []
                # Check if main metadata JSON already exists
                if mode == "reforecasts":
                    hindcast_path = None
                    selected_model_version_date = None
                    if level_type and level_type[1] == "pressure_level":
                        levels = extract_available_levels_for_param(origin, param, type_, mode=mode)
                        level = levels[0] if levels else None
                        model_version_dates = extract_model_version_dates(origin, param, type_, level=level)
                    else:
                        level = None
                        model_version_dates = extract_model_version_dates(origin, param, type_)
                    if not model_version_dates:
                        msg = f"WARNING: No model version dates found for param {param} (level: {level}). Skipping this parameter."
                        self.log(msg)
                        return (i, [], msg)
                    llm_prompt = f"""
Given the following ECMWF S2S reforecast download task and the available model version dates, select the best model version date to use for this download. 
**Important:** The model version date must be one of the available model version dates listed below. Select the most recent available date that is strictly before the date (or date range) mentioned in the subtask. Only return the date string (YYYY-MM-DD), with no explanation or extra text.

Task description:
{task_description}

Available model version dates:
{model_version_dates}
"""
                    response = chat_completions_create(
                        openai,
                        model="gpt-4.1",
                        messages=[{"role": "user", "content": llm_prompt}],
                        token_usage_tracker=self.token_usage_tracker,
                        token_usage_context={
                            "agent": "data_download_agent",
                            "subtask_idx": subtask_idx,
                            "attempt": orchestrator_attempt,
                            "stage": "select_model_version_date",
                        },
                    )
                    self.log(f"LLM prompt for model version date selection:\n{llm_prompt}")
                    self.log(f"LLM response: {response.choices[0].message.content}")
                    print("LLM prompt for model version date selection:\n" + llm_prompt)
                    print("LLM response: " + response.choices[0].message.content)
                    selected_model_version_date = response.choices[0].message.content.strip().split("\n")[0]
                    if selected_model_version_date not in model_version_dates:
                        selected_model_version_date = model_version_dates[0]
                    hindcast_path = os.path.join(
                        self.output_dir,
                        f"hindcast_dates_{origin}_{param}_{type_}_{mode}_{selected_model_version_date}.json"
                    )
                    # Always extract metadata and hindcast, do not skip if files exist
                    meta = extract_reforecast_metadata_for_model_version(
                        origin, param, type_, model_version_date=selected_model_version_date, level=level, outpath=meta_path)
                    self.log(f"Saved metadata JSON to {meta_path}")
                    paths.append(meta_path)
                    # Hindcast extraction
                    with open(meta_path, 'r', encoding='utf-8') as f:
                        meta = json.load(f)
                    hindcast_dates = meta.get("hindcast_dates") or meta.get("hdate")
                    if hindcast_dates:
                        hindcast_json = {
                            "selected_model_version_date": selected_model_version_date,
                            "hindcast_dates": hindcast_dates
                        }
                        with open(hindcast_path, "w", encoding="utf-8") as f:
                            json.dump(hindcast_json, f, indent=2)
                        self.log(f"Saved hindcast dates to {hindcast_path}")
                        paths.append(hindcast_path)
                else:
                    # For real_time or other modes
                    if level_type and level_type[1] == "pressure_level":
                        levels = extract_available_levels_for_param(origin, param, type_, mode=mode)
                        level = levels[0] if levels else None
                    else:
                        level = None
                    meta = extract_realtime_metadata_for_model_version(
                        origin, param, type_, level=level, outpath=meta_path)
                    self.log(f"Saved metadata JSON to {meta_path}")
                    paths.append(meta_path)
                return (i, paths, None)
            except Exception as e:
                return (i, [], f"Metadata extraction failed for {info}: {e}")

        if parallel:
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
                futures = [executor.submit(process_one, i, info) for i, info in enumerate(param_info)]
                for fut in concurrent.futures.as_completed(futures):
                    i, paths, err = fut.result()
                    if err:
                        errors[i] = err
                    else:
                        meta_jsons[i] = paths
        else:
            for i, info in enumerate(param_info):
                i, paths, err = process_one(i, info)
                if err:
                    errors[i] = err
                else:
                    meta_jsons[i] = paths

        for err in errors:
            if err:
                self.log(f"ERROR: {err}")
        # Flatten the list of lists, filter out None/empty
        all_paths = [p for paths in meta_jsons if paths for p in paths]
        if not all_paths:
            raise RuntimeError("All metadata extraction tasks failed. See log for details.")
        return all_paths

    def _generate_code_with_llm(self, task_description, param_info, meta_jsons, n_samples=8, *, subtask_idx=None, orchestrator_attempt=None):
        """
        Use LLM to generate multiple download code samples, providing the task, param info, and metadata paths.
        Returns a list of code samples (strings).
        """
        def get_common_prompt_instructions():
            mapping_str = """Model/Database to origin code mapping:\n""" + "\n".join([f"- {k}: {v}" for k, v in MODEL_ORIGIN_MAPPING.items()])
            return f"""
General Requirements for the Code:
- The code must be modular, well-structured, and include clear, descriptive comments explaining each step and function.
- Follow Python best practices for readability, maintainability, and efficiency.
- Use appropriate scientific/data libraries (e.g., numpy, pandas, matplotlib, xarray, etc.).
- All necessary imports must be included at the top of the script.
- All code should be directly executable, with all necessary fields and values filled in.
- The script must be runnable as: python [code_name].py (with no arguments). Do not require or parse any command-line arguments.
- All downloaded data files must be saved in the 'data' subdirectory of the current task folder. Do not save data files elsewhere.
- Do NOT use 'experiments/user_provided_data' for any downloaded data outputs. That directory is reserved for user-provided data only.
- All relative paths should be constructed relative to the directory the code is running. Don't use absolute paths.

IMPORTANT: For efficiency, always batch all required parameters and levels into a single API call using '/'-separated lists for 'param' and 'levelist'. Do NOT make a separate retrieve call for each parameter or level unless required by the API. Only loop over forecast type (cf/pf) or origin if absolutely necessary.

Available parameters (with codes):
{AVAILABLE_PARAMS_TEXT}

IMPORTANT: Always use the correct 'origin' code for the requested model/database.\n{mapping_str}\n(Always use the correct origin code for the requested model/database. For IAP-CAS, use origin=\"anso\". Do NOT use origin=\"ecmf\" unless ECMWF is specifically requested.)

Special Instructions for Data Downloading:
- If the subtask involves data download, you must use the `ecmwf-api-client` library or the provided download tool.
- Only include the required fields below in the API call (do not add any others, especially 'area'):
    - class: s2
    - dataset: s2s
    - date: <date range for real-time|model version date for hindcast> 
    - expver: prod
    - levelist: <level range> (only for pl, omit for sfc)
    - levtype: <sfc|pl> (if requesting both, call API separately for each)
    - model: glob
    - origin: <origin> (e.g. anso, ecmf, kwbc)
    - param: <parameter> (if requesting multiple parameters, call API separately for each)
    - step: <step range> (use a '/'-separated list of step values; for details, please refer to the instructions below)
    - stream: <enfo|enfh> (enfo: realtime, enfh: hindcast)
    - time: '00:00:00'
    - type: <cf|pf> (cf: control, pf: perturbed)
    - target: <target file name>
    - hdate: <yyyy-mm-dd> (only for hindcast, specify a list of hindcast initialization dates)
    - number: <number of ensemble members> (only for perturbed hindcast, use '/'-separated list for multiple members e.g. "1/2/3/4/5", maximum 15 members allowed)
- Do not include any other fields.

Guideline for Setting 'date', 'hdate', and 'step' Fields in Requests:
1. Real-Time Forecast Setting
  - Goal: Retrieve the real-time forecast initialized on a specific date, using the operational model version available on that date.
  - How to Set Parameters:
    A. `date` field: Real-time forecast start date (model initialization date)
    B. `hdate` field: Do not include in the request (leave it out)
    C. You may specify the date range in the `date` field.
2. Hindcast (Reforecast) Setting
  - Goal: Retrieve hindcast (reforecast) data for a set of past years, typically for statistical skill assessment or calibration.
  - How to Set Parameters:    
    A. `date` field: Model version date (the "reference" version to use for all requested forecasts, real-time and hindcast). e.g. "2025-06-19"
    B. `hdate` field: Hindcast initialization dates (use `hindcast_dates` fields in data/hindcast_dates_..._YYYY-MM-DD.json files) e.g. "2024-06-19/2023-06-19/2022-06-19"
    C. You cannot set multiple dates in the `date` field for hindcast requests. It must be a single date.
    D. **Important:** For `date` field, not all model version dates (even a date in a task description) are available. You must select a date from the available dates listed in the metadata! 
       (Hint. Alternative model version date is already chosen. Pay attention to <selected_model_version_date> from file names `hindcast_dates_<origin>_<param>_<type>_<mode>_<selected_model_version_date>`).
    E. Never set date and hdate to the same value in a request.
3. `step` field
  - Goal: Specifies the forecast lead time in hours from the `date`. It determines for which time period or forecast range you want to retrieve model output.
  - How to Set: 
    - For daily-averaged parameters:
      - Use hour ranges that represent 24-hour periods.
      - Example: "384-408/408-432/432-456/456-480/480-504/504-528"
    - For instantaneous or accumulated parameters:
      - Use single time steps in hours.
      - Example: "0/6/12/18"
  
For Download Tasks, add this information in comments before the code:
- Dataset: <Dataset name, Model name, S2S sets, Statistical Process>
- Source: <Source code (e.g. anso, ecmf, kwbc)>
- Level: <sfc / pl>
- Type: <cf / pf>
- Period: e.g. Week 2 of March 2025 (8 March 2025 to 14 March 2025)
- Variables: List each variable and its parameter code

After Downloading the Data / After outputing files (csv, txt, etc.):
 1. Create / Update a README.md File:
    - Generate a README.md file in the `data` directory (same as a directory for downloaded files).
    - If there is an existing README.md file, append the new information to it.
 2. Contents of the README:
    - Directory Structure: List all downloaded data (or generated) files and specify the directory path where each file is located.
    - File Descriptions: For each downloaded (or generated) file, provide a brief description of its contents or purpose (e.g., what kind of data it contains, its source, or its intended use).
    - For each downloaded GRIB file:
        - Using `cfgrib` library, extract and include a summary of its metadata (e.g., variable names, dimensions, time range) in the README using cfgrib.
        - If possible, preview the first and last few records/rows and include them in the README.
        - **Tip:**
          1. Avoid dictionary-style access
           - Use attribute access (e.g., grb.name) instead of grb["name"]; the latter often causes Key/value not found errors.
          2. Handle missing attributes gracefully:
          3. Always use try/except: 
            - Wrap access to any metadata field in a try/except block. Some attributes might not exist in all GRIB files.
          4. Print available attributes for unknown files

    - For other file types (csv, txt, etc.), provide a similar preview or summary appropriate for the file type.

        When Writing the File:
         1. Make sure to set encoding to 'utf-8' when writing the file.
"""
        common_instructions = get_common_prompt_instructions()
        def contract_json_arrays(obj, max_items=8, head=3, tail=3):
            """
            Recursively contract large arrays in a JSON-like object.
            Arrays longer than max_items are shown as [first N, ..., last N].
            """
            if isinstance(obj, list):
                if len(obj) > max_items:
                    return obj[:head] + ["..."] + obj[-tail:]
                else:
                    return [contract_json_arrays(x, max_items, head, tail) for x in obj]
            elif isinstance(obj, dict):
                return {k: contract_json_arrays(v, max_items, head, tail) for k, v in obj.items()}
            else:
                return obj
        meta_summaries = []
        seen = set()
        # Only summarize each meta_json file once
        for meta_path in meta_jsons:
            meta_path_abs = os.path.abspath(meta_path)
            if meta_path_abs in seen:
                continue
            seen.add(meta_path_abs)
            try:
                with open(meta_path, 'r', encoding='utf-8') as f:
                    meta_content = json.load(f)
                contracted_meta = contract_json_arrays(meta_content)
                meta_json_str = json.dumps(contracted_meta, ensure_ascii=False)
                rel_meta_path = os.path.join(os.path.basename(self.output_dir), os.path.relpath(meta_path, self.output_dir))
                fname = os.path.basename(meta_path)
                desc = f"File: {rel_meta_path}\nDescription: "
                if fname.startswith("meta_"):
                    # meta_{origin}_{param}_{type_}_{mode}.json
                    parts = fname.replace("meta_", "").replace(".json", "").split("_")
                    if len(parts) >= 4:
                        desc += f"Metadata for parameter {parts[1]}, origin: {parts[0]}, mode: {parts[3]}, type: {parts[2]}. "
                elif fname.startswith("hindcast_dates_"):
                    # hindcast_dates_{origin}_{param}_{type_}_{mode}_{model_version_date}.json
                    parts = fname.replace("hindcast_dates_", "").replace(".json", "").split("_")
                    if len(parts) >= 5:
                        desc += f"Hindcast dates for parameter {parts[1]}, origin: {parts[0]}, mode: {parts[3]}, type: {parts[2]}, model_version_date: {parts[4]}. "
                desc += "Contains available options for API call (e.g., steps, ensemble members, valid dates, etc.).\nContent: " + meta_json_str
            except Exception as e:
                desc = f"File: {os.path.basename(meta_path)}\nDescription: [Could not load metadata: {e}]"
            meta_summaries.append(desc)
        meta_block = '\n\n'.join(meta_summaries)
        prompt = f"""
You are an expert in ECMWF S2S data download. Given the following task, parameter info, and metadata JSONs, write a Python script that downloads the required data using the ecmwf-api-client library. 
- Use only the available options in the metadata JSONs (see file names and their content summaries below).
- The purpose of these metadata JSONs is to reduce errors in the API calls of the generated Python code.

{common_instructions}

======================================

Metadata JSONs (file name, description, and content preview):
{meta_block}

Note. Make use of these JSONs to reduce API call errors. 

======================================

**Task description:**
{task_description}

Return only the Python code, with all explanations and context provided through code comments. Do not include any narrative or markdown outside the code block.
"""
        self.log(prompt)
        # Request n_samples completions from the LLM
        response = chat_completions_create(
            openai,
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            n=n_samples,
            token_usage_tracker=self.token_usage_tracker,
            token_usage_context={
                "agent": "data_download_agent",
                "subtask_idx": subtask_idx,
                "attempt": orchestrator_attempt,
                "stage": "generate_download_code",
            },
            # temperature=0.8 # work only for gpt-4.1, not o4-mini
        )
        code_samples = []
        for choice in response.choices:
            code = choice.message.content
            if code.strip().startswith('```python'):
                code = code.strip().split('```python')[1].split('```')[0]
            code_samples.append(code)
        return code_samples

    def _run_script(self, script_path):
        import subprocess
        import sys
        result = subprocess.run([sys.executable, script_path], capture_output=True, text=True)
        return result.stdout, result.stderr, result.returncode

    def _short_hash(self, text, length=8):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()[:length]

    def run(self, task_description: str, subtask_idx: int, *, orchestrator_attempt: int = 1) -> dict:
        """
        Multi-step robust workflow: extract params, fetch metadata, generate code with context.
        Now generates 10 code samples, validates each, and returns all syntax-valid samples for orchestrator to execute.
        """
        logs = []
        try:
            self.log("Step 1: Parsing task description with LLM...")
            param_info = self._extract_param_info(
                task_description,
                subtask_idx=subtask_idx,
                orchestrator_attempt=orchestrator_attempt,
            )
            self.log(f"Extracted param info: {param_info}")

            self.log("Step 2: Extracting ECMWF metadata...")
            meta_jsons = self._extract_metadata(
                param_info,
                task_description,
                subtask_idx=subtask_idx,
                orchestrator_attempt=orchestrator_attempt,
            )
            self.log(f"Saved metadata: {meta_jsons}")

            self.log("Step 3: Generating 10 download code samples with LLM...")
            code_samples = self._generate_code_with_llm(
                task_description,
                param_info,
                meta_jsons,
                n_samples=8,
                subtask_idx=subtask_idx,
                orchestrator_attempt=orchestrator_attempt,
            )
            code_files = []
            validation_results = []
            valid_code_samples = []
            valid_code_files = []
            # Save and validate each code sample
            for idx, code in enumerate(code_samples):
                code_file = os.path.join(self.output_dir, f'download_script_attempt_{idx+1}.py')
                with open(code_file, 'w', encoding='utf-8') as f:
                    f.write(code)
                code_files.append(code_file)
                # Validate code (syntax check only)
                try:
                    compile(code, code_file, 'exec')
                    validation_results.append({'index': idx, 'file': code_file, 'valid': True, 'error': None})
                    valid_code_samples.append(code)
                    valid_code_files.append(code_file)
                except Exception as e:
                    validation_results.append({'index': idx, 'file': code_file, 'valid': False, 'error': str(e)})
            logs.append(f"Generated and syntax-validated 10 code samples for subtask: {task_description}")
            self.log(f"All code samples saved. Validation results: {validation_results}")

            result = {
                "protocol_version": self.protocol_version,
                "status": "ok" if valid_code_samples else "error",
                "code": valid_code_samples[0] if valid_code_samples else None,
                "code_path": valid_code_files[0] if valid_code_files else None,
                "outputs": valid_code_files,
                "result": {
                    "all_code_samples": code_samples,
                    "validation_results": validation_results,
                    "valid_code_samples": valid_code_samples,
                    "valid_code_files": valid_code_files
                },
                "error": None if valid_code_samples else "No valid code sample passed syntax check.",
                "error_type": None if valid_code_samples else "SyntaxError",
                "traceback": None,
                "logs": logs,
                "metadata": {}
            }
            # Generate a safe log filename for the subtask
            now_str = datetime.datetime.now().strftime('%Y%m%dT%H%M%S')
            safe_log_filename = f"ecmwf_download_agent_subtask_{subtask_idx}_{now_str}.log"
            log_path = os.path.join(self.log_dir, safe_log_filename)
            with open(log_path, 'a', encoding='utf-8') as f:
                for line in logs:
                    f.write(line + "\n")
            return self.enforce_protocol(result)
        except Exception as e:
            import traceback as tb
            logs.append(f"ERROR: {str(e)}")
            result = {
                "protocol_version": self.protocol_version,
                "status": "error",
                "code": None,
                "code_path": None,
                "outputs": [],
                "result": None,
                "error": str(e),
                "error_type": type(e).__name__,
                "traceback": tb.format_exc(),
                "logs": logs,
                "metadata": {}
            }
            # Generate a safe log filename for the subtask (error case)
            now_str = datetime.datetime.now().strftime('%Y%m%dT%H%M%S')
            safe_log_filename = f"ecmwf_download_agent_subtask_{subtask_idx}_{now_str}.log"
            log_path = os.path.join(self.log_dir, safe_log_filename)
            with open(log_path, 'a', encoding='utf-8') as f:
                for line in logs:
                    f.write(line + "\n")
            return self.enforce_protocol(result)
