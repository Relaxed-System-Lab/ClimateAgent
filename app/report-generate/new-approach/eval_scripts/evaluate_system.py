#!/usr/bin/env python3
"""
Comprehensive evaluation system for the orchestrating agent system.

This script evaluates both code quality and report quality for system-generated results.
It supports both single task evaluation and batch evaluation of multiple tasks.
"""

import os
import json
import re
import base64
import argparse
from pathlib import Path
from dotenv import load_dotenv
from typing import Dict, List, Tuple, Optional, Any
import openai


class SystemEvaluator:
    """Evaluator for orchestrating agent system results."""
    
    def __init__(self, api_key: str = None):
        """Initialize the evaluator with OpenAI API."""
        load_dotenv()
        self.client = openai.OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))
        
    def load_task_results(self, task_dir: Path) -> Dict:
        """Load task results from a system task directory."""
        results = {}
        
        # Try to find task in evaluation_pair.json first
        evaluation_pair_file = Path("evaluation_pair.json")
        report_from_eval_pair = None
        
        if evaluation_pair_file.exists():
            try:
                with open(evaluation_pair_file, 'r', encoding='utf-8') as f:
                    eval_pairs = json.load(f)
                
                # Look for matching task
                for pair in eval_pairs:
                    sys_answer_path = Path(pair['system_generated_answer'])
                    # Check if the task directory name appears in the system answer path
                    if task_dir.name in sys_answer_path.parts:
                        # Found matching task in evaluation pair
                        if sys_answer_path.exists() and sys_answer_path.stat().st_size > 0:
                            report_from_eval_pair = sys_answer_path
                            break
            except Exception as e:
                print(f"Warning: Could not load evaluation_pair.json: {e}")
        
        # Load code files from context.json if available
        context_file = task_dir / "context.json"
        code_files_from_context = []
        
        if context_file.exists():
            try:
                with open(context_file, 'r', encoding='utf-8') as f:
                    context = json.load(f)
                
                # Extract code files from codes section (don't filter by existence yet)
                if 'codes' in context:
                    for code_id, code_path in context['codes'].items():
                        code_path_obj = Path(code_path)
                        if code_path_obj.suffix == '.py':  # Only check extension, not existence
                            code_files_from_context.append(code_path_obj)
                
                # Store original prompt from context
                if 'main_task' in context:
                    results['original_prompt'] = context['main_task']
                else:
                    results['original_prompt'] = ""
                
                # Store execution metadata
                results['execution_metadata'] = context
                
            except Exception as e:
                print(f"Warning: Could not load context.json: {e}")
                results['original_prompt'] = ""
                results['execution_metadata'] = {}
        else:
            results['original_prompt'] = ""
            results['execution_metadata'] = {}
        
        # Use code files from context.json if available, otherwise search filesystem
        if code_files_from_context:
            # Combine all code files from context.json in order
            all_code_content = []
            code_source_info = []
            
            # Sort by the original order in the codes dictionary
            sorted_code_files = []
            if 'codes' in results['execution_metadata']:
                # Sort by key (0, 1, 2, ...) to maintain order
                for code_id in sorted(results['execution_metadata']['codes'].keys(), key=lambda x: int(x)):
                    code_path_obj = Path(results['execution_metadata']['codes'][code_id])
                    
                    # If the file doesn't exist at the specified path, try to find it in the current task directory
                    if not code_path_obj.exists():
                        # Look for a file with similar name in current task directory
                        code_name = code_path_obj.name
                        potential_paths = [
                            task_dir / code_name,
                            task_dir / "code" / code_name,
                            task_dir / "code_output" / code_name
                        ]
                        
                        for potential_path in potential_paths:
                            if potential_path.exists():
                                code_path_obj = potential_path
                                break
                    
                    if code_path_obj.exists() and code_path_obj.suffix == '.py':
                        sorted_code_files.append((code_id, code_path_obj))
            
            for code_id, code_file in sorted_code_files:
                try:
                    with open(code_file, 'r', encoding='utf-8') as f:
                        code_content = f.read()
                    all_code_content.append(f"# === Code File {code_id}: {code_file.name} ===\n{code_content}")
                    code_source_info.append(f"context.json[{code_id}]:{code_file.name}")
                except Exception as e:
                    print(f"Warning: Could not read code file {code_file}: {e}")
                    all_code_content.append(f"# === Code File {code_id}: {code_file.name} (ERROR) ===\n# Error reading file: {e}")
                    code_source_info.append(f"context.json[{code_id}]:ERROR")
            
            # If no files found in context.json (due to path issues), fall back to filesystem search
            if not sorted_code_files:
                print("    Code files from context.json not found, falling back to filesystem search...")
                # Look for code files in current directory using patterns
                code_search_paths = [
                    task_dir / "code",
                    task_dir,
                    task_dir / "code_output",
                ]
                
                all_code_files = []
                for search_path in code_search_paths:
                    if search_path.exists():
                        # Look for subtask files in order
                        subtask_files = sorted(search_path.glob("subtask_*.py"))
                        all_code_files.extend(subtask_files[:4])  # Limit to avoid too many files
                        if all_code_files:
                            break
                
                for i, code_file in enumerate(all_code_files):
                    try:
                        with open(code_file, 'r', encoding='utf-8') as f:
                            code_content = f.read()
                        all_code_content.append(f"# === Code File {i}: {code_file.name} ===\n{code_content}")
                        code_source_info.append(f"filesystem[{i}]:{code_file.name}")
                    except Exception as e:
                        print(f"Warning: Could not read code file {code_file}: {e}")
            
            if all_code_content:
                results['code_to_evaluate'] = "\n\n".join(all_code_content)
                results['code_source'] = " | ".join(code_source_info)
                print(f"  Combined {len(all_code_content)} code files")
            else:
                results['code_to_evaluate'] = ""
                results['code_source'] = 'none_found'
                
        else:
            # Fallback: Look for code files in various locations
            code_search_paths = [
                task_dir,
                task_dir / "code",
                task_dir / "code_output",
            ]
            
            code_files = []
            for search_path in code_search_paths:
                if search_path.exists():
                    # Look for final/success files first
                    code_files.extend(list(search_path.glob("*final*.py")))
                    code_files.extend(list(search_path.glob("*success*.py")))
                    # Look for main task files
                    code_files.extend(list(search_path.glob("main*.py")))
                    code_files.extend(list(search_path.glob("task*.py")))
                    # Look for subtask files as fallback
                    if not code_files:
                        subtask_files = list(search_path.glob("subtask_*.py"))
                        if subtask_files:
                            # Get the most recent subtask file
                            code_files = [sorted(subtask_files, key=lambda x: x.stat().st_mtime)[-1]]
            
            if code_files:
                # Use the most recent or final code file
                code_file = sorted(code_files, key=lambda x: x.stat().st_mtime)[-1]
                with open(code_file, 'r', encoding='utf-8') as f:
                    results['code_to_evaluate'] = f.read()
                results['code_source'] = f"filesystem:{code_file.name}"
            else:
                results['code_to_evaluate'] = ""
                results['code_source'] = 'none'
        
        # Use report from evaluation_pair.json if available, otherwise search
        if report_from_eval_pair:
            with open(report_from_eval_pair, 'r', encoding='utf-8') as f:
                results['report_content'] = f.read()
            results['report_exists'] = True
            results['report_path'] = str(report_from_eval_pair)
            results['report_source'] = 'evaluation_pair'
        else:
            # Look for report in various locations
            report_search_paths = [
                task_dir / "report.md",
                task_dir / "final_report.md",
                task_dir / "code_output" / "report.md",
                task_dir / "code_output" / "final_report.md",
                task_dir / "code" / "code_output" / "report.md",
                task_dir / "code" / "code_output" / "final_report.md",
            ]
            
            report_file = None
            for report_path in report_search_paths:
                if report_path.exists() and report_path.stat().st_size > 0:
                    report_file = report_path
                    break
            
            if report_file:
                with open(report_file, 'r', encoding='utf-8') as f:
                    results['report_content'] = f.read()
                results['report_exists'] = True
                results['report_path'] = str(report_file)
                results['report_source'] = 'filesystem_search'
            else:
                results['report_content'] = ""
                results['report_exists'] = False
                results['report_source'] = 'not_found'
        
        return results
    
    def extract_images_from_markdown(self, md_content: str, base_dir: Path) -> List[Dict]:
        """Extract and encode images from markdown content."""
        # Markdown image syntax: ![alt](path)
        image_paths = re.findall(r'!\[.*?\]\((.*?)\)', md_content)
        # Remove URL fragments (e.g., #id)
        image_paths = [p.split('#')[0] for p in image_paths]
        
        images = []
        for img_path in image_paths:
            abs_path = base_dir / img_path
            if abs_path.exists():
                with open(abs_path, 'rb') as f:
                    img_bytes = f.read()
                images.append({
                    'filename': abs_path.name,
                    'data': base64.b64encode(img_bytes).decode('utf-8')
                })
        return images
    
    def load_golden_answer(self, task_name: str, task_dir: Path) -> Tuple[str, List[Dict]]:
        """Load golden answer report and images for comparison."""
        try:
            # First check if there's a direct mapping in evaluation_pair.json
            eval_pair_file = Path("evaluation_pair.json")
            if eval_pair_file.exists():
                with open(eval_pair_file, 'r', encoding='utf-8') as f:
                    pairs = json.load(f)
                
                # Look for matching task directory
                for pair in pairs:
                    sys_path = Path(pair['system_generated_answer'])
                    # Check if the task directory name appears in the system answer path
                    if task_dir.name in sys_path.parts:
                        golden_path = Path(pair['golden_answer'])
                        if golden_path.exists():
                            with open(golden_path, 'r', encoding='utf-8') as f:
                                golden_content = f.read()
                            golden_images = self.extract_images_from_markdown(golden_content, golden_path.parent)
                            print(f"  Using golden answer from evaluation_pair.json: {golden_path}")
                            return golden_content, golden_images
            
            # If no direct mapping, try to find in experiments_reference
            # Extract domain and task number from directory name
            domain_patterns = {
                'HW': ['hw', 'heat', 'temperature', 'heatwave'],
                'DR': ['dr', 'drought'],
                'TC': ['tc', 'cyclone', 'storm', 'tropical_cyclone'],
                'AR': ['ar', 'atmospheric_river'],
                'EP': ['ep', 'precip', 'precipitation'],
                'SST': ['sst', 'sea_surface_temperature']
            }
            
            task_num = None
            domain = None
            
            # Try to extract from task directory name (e.g., task_HW_2)
            dir_parts = task_dir.name.split('_')
            if len(dir_parts) >= 3 and dir_parts[0] == 'task':
                domain = dir_parts[1]
                task_num = dir_parts[2]
            else:
                # Try to extract from task directory or files using patterns
                for d, keywords in domain_patterns.items():
                    if any(kw in task_name.lower() or kw in str(task_dir).lower() for kw in keywords):
                        domain = d
                        break
                
                # Extract task number
                numbers = re.findall(r'task(\d+)', task_name.lower() + str(task_dir).lower())
                if numbers:
                    task_num = numbers[0]
            
            if domain and task_num:
                golden_task_name = f"task_{domain}_{task_num}"
                golden_dir = Path("experiments_reference") / golden_task_name
                
                if golden_dir.exists():
                    golden_report_file = golden_dir / "report.md"
                    if golden_report_file.exists():
                        with open(golden_report_file, 'r', encoding='utf-8') as f:
                            golden_content = f.read()
                        golden_images = self.extract_images_from_markdown(golden_content, golden_dir)
                        print(f"  Using golden answer from experiments_reference: {golden_report_file}")
                        return golden_content, golden_images
            
            print(f"Warning: No golden answer found for {task_name}")
            return "", []
            
        except Exception as e:
            print(f"Error loading golden answer for {task_name}: {e}")
            return "", []
    
    def evaluate_code_quality(self, code: str, prompt: str, task_name: str) -> Dict:
        """Evaluate code quality using LLM."""
        code_prompt = f"""You are an expert Python code reviewer specializing in climate science and data analysis. 

Evaluate the following Python code that was generated by an AI system to solve a climate analysis task.

Task Description:
{prompt[:2000]}...  # Truncated for brevity

Generated Code:
```python
{code}
```

Evaluate the code on the following criteria (0-10 for each):

1. **Correctness**: Does the code correctly implement the required functionality? Are there logical errors?
2. **Code Quality**: Is the code well-structured, readable, and following Python best practices?
3. **Robustness**: Does the code handle errors gracefully and include appropriate error checking?
4. **Completeness**: Does the code fulfill all requirements specified in the task?
5. **Efficiency**: Is the code reasonably efficient and well-optimized for the task?

**SCORING GUIDELINES:**
- 10/10: Excellent - fully meets or exceeds expectations for this criterion
- 8-9/10: Very good - meets expectations with minor issues
- 6-7/10: Good - generally acceptable but with notable deficiencies
- 4-5/10: Fair - partially meets expectations but has significant issues
- 1-3/10: Poor - major problems that prevent proper functionality
- 0/10: Completely inadequate or missing

For each criterion, provide:
- Score (0-10)
- Brief justification (1-2 sentences)

Format your response as:
**Correctness: X/10** - [justification]
**Code Quality: X/10** - [justification]  
**Robustness: X/10** - [justification]
**Completeness: X/10** - [justification]
**Efficiency: X/10** - [justification]

**Overall Code Quality: X.X/10** (average of the 5 scores)
"""
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",  # Use GPT-4o for code evaluation
                messages=[
                    {"role": "system", "content": "You are an expert Python code reviewer."},
                    {"role": "user", "content": code_prompt}
                ],
                max_tokens=1500,
                temperature=0.3  # Lower temperature for more consistent evaluation
            )
            
            evaluation_text = response.choices[0].message.content or ""
            
            # Extract scores using regex
            scores = {}
            criteria = ['Correctness', 'Code Quality', 'Robustness', 'Completeness', 'Efficiency']
            for criterion in criteria:
                match = re.search(rf'\*\*{criterion}:\s*(\d+(?:\.\d+)?)/10\*\*', evaluation_text)
                if match:
                    scores[criterion.lower().replace(' ', '_')] = float(match.group(1))
            
            # Extract overall score
            overall_match = re.search(r'\*\*Overall Code Quality:\s*(\d+(?:\.\d+)?)/10\*\*', evaluation_text)
            overall_score = float(overall_match.group(1)) if overall_match else (sum(scores.values()) / len(scores) if scores else 0)
            
            return {
                'overall_score': overall_score,
                'detailed_scores': scores,
                'evaluation_text': evaluation_text,
                'evaluation_successful': True,
                'evaluation_error': None
            }
            
        except Exception as e:
            return {
                'overall_score': 0.0,
                'detailed_scores': {},
                'evaluation_text': "",
                'evaluation_successful': False,
                'evaluation_error': str(e)
            }
    
    def evaluate_report_quality(self, report_content: str, task_dir: Path, task_name: str, main_task_dir: Optional[Path] = None) -> Dict:
        """Evaluate report quality using LLM with images and golden answer comparison."""
        # Extract images from report
        images = self.extract_images_from_markdown(report_content, task_dir)
        
        # Find golden answer for comparison
        # Use main_task_dir for matching if provided, otherwise use task_dir
        search_dir = main_task_dir if main_task_dir else task_dir
        golden_report_content, golden_images = self.load_golden_answer(task_name, search_dir)
        
        if not golden_report_content:
            # Fall back to standalone evaluation if no golden answer
            return self.evaluate_report_quality_standalone(report_content, task_dir, task_name)
        
        report_prompt = f"""You are an expert scientific report evaluator specializing in climate science.

Compare the following system-generated report against the reference (golden) report. The golden report represents the target quality standard - a system report that matches the golden report quality should receive 10/10.

Task: {task_name}

**IMPORTANT EVALUATION PRINCIPLES:**
- Focus on CONTENT, not formatting differences
- Identical or nearly identical content should receive 10/10 scores
- Minor differences in image filenames, formatting, or wording should NOT significantly impact scores
- Evaluate the scientific substance, completeness, and clarity of the information presented

Evaluate the system report against the golden report on these four criteria (0-10 for each):

1. **Readability**: Is the report clear, well-structured, and easy to follow compared to the golden report?
2. **Scientific Rigor**: Are the scientific explanations, methods, and interpretations correct and thorough compared to the golden report?
3. **Completeness**: Does the report cover all required aspects and information present in the golden report?
4. **Visual Quality**: Are the figures/plots clear, relevant, and well-presented compared to the golden report? Are legends/colorbars placed well?

**SCORING GUIDELINES:**
- 10/10: Matches or exceeds the golden report quality in this criterion (identical content = 10/10)
- 8-9/10: Very close to golden report quality with minor differences that don't affect understanding
- 6-7/10: Good quality but noticeably below golden report standard in substance
- 4-5/10: Adequate but significantly below golden report quality in content
- 1-3/10: Poor quality, far below golden report standard
- 0/10: Missing or completely inadequate

**NOTE:** If the reports contain essentially the same information with only minor formatting differences (like different image filenames), they should receive high scores (9-10/10).

For each criterion, provide:
- Score (0-10)
- Brief justification focusing on content differences, not formatting

Format your response as:
**Readability: X/10** - [content-focused justification]
**Scientific Rigor: X/10** - [content-focused justification]
**Completeness: X/10** - [content-focused justification]
**Visual Quality: X/10** - [content-focused justification]

**Overall Report Quality: X.X/10** (average of the 4 scores)

---
System Report (Generated):
{report_content}

---
Golden Report (Reference - Target Quality Standard):
{golden_report_content}
"""
        
        try:
            # Prepare content blocks with images
            content_blocks: List[Dict[str, Any]] = [{"type": "text", "text": report_prompt}]
            
            # Add system report images
            for img in images:
                ext = Path(img['filename']).suffix.lower()
                mime = 'image/png' if ext == '.png' else 'image/jpeg' if ext in ['.jpg', '.jpeg'] else 'image/png'
                content_blocks.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{mime};base64,{img['data']}"
                    }
                })
            
            # Add golden report images
            for img in golden_images:
                ext = Path(img['filename']).suffix.lower()
                mime = 'image/png' if ext == '.png' else 'image/jpeg' if ext in ['.jpg', '.jpeg'] else 'image/png'
                content_blocks.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{mime};base64,{img['data']}"
                    }
                })
            
            response = self.client.chat.completions.create(
                model="gpt-4o",  # Use GPT-4o for vision capabilities
                messages=[
                    {"role": "system", "content": "You are an expert scientific report evaluator."},
                    {"role": "user", "content": content_blocks}  # type: ignore
                ],
                max_tokens=1500,
                temperature=0.3
            )
            
            evaluation_text = response.choices[0].message.content or ""
            
            # Extract scores using regex
            scores = {}
            criteria = ['Readability', 'Scientific Rigor', 'Completeness', 'Visual Quality']
            for criterion in criteria:
                match = re.search(rf'\*\*{criterion}:\s*(\d+(?:\.\d+)?)/10\*\*', evaluation_text)
                if match:
                    scores[criterion.lower().replace(' ', '_')] = float(match.group(1))
            
            # Extract overall score
            overall_match = re.search(r'\*\*Overall Report Quality:\s*(\d+(?:\.\d+)?)/10\*\*', evaluation_text)
            overall_score = float(overall_match.group(1)) if overall_match else (sum(scores.values()) / len(scores) if scores else 0)
            
            return {
                'overall_score': overall_score,
                'detailed_scores': scores,
                'evaluation_text': evaluation_text,
                'evaluation_successful': True,
                'evaluation_error': None,
                'images_found': len(images),
                'golden_answer_used': True,
                'golden_images_found': len(golden_images)
            }
            
        except Exception as e:
            return {
                'overall_score': 0.0,
                'detailed_scores': {},
                'evaluation_text': "",
                'evaluation_successful': False,
                'evaluation_error': str(e),
                'images_found': 0,
                'golden_answer_used': False,
                'golden_images_found': 0
            }
    
    def evaluate_report_quality_standalone(self, report_content: str, task_dir: Path, task_name: str) -> Dict:
        """Evaluate report quality using LLM with images (fallback without golden answer)."""
        # Extract images from report
        images = self.extract_images_from_markdown(report_content, task_dir)
        
        report_prompt = f"""You are an expert scientific report evaluator specializing in climate science.

Evaluate the following scientific report on climate data analysis.

Task: {task_name}

Report Content:
{report_content}

Evaluate the report on these four criteria (0-10 for each):

1. **Readability**: Is the report clear, well-structured, and easy to follow?
2. **Scientific Rigor**: Are the scientific explanations, methods, and interpretations correct and thorough?
3. **Completeness**: Does the report cover all required aspects and provide comprehensive analysis?
4. **Visual Quality**: Are the figures/plots clear, relevant, and well-presented? Are legends/colorbars placed well?

For each criterion, provide:
- Score (0-10)
- Brief justification (1-2 sentences)

Format your response as:
**Readability: X/10** - [justification]
**Scientific Rigor: X/10** - [justification]
**Completeness: X/10** - [justification]
**Visual Quality: X/10** - [justification]

**Overall Report Quality: X.X/10** (average of the 4 scores)
"""
        
        try:
            # Prepare content blocks with images
            content_blocks: List[Dict[str, Any]] = [{"type": "text", "text": report_prompt}]
            
            for img in images:
                # Infer MIME type from filename
                ext = Path(img['filename']).suffix.lower()
                mime = 'image/png' if ext == '.png' else 'image/jpeg' if ext in ['.jpg', '.jpeg'] else 'image/png'
                content_blocks.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{mime};base64,{img['data']}"
                    }
                })
            
            response = self.client.chat.completions.create(
                model="gpt-4o",  # Use GPT-4o for vision capabilities
                messages=[
                    {"role": "system", "content": "You are an expert scientific report evaluator."},
                    {"role": "user", "content": content_blocks}  # type: ignore
                ],
                max_tokens=1500,
                temperature=0.3
            )
            
            evaluation_text = response.choices[0].message.content or ""
            
            # Extract scores using regex
            scores = {}
            criteria = ['Readability', 'Scientific Rigor', 'Completeness', 'Visual Quality']
            for criterion in criteria:
                match = re.search(rf'\*\*{criterion}:\s*(\d+(?:\.\d+)?)/10\*\*', evaluation_text)
                if match:
                    scores[criterion.lower().replace(' ', '_')] = float(match.group(1))
            
            # Extract overall score
            overall_match = re.search(r'\*\*Overall Report Quality:\s*(\d+(?:\.\d+)?)/10\*\*', evaluation_text)
            overall_score = float(overall_match.group(1)) if overall_match else (sum(scores.values()) / len(scores) if scores else 0)
            
            return {
                'overall_score': overall_score,
                'detailed_scores': scores,
                'evaluation_text': evaluation_text,
                'evaluation_successful': True,
                'evaluation_error': None,
                'images_found': len(images),
                'golden_answer_used': False
            }
            
        except Exception as e:
            return {
                'overall_score': 0.0,
                'detailed_scores': {},
                'evaluation_text': "",
                'evaluation_successful': False,
                'evaluation_error': str(e),
                'images_found': 0,
                'golden_answer_used': False
            }
    
    def estimate_system_cost(self, task_dir: Path, execution_metadata: Dict) -> Dict:
        """Estimate system cost based on execution metadata or task complexity."""
        cost_metrics = {
            'estimated_total_tokens': 0,
            'estimated_cost_usd': 0.0,
            'execution_steps': 0,
            'code_generations': 0,
            'subtasks_completed': 0
        }
        
        try:
            # Extract information from context.json execution metadata
            if 'codes' in execution_metadata:
                cost_metrics['code_generations'] = len(execution_metadata['codes'])
            
            if 'subtasks' in execution_metadata:
                cost_metrics['subtasks_completed'] = len(execution_metadata['subtasks'])
            
            if 'results' in execution_metadata:
                cost_metrics['execution_steps'] = len([r for r in execution_metadata['results'].values() if r])
            
            # Look for any token or cost information if available in metadata
            if 'total_tokens' in execution_metadata:
                cost_metrics['estimated_total_tokens'] = execution_metadata['total_tokens']
            if 'cost' in execution_metadata:
                cost_metrics['estimated_cost_usd'] = execution_metadata['cost']
            
            # Count actual code files as additional proxy
            if 'codes' in execution_metadata:
                actual_code_files = 0
                for code_path in execution_metadata['codes'].values():
                    if Path(code_path).exists():
                        actual_code_files += 1
                cost_metrics['actual_code_files'] = actual_code_files
            
            # If no actual cost data, estimate based on system complexity
            if cost_metrics['estimated_cost_usd'] == 0:
                # More sophisticated estimation based on system characteristics
                # Base cost for orchestrating agent overhead
                base_cost = 1.0
                
                # Cost per subtask (includes planning, coding, execution)
                subtask_cost = cost_metrics['subtasks_completed'] * 2.0
                
                # Cost per code generation (multiple candidates)
                code_cost = cost_metrics['code_generations'] * 0.75
                
                # Additional cost for failed attempts (estimated from execution steps vs code generations)
                failed_attempts = max(0, cost_metrics['execution_steps'] - cost_metrics['code_generations'])
                failure_cost = failed_attempts * 0.25
                
                estimated_cost = base_cost + subtask_cost + code_cost + failure_cost
                cost_metrics['estimated_cost_usd'] = estimated_cost
                
                # Rough token estimation (assuming ~$0.03 per 1K tokens average)
                cost_metrics['estimated_total_tokens'] = int(estimated_cost * 1000 / 0.03)
        
        except Exception as e:
            print(f"Warning: Could not estimate costs for {task_dir}: {e}")
            # Fallback to simple estimation
            cost_metrics['estimated_cost_usd'] = 2.0  # Default estimate for orchestrating agent
            cost_metrics['estimated_total_tokens'] = 60000  # Default token estimate
        
        return cost_metrics
    
    def evaluate_task(self, task_dir: Path, code_evaluate: bool = False) -> Dict:
        """Evaluate a single task directory comprehensively."""
        task_name = task_dir.name
        
        # Skip if evaluation_results.json already exists
        results_path = task_dir / 'evaluation_results.json'
        if results_path.exists():
            print(f"Skipping task: {task_name} (already evaluated)")
            return {}
            
        print(f"\nEvaluating task: {task_name}")
        
        # Load task data
        task_data = self.load_task_results(task_dir)
        
        # Initialize results
        evaluation_results = {
            'task_name': task_name,
            'task_dir': str(task_dir),
            'report_exists': task_data.get('report_exists', False),
            'report_source': task_data.get('report_source', 'not_found'),
            'code_source': task_data.get('code_source', 'none'),
            'evaluation_timestamp': os.popen('date /t').read().strip() if os.name == 'nt' else os.popen('date').read().strip(),
            'system_type': 'orchestrating_agent'
        }
        
        # Calculate cost estimates
        evaluation_results['cost_estimate'] = self.estimate_system_cost(task_dir, task_data)
        
        # Evaluate code quality (optional)
        if code_evaluate:
            if task_data.get('code_to_evaluate'):
                print("  Evaluating code quality...")
                code_eval = self.evaluate_code_quality(
                    task_data['code_to_evaluate'],
                    task_data.get('original_prompt', ''),
                    task_name
                )
                evaluation_results['code_quality'] = code_eval
            else:
                evaluation_results['code_quality'] = {
                    'overall_score': 0.0,
                    'detailed_scores': {},
                    'evaluation_text': "No code available for evaluation",
                    'evaluation_successful': False,
                    'evaluation_error': "No code found"
                }
        else:
            evaluation_results['code_quality'] = {
                'overall_score': 0.0,
                'detailed_scores': {},
                'evaluation_text': "Code evaluation skipped",
                'evaluation_successful': False,
                'evaluation_error': "Skipped"
            }
        
        # Evaluate report quality if report exists
        if task_data.get('report_exists'):
            print("  Evaluating report quality...")
            # Use the report's directory as base for images
            report_base_dir = task_dir
            if 'report_path' in task_data:
                report_base_dir = Path(task_data['report_path']).parent
            
            report_eval = self.evaluate_report_quality(
                task_data['report_content'],
                report_base_dir,
                task_name,
                task_dir  # Pass the main task directory for golden answer matching
            )
            evaluation_results['report_quality'] = report_eval
        else:
            evaluation_results['report_quality'] = {
                'overall_score': 0.0,
                'detailed_scores': {},
                'evaluation_text': "No report generated",
                'evaluation_successful': False,
                'evaluation_error': "No report found",
                'images_found': 0
            }
        
        # Calculate overall task score
        code_score = evaluation_results['code_quality']['overall_score']
        report_score = evaluation_results['report_quality']['overall_score']
        
        if task_data.get('report_exists'):
            # If report exists and code evaluation is enabled, average; otherwise use report only
            if code_evaluate and evaluation_results['code_quality'].get('evaluation_successful'):
                task_score = (code_score + report_score) / 2.0
            else:
                task_score = report_score
        else:
            # If no report, use code score only if code evaluation is enabled; otherwise 0
            task_score = code_score if code_evaluate else 0.0
        
        evaluation_results['task_score'] = task_score
        
        if code_evaluate:
            print(f"  Code Quality: {code_score:.1f}/10")
        else:
            print("  Code Quality: (skipped)")
        print(f"  Report Quality: {report_score:.1f}/10")
        print(f"  Task Score: {task_score:.1f}/10")
        
        # Save evaluation results in the task directory
        eval_file = task_dir / "evaluation_results.json"
        with open(eval_file, 'w', encoding='utf-8') as f:
            json.dump(evaluation_results, f, indent=2, ensure_ascii=False)
        
        return evaluation_results


def compute_average_scores(task_dirs):
    """Compute average scores across multiple task directories."""
    all_results = []
    
    for task_dir_path in task_dirs:
        task_dir = Path(task_dir_path)
        eval_file = task_dir / "evaluation_results.json"
        
        if eval_file.exists():
            with open(eval_file, 'r', encoding='utf-8') as f:
                result = json.load(f)
                all_results.append(result)
        else:
            print(f"Warning: No evaluation results found in {task_dir}")
    
    if not all_results:
        print("No evaluation results found in any task directory")
        return None
    
    # Calculate averages
    task_scores = [r['task_score'] for r in all_results if 'task_score' in r]
    code_scores = [r['code_quality']['overall_score'] for r in all_results if r['code_quality']['evaluation_successful']]
    report_scores = [r['report_quality']['overall_score'] for r in all_results if r['report_quality']['evaluation_successful']]
    
    total_cost = sum([r.get('cost_estimate', {}).get('estimated_cost_usd', 0) for r in all_results])
    total_tokens = sum([r.get('cost_estimate', {}).get('estimated_total_tokens', 0) for r in all_results])
    
    summary = {
        'total_tasks': len(all_results),
        'tasks_with_reports': len([r for r in all_results if r.get('report_exists')]),
        'average_task_score': sum(task_scores) / len(task_scores) if task_scores else 0,
        'average_code_quality': sum(code_scores) / len(code_scores) if code_scores else 0,
        'average_report_quality': sum(report_scores) / len(report_scores) if report_scores else 0,
        'total_estimated_cost': total_cost,
        'total_estimated_tokens': total_tokens,
        'average_cost_per_task': total_cost / len(all_results) if all_results else 0,
        'system_type': 'orchestrating_agent',
        'task_results': all_results
    }
    
    return summary


def main():
    parser = argparse.ArgumentParser(description="Evaluate orchestrating agent system results")
    parser.add_argument("--task_dir", type=str, help="Single task directory to evaluate")
    parser.add_argument("--experiments_dir", type=str, default="experiments", help="Experiments directory containing multiple tasks")
    parser.add_argument("--task_dirs", nargs='+', help="List of specific task directories to evaluate and average")
    parser.add_argument("--output_file", type=str, default="system_evaluation_results.json", help="Output file for batch evaluation results")
    parser.add_argument("--summary_file", type=str, default="system_evaluation_summary.txt", help="Output file for batch evaluation summary")
    parser.add_argument("--code-evaluate", action="store_true", help="Enable code quality evaluation (disabled by default)")
    
    args = parser.parse_args()
    
    evaluator = SystemEvaluator()
    
    if args.task_dir:
        # Evaluate single task
        task_path = Path(args.task_dir)
        if not task_path.exists():
            print(f"Error: Task directory {task_path} does not exist")
            return
        result = evaluator.evaluate_task(task_path, code_evaluate=args.code_evaluate)
        print(f"\nEvaluation completed and saved to: {task_path / 'evaluation_results.json'}")
        
    elif args.task_dirs:
        # Evaluate specific list of task directories and compute averages
        print(f"Evaluating {len(args.task_dirs)} specified task directories...")
        
        for task_dir_str in args.task_dirs:
            task_path = Path(task_dir_str)
            if not task_path.exists():
                print(f"Warning: Task directory {task_path} does not exist, skipping...")
                continue
            
            try:
                evaluator.evaluate_task(task_path, code_evaluate=args.code_evaluate)
            except Exception as e:
                print(f"Error evaluating {task_path}: {e}")
                continue
        
        # Compute average scores
        summary = compute_average_scores(args.task_dirs)
        if summary:
            # Save batch results
            with open(args.output_file, 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)
            
            # Generate and save summary
            summary_text = f"""
=== Orchestrating Agent System Evaluation Summary ===

Total Tasks Evaluated: {summary['total_tasks']}
Tasks with Reports: {summary['tasks_with_reports']}

== Average Scores ==
Average Task Score: {summary['average_task_score']:.2f}/10
Average Code Quality: {summary['average_code_quality']:.2f}/10
Average Report Quality: {summary['average_report_quality']:.2f}/10

== Cost Analysis ==
Total Estimated Cost: ${summary['total_estimated_cost']:.4f}
Total Estimated Tokens: {summary['total_estimated_tokens']:,}
Average Cost per Task: ${summary['average_cost_per_task']:.4f}

== Individual Task Results ==
"""
            
            for result in summary['task_results']:
                summary_text += f"""
Task: {result['task_name']}
  Task Score: {result.get('task_score', 0):.1f}/10
  Code Quality: {result['code_quality']['overall_score']:.1f}/10
  Report Quality: {result['report_quality']['overall_score']:.1f}/10
  Report Generated: {'Yes' if result.get('report_exists') else 'No'}
  Estimated Cost: ${result.get('cost_estimate', {}).get('estimated_cost_usd', 0):.4f}
"""
            
            print(summary_text)
            
            with open(args.summary_file, 'w', encoding='utf-8') as f:
                f.write(summary_text)
            
            print(f"\nBatch evaluation results saved to: {args.output_file}")
            print(f"Batch summary saved to: {args.summary_file}")
        
    else:
        # Evaluate all tasks in experiments directory
        experiments_dir = Path(args.experiments_dir)
        if not experiments_dir.exists():
            print(f"Error: Experiments directory {experiments_dir} does not exist")
            return
        
        task_dirs = [d for d in experiments_dir.iterdir() if d.is_dir()]
        if not task_dirs:
            print(f"No task directories found in {experiments_dir}")
            return
        
        print(f"Found {len(task_dirs)} task directories to evaluate")
        evaluated_dirs = []
        
        for task_dir in sorted(task_dirs):
            try:
                evaluator.evaluate_task(task_dir, code_evaluate=args.code_evaluate)
                evaluated_dirs.append(str(task_dir))
            except Exception as e:
                print(f"Error evaluating {task_dir}: {e}")
                continue
        
        # Compute average scores for all evaluated tasks
        if evaluated_dirs:
            summary = compute_average_scores(evaluated_dirs)
            if summary:
                # Save batch results
                with open(args.output_file, 'w', encoding='utf-8') as f:
                    json.dump(summary, f, indent=2, ensure_ascii=False)
                
                # Generate and save summary (same format as above)
                summary_text = f"""
=== Orchestrating Agent System Evaluation Summary ===

Total Tasks Evaluated: {summary['total_tasks']}
Tasks with Reports: {summary['tasks_with_reports']}

== Average Scores ==
Average Task Score: {summary['average_task_score']:.2f}/10
Average Code Quality: {summary['average_code_quality']:.2f}/10
Average Report Quality: {summary['average_report_quality']:.2f}/10

== Cost Analysis ==
Total Estimated Cost: ${summary['total_estimated_cost']:.4f}
Total Estimated Tokens: {summary['total_estimated_tokens']:,}
Average Cost per Task: ${summary['average_cost_per_task']:.4f}

== Individual Task Results ==
"""
                
                for result in summary['task_results']:
                    summary_text += f"""
Task: {result['task_name']}
  Task Score: {result.get('task_score', 0):.1f}/10
  Code Quality: {result['code_quality']['overall_score']:.1f}/10
  Report Quality: {result['report_quality']['overall_score']:.1f}/10
  Report Generated: {'Yes' if result.get('report_exists') else 'No'}
  Estimated Cost: ${result.get('cost_estimate', {}).get('estimated_cost_usd', 0):.4f}
"""
                
                print(summary_text)
                
                with open(args.summary_file, 'w', encoding='utf-8') as f:
                    f.write(summary_text)
                
                print(f"\nBatch evaluation results saved to: {args.output_file}")
                print(f"Batch summary saved to: {args.summary_file}")


if __name__ == "__main__":
    main()
