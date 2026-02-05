"""
CDSAPIDownloadAgent: Generates code for CDS (Copernicus Data Store) data download subtasks using cdsapi.
"""
import os
from dotenv import load_dotenv
import openai
from .base import BaseAgent
from .logger_utils import get_agent_logger
from .token_usage import chat_completions_create

class CDSAPIDownloadAgent(BaseAgent):
    def __init__(self, output_dir="./cdsapi_downloads", log_file="cdsapi_download_agent.log", token_usage_tracker=None):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.log_dir = os.path.join(os.path.dirname(os.path.abspath(self.output_dir)), "log")
        os.makedirs(self.log_dir, exist_ok=True)
        self.log_path = os.path.join(self.log_dir, log_file)
        self.logger = get_agent_logger("CDSAPIDownloadAgent", self.log_dir, log_file)
        load_dotenv()
        openai.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "o4-mini"
        self.token_usage_tracker = token_usage_tracker

    def log(self, msg, level="info"):
        print(msg)
        getattr(self.logger, level)(msg)

    def _generate_code_with_llm(self, task_description, metadata=None, n_samples=8, *, subtask_idx=None, orchestrator_attempt=None):
        """
        Use LLM to generate multiple download code samples, providing the task description and (optionally) extracted metadata.
        Returns a list of code samples (strings).
        """
        metadata_str = f"\n\nCDS dataset metadata (JSON):\n{metadata}" if metadata else ""
        prompt = f"""
You are an expert in CDS (Copernicus Data Store) data download. Given the following task, write a Python script that downloads the required data using the cdsapi library.
- The code must be modular, well-structured, and include clear, descriptive comments explaining each step and function.
- Use only the required fields for the cdsapi call (see https://cds.climate.copernicus.eu/api-how-to for reference).
- All necessary imports must be included at the top of the script.
- All code should be directly executable.
- The script must be runnable as: python [code_name].py (with no arguments). Do not require or parse any command-line arguments.
- All downloaded data files and the README.md must be saved in the directory: [DATA_DIR], which will be the current working directory when the script is run (e.g., experiments/task_YYYYMMDD_HHMMSS/data). Do not use ../user_provided_data or any other directory.
- The script must use the current working directory (os.getcwd()) or a provided variable for all output paths.
- After downloading, create or update a README.md file in the data directory, listing the files and a brief description of their contents.
- If the dataset or variable is not available, the script should print a clear error message.
- Important: Note that the `cdsapi.Client` only supports `retrieve` method.
- **At the end of the script, print to stdout a single line containing a JSON array of the absolute paths of all files that were downloaded by the script.** For example: print(json.dumps(["/path/to/file1", "/path/to/file2"]))
- Do not print anything else to stdout after this line. This is required for downstream automation and cleanup.

Task description:
{task_description}
{metadata_str}

Return only the Python code, with all explanations and context provided through code comments. Do not include any narrative or markdown outside the code block.
        """
        self.log(prompt)
        response = chat_completions_create(
            openai,
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            n=n_samples,
            token_usage_tracker=self.token_usage_tracker,
            token_usage_context={
                "agent": "cdsapi_download_agent",
                "subtask_idx": subtask_idx,
                "attempt": orchestrator_attempt,
                "stage": "generate_code",
            },
        )
        code_samples = []
        for choice in response.choices:
            code = choice.message.content
            if code.strip().startswith('```python'):
                code = code.strip().split('```python')[1].split('```')[0]
            code_samples.append(code)
        return code_samples

    def _get_dataset_name_with_llm(self, task_description, *, subtask_idx=None, orchestrator_attempt=None):
        """
        Use LLM to determine the most appropriate CDS dataset name for the given task description,
        providing the list of available datasets for selection.
        """
        import json
        # Load dataset info from cds_datasets.json (assume same directory as this file)
        datasets_path = os.path.join(os.path.dirname(__file__), 'cds_datasets.json')
        with open(datasets_path, 'r', encoding='utf-8') as f:
            datasets = json.load(f)
        dataset_list_str = '\n'.join([
            f"- {d['dataset']} (URL: {d['url']})" for d in datasets
        ])
        prompt = f"""
You are an expert in the Copernicus Data Store (CDS). Given the following task description and the list of available datasets, return ONLY the most appropriate CDS dataset name (as used in the CDS URL, e.g., 'reanalysis-era5-single-levels').
- Only choose from the provided list. Do not invent new dataset names.
- Do not include any explanation or extra text.

        Available datasets:\n{dataset_list_str}\n\nTask description:\n{task_description}
"""
        self.log(f"LLM dataset name prompt: {prompt}")
        response = chat_completions_create(
            openai,
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            token_usage_tracker=self.token_usage_tracker,
            token_usage_context={
                "agent": "cdsapi_download_agent",
                "subtask_idx": subtask_idx,
                "attempt": orchestrator_attempt,
                "stage": "get_dataset_name",
            },
        )
        dataset_name = response.choices[0].message.content.strip()
        return dataset_name

    def _extract_cds_dataset_metadata(self, dataset_name):
        """
        Extract CDS dataset metadata by parsing the __NEXT_DATA__ JSON script on the dataset page.
        Returns a JSON-serializable dict of the metadata, using both the name and value for each option.
        """
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        import time
        import json
        import os

        url = f"https://cds.climate.copernicus.eu/datasets/{dataset_name}?tab=download"
        self.log(f"Extracting metadata from: {url}")
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--disable-gpu')
        driver = webdriver.Chrome(options=options)
        try:
            driver.get(url)
            # Wait up to 20 seconds for the __NEXT_DATA__ element to be present
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.ID, "__NEXT_DATA__"))
            )
            # Save the HTML for debugging
            html_debug_path = os.path.join(self.output_dir, f'{dataset_name}_cds_form_debug.html')
            with open(html_debug_path, 'w', encoding='utf-8') as f:
                f.write(driver.page_source)
            self.log(f"Saved CDS form HTML to {html_debug_path}")
            fields = []
            try:
                # Extract the __NEXT_DATA__ script content
                next_data_script = driver.find_element(By.ID, "__NEXT_DATA__")
                next_data_json = json.loads(next_data_script.get_attribute('innerHTML'))
                # Traverse to formConfiguration (structure may change, so be defensive)
                form_config = None
                try:
                    form_config = next_data_json['props']['pageProps']['formConfiguration']
                except Exception:
                    # Try alternative paths if needed
                    for k in ['props', 'pageProps']:
                        next_data_json = next_data_json.get(k, next_data_json)
                    form_config = next_data_json.get('formConfiguration', None)
                if not form_config:
                    self.log("Could not find formConfiguration in __NEXT_DATA__ JSON.")
                    return []
                for field in form_config:
                    label = field.get('label', field.get('name', 'Unknown Field')).strip()
                    name = field.get('name', label)
                    field_type = field.get('type', '')
                    options_list = []
                    # Handle fields with allowed values
                    if 'details' in field and 'values' in field['details']:
                        values = field['details']['values']
                        options_list = list(values)
                    elif field_type == 'text':
                        options_list = ['[free text]']
                    if name and options_list:
                        fields.append({"name": name, "label": label, "options": options_list})
                self.log(f"Extracted {len(fields)} fields from CDS __NEXT_DATA__ JSON.")
            except Exception as e:
                self.log(f"Metadata extraction error: {e}")
            return fields
        finally:
            driver.quit()

    def _save_metadata_json(self, metadata, dataset_name):
        import json
        data_dir = os.path.join(self.output_dir, 'data')
        os.makedirs(data_dir, exist_ok=True)
        json_path = os.path.join(data_dir, f'{dataset_name}_metadata.json')
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2)
        self.log(f"Saved metadata JSON to {json_path}")
        return json_path

    def run(self, task_description: str, subtask_idx: int, *, orchestrator_attempt: int = 1) -> dict:
        """
        Multi-step robust workflow: extract params, fetch metadata, generate code with context.
        Now generates multiple code samples, validates each, and executes all valid samples in an ensemble/hybrid fashion.
        Returns the first successful result, but also aggregates all outputs for further use.
        """
        import subprocess
        import hashlib
        import threading
        import queue
        import json
        import re
        logs = []
        try:
            self.log("Step 1: Getting dataset name with LLM...")
            dataset_name = self._get_dataset_name_with_llm(
                task_description,
                subtask_idx=subtask_idx,
                orchestrator_attempt=orchestrator_attempt,
            )
            logs.append(f"Identified dataset: {dataset_name}")

            self.log("Step 2: Extracting dataset metadata with Selenium...")
            metadata = self._extract_cds_dataset_metadata(dataset_name)
            metadata_path = self._save_metadata_json(metadata, dataset_name)
            logs.append(f"Extracted metadata for dataset: {dataset_name}")

            self.log("Step 3: Generating multiple download code samples with LLM (with metadata)...")
            code_samples = self._generate_code_with_llm(
                task_description,
                metadata=metadata,
                n_samples=4,
                subtask_idx=subtask_idx,
                orchestrator_attempt=orchestrator_attempt,
            )
            code_files = []
            validation_results = []
            valid_code_samples = []
            valid_code_files = []
            # Save and validate each code sample
            for idx, code in enumerate(code_samples):
                code_file = os.path.join(self.output_dir, f'download_script_attempt_{subtask_idx}_{idx+1}.py')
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
            logs.append(f"Generated and syntax-validated {len(code_samples)} code samples for subtask: {task_description}")
            self.log(f"All code samples saved. Validation results: {validation_results}")

            # --- Ensemble/Hybrid Execution Implementation ---
            # Run all valid code samples in parallel (or sequentially if needed), collect their outputs, and return the first successful result.
            # This is modular and can be extended to more advanced ensemble logic if desired.
            results_queue = queue.Queue()
            threads = []
            execution_results = []

            def run_code_sample(code_file, idx):
                try:
                    # Each script is run in a subprocess; output and errors are captured
                    proc = subprocess.run([
                        'python', code_file
                    ], capture_output=True, text=True, timeout=600)
                    result = {
                        'index': idx,
                        'file': code_file,
                        'returncode': proc.returncode,
                        'stdout': proc.stdout,
                        'stderr': proc.stderr
                    }
                    results_queue.put(result)
                except Exception as e:
                    results_queue.put({
                        'index': idx,
                        'file': code_file,
                        'returncode': -1,
                        'stdout': '',
                        'stderr': str(e)
                    })

            # Launch threads for each valid code sample
            for idx, code_file in enumerate(valid_code_files):
                t = threading.Thread(target=run_code_sample, args=(code_file, idx))
                t.start()
                threads.append(t)

            # Collect results as they finish, but store by index to preserve order
            results_by_index = {}
            for _ in range(len(valid_code_files)):
                res = results_queue.get()
                idx = res.get('index')
                results_by_index[idx] = res
            # Wait for all threads to finish
            for t in threads:
                t.join()
            # Reconstruct execution_results in the order of valid_code_files
            execution_results = [results_by_index[i] for i in range(len(valid_code_files))]

            # --- Parse outputs for downloaded file paths and clean up unsuccessful runs (robust version) ---
            downloaded_files_by_sample = []  # List of lists of file paths, order matches valid_code_files
            for res in execution_results:
                file_list = []
                try:
                    # Robust: parse only the last non-empty line of stdout as JSON
                    stdout = res.get('stdout', '')
                    lines = [l for l in stdout.strip().splitlines() if l.strip()]
                    if lines:
                        last_line = lines[-1]
                        try:
                            file_list = json.loads(last_line)
                            if not isinstance(file_list, list):
                                file_list = []
                        except Exception:
                            file_list = []
                    else:
                        file_list = []
                except Exception:
                    file_list = []
                downloaded_files_by_sample.append(file_list)

            # Find the first successful result (returncode == 0)
            first_success = None
            first_success_idx = None
            for idx, r in enumerate(execution_results):
                if r['returncode'] == 0:
                    first_success = r
                    first_success_idx = idx
                    break
            # Defensive: Only clean up if there was a successful run
            files_to_keep = set(downloaded_files_by_sample[first_success_idx]) if first_success_idx is not None else set()
            # Remove files created by unsuccessful code samples, but do not delete files that are also in the successful run's output
            for idx, file_list in enumerate(downloaded_files_by_sample):
                if idx == first_success_idx:
                    continue  # Keep files from the first successful script
                for fpath in file_list:
                    try:
                        if fpath not in files_to_keep and os.path.exists(fpath):
                            os.remove(fpath)
                            logs.append(f"Removed file from unsuccessful run: {fpath}")
                    except Exception as e:
                        logs.append(f"Failed to remove file {fpath}: {e}")

            # Aggregate all outputs for further use (modular for future ensemble logic)
            result = {
                "protocol_version": getattr(self, 'protocol_version', '1.0'),
                "status": "ok" if first_success else "error",
                "code": valid_code_samples[first_success['index']] if first_success else None,
                "code_path": first_success['file'] if first_success else None,
                "outputs": valid_code_files,
                "result": {
                    "all_code_samples": code_samples,
                    "validation_results": validation_results,
                    "valid_code_samples": valid_code_samples,
                    "valid_code_files": valid_code_files,
                    "execution_results": execution_results,
                    "first_success": first_success,
                    "downloaded_files_by_sample": downloaded_files_by_sample
                },
                "error": None if first_success else "No code sample succeeded at runtime.",
                "error_type": None if first_success else "RuntimeError",
                "traceback": None,
                "logs": logs,
                "metadata": {}
            }
            desc_str = str(task_description)
            desc_hash = hashlib.md5(desc_str.encode('utf-8')).hexdigest()[:8]
            safe_log_filename = f"cdsapi_download_{desc_hash}.log"
            log_path = os.path.join(self.log_dir, safe_log_filename)
            with open(log_path, 'a', encoding='utf-8') as f:
                for line in logs:
                    f.write(line + "\n")
            return result
        except Exception as e:
            import traceback as tb
            logs.append(f"ERROR: {str(e)}")
            result = {
                "protocol_version": getattr(self, 'protocol_version', '1.0'),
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
            desc_str = str(task_description)
            desc_hash = hashlib.md5(desc_str.encode('utf-8')).hexdigest()[:8]
            safe_log_filename = f"cdsapi_download_{desc_hash}.log"
            log_path = os.path.join(self.log_dir, safe_log_filename)
            with open(log_path, 'a', encoding='utf-8') as f:
                for line in logs:
                    f.write(line + "\n")
            return result
