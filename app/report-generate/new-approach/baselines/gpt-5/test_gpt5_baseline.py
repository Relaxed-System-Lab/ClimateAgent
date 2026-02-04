"""
GPT-5 Baseline Implementation
Non-agentic baseline that generates multiple code candidates and executes them.
Uses best-of-N sampling with execution validation.
Supports image inputs for vision tasks.
"""

import argparse
import os
import sys
import json
import time
import subprocess
import tempfile
import shutil
import base64
import re
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import openai

class GPT5Baseline:
    def __init__(self, model="gpt-5", api_key=None):
        """
        Initialize GPT-5 baseline.
        
        Args:
            model: GPT model to use (default: "gpt-5")
            api_key: OpenAI API key (if None, uses environment variable)
        """
        # Try to load .env file from multiple locations
        load_dotenv()  # Current directory
        
        self.model = model
        
        # Set API key using the same pattern as planning.py
        if api_key:
            api_key_to_use = api_key
        else:
            api_key_to_use = os.getenv("OPENAI_API_KEY")
        
        if not api_key_to_use:
            raise ValueError("OpenAI API key must be provided either as parameter or OPENAI_API_KEY environment variable")
        
        # Initialize OpenAI client with explicit API key
        self.client = openai.OpenAI(api_key=api_key_to_use)
    
    def _encode_image_to_base64(self, image_path):
        """
        Encode an image file to base64 for API consumption.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            str: Base64 encoded image data with data URL prefix
        """
        try:
            with open(image_path, "rb") as image_file:
                base64_image = base64.b64encode(image_file.read()).decode('utf-8')
            
            # Determine MIME type based on file extension
            ext = Path(image_path).suffix.lower()
            if ext in ['.jpg', '.jpeg']:
                mime_type = 'image/jpeg'
            elif ext == '.png':
                mime_type = 'image/png'
            elif ext == '.gif':
                mime_type = 'image/gif'
            elif ext == '.webp':
                mime_type = 'image/webp'
            else:
                mime_type = 'image/png'  # Default fallback
            
            return f"data:{mime_type};base64,{base64_image}"
        except Exception as e:
            print(f"Warning: Could not encode image {image_path}: {e}")
            return None
    
    def _extract_image_paths_from_prompt(self, task_prompt):
        """
        Extract image file paths referenced in the task prompt.
        
        Args:
            task_prompt: The task description text
            
        Returns:
            list: List of image file paths found in the prompt
        """
        # Look for image references in the prompt
        # Pattern: any path ending with common image extensions
        image_patterns = [
            r'`([^`]*\.(?:png|jpg|jpeg|gif|webp))`',  # Backtick quoted paths
            r'"([^"]*\.(?:png|jpg|jpeg|gif|webp))"',  # Double quoted paths
            r"'([^']*\.(?:png|jpg|jpeg|gif|webp))'",  # Single quoted paths
        ]
        
        image_paths = []
        for pattern in image_patterns:
            matches = re.findall(pattern, task_prompt, re.IGNORECASE)
            image_paths.extend(matches)
        
        # Deduplicate and filter for existing files
        unique_paths = list(set(image_paths))
        existing_paths = []
        
        for path in unique_paths:
            # Skip malformed paths with backticks or special characters
            if '`' in path or path.startswith('`'):
                continue
                
            # Try to resolve the path relative to different base directories
            base_dirs = [
                Path.cwd(),  # Current working directory
                Path(__file__).parent,  # Same directory as this script
                Path(__file__).parent.parent,  # Parent directory
                Path(__file__).parent.parent / "experiments" / "user_provided_data"  # User data directory
            ]
            
            for base_dir in base_dirs:
                full_path = base_dir / path
                if full_path.exists() and full_path.is_file():
                    existing_paths.append(str(full_path))
                    break
                
                # Also try without leading path separators
                clean_path = path.lstrip('./')
                full_path = base_dir / clean_path
                if full_path.exists() and full_path.is_file():
                    existing_paths.append(str(full_path))
                    break
        
        return existing_paths
    
    def generate_code_candidate(self, task_prompt, candidate_id=0, temperature=0.7, work_dir=None):
        """
        Generate a single code candidate for the task.
        
        Args:
            task_prompt: The full task description
            candidate_id: ID for this candidate (for logging)
            temperature: Sampling temperature for diversity
            work_dir: Working directory where code will be executed (for image copying)
            
        Returns:
            dict: Generated code and metadata
        """
        system_message = """You are an expert climate scientist and programmer. You will be given a detailed task description for climate data analysis.

Your task is to generate complete, executable Python code that:
1. Accomplishes the specified analysis exactly as described
2. Is syntactically correct and follows best practices
3. Includes all necessary imports and dependencies
4. Generates a report.md file with findings (as specified in task)
5. Creates any required visualizations and data files

IMPORTANT: 
- Generate ONLY the Python code, no explanations or markdown
- The code should be ready to run as-is
- Make sure to save outputs to report.md (not readme.md)
- Include proper error handling where appropriate
- Follow the exact specifications in the task description
- If the task mentions image files, they will be available in the current working directory

Your response should be complete Python code only."""

        try:
            # Check if the task requires image analysis and copy images to work directory
            image_paths = self._extract_image_paths_from_prompt(task_prompt)
            copied_images = []
            
            if image_paths and work_dir:
                import shutil
                for image_path in image_paths:
                    try:
                        # Copy image to working directory
                        image_name = Path(image_path).name
                        dest_path = Path(work_dir) / image_name
                        shutil.copy2(image_path, dest_path)
                        copied_images.append(image_name)
                        print(f"  Copied image to work directory: {image_name}")
                    except Exception as e:
                        print(f"  Warning: Could not copy image {image_path}: {e}")
            
            # Modify the task prompt to reference local image files
            modified_prompt = task_prompt
            if copied_images:
                # Replace image paths in the prompt with local filenames
                for i, image_path in enumerate(image_paths):
                    image_name = copied_images[i] if i < len(copied_images) else Path(image_path).name
                    modified_prompt = modified_prompt.replace(image_path, image_name)
                    
                # Add a note about image availability
                modified_prompt += f"\n\nNOTE: The following image files are available in the current working directory: {', '.join(copied_images)}"
            
            # Prepare API call parameters (no image in API call)
            api_params = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": modified_prompt}
                ],
                "max_completion_tokens": 16000,  # Increased significantly for GPT-5 reasoning tokens
            }
            
            # Only add temperature if not using GPT-5 (which only supports default temperature=1)
            if not self.model.startswith("gpt-5"):
                api_params["temperature"] = temperature
            
            response = self.client.chat.completions.create(**api_params)
            
            # Enhanced debugging for empty responses
            raw_response_content = response.choices[0].message.content
            if raw_response_content is None:
                print(f"  WARNING: API returned None content for candidate {candidate_id}")
                print(f"  Response finish_reason: {response.choices[0].finish_reason}")
                print(f"  Response usage: {response.usage}")
                raw_response_content = ""
            
            code_content = raw_response_content
            
            # Clean up the code (remove markdown fences if present)
            code_content = self._clean_code(code_content)
            
            # Debug: Save raw response to file for debugging
            debug_file = f"/tmp/gpt5_debug_candidate_{candidate_id}.txt" if os.name != 'nt' else f"debug_candidate_{candidate_id}.txt"
            try:
                with open(debug_file, 'w', encoding='utf-8') as f:
                    f.write(f"Images copied to work dir: {copied_images}\n")
                    f.write(f"Raw response is None: {raw_response_content is None}\n")
                    f.write(f"Raw response length: {len(raw_response_content) if raw_response_content else 0}\n")
                    f.write(f"Cleaned code length: {len(code_content)}\n")
                    f.write(f"Finish reason: {response.choices[0].finish_reason}\n")
                    f.write(f"Usage: {response.usage}\n")
                    f.write(f"Raw response:\n{raw_response_content or 'None'}\n")
                    f.write(f"Cleaned code:\n{code_content}")
            except:
                pass  # Ignore debug file errors
            
            return {
                "candidate_id": candidate_id,
                "code": code_content,
                "raw_response": raw_response_content,
                "images_copied": copied_images,
                "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                "total_tokens": response.usage.total_tokens if response.usage else 0,
                "generation_successful": True,
                "generation_error": None
            }
            
        except Exception as e:
            return {
                "candidate_id": candidate_id,
                "code": "",
                "raw_response": "",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "generation_successful": False,
                "generation_error": str(e)
            }
    
    def generate_code_candidates_parallel(self, task_prompt, num_candidates, candidate_dirs):
        """
        Generate multiple code candidates in parallel using the 'n' parameter.
        
        Args:
            task_prompt: The full task description
            num_candidates: Number of candidates to generate
            candidate_dirs: List of candidate directories for image copying
            
        Returns:
            list: List of generated code candidates and metadata
        """
        system_message = """You are an expert climate scientist and programmer. You will be given a detailed task description for climate data analysis.

Your task is to generate complete, executable Python code that:
1. Accomplishes the specified analysis exactly as described
2. Is syntactically correct and follows best practices
3. Includes all necessary imports and dependencies
4. Generates a report.md file with findings (as specified in task)
5. Creates any required visualizations and data files

IMPORTANT: 
- Generate ONLY the Python code, no explanations or markdown
- The code should be ready to run as-is
- Make sure to save outputs to report.md (not readme.md)
- Include proper error handling where appropriate
- Follow the exact specifications in the task description
- If the task mentions image files, they will be available in the current working directory

Your response should be complete Python code only."""

        try:
            # Check if the task requires image analysis and copy images to all work directories
            image_paths = self._extract_image_paths_from_prompt(task_prompt)
            all_copied_images = []
            
            if image_paths:
                import shutil
                for i, candidate_dir in enumerate(candidate_dirs):
                    copied_images = []
                    for image_path in image_paths:
                        try:
                            # Copy image to each working directory
                            image_name = Path(image_path).name
                            dest_path = Path(candidate_dir) / image_name
                            shutil.copy2(image_path, dest_path)
                            copied_images.append(image_name)
                        except Exception as e:
                            print(f"Warning: Could not copy image {image_path} to candidate {i}: {e}")
                    all_copied_images.append(copied_images)
                
                # Modify prompt to reference local image files
                modified_prompt = task_prompt
                for i, image_path in enumerate(image_paths):
                    image_name = Path(image_path).name
                    modified_prompt = modified_prompt.replace(image_path, image_name)
                    
                # Add a note about image availability
                if all_copied_images and all_copied_images[0]:  # Use first candidate's images as reference
                    modified_prompt += f"\n\nNOTE: The following image files are available in the current working directory: {', '.join(all_copied_images[0])}"
            else:
                modified_prompt = task_prompt
                all_copied_images = [[] for _ in range(num_candidates)]
            
            # Prepare API call parameters with 'n' parameter for parallel generation
            api_params = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": modified_prompt}
                ],
                "max_completion_tokens": 16000,  # Increased significantly for GPT-5 reasoning tokens
                "n": num_candidates  # Generate multiple candidates in parallel
            }
            
            # Only add temperature if not using GPT-5 (which only supports default temperature=1)
            if not self.model.startswith("gpt-5"):
                api_params["temperature"] = 0.7
            
            print(f"  Generating all {num_candidates} candidates in parallel...")
            response = self.client.chat.completions.create(**api_params)
            
            # Process all candidates from the single response
            candidates = []
            for i, choice in enumerate(response.choices):
                # Enhanced debugging for empty responses
                raw_response_content = choice.message.content
                if raw_response_content is None:
                    print(f"  WARNING: API returned None content for candidate {i}")
                    print(f"  Response finish_reason: {choice.finish_reason}")
                    raw_response_content = ""
                
                code_content = raw_response_content
                
                # Clean up the code (remove markdown fences if present)
                code_content = self._clean_code(code_content)
                
                # Debug: Save raw response to file for debugging
                debug_file = f"debug_candidate_{i}.txt"
                try:
                    with open(debug_file, 'w', encoding='utf-8') as f:
                        f.write(f"Images copied to work dir: {all_copied_images[i] if i < len(all_copied_images) else []}\n")
                        f.write(f"Raw response is None: {raw_response_content is None}\n")
                        f.write(f"Raw response length: {len(raw_response_content) if raw_response_content else 0}\n")
                        f.write(f"Cleaned code length: {len(code_content)}\n")
                        f.write(f"Finish reason: {choice.finish_reason}\n")
                        f.write(f"Usage: {response.usage}\n")
                        f.write(f"Raw response:\n{raw_response_content or 'None'}\n")
                        f.write(f"Cleaned code:\n{code_content}")
                except:
                    pass  # Ignore debug file errors
                
                candidates.append({
                    "candidate_id": i,
                    "code": code_content,
                    "raw_response": raw_response_content,
                    "images_copied": all_copied_images[i] if i < len(all_copied_images) else [],
                    "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                    "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                    "total_tokens": response.usage.total_tokens if response.usage else 0,
                    "generation_successful": True,
                    "generation_error": None
                })
            
            return candidates
            
        except Exception as e:
            # If parallel generation fails, fall back to sequential generation
            print(f"  Parallel generation failed: {e}")
            print(f"  Falling back to sequential generation...")
            
            candidates = []
            for i in range(num_candidates):
                print(f"    Generating candidate {i+1}/{num_candidates}...")
                candidate = self.generate_code_candidate(task_prompt, candidate_id=i, temperature=0.7, work_dir=candidate_dirs[i])
                candidates.append(candidate)
            
            return candidates

    def _clean_code(self, raw_code):
        """Clean up generated code by removing markdown fences and extra text."""
        lines = raw_code.split('\n')
        code_lines = []
        in_code_block = False
        
        for line in lines:
            if line.strip().startswith('```python'):
                in_code_block = True
                continue
            elif line.strip() == '```' and in_code_block:
                in_code_block = False
                continue
            elif in_code_block or (not line.strip().startswith('```') and 'python' not in line.lower()[:10]):
                code_lines.append(line)
        
        # If no code blocks found, return original
        if not any('```' in raw_code for _ in [1]):
            return raw_code
            
        return '\n'.join(code_lines).strip()
    
    def execute_code(self, code, work_dir, timeout=600):
        """
        Execute code in a sandboxed environment.
        
        Args:
            code: Python code to execute
            work_dir: Working directory for execution
            timeout: Maximum execution time in seconds
            
        Returns:
            dict: Execution results
        """
        code_file = work_dir / "generated_code.py"
        
        try:
            # Write code to file
            with open(code_file, 'w', encoding='utf-8') as f:
                f.write(code)
            
            # Execute code using absolute paths to avoid path resolution issues
            start_time = time.time()
            result = subprocess.run(
                [sys.executable, str(code_file.absolute())],
                cwd=str(work_dir.absolute()),
                capture_output=True,
                text=True,
                timeout=timeout
            )
            end_time = time.time()
            
            # Check for generated files
            generated_files = self._find_generated_files(work_dir)
            
            return {
                "execution_successful": result.returncode == 0,
                "return_code": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "execution_time": end_time - start_time,
                "generated_files": generated_files,
                "report_generated": (work_dir / "report.md").exists(),
                "execution_error": None
            }
            
        except subprocess.TimeoutExpired:
            return {
                "execution_successful": False,
                "return_code": -1,
                "stdout": "",
                "stderr": f"Execution timed out after {timeout} seconds",
                "execution_time": timeout,
                "generated_files": [],
                "report_generated": False,
                "execution_error": "timeout"
            }
        except Exception as e:
            return {
                "execution_successful": False,
                "return_code": -1,
                "stdout": "",
                "stderr": str(e),
                "execution_time": 0,
                "generated_files": [],
                "report_generated": False,
                "execution_error": str(e)
            }
    
    def _find_generated_files(self, work_dir):
        """Find all files generated in the working directory."""
        generated_files = []
        
        # Common output files to look for
        expected_files = [
            "report.md", "readme.md", "*.png", "*.jpg", "*.pdf", 
            "*.nc", "*.csv", "*.json", "*.txt"
        ]
        
        for pattern in expected_files:
            if "*" in pattern:
                files = list(work_dir.glob(pattern))
            else:
                files = [work_dir / pattern] if (work_dir / pattern).exists() else []
            
            for file in files:
                if file.is_file() and file.name != "generated_code.py":
                    generated_files.append(str(file.name))
        
        return generated_files
    
    def _extract_task_name_from_prompt_path(self, prompt_path):
        """Extract task name from prompt file path for directory naming."""
        try:
            prompt_path = Path(prompt_path)
            # Extract domain (parent folder) and task name (filename without extension)
            domain = prompt_path.parent.name.upper() if prompt_path.parent.name != '.' else 'UNKNOWN'
            task_name = prompt_path.stem  # filename without extension
            return f"{domain}_{task_name}"
        except:
            return "UNKNOWN_TASK"
    
    def run_task(self, task_prompt, output_dir=None, num_candidates=5, prompt_path=None):
        """
        Run a task using best-of-N approach with execution validation.
        
        Args:
            task_prompt: The full task description
            output_dir: Directory to save results
            num_candidates: Number of candidates to generate
            prompt_path: Path to original prompt file (for directory naming)
            
        Returns:
            dict: Complete results including all candidates and best selection
        """
        # Create output directory with custom naming
        if output_dir is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            if prompt_path:
                task_name = self._extract_task_name_from_prompt_path(prompt_path)
                output_dir = Path(f"results/{task_name}_{timestamp}")
            else:
                output_dir = Path(f"results/gpt5_task_{timestamp}")
        else:
            output_dir = Path(output_dir)
        
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save the original prompt
        prompt_file = output_dir / "original_prompt.txt"
        with open(prompt_file, 'w', encoding='utf-8') as f:
            f.write(task_prompt)
        
        print(f"Generating {num_candidates} code candidates...")
        
        # Generate multiple candidates in parallel using the 'n' parameter
        candidates = []
        total_tokens = 0
        
        # Create all candidate directories first for image copying
        candidate_dirs = []
        for i in range(num_candidates):
            candidate_dir = output_dir / f"candidate_{i}"
            candidate_dir.mkdir(exist_ok=True)
            candidate_dirs.append(candidate_dir)
        
        # Use parallel generation with 'n' parameter
        candidates = self.generate_code_candidates_parallel(task_prompt, num_candidates, candidate_dirs)
        
        # Calculate total tokens
        for candidate in candidates:
            total_tokens += candidate["total_tokens"]
        
        # Save candidates
        for i, candidate in enumerate(candidates):
            candidate_dir = candidate_dirs[i]
            
            with open(candidate_dir / "generated_code.py", 'w', encoding='utf-8') as f:
                f.write(candidate["code"])
            
            with open(candidate_dir / "generation_metadata.json", 'w', encoding='utf-8') as f:
                json.dump(candidate, f, indent=2)
        
        print(f"Executing candidates (first successful wins)...")
        
        # Execute candidates in order, stop at first successful
        successful_candidate = None
        execution_results = []
        
        for i, candidate in enumerate(candidates):
            if not candidate["generation_successful"]:
                print(f"  Candidate {i+1}: Skipped (generation failed)")
                execution_results.append({
                    "candidate_id": i,
                    "execution_attempted": False,
                    "execution_successful": False,
                    "skip_reason": "generation_failed"
                })
                continue
            
            print(f"  Executing candidate {i+1}...")
            
            # Use the existing candidate directory that we already created
            candidate_work_dir = output_dir / f"candidate_{i}"
            
            # Execute the code
            exec_result = self.execute_code(candidate["code"], candidate_work_dir)
            exec_result["candidate_id"] = i
            execution_results.append(exec_result)
            
            # Save execution results
            with open(candidate_work_dir / "execution_results.json", 'w', encoding='utf-8') as f:
                json.dump(exec_result, f, indent=2)
            
            if exec_result["execution_successful"]:
                successful_candidate = i
                print(f"    [SUCCESS] Using candidate {i+1}")
                break
            else:
                print(f"    ✗ Failed: {exec_result['stderr'][:100]}...")
        
        # Calculate statistics
        execution_rate = 1.0 if successful_candidate is not None else 0.0
        generation_success_rate = sum(1 for c in candidates if c["generation_successful"]) / len(candidates)
        
        # Compile final results
        results = {
            "task_completed": datetime.now().isoformat(),
            "model": self.model,
            "num_candidates": num_candidates,
            "successful_candidate_id": successful_candidate,
            "execution_rate": execution_rate,
            "generation_success_rate": generation_success_rate,
            "total_tokens": total_tokens,
            "output_directory": str(output_dir),
            "candidates": candidates,
            "execution_results": execution_results,
            "report_generated": False,
            "generated_files": []
        }
        
        # Add details from successful candidate
        if successful_candidate is not None:
            success_result = execution_results[successful_candidate]
            results["report_generated"] = success_result["report_generated"]
            results["generated_files"] = success_result["generated_files"]
            
            # Copy successful candidate's outputs to main directory
            successful_dir = output_dir / f"candidate_{successful_candidate}"
            for file_name in success_result["generated_files"]:
                src_file = successful_dir / file_name
                dst_file = output_dir / file_name
                if src_file.exists():
                    shutil.copy2(src_file, dst_file)
            
            # Also copy the successful code to main directory
            success_code = successful_dir / "generated_code.py"
            main_code = output_dir / "successful_code.py"
            if success_code.exists():
                shutil.copy2(success_code, main_code)
        
        # Save overall results
        results_file = output_dir / "task_results.json"
        with open(results_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2)
        
        print(f"\nTask completed!")
        print(f"  Execution rate: {execution_rate:.1%}")
        print(f"  Report generated: {results['report_generated']}")
        print(f"  Generated files: {len(results['generated_files'])}")
        print(f"  Results saved to: {output_dir}")
        
        return results

def main():
    parser = argparse.ArgumentParser(description="Test GPT-5 baseline with multiple candidates and execution.")
    parser.add_argument('--prompt', type=str, required=True, 
                       help='Path to the prompt/task file (e.g., ../prompts/AR/task1.txt)')
    parser.add_argument('--output_dir', type=str, default=None,
                       help='Output directory for results (default: auto-generated timestamped directory)')
    parser.add_argument('--model', type=str, default='gpt-5',
                       help='GPT model to use (default: gpt-5)')
    parser.add_argument('--api_key', type=str, default=None,
                       help='OpenAI API key (default: uses OPENAI_API_KEY environment variable)')
    parser.add_argument('--num_candidates', type=int, default=5,
                       help='Number of code candidates to generate (default: 5)')
    parser.add_argument('--evaluate', action='store_true',
                       help='Run evaluation after task completion')
    
    args = parser.parse_args()
    
    # Read the prompt file
    if not os.path.exists(args.prompt):
        print(f"Error: Prompt file not found: {args.prompt}")
        sys.exit(1)
    
    with open(args.prompt, 'r', encoding='utf-8') as f:
        task_prompt = f.read().strip()
    
    print(f"Running GPT-5 baseline on: {args.prompt}")
    print(f"Model: {args.model}")
    print(f"Candidates: {args.num_candidates}")
    
    # Initialize and run baseline
    try:
        baseline = GPT5Baseline(model=args.model, api_key=args.api_key)
        result = baseline.run_task(
            task_prompt, 
            output_dir=args.output_dir, 
            num_candidates=args.num_candidates,
            prompt_path=args.prompt
        )
        
        if result["execution_rate"] > 0:
            print(f"\n[SUCCESS] Task completed with execution success!")
            print(f"Successful candidate: {result['successful_candidate_id'] + 1}")
            if result["report_generated"]:
                print(f"Report generated: report.md")
        else:
            print(f"\n✗ All candidates failed to execute successfully")
            print(f"Check individual candidate directories for details")
        
        # Run evaluation if requested
        if args.evaluate:
            print(f"\n" + "="*50)
            print("RUNNING EVALUATION")
            print("="*50)
            
            try:
                from evaluate_baseline import BaselineEvaluator
                evaluator = BaselineEvaluator(api_key=args.api_key)
                task_dir = Path(result["output_directory"])
                eval_result = evaluator.evaluate_task(task_dir)
                
                print(f"\n[SUCCESS] Evaluation completed!")
                print(f"Evaluation results saved to: {task_dir / 'evaluation_results.json'}")
                
            except ImportError:
                print(f"Warning: Could not import evaluation module. Make sure evaluate_baseline.py is available.")
            except Exception as e:
                print(f"Error during evaluation: {e}")
            
    except Exception as e:
        print(f"Error running baseline: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
