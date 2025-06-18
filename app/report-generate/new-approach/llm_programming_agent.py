import os
import json
import shutil
import logging
from datetime import datetime
from dotenv import load_dotenv
import openai
import traceback

# Helper: recursively get directory tree as a string
def get_directory_tree(root_dir):
    tree = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        level = dirpath.replace(root_dir, '').count(os.sep)
        indent = '    ' * level
        tree.append(f"{indent}{os.path.basename(dirpath)}/")
        for f in filenames:
            tree.append(f"{indent}    {f}")
    return '\n'.join(tree)

# Helper: summarize README.md (simple, can be improved with LLM)
def summarize_readme(readme_path, subtask=None, max_chars=2000):
    if not os.path.exists(readme_path):
        return ""
    with open(readme_path, 'r', encoding='utf-8') as f:
        content = f.read()
    if len(content) > max_chars:
        summary = content[:max_chars] + "... (truncated)"
    else:
        summary = content
    # Optionally, highlight subtask-relevant sections (not implemented here)
    return summary

class LLMProgrammingAgent:
    def __init__(self, output_dir, debug_mode=False):
        self.output_dir = output_dir
        self.code_dir = os.path.join(output_dir, 'code')
        self.code_output_dir = os.path.join(output_dir, 'code_output')
        self.log_dir = os.path.join(output_dir, 'log')
        os.makedirs(self.code_dir, exist_ok=True)
        os.makedirs(self.code_output_dir, exist_ok=True)
        os.makedirs(self.log_dir, exist_ok=True)
        self.context_path = os.path.join(self.code_dir, 'context.json')
        self.readme_path = os.path.join(output_dir, 'README.md')
        load_dotenv()
        openai.api_key = os.getenv("OPENAI_API_KEY")
        self.model = "gpt-4.1"
        self.debug_mode = debug_mode

    def log(self, subtask, msg):
        log_path = os.path.join(self.log_dir, f"{subtask}.log")
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(f"[{datetime.now()}] {msg}\n")

    def load_context(self):
        if os.path.exists(self.context_path):
            with open(self.context_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {"main_task": "", "subtasks": [], "codes": {}, "code_outputs": {}, "debug_history": {}, "readme_summary": ""}

    def save_context(self, context):
        with open(self.context_path, 'w', encoding='utf-8') as f:
            json.dump(context, f, indent=2, ensure_ascii=False)

    def run(self, main_task, subtask, subtask_idx, debug_mode=False, error_message=None):
        try:
            context = self.load_context()
            # Update context with new subtask if needed
            if subtask not in context['subtasks']:
                context['subtasks'].append(subtask)
            # Gather previous codes
            previous_codes = {}
            for st, code_path in context.get('codes', {}).items():
                if os.path.exists(code_path):
                    with open(code_path, 'r', encoding='utf-8') as f:
                        previous_codes[st] = f.read()
            # Summarize README
            readme_summary = summarize_readme(self.readme_path, subtask)
            context['readme_summary'] = readme_summary
            # Directory tree
            dir_tree = get_directory_tree(self.output_dir)
            # Prepare LLM prompt
            prompt = self._build_prompt(main_task, subtask, previous_codes, dir_tree, readme_summary, debug_mode, error_message)
            # If debugging, handle old code renaming
            code_file = os.path.join(self.code_dir, f"subtask_{subtask_idx}_{self._short_hash(subtask)}.py")
            if debug_mode and os.path.exists(code_file):
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                old_code_file = os.path.join(self.code_dir, f"subtask_{subtask_idx}_{self._short_hash(subtask)}_old_{timestamp}.py")
                shutil.move(code_file, old_code_file)
            # Call LLM
            response = openai.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}]
            )
            code = response.choices[0].message.content
            # Remove markdown if present
            if code.strip().startswith('```python'):
                code = code.strip().split('```python')[1].split('```')[0]
            # Save code
            with open(code_file, 'w', encoding='utf-8') as f:
                f.write(code)
            context['codes'][subtask] = code_file
            # Update README in code dir
            self._update_code_readme(subtask, code)
            # Log summary of changes if debug
            summary = self._summarize_change(debug_mode, error_message)
            self.log(f"subtask_{subtask_idx}_{self._short_hash(subtask)}", summary)
            # Save context
            self.save_context(context)
            return {"status": "ok", "code_path": code_file, "summary": summary}
        except Exception as e:
            tb = traceback.format_exc()
            self.log(f"subtask_{subtask_idx}_{self._short_hash(subtask)}", f"ERROR: {str(e)}\n{tb}")
            return {"status": "error", "error": str(e), "traceback": tb}

    def _build_prompt(self, main_task, subtask, previous_codes, dir_tree, readme_summary, debug_mode, error_message):
        # Load context for injection
        context = self.load_context()
        context_summary = json.dumps(context, indent=2)[:1500]  # Truncate if too long
        system_prompt = (
            "You are an expert Python programmer and agent developer. "
            f"You are working on a climate report generation task. The orchestrating agent has created a root folder for this task at: {self.output_dir}\n"
            "Use the following subfolders:\n"
            "  - code/: for all generated scripts and notebooks\n"
            "  - code_output/: for all outputs produced by code (figures, CSVs, logs, etc.)\n"
            "  - data/: for all downloaded datasets (e.g., ECMWF files)\n"
            "Do not write files outside these folders. Always use relative paths from the task root.\n"
            "Before starting, review the current context below (from context.json), which contains:\n"
            "  - Previous subtasks and their outputs\n"
            "  - File locations and summaries\n"
            "  - Any errors or user feedback\n"
            "After your subtask completes, update context.json with new outputs, file paths, and errors.\n"
            "General Requirements for the Code:\n"
            "- The code must be modular, well-structured, and include clear, descriptive comments explaining each step and function.\n"
            "- Follow Python best practices for readability, maintainability, and efficiency.\n"
            "- Use appropriate scientific/data libraries (e.g., numpy, pandas, matplotlib, xarray, etc.).\n"
            "- All necessary imports must be included at the top of the script.\n"
            "- All code should be directly executable.\n"
            "- All downloaded data files must be saved in the 'data' subdirectory of the current task folder. Do not save data files elsewhere.\n"
            "- Make sure to set encoding to 'utf-8' when writing the file.\n"
        )
        prompt = f"""
{system_prompt}

Current context (from context.json):
{context_summary}

Main task:
{main_task}

Subtask:
{subtask}

Previous subtasks and codes:
{json.dumps(previous_codes, indent=2) if previous_codes else 'None'}

Directory structure:
{dir_tree}

README.md summary:
{readme_summary}
"""
        if debug_mode:
            prompt += f"\nThis is a debug run. The previous code for this subtask failed with the following error message:\n{error_message}\nYou may either improve the previous code or generate a new one from scratch. At the top of the code, add a comment summarizing what was changed or fixed."
        prompt += "\nAll output files generated by the code must be saved in the [output directory]/code_output directory. After saving the code, update or create a README.md file in [output directory]/code describing the generated code."
        return prompt

    def _update_code_readme(self, subtask, code):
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
        # Simple: extract first docstring or comment block
        import re
        docstring = re.findall(r'"""(.*?)"""', code, re.DOTALL)
        if docstring:
            return docstring[0].strip().replace('\n', ' ')
        comment = re.findall(r'#(.*)', code)
        if comment:
            return comment[0].strip()
        return code[:100].replace('\n', ' ')

    def _summarize_change(self, debug_mode, error_message):
        if debug_mode:
            return f"Debug mode: fixed code based on error: {error_message}"
        else:
            return "Initial code generation."

# Example usage:
# agent = LLMProgrammingAgent(output_dir="/path/to/output")
# result = agent.run(main_task, subtask, debug_mode=False)
# print(result)
