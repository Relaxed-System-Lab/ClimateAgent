"""
CDSAPIDownloadAgent: Generates code for CDS (Copernicus Data Store) data download subtasks using cdsapi.
"""
import os
import logging
from dotenv import load_dotenv
import openai
from .base import BaseAgent

class CDSAPIDownloadAgent(BaseAgent):
    def __init__(self, output_dir="./cdsapi_downloads", log_file="cdsapiDownloadAgent.log"):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.log_dir = os.path.join(os.path.dirname(os.path.abspath(self.output_dir)), "log")
        os.makedirs(self.log_dir, exist_ok=True)
        self.log_path = os.path.join(self.log_dir, log_file)
        logging.basicConfig(filename=self.log_path, level=logging.INFO, 
                            format='%(asctime)s %(levelname)s %(message)s')
        load_dotenv()
        openai.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "o4-mini"

    def log(self, msg):
        print(msg)
        logging.info(msg)

    def _generate_code_with_llm(self, task_description, metadata=None):
        """
        Use LLM to generate the download code, providing the task description and (optionally) extracted metadata.
        """
        metadata_str = f"\n\nCDS dataset metadata (JSON):\n{metadata}" if metadata else ""
        prompt = f"""
You are an expert in CDS (Copernicus Data Store) data download. Given the following task, write a Python script that downloads the required data using the cdsapi library.
- The code must be modular, well-structured, and include clear, descriptive comments explaining each step and function.
- Use only the required fields for the cdsapi call (see https://cds.climate.copernicus.eu/api-how-to for reference).
- All necessary imports must be included at the top of the script.
- All code should be directly executable.
- After downloading, create or update a README.md file in the data directory, listing the files and a brief description of their contents.
- If the dataset or variable is not available, the script should print a clear error message.
- Important: Note that the `cdsapi.Client` only supports `retrieve` method.

Task description:
{task_description}
{metadata_str}

Return only the Python code, with all explanations and context provided through code comments. Do not include any narrative or markdown outside the code block.
"""
        self.log(prompt)
        response = openai.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
        )
        code = response.choices[0].message.content
        if code.strip().startswith('```python'):
            code = code.strip().split('```python')[1].split('```')[0]
        return code

    def _get_dataset_name_with_llm(self, task_description):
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
        response = openai.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}]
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
        import time
        import json
        import os

        url = f"https://cds.climate.copernicus.eu/datasets/{dataset_name}?tab=download"
        self.log(f"Extracting metadata from: {url}")
        options = Options()
        options.add_argument('--headless')
        options.add_argument('--disable-gpu')
        driver = webdriver.Chrome(options=options)
        driver.get(url)
        time.sleep(5)  # Wait for page to load; adjust as needed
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
                driver.quit()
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
        driver.quit()
        return fields

    def _save_metadata_json(self, metadata, dataset_name):
        import json
        data_dir = os.path.join(self.output_dir, 'data')
        os.makedirs(data_dir, exist_ok=True)
        json_path = os.path.join(data_dir, f'{dataset_name}_metadata.json')
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2)
        self.log(f"Saved metadata JSON to {json_path}")
        return json_path

    def run(self, task_description: str, subtask_idx: int) -> dict:
        logs = []
        try:
            self.log("Step 1: Getting dataset name with LLM...")
            dataset_name = self._get_dataset_name_with_llm(task_description)
            logs.append(f"Identified dataset: {dataset_name}")

            self.log("Step 2: Extracting dataset metadata with Selenium...")
            metadata = self._extract_cds_dataset_metadata(dataset_name)
            metadata_path = self._save_metadata_json(metadata, dataset_name)
            logs.append(f"Extracted metadata for dataset: {dataset_name}")

            self.log("Step 3: Generating download code with LLM (with metadata)...")
            code = self._generate_code_with_llm(task_description, metadata=metadata)
            code_file = os.path.join(self.output_dir, f'download_script_{subtask_idx}.py')
            base, ext = os.path.splitext(code_file)
            suffix = 1
            while os.path.exists(code_file):
                code_file = f"{base}_{suffix}{ext}"
                suffix += 1
            with open(code_file, 'w', encoding='utf-8') as f:
                f.write(code)
            logs.append(f"Generated download code for subtask: {task_description}")
            self.log(f"Download code saved to {code_file}")

            self.log("Step 4: Validating generated code (syntax check)...")
            compile(code, code_file, 'exec')
            self.log("Code validation passed.")

            result = {
                "protocol_version": getattr(self, 'protocol_version', '1.0'),
                "status": "ok",
                "code": code,
                "code_path": code_file,
                "outputs": [code_file],
                "result": None,
                "error": None,
                "error_type": None,
                "traceback": None,
                "logs": logs,
                "metadata": {}
            }
            import hashlib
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
            import hashlib
            desc_str = str(task_description)
            desc_hash = hashlib.md5(desc_str.encode('utf-8')).hexdigest()[:8]
            safe_log_filename = f"cdsapi_download_{desc_hash}.log"
            log_path = os.path.join(self.log_dir, safe_log_filename)
            with open(log_path, 'a', encoding='utf-8') as f:
                for line in logs:
                    f.write(line + "\n")
            return result
