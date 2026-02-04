#!/usr/bin/env python3
"""
Comprehensive evaluation system for GPT-5 baseline results.

This script evaluates both code quality and report quality for baseline task results.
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


class BaselineEvaluator:
    """Evaluator for GPT-5 baseline task results."""
    
    def __init__(self, api_key: str = None):
        """Initialize the evaluator with OpenAI API."""
        load_dotenv()
        self.client = openai.OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY"))
        
    def load_task_results(self, task_dir: Path) -> Dict:
        """Load task results from a baseline task directory."""
        results = {}
        
        # Load task_results.json
        task_results_file = task_dir / "task_results.json"
        if task_results_file.exists():
            with open(task_results_file, 'r', encoding='utf-8') as f:
                results['task_results'] = json.load(f)
        
        # Load successful code or first candidate code
        successful_code_file = task_dir / "successful_code.py"
        if successful_code_file.exists() and successful_code_file.stat().st_size > 0:
            with open(successful_code_file, 'r', encoding='utf-8') as f:
                results['code_to_evaluate'] = f.read()
            results['code_source'] = 'successful'
        else:
            # Fall back to first candidate
            candidate_0_code = task_dir / "candidate_0" / "generated_code.py"
            if candidate_0_code.exists():
                with open(candidate_0_code, 'r', encoding='utf-8') as f:
                    results['code_to_evaluate'] = f.read()
                results['code_source'] = 'candidate_0'
            else:
                results['code_to_evaluate'] = ""
                results['code_source'] = 'none'
        
        # Load report if exists
        report_file = task_dir / "report.md"
        if report_file.exists() and report_file.stat().st_size > 0:
            try:
                with open(report_file, 'r', encoding='utf-8') as f:
                    results['report_content'] = f.read()
            except UnicodeDecodeError:
                # Try with different encodings for Windows compatibility
                try:
                    with open(report_file, 'r', encoding='utf-8', errors='replace') as f:
                        results['report_content'] = f.read()
                except Exception:
                    try:
                        with open(report_file, 'r', encoding='windows-1252') as f:
                            results['report_content'] = f.read()
                    except Exception:
                        print(f"Warning: Could not read {report_file} with any encoding, using empty content")
                        results['report_content'] = ""
            results['report_exists'] = True
        else:
            results['report_content'] = ""
            results['report_exists'] = False
        
        # Load original prompt
        prompt_file = task_dir / "original_prompt.txt"
        if prompt_file.exists():
            with open(prompt_file, 'r', encoding='utf-8') as f:
                results['original_prompt'] = f.read()
        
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
    
    def load_golden_answer(self, task_name: str) -> Tuple[str, List[Dict]]:
        """Load golden answer report and images for comparison."""
        try:
            # Map baseline task names to experiments_reference format
            # Example: "HW_task1_20250824_005800" -> "task_HW_1"
            parts = task_name.split('_')
            if len(parts) >= 2:
                domain = parts[0]  # e.g., "HW"
                task_part = parts[1]  # e.g., "task1"
                # Extract number from task part
                task_num = ''.join(filter(str.isdigit, task_part))
                if task_num:
                    golden_task_name = f"task_{domain}_{task_num}"
                else:
                    return "", []
            else:
                return "", []
            
            # Look for golden answer in experiments_reference
            golden_dir = Path(__file__).parent.parent.parent / "experiments_reference" / golden_task_name
            if not golden_dir.exists():
                print(f"Warning: No golden answer found for {golden_task_name}")
                return "", []
            
            # Load golden report
            golden_report_file = golden_dir / "report.md"
            if not golden_report_file.exists():
                print(f"Warning: No golden report found at {golden_report_file}")
                return "", []
            
            with open(golden_report_file, 'r', encoding='utf-8') as f:
                golden_content = f.read()
            
            # Load golden images
            golden_images = self.extract_images_from_markdown(golden_content, golden_dir)
            
            return golden_content, golden_images
            
        except Exception as e:
            print(f"Error loading golden answer for {task_name}: {e}")
            return "", []
    
    def evaluate_code_quality(self, code: str, prompt: str, task_name: str) -> Dict:
        """Evaluate code quality using LLM."""
        code_prompt = f"""You are an expert Python code reviewer specializing in climate science and data analysis. 

Evaluate the following Python code that was generated to solve a climate analysis task.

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
    
    def evaluate_report_quality(self, report_content: str, task_dir: Path, task_name: str) -> Dict:
        """Evaluate report quality using LLM with images and golden answer comparison."""
        # Extract images from report
        images = self.extract_images_from_markdown(report_content, task_dir)
        
        # Find golden answer for comparison
        golden_report_content, golden_images = self.load_golden_answer(task_name)
        
        if not golden_report_content:
            # Fall back to standalone evaluation if no golden answer
            return self.evaluate_report_quality_standalone(report_content, task_dir, task_name)
        
        report_prompt = f"""You are an expert scientific report evaluator specializing in climate science.

Compare the following system-generated report against the reference (golden) report. Consider both the text and the images/figures.

Task: {task_name}

Evaluate the system report against the golden report on these four criteria (0-10 for each):

1. **Readability**: Is the report clear, well-structured, and easy to follow?
2. **Scientific Rigor**: Are the scientific explanations, methods, and interpretations correct and thorough?
3. **Completeness**: Does the report cover all required aspects and information present in the golden report?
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

---
System Report (Generated):
{report_content}

---
Golden Report (Reference):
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
                'images_found': len(images)
            }
            
        except Exception as e:
            return {
                'overall_score': 0.0,
                'detailed_scores': {},
                'evaluation_text': "",
                'evaluation_successful': False,
                'evaluation_error': str(e),
                'images_found': 0
            }
    
    def calculate_api_cost(self, task_results: Dict) -> Dict:
        """Calculate API cost metrics for the task."""
        cost_metrics = {
            'total_tokens': 0,
            'prompt_tokens': 0,
            'completion_tokens': 0,
            'reasoning_tokens': 0,
            'estimated_cost_usd': 0.0
        }
        
        if 'candidates' in task_results:
            for candidate in task_results['candidates']:
                cost_metrics['total_tokens'] += candidate.get('total_tokens', 0)
                cost_metrics['prompt_tokens'] += candidate.get('prompt_tokens', 0)
                cost_metrics['completion_tokens'] += candidate.get('completion_tokens', 0)
                # Note: reasoning_tokens might not be available in older results
        
        # GPT-5 pricing (estimated - adjust based on actual pricing)
        # Assuming $0.03/1K input tokens, $0.06/1K output tokens
        input_cost = (cost_metrics['prompt_tokens'] / 1000) * 0.03
        output_cost = (cost_metrics['completion_tokens'] / 1000) * 0.06
        cost_metrics['estimated_cost_usd'] = input_cost + output_cost
        
        return cost_metrics
    
    def evaluate_task(self, task_dir: Path) -> Dict:
        """Evaluate a single task directory comprehensively."""
        task_name = task_dir.name
        print(f"\nEvaluating task: {task_name}")
        
        # Load task data
        task_data = self.load_task_results(task_dir)
        
        # Initialize results
        evaluation_results = {
            'task_name': task_name,
            'task_dir': str(task_dir),
            'report_exists': task_data.get('report_exists', False),
            'code_source': task_data.get('code_source', 'none'),
            'evaluation_timestamp': os.popen('date /t').read().strip() if os.name == 'nt' else os.popen('date').read().strip()
        }
        
        # Calculate API cost metrics
        if 'task_results' in task_data:
            evaluation_results['api_cost'] = self.calculate_api_cost(task_data['task_results'])
            evaluation_results['execution_rate'] = task_data['task_results'].get('execution_rate', 0.0)
            evaluation_results['generation_success_rate'] = task_data['task_results'].get('generation_success_rate', 0.0)
        
        # Evaluate code quality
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
        
        # Evaluate report quality if report exists
        if task_data.get('report_exists'):
            print("  Evaluating report quality...")
            report_eval = self.evaluate_report_quality(
                task_data['report_content'],
                task_dir,
                task_name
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
            # If report exists, average of code and report quality
            task_score = (code_score + report_score) / 2.0
        else:
            # If no report, only code quality
            task_score = code_score
        
        evaluation_results['task_score'] = task_score
        
        print(f"  Code Quality: {code_score:.1f}/10")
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
    
    total_cost = sum([r.get('api_cost', {}).get('estimated_cost_usd', 0) for r in all_results])
    total_tokens = sum([r.get('api_cost', {}).get('total_tokens', 0) for r in all_results])
    execution_rates = [r.get('execution_rate', 0) for r in all_results]
    generation_rates = [r.get('generation_success_rate', 0) for r in all_results]
    
    summary = {
        'total_tasks': len(all_results),
        'tasks_with_reports': len([r for r in all_results if r.get('report_exists')]),
        'average_task_score': sum(task_scores) / len(task_scores) if task_scores else 0,
        'average_code_quality': sum(code_scores) / len(code_scores) if code_scores else 0,
        'average_report_quality': sum(report_scores) / len(report_scores) if report_scores else 0,
        'average_execution_rate': sum(execution_rates) / len(execution_rates) if execution_rates else 0,
        'average_generation_rate': sum(generation_rates) / len(generation_rates) if generation_rates else 0,
        'total_api_cost': total_cost,
        'total_tokens': total_tokens,
        'average_cost_per_task': total_cost / len(all_results) if all_results else 0,
        'task_results': all_results
    }
    
    return summary


def main():
    parser = argparse.ArgumentParser(description="Evaluate GPT-5 baseline results")
    parser.add_argument("--task_dir", type=str, help="Single task directory to evaluate")
    parser.add_argument("--results_dir", type=str, default="results", help="Results directory containing multiple tasks")
    parser.add_argument("--task_dirs", nargs='+', help="List of specific task directories to evaluate and average")
    parser.add_argument("--output_file", type=str, default="batch_evaluation_results.json", help="Output file for batch evaluation results")
    parser.add_argument("--summary_file", type=str, default="batch_evaluation_summary.txt", help="Output file for batch evaluation summary")
    
    args = parser.parse_args()
    
    evaluator = BaselineEvaluator()
    
    if args.task_dir:
        # Evaluate single task
        task_path = Path(args.task_dir)
        if not task_path.exists():
            print(f"Error: Task directory {task_path} does not exist")
            return
        
        result = evaluator.evaluate_task(task_path)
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
                evaluator.evaluate_task(task_path)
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
=== GPT-5 Baseline Batch Evaluation Summary ===

Total Tasks Evaluated: {summary['total_tasks']}
Tasks with Reports: {summary['tasks_with_reports']}

== Average Scores ==
Average Task Score: {summary['average_task_score']:.2f}/10
Average Code Quality: {summary['average_code_quality']:.2f}/10
Average Report Quality: {summary['average_report_quality']:.2f}/10

== Performance Metrics ==
Average Execution Rate: {summary['average_execution_rate']:.1%}
Average Generation Success Rate: {summary['average_generation_rate']:.1%}

== Cost Analysis ==
Total API Cost: ${summary['total_api_cost']:.4f}
Total Tokens Used: {summary['total_tokens']:,}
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
  API Cost: ${result.get('api_cost', {}).get('estimated_cost_usd', 0):.4f}
"""
            
            print(summary_text)
            
            with open(args.summary_file, 'w', encoding='utf-8') as f:
                f.write(summary_text)
            
            print(f"\nBatch evaluation results saved to: {args.output_file}")
            print(f"Batch summary saved to: {args.summary_file}")
        
    else:
        # Evaluate all tasks in results directory
        results_dir = Path(args.results_dir)
        if not results_dir.exists():
            print(f"Error: Results directory {results_dir} does not exist")
            return
        
        task_dirs = [d for d in results_dir.iterdir() if d.is_dir()]
        if not task_dirs:
            print(f"No task directories found in {results_dir}")
            return
        
        print(f"Found {len(task_dirs)} task directories to evaluate")
        evaluated_dirs = []
        
        for task_dir in sorted(task_dirs):
            try:
                evaluator.evaluate_task(task_dir)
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
=== GPT-5 Baseline Batch Evaluation Summary ===

Total Tasks Evaluated: {summary['total_tasks']}
Tasks with Reports: {summary['tasks_with_reports']}

== Average Scores ==
Average Task Score: {summary['average_task_score']:.2f}/10
Average Code Quality: {summary['average_code_quality']:.2f}/10
Average Report Quality: {summary['average_report_quality']:.2f}/10

== Performance Metrics ==
Average Execution Rate: {summary['average_execution_rate']:.1%}
Average Generation Success Rate: {summary['average_generation_rate']:.1%}

== Cost Analysis ==
Total API Cost: ${summary['total_api_cost']:.4f}
Total Tokens Used: {summary['total_tokens']:,}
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
  API Cost: ${result.get('api_cost', {}).get('estimated_cost_usd', 0):.4f}
"""
                
                print(summary_text)
                
                with open(args.summary_file, 'w', encoding='utf-8') as f:
                    f.write(summary_text)
                
                print(f"\nBatch evaluation results saved to: {args.output_file}")
                print(f"Batch summary saved to: {args.summary_file}")


if __name__ == "__main__":
    main()
