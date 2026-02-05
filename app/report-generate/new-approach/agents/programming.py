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
from .logger_utils import get_agent_logger
import hashlib
from .token_usage import chat_completions_create

class LLMProgrammingAgent(BaseAgent):
    def __init__(self, output_dir, debug_mode=False, token_usage_tracker=None):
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
        self.logger = get_agent_logger("LLMProgrammingAgent", self.log_dir, "programming_agent.log")
        load_dotenv()
        openai.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "gpt-5" # "o4-mini"
        self.debug_mode = debug_mode
        self.token_usage_tracker = token_usage_tracker

    def resolve_user_data_path(self, relative_path):
        base_dir = os.path.join(os.path.dirname(__file__), "..", "experiments")
        user_data_dir = os.path.join(base_dir, "user_provided_data")
        return os.path.abspath(os.path.join(user_data_dir, os.path.normpath(relative_path)))

    def llm_validate_code(self, code, main_task, subtask, *, subtask_idx=None, orchestrator_attempt=None):
        """
        Use LLM to validate if the code achieves the main task and subtask goal.
        Returns (is_valid, feedback).
        """
        prompt = (
            "You are an expert code reviewer. Given the following main task, subtask, and Python code, "
            "determine if the code fully achieves the intended goal. "
            "If it does, respond ONLY with 'VALID'. If not, respond with 'INVALID' and provide specific feedback on what is missing or needs improvement.\n"
            "Main task:\n" + main_task + "\n"
            "Subtask:\n" + str(subtask) + "\n"
            "Python code:\n" + code + "\n"
            "Respond with either 'VALID' or 'INVALID: <feedback>'."
        )
        response = chat_completions_create(
            openai,
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            token_usage_tracker=self.token_usage_tracker,
            token_usage_context={
                "agent": "programming_agent",
                "subtask_idx": subtask_idx,
                "attempt": orchestrator_attempt,
                "stage": "validate_code",
            },
        )
        content = response.choices[0].message.content.strip()
        if content.startswith("VALID"):
            return True, None
        elif content.startswith("INVALID"):
            feedback = content[len("INVALID"):].lstrip(": ")
            return False, feedback
        else:
            # Fallback: treat as invalid with generic feedback
            return False, "LLM response unclear: " + content

    def run(
        self,
        main_task,
        subtask,
        subtask_idx,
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
            if use_context:
                previous_codes = {}
                code_dir = self.code_dir
                for fname in os.listdir(code_dir):
                    if fname.endswith('.py') and fname.startswith('subtask_'):
                        fpath = os.path.join(code_dir, fname)
                        with open(fpath, 'r', encoding='utf-8') as f:
                            previous_codes[fname] = '```' + f.read() + '```'
                all_readmes = self._gather_all_readmes(self.output_dir)
                dir_tree = get_directory_tree(self.output_dir)
            else:
                previous_codes = None
                all_readmes = None
                dir_tree = None

            # --- Refactored: Generate multiple code candidates in a single LLM call using n parameter ---
            prompt = self._build_prompt(main_task, subtask, previous_codes, dir_tree, all_readmes, debug_mode, error_message, subtask_idx=subtask_idx, previous_code=previous_code)
            response = chat_completions_create(
                openai,
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                n=n_candidates,
                token_usage_tracker=self.token_usage_tracker,
                token_usage_context={
                    "agent": "programming_agent",
                    "subtask_idx": subtask_idx,
                    "attempt": orchestrator_attempt,
                    "stage": "generate_candidates",
                },
            )
            candidates = []
            for idx, choice in enumerate(response.choices):
                code = choice.message.content
                if code.strip().startswith('```python'):
                    code = code.strip().split('```python')[1].split('```')[0]
                subtask_hash = hashlib.md5(subtask.encode('utf-8')).hexdigest()[:8]
                code_path = os.path.join(self.code_dir, f"subtask_{subtask_idx}_{subtask_hash}_cand{idx}.py")
                with open(code_path, 'w', encoding='utf-8') as f:
                    f.write(code)
                candidates.append({'code': code, 'code_path': code_path, 'subtask_hash': subtask_hash})
            # Filter/validate candidates (syntax check)
            valid_candidates = []
            for cand in candidates:
                try:
                    compile(cand["code"], cand["code_path"], 'exec')
                    valid_candidates.append(cand)
                except Exception as e:
                    self.log(f"subtask_{subtask_idx}_{cand['subtask_hash']}", f"Syntax error: {e}", level="error")
            if not valid_candidates:
                logs.append("ERROR: All code candidates failed syntax check.")
                return {"status": "error", "error": "All code candidates failed syntax check.", "logs": logs}
            # LLM-rank candidates
            candidates = self.llm_rank_candidates(candidates, main_task, subtask, subtask_idx, orchestrator_attempt=orchestrator_attempt)
            # Ensure we use 'candidates' consistently, not 'ranked_candidates'
            if not candidates or not isinstance(candidates, list) or not candidates[0].get('code'):
                logs.append("No valid code candidates after ranking.")
                return {
                    "status": "error",
                    "error": "No valid code candidates after ranking.",
                    "logs": logs
                }
            best_candidate = candidates[0]
            code = best_candidate['code']
            max_goal_validation_attempts = 3
            for goal_validation_attempt in range(max_goal_validation_attempts):
                if code is None or not isinstance(code, str) or not code.strip():
                    logs.append("No valid code generated in goal validation loop.")
                    return {
                        "status": "error",
                        "error": "No valid code generated in goal validation loop.",
                        "logs": logs
                    }
                is_valid, feedback = self.llm_validate_code(
                    code,
                    main_task,
                    subtask,
                    subtask_idx=subtask_idx,
                    orchestrator_attempt=orchestrator_attempt,
                )
                if is_valid:
                    break
                else:
                    logs.append(f"LLM validation feedback: {feedback}")
                    # Regenerate/polish code with feedback
                    prompt = self._build_prompt(
                        main_task, subtask, previous_codes=None, dir_tree=None, readme_summary=None,
                        debug_mode=True, error_message=feedback, subtask_idx=subtask_idx, previous_code=code
                    )
                    response = chat_completions_create(
                        openai,
                        model=self.model,
                        messages=[{"role": "user", "content": prompt}],
                        token_usage_tracker=self.token_usage_tracker,
                        token_usage_context={
                            "agent": "programming_agent",
                            "subtask_idx": subtask_idx,
                            "attempt": orchestrator_attempt,
                            "stage": f"goal_validation_regen_{goal_validation_attempt + 1}",
                        },
                    )
                    code = response.choices[0].message.content if response.choices and response.choices[0].message.content else None
            else:
                logs.append("Code did not pass LLM goal validation after multiple attempts.")
                return {
                    "status": "error",
                    "error": "Code did not pass LLM goal validation.",
                    "logs": logs
                }
            if code is None or not isinstance(code, str) or not code.strip():
                logs.append("No valid code after LLM validation loop.")
                return {
                    "status": "error",
                    "error": "No valid code after LLM validation loop.",
                    "logs": logs
                }
            # Try to run each candidate in order, stop at first success
            for cand in candidates:
                debug_attempts = 0
                max_debug_attempts = 5
                last_error = None
                while debug_attempts < max_debug_attempts:
                    try:
                        import subprocess
                        result = subprocess.run([
                            'python', cand["code_path"]
                        ], cwd=self.output_dir, capture_output=True, text=True, timeout=240)
                        if result.returncode == 0:
                            self.log(f"subtask_{subtask_idx}_{cand['subtask_hash']}", f"Execution succeeded. Output: {result.stdout}")
                            logs.append(f"Candidate {cand['subtask_hash']} succeeded. Output: {result.stdout}")
                            self._update_code_readme(subtask, cand["code"])
                            summary = self._summarize_change(debug_mode, error_message)
                            return self.enforce_protocol({
                                "protocol_version": self.protocol_version,
                                "status": "ok",
                                "code": cand["code"],
                                "code_path": cand["code_path"],
                                "outputs": [cand["code_path"]],
                                "result": summary,
                                "error": None,
                                "error_type": None,
                                "traceback": None,
                                "logs": logs,
                                "metadata": {"run_output": result.stdout}
                            })
                        else:
                            last_error = result.stderr
                            self.log(f"subtask_{subtask_idx}_{cand['subtask_hash']}", f"Execution failed (attempt {debug_attempts+1}). Stderr: {result.stderr}", level="error")
                            logs.append(f"Candidate {cand['subtask_hash']} failed (attempt {debug_attempts+1}). Error: {result.stderr}")
                    except Exception as e:
                        last_error = str(e)
                        self.log(f"subtask_{subtask_idx}_{cand['subtask_hash']}", f"Exception during execution (attempt {debug_attempts+1}): {e}", level="error")
                        logs.append(f"Candidate {cand['subtask_hash']} exception (attempt {debug_attempts+1}): {e}")
                    # Debug: Regenerate code with error context
                    debug_attempts += 1
                    if debug_attempts < max_debug_attempts:
                        # Enhanced debug prompt: include attempt count and encourage minimal fix
                        debug_prompt = self._build_prompt(
                            main_task, subtask, previous_codes, dir_tree, all_readmes, True,
                            f"[Attempt {debug_attempts}/{max_debug_attempts}] Error: {last_error}",
                            subtask_idx=subtask_idx, previous_code=cand["code"]
                        )
                        debug_prompt += ("\n---\n"
                            "This is a debugging attempt. Please fix ONLY what is necessary to resolve the error above. "
                            "Add a comment at the top of the code describing the fix. "
                            "If the error is unclear, add extra logging to help diagnose the issue. "
                            "Do not change working parts of the code.\n")
                        self.log(f"subtask_{subtask_idx}_{cand['subtask_hash']}", f"Debug attempt {debug_attempts}: Regenerating code with error: {last_error}")
                        response = chat_completions_create(
                            openai,
                            model=self.model,
                            messages=[{"role": "user", "content": debug_prompt}],
                            token_usage_tracker=self.token_usage_tracker,
                            token_usage_context={
                                "agent": "programming_agent",
                                "subtask_idx": subtask_idx,
                                "attempt": orchestrator_attempt,
                                "stage": f"debug_regen_{debug_attempts}",
                            },
                        )
                        new_code = response.choices[0].message.content
                        if new_code.strip().startswith('```python'):
                            new_code = new_code.strip().split('```python')[1].split('```')[0]
                        with open(cand["code_path"], 'w', encoding='utf-8') as f:
                            f.write(new_code)
                        cand["code"] = new_code
                # If all debug attempts fail, move to next candidate
            logs.append("ERROR: All code candidates failed to execute successfully after debugging.")
            return {"status": "error", "error": "All code candidates failed to execute after debugging.", "logs": logs}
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
            subtask_hash = hashlib.md5(str(subtask).encode('utf-8')).hexdigest()[:8]
            log_path = os.path.join(self.log_dir, f"subtask_{subtask_idx}_{subtask_hash}.log")
            with open(log_path, 'a', encoding='utf-8') as f:
                for line in logs:
                    f.write(line + "\n")
            return self.enforce_protocol(result)

    def log(self, subtask, msg, level="info"):
        import hashlib
        subtask_hash = hashlib.md5(subtask.encode('utf-8')).hexdigest()[:8]
        log_path = os.path.join(self.log_dir, f"{subtask_hash}.log")
        print(msg)
        getattr(self.logger, level)(f"[{subtask}] {msg}")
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
            "- IMPORTANT: All user-provided data (files or directories) must be loaded from the directory '../user_provided_data/'. If the user specifies a file or directory, always assume it is located under '../user_provided_data/' and use the relative path from the task root. Do NOT use 'experiments/user_provided_data/'.\n"
            "- Plotting Tip: Always place your colorbar or legend outside the main plot area using the fig.colorbar() method or by adjusting the legend’s position with bbox_to_anchor. Avoid the default positions which can overlap your plots. Use tight_layout or constrained_layout to help with spacing.\n"
            "- FILE SYSTEM CONVENTION: All outputs created by this programming agent (including processed data, intermediate results, and analysis outputs) MUST be saved in the 'code_output/' directory under the current task root. NEVER write any files to the 'data/' directory. Only download agents are allowed to write to 'data/'.\n"
        )
        prompt = f"""
{system_prompt}

Write a python script that executes the given **subtask**. At the end of the python script, include a test script to validate the generated output from the code.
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
            previous_codes_dict = previous_codes or {}
            prev_code_key = None
            if subtask_idx is not None:
                for k in previous_codes_dict:
                    if k.startswith(f"subtask_{subtask_idx}_"):
                        prev_code_key = k
                        break
            prev_code = previous_code or (previous_codes_dict.get(prev_code_key) if prev_code_key else None)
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

    def llm_rank_candidates(self, candidates, main_task, subtask, subtask_idx, *, orchestrator_attempt: int = 1):
        """
        Use LLM to rank code candidates for quality, correctness, and robustness.
        Args:
            candidates (list): List of dicts with 'code', 'code_path', 'subtask_hash'.
            main_task (str): Main user task.
            subtask (str): Subtask description.
            subtask_idx (int): Subtask index.
        Returns:
            list: Ranked list of candidates (best first).
        """
        if len(candidates) == 1:
            return candidates
        # Build ranking prompt
        prompt = (
            "You are an expert code reviewer. Given multiple Python code candidates for the same subtask, rank them from best to worst for correctness, robustness, clarity, and adherence to requirements. "
            "Return a JSON list of the indices of the candidates in best-to-worst order.\n"
            f"Main task: {main_task}\n"
            f"Subtask: {subtask}\n"
            "Candidates:"
        )
        for i, cand in enumerate(candidates):
            prompt += f"\nCandidate {i}:\n" + cand["code"]
        prompt += "\nRespond with a JSON list of indices, e.g. [2,0,1]. Do not explain."
        response = chat_completions_create(
            openai,
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            token_usage_tracker=self.token_usage_tracker,
            token_usage_context={
                "agent": "programming_agent",
                "subtask_idx": subtask_idx,
                "attempt": orchestrator_attempt,
                "stage": "rank_candidates",
            },
        )
        import re, json
        match = re.search(r'\[.*?\]', response.choices[0].message.content, re.DOTALL)
        if match:
            try:
                order = json.loads(match.group(0))
                ranked = [candidates[i] for i in order if 0 <= i < len(candidates)]
                if ranked:
                    return ranked
            except Exception as e:
                self.logger.warning(f"LLM ranking parse error: {e}")
        # Fallback: return as-is
        return candidates
