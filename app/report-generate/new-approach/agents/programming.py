"""
LLMProgrammingAgent: Generates code for analysis/processing subtasks.
"""
import os
import json
import shutil
import traceback
from datetime import datetime
from dotenv import load_dotenv
import openai
from .utils import get_directory_tree
from .base import BaseAgent
import hashlib

class LLMProgrammingAgent(BaseAgent):
    def __init__(self, output_dir, debug_mode=False):
        """
        Initialize the LLMProgrammingAgent.
        Args:
            output_dir (str): Output directory for code and logs.
            debug_mode (bool): Enable debug mode for code regeneration.
        """
        self.output_dir = output_dir
        self.code_dir = os.path.join(output_dir, 'code')
        self.code_output_dir = os.path.join(output_dir, 'code_output')
        self.log_dir = os.path.join(output_dir, 'log')
        os.makedirs(self.code_dir, exist_ok=True)
        os.makedirs(self.code_output_dir, exist_ok=True)
        os.makedirs(self.log_dir, exist_ok=True)
        self.readme_path = os.path.join(output_dir, 'README.md')
        load_dotenv()
        openai.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "o4-mini"
        self.debug_mode = debug_mode

    def run(self, main_task, subtask, subtask_idx, debug_mode=False, error_message=None, previous_code=None):
        logs = []
        try:
            # No persistent context.json is used; reconstruct context from arguments and file system
            previous_codes = {}
            code_dir = self.code_dir
            for fname in os.listdir(code_dir):
                if fname.endswith('.py') and fname.startswith('subtask_'):
                    fpath = os.path.join(code_dir, fname)
                    with open(fpath, 'r', encoding='utf-8') as f:
                        previous_codes[fname] = '```' + f.read() + '```'
            # Gather all README.md files under output dir
            all_readmes = self._gather_all_readmes(self.output_dir)
            dir_tree = get_directory_tree(self.output_dir)
            prompt = self._build_prompt(main_task, subtask, previous_codes, dir_tree, all_readmes, debug_mode, error_message, subtask_idx=subtask_idx, previous_code=previous_code)
            # Use a safe filename for the code file (subtask number + hash of subtask)
            subtask_hash = hashlib.md5(subtask.encode('utf-8')).hexdigest()[:8]
            code_file = os.path.join(self.code_dir, f"subtask_{subtask_idx}_{subtask_hash}.py")
            if debug_mode and os.path.exists(code_file):
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                old_code_file = os.path.join(self.code_dir, f"subtask_{subtask_idx}_{subtask_hash}_old_{timestamp}.py")
                shutil.move(code_file, old_code_file)
            self.log(f"subtask_{subtask_idx}_{subtask_hash}", f"prompt used for generating a code: {prompt}")
            response = openai.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}]
            )
            code = response.choices[0].message.content
            if code.strip().startswith('```python'):
                code = code.strip().split('```python')[1].split('```')[0]
            with open(code_file, 'w', encoding='utf-8') as f:
                f.write(code)
            self.log(f"subtask_{subtask_idx}_{subtask_hash}", f"Written code: {code}")
            self._update_code_readme(subtask, code)
            summary = self._summarize_change(debug_mode, error_message)
            logs.append(f"Generated code for subtask: {subtask}")
            self.log(f"subtask_{subtask_idx}_{subtask_hash}", summary)
            # Uniform protocol output
            result = {
                "protocol_version": self.protocol_version,
                "status": "ok",
                "code": code,
                "code_path": code_file,
                "outputs": [code_file],
                "result": summary,
                "error": None,
                "error_type": None,
                "traceback": None,
                "logs": logs,
                "metadata": {}
            }
            # Write log file with safe filename
            log_path = os.path.join(self.log_dir, f"subtask_{subtask_idx}_{subtask_hash}.log")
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
            # Write log file with safe filename (error case)
            log_path = os.path.join(self.log_dir, f"subtask_{subtask_idx}_{subtask_hash}.log")
            with open(log_path, 'a', encoding='utf-8') as f:
                for line in logs:
                    f.write(line + "\n")
            return self.enforce_protocol(result)

    def log(self, subtask, msg):
        """
        Log a message for a subtask.
        Args:
            subtask (str): Subtask name.
            msg (str): Log message.
        """
        import hashlib
        subtask_hash = hashlib.md5(subtask.encode('utf-8')).hexdigest()[:8]
        log_path = os.path.join(self.log_dir, f"{subtask_hash}.log")
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(f"[{datetime.now()}] {msg}\n")

    def _build_prompt(self, main_task, subtask, previous_codes, dir_tree, readme_summary, debug_mode, error_message, subtask_idx=None, previous_code=None):
        """
        Build the LLM prompt for code generation.
        Args:
            main_task (str): Main user task.
            subtask (str): Subtask.
            previous_codes (dict): Previous code for subtasks.
            dir_tree (str): Directory tree string.
            readme_summary (str): README summary.
            debug_mode (bool): Debug mode flag.
            error_message (str): Error message from previous run.
        Returns:
            str: Prompt for LLM.
        """
        system_prompt = (
            "You are an expert Python programmer and agent developer. "
            "You are programming for predicting and forecasting atmospheric phenomena in climatology. "
            "Downloads from ECMWF datasets are already handled by the data download agent. "
            "Do not write code to download climate data."
            "General Requirements for the Code:\n"
            "- The code must be modular, well-structured, and include clear, descriptive comments explaining each step and function.\n"
            "- Follow Python best practices for readability, maintainability, and efficiency.\n"
            "- Use appropriate scientific/data libraries (e.g., numpy, pandas, matplotlib, xarray, etc.).\n"
            "- All necessary imports must be included at the top of the script.\n"
            "- All code should be directly executable.\n"
            "- All downloaded data files must be saved in the 'data' subdirectory of the current task folder. Do not save data files elsewhere.\n"
            "- Make sure to set encoding to 'utf-8' when writing the file.\n"
            "- IMPORTANT: Assume the code will be run from the [output_dir] (the task root), NOT from [output_dir]/code. All relative paths should be constructed accordingly.\n"
            "- IMPORTANT: For every output file (such as figures, plots, CSVs, etc.) generated in code_output or any output directory, also create or update a readme.md file in that directory describing the outputs.\n"
        )
        prompt = f"""
{system_prompt}

Write a python script that executes the given **subtask**.
Return only the Python code, with all explanations and context provided through code comments. Do not include any narrative or markdown outside the code block.

Main task:
{main_task}

Subtask:
{subtask}

Previous subtasks and codes:
{json.dumps(previous_codes) if previous_codes else 'None'}

Directory structure:
{dir_tree}

README.md summary:
{readme_summary}
"""
        if debug_mode:
            prev_code_key = None
            if subtask_idx is not None:
                for k in previous_codes:
                    if k.startswith(f"subtask_{subtask_idx}_"):
                        prev_code_key = k
                        break
            prev_code = previous_code or (previous_codes.get(prev_code_key) if prev_code_key else None)
            prompt += f"\nThis is a debug run. The previous code for this subtask failed with the following error message:\n{error_message}\n"
            if prev_code:
                prompt += f"Here is the previous code that failed:\n```python\n{prev_code}\n```\n"
            prompt += "You may either improve the previous code or generate a new one from scratch. At the top of the code, add a comment summarizing what was changed or fixed."
        prompt += "\nAll output files generated by the code must be saved in the [output directory]/code_output directory. After saving the code, update or create a README.md file in [output directory]/code describing the generated code."
        return prompt

    def _update_code_readme(self, subtask, code):
        """
        Update or create a README.md for the generated code.
        Args:
            subtask (str): Subtask name.
            code (str): Generated code.
        """
        readme_path = os.path.join(self.code_dir, 'README.md')
        lines = []
        if os.path.exists(readme_path):
            with open(readme_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        lines.append(f"\n## {subtask} ({datetime.now().strftime('%Y-%m-%d %H:%M')})\n")
        lines.append(f"- Code file: {subtask}.py\n")
        lines.append(f"- Description: {self._extract_code_description(code)}\n")
        with open(readme_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)

    def _extract_code_description(self, code):
        """
        Extract a description from the code (docstring or first comment).
        Args:
            code (str): Code string.
        Returns:
            str: Description string.
        """
        import re
        docstring = re.findall(r'"""(.*?)"""', code, re.DOTALL)
        if docstring:
            return docstring[0].strip().replace('\n', ' ')
        comment = re.findall(r'#(.*)', code)
        if comment:
            return comment[0].strip()
        return code[:100].replace('\n', ' ')

    def _summarize_change(self, debug_mode, error_message):
        """
        Summarize the change for logging/debugging.
        Args:
            debug_mode (bool): Debug mode flag.
            error_message (str): Error message from previous run.
        Returns:
            str: Summary string.
        """
        if debug_mode:
            return f"Debug mode: fixed code based on error: {error_message}"
        else:
            return "Initial code generation."

    def _gather_all_readmes(self, root_dir, max_chars=2000):
        """
        Recursively gather all README.md and readme.md files under root_dir and concatenate their contents (truncated).
        Returns:
            str: Combined README content.
        """
        readmes = []
        for dirpath, _, filenames in os.walk(root_dir):
            for fname in filenames:
                if fname.lower() in ('readme.md', 'readme.md'):
                    fpath = os.path.join(dirpath, fname)
                    try:
                        with open(fpath, 'r', encoding='utf-8') as f:
                            content = f.read()
                        if len(content) > max_chars:
                            content = content[:max_chars] + '... (truncated)'
                        relpath = os.path.relpath(fpath, root_dir)
                        readmes.append(f"# {relpath}\n{content}\n")
                    except Exception as e:
                        readmes.append(f"# {relpath}\n[Error reading file: {e}]\n")
        return '\n'.join(readmes)
