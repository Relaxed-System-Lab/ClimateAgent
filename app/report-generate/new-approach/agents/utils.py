"""
Utility functions shared by agent classes (parameter formatting, directory tree, README summarization, etc).
"""
import os

def format_available_params(params_dict):
    """
    Format the available parameters for inclusion in LLM prompts.
    Args:
        params_dict (dict): Dictionary of parameter groups and codes.
    Returns:
        str: Formatted string for prompt context.
    """
    lines = []
    for group, params in params_dict.items():
        lines.append(f"- {group}:")
        for code, name in params.items():
            lines.append(f"    {code}: {name}")
    return "\n".join(lines)

def get_directory_tree(root_dir):
    """
    Recursively get the directory tree as a string for LLM context.
    Args:
        root_dir (str): Root directory path.
    Returns:
        str: Directory tree as a string.
    """
    tree = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        level = dirpath.replace(root_dir, '').count(os.sep)
        indent = '    ' * level
        tree.append(f"{indent}{os.path.basename(dirpath)}/")
        for f in filenames:
            tree.append(f"{indent}    {f}")
    return '\n'.join(tree)

def summarize_readme(readme_path, subtask=None, max_chars=2000):
    """
    Summarize the README.md file for LLM context.
    Args:
        readme_path (str): Path to README.md
        subtask (str, optional): Subtask name for context (not used)
        max_chars (int): Maximum characters to include
    Returns:
        str: Summary of README.md
    """
    if not os.path.exists(readme_path):
        return ""
    with open(readme_path, 'r', encoding='utf-8') as f:
        content = f.read()
    if len(content) > max_chars:
        summary = content[:max_chars] + "... (truncated)"
    else:
        summary = content
    return summary

def extract_code_blocks(relevant_codes):
    """
    Given a list of file paths or code strings, extract and concatenate code blocks for LLM context.
    """
    code_blocks = []
    for item in relevant_codes:
        if os.path.isfile(item):
            with open(item, 'r', encoding='utf-8') as f:
                code_blocks.append(f"# {os.path.basename(item)}\n" + f.read())
        else:
            code_blocks.append(item)
    return '\n\n'.join(code_blocks)

def read_readme(readme_path, max_chars=2000):
    """
    Read up to max_chars from a README.md file for LLM context.
    """
    if not os.path.exists(readme_path):
        return ""
    with open(readme_path, 'r', encoding='utf-8') as f:
        return f.read()[:max_chars]
