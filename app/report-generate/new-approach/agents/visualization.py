from .base import BaseAgent
from .utils import extract_code_blocks
import os
import hashlib
import json
import openai
from dotenv import load_dotenv
from .token_usage import chat_completions_create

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
                relpath = os.path.relpath(fpath, root_dir)  # Ensure relpath is always defined
                try:
                    with open(fpath, 'r', encoding='utf-8') as f:
                        content = f.read()
                    if len(content) > max_chars:
                        content = content[:max_chars] + '... (truncated)'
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
    def __init__(self, output_dir=None, token_usage_tracker=None):
        super().__init__()
        if output_dir is not None:
            self.log_dir = os.path.join(output_dir, 'log')
            self.code_dir = os.path.join(output_dir, 'code')
            os.makedirs(self.log_dir, exist_ok=True)
            os.makedirs(self.code_dir, exist_ok=True)
        load_dotenv()
        openai.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "gpt-5" #"o4-mini"
        self.token_usage_tracker = token_usage_tracker

    def log(self, msg, output_dir=None):
        log_dir = self.log_dir if hasattr(self, 'log_dir') else (os.path.join(output_dir, 'log') if output_dir else None)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
            log_path = os.path.join(log_dir, 'visualization.log')
            with open(log_path, 'a', encoding='utf-8') as f:
                f.write(msg + "\n")

    def resolve_user_data_path(self, relative_path):
        base_dir = os.path.join(os.path.dirname(__file__), "..", "experiments")
        user_data_dir = os.path.join(base_dir, "user_provided_data")
        return os.path.abspath(os.path.join(user_data_dir, os.path.normpath(relative_path)))

    def run(
        self,
        main_task,
        subtask,
        subtask_idx,
        previous_subtasks,
        relevant_codes,
        output_dir,
        debug_mode=False,
        error_message=None,
        previous_code=None,
        n_candidates=4,
        *,
        orchestrator_attempt: int = 1,
        use_context: bool = True,
    ):
        logs = []
        # If subtask is a dict and has input_path, normalize it
        if isinstance(subtask, dict) and "input_path" in subtask:
            orig_path = subtask["input_path"]
            resolved_path = self.resolve_user_data_path(orig_path)
            subtask["input_path"] = resolved_path
            if not os.path.exists(resolved_path):
                logs.append(f"ERROR: User-provided data not found: {resolved_path}")
                return {"status": "error", "error": f"User-provided data not found: {resolved_path}", "logs": logs}
        try:
            if not use_context:
                previous_subtasks = []
                relevant_codes = []

            if use_context:
                # Gather all README.md files under output dir
                all_readmes = gather_all_readmes(output_dir)
                dir_tree = get_directory_tree(output_dir)
                prev_code_dict = {}
                code_dir = os.path.join(output_dir, 'code')
                if os.path.exists(code_dir):
                    for fname in os.listdir(code_dir):
                        if fname.endswith('.py') and fname.startswith('subtask_'):
                            fpath = os.path.join(code_dir, fname)
                            with open(fpath, 'r', encoding='utf-8') as f:
                                prev_code_dict[fname] = '```' + f.read() + '```'
            else:
                all_readmes = ""
                dir_tree = ""
                prev_code_dict = {}
            # Compose prompt
            prompt = (
                f"You are responsible for fully executing the following visualization/reporting subtask.\n"
                f"You must generate all required plots, Markdown, and outputs as specified, and ensure all results are saved and documented as described below.\n\n"
                "Requirements:\n"
                "- Assume code is run from the task root ([output_dir]).\n"
                "- Save all outputs (figures, CSVs, Markdown) in code_output/.\n"
                "- For every output file, create or update a README.md in its directory describing the outputs.\n"
                "- The final output must be a Markdown report named final_report.md in code_output/, containing all relevant analysis and images.\n\n"
                "- IMPORTANT: All user-provided data (files or directories) must be loaded from the directory experiments/user_provided_data/. If the user specifies a file or directory, always assume it is located under experiments/user_provided_data/ and use the relative path from there.\n\n"
                "- IMPORTANT: Return only the Python code, with all explanations and context provided through code comments. Do NOT include any narrative, markdown, or code block markers (no triple backticks) outside the code. The output must be a valid, directly runnable Python script.\n\n"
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
            # --- Multiple candidate generation and debugging logic ---
            response = chat_completions_create(
                openai,
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                n=n_candidates,
                token_usage_tracker=self.token_usage_tracker,
                token_usage_context={
                    "agent": "visualization_agent",
                    "subtask_idx": subtask_idx,
                    "attempt": orchestrator_attempt,
                    "stage": "generate_candidates",
                },
            )
            candidates = []
            for idx, choice in enumerate(response.choices):
                code = choice.message.content
                # Strip markdown code block markers and any non-Python preamble
                if code.strip().startswith('```python'):
                    code = code.strip().split('```python')[1].split('```')[0]
                elif code.strip().startswith('```'):
                    code = code.strip().split('```')[1].split('```')[0]
                # Remove any leading markdown or text before the first 'import' or 'def' or shebang
                lines = code.splitlines()
                for i, line in enumerate(lines):
                    if line.strip().startswith(('import ', 'def ', '#!', 'from ')):
                        code = '\n'.join(lines[i:])
                        break
                code_file = os.path.join(self.code_dir, f"subtask_{subtask_idx}_{self._short_hash(subtask)}_viz_cand{idx}.py")
                with open(code_file, 'w', encoding='utf-8') as f:
                    f.write(code)
                candidates.append({'code': code, 'code_path': code_file})
            errors = []
            max_debug_attempts = 5
            for idx, cand in enumerate(candidates):
                debug_attempts = 0
                last_error = None
                code = cand['code']
                code_path = cand['code_path']
                while debug_attempts < max_debug_attempts:
                    try:
                        result = self._run_python(code_path)
                        self.log(f"Candidate {idx+1} succeeded.", output_dir)
                        logs.append(f"Candidate {idx+1} succeeded.")
                        return {
                            "protocol_version": self.protocol_version,
                            "status": "ok",
                            "code": code,
                            "code_path": code_path,
                            "outputs": [code_path],
                            "result": result,
                            "error": None,
                            "error_type": None,
                            "traceback": None,
                            "logs": logs,
                            "metadata": {}
                        }
                    except Exception as e:
                        last_error = str(e)
                        self.log(f"Candidate {idx+1} debug attempt {debug_attempts+1} failed: {last_error}", output_dir)
                        logs.append(f"Candidate {idx+1} debug attempt {debug_attempts+1} failed: {last_error}")
                        errors.append((idx, last_error))
                        # Regenerate code for this candidate with error feedback
                        debug_attempts += 1
                        if debug_attempts < max_debug_attempts:
                            debug_prompt = prompt + f"\nPrevious error for candidate {idx+1}:\n{last_error}\n"
                            debug_response = chat_completions_create(
                                openai,
                                model=self.model,
                                messages=[{"role": "user", "content": debug_prompt}],
                                n=1,
                                token_usage_tracker=self.token_usage_tracker,
                                token_usage_context={
                                    "agent": "visualization_agent",
                                    "subtask_idx": subtask_idx,
                                    "attempt": orchestrator_attempt,
                                    "stage": f"debug_regen_cand{idx}_attempt{debug_attempts}",
                                },
                            )
                            new_code = debug_response.choices[0].message.content
                            if new_code.strip().startswith('```python'):
                                new_code = new_code.strip().split('```python')[1].split('```')[0]
                            code = new_code
                            code_path = os.path.join(self.code_dir, f"subtask_{subtask_idx}_{self._short_hash(subtask)}_viz_cand{idx}_debug{debug_attempts}.py")
                            with open(code_path, 'w', encoding='utf-8') as f:
                                f.write(code)
                # If all debug attempts fail for this candidate, continue to next candidate
            self.log("All visualization candidates failed.", output_dir)
            logs.append("All visualization candidates failed.")
            return {
                "protocol_version": self.protocol_version,
                "status": "error",
                "code": None,
                "code_path": None,
                "outputs": [],
                "result": None,
                "error": str(errors),
                "error_type": "AllCandidatesFailed",
                "traceback": None,
                "logs": logs,
                "metadata": {}
            }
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

    def _run_python(self, script_path):
        import subprocess
        result = subprocess.run(
            ["python", script_path],
            cwd=os.path.dirname(script_path),
            capture_output=True,
            text=True,
            timeout=600
        )
        if result.returncode != 0:
            raise RuntimeError(f"Script failed: {result.stderr}")
        return result.stdout
