from .base import BaseAgent
from .utils import extract_code_blocks
import os
import hashlib
import json
import openai
from dotenv import load_dotenv

def get_directory_tree(root_dir):
    tree = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        level = dirpath.replace(root_dir, '').count(os.sep)
        indent = '    ' * level
        tree.append(f"{indent}{os.path.basename(dirpath)}/")
        for f in filenames:
            tree.append(f"{indent}    {f}")
    return '\n'.join(tree)

def gather_all_readmes(root_dir, max_chars=2000):
    readmes = []
    for dirpath, _, filenames in os.walk(root_dir):
        for fname in filenames:
            if fname.lower() == 'readme.md':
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

class LLMVisualizationAgent(BaseAgent):
    """
    LLM-based agent that generates Python code to create Markdown reports with visualizations/plots as specified in a subtask.
    Inputs:
        - main_task: str
        - subtask: str
        - subtask_idx: int
        - previous_subtasks: list[str]
        - relevant_codes: list[str] (file paths or code strings)
        - output_dir: str (directory containing data/ and README.md)
    Output:
        - Python code (str) that generates a Markdown report with requested plots/visualizations
    """
    def __init__(self, output_dir=None):
        super().__init__()
        if output_dir is not None:
            self.log_dir = os.path.join(output_dir, 'log')
            self.code_dir = os.path.join(output_dir, 'code')
            os.makedirs(self.log_dir, exist_ok=True)
            os.makedirs(self.code_dir, exist_ok=True)
        load_dotenv()
        openai.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "gpt-4.1"

    def log(self, msg, output_dir=None):
        log_dir = self.log_dir if hasattr(self, 'log_dir') else (os.path.join(output_dir, 'log') if output_dir else None)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
            log_path = os.path.join(log_dir, 'visualization.log')
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(msg + "\n")

    def run(self, main_task, subtask, subtask_idx, previous_subtasks, relevant_codes, output_dir):
        logs = []
        try:
            # Gather all README.md files under output dir
            all_readmes = gather_all_readmes(output_dir)
            dir_tree = get_directory_tree(output_dir)
            # Prepare previous codes as in programming agent
            prev_code_dict = {}
            code_dir = os.path.join(output_dir, 'code')
            if os.path.exists(code_dir):
                for fname in os.listdir(code_dir):
                    if fname.endswith('.py') and fname.startswith('subtask_'):
                        fpath = os.path.join(code_dir, fname)
                        with open(fpath, 'r', encoding='utf-8') as f:
                            prev_code_dict[fname] = '```' + f.read() + '```'
            # Compose prompt
            prompt = (
                f"You are responsible for fully executing the following visualization/reporting subtask.\n"
                f"You must generate all required plots, Markdown, and outputs as specified, and ensure all results are saved and documented as described below.\n\n"
                "Requirements:\n"
                "- Assume code is run from the task root ([output_dir]).\n"
                "- Save all outputs (figures, CSVs, Markdown) in code_output/.\n"
                "- For every output file, create or update a README.md in its directory describing the outputs.\n"
                "- The final output must be a Markdown report named final_report.md in code_output/, containing all relevant analysis and images.\n\n"
                f"Subtask to execute (Subtask Index: {subtask_idx}):\n{subtask}\n\n"
                f"Main Task:\n{main_task}\n\n"
                "Context:\n"
                "--- Previous Subtasks ---\n"
                f"{json.dumps(previous_subtasks, indent=2)}\n\n"
                "--- Previous Codes (truncated if long) ---\n"
                f"{json.dumps({k: (v[:500] + '... (truncated)' if len(v) > 600 else v) for k, v in prev_code_dict.items()}, indent=2) if prev_code_dict else 'None'}\n\n"
                "--- Directory Structure ---\n"
                f"{dir_tree}\n\n"
                "--- Key README.md Summaries (truncated if long) ---\n"
                f"{all_readmes}\n\n"
                "Generate a complete Python script that accomplishes the above, using the context provided.\n"
            )
            self.log(f"Prompt for subtask {subtask_idx}:\n{prompt}", output_dir)
            response = openai.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}]
            )
            code = response.choices[0].message.content
            if code.strip().startswith('```python'):
                code = code.strip().split('```python')[1].split('```')[0]
            code_file = os.path.join(self.code_dir, f"subtask_{subtask_idx}_{self._short_hash(subtask)}_viz.py")
            with open(code_file, 'w', encoding='utf-8') as f:
                f.write(code)
            self.log(f"Generated visualization code for subtask: {subtask}", output_dir)
            logs.append(f"Generated visualization code for subtask: {subtask}")
            result = {
                "protocol_version": self.protocol_version,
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
            subtask_hash = hashlib.md5(subtask.encode('utf-8')).hexdigest()[:8]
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
            subtask_hash = hashlib.md5(subtask.encode('utf-8')).hexdigest()[:8]
            log_path = os.path.join(self.log_dir, f"subtask_{subtask_idx}_{subtask_hash}.log")
            with open(log_path, 'a', encoding='utf-8') as f:
                for line in logs:
                    f.write(line + "\n")
            return self.enforce_protocol(result)

    def _short_hash(self, text, length=8):
        return hashlib.sha256(text.encode('utf-8')).hexdigest()[:length]
