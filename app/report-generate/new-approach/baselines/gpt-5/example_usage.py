"""
Simple example of using the GPT-5 baseline.
"""

import os
from pathlib import Path
from test_gpt5_baseline import GPT5Baseline

def main():
    # Example task prompt (you would normally read this from a file)
    example_prompt = """
## Task Description: Simple Climate Data Analysis

Analyze temperature data and create a basic visualization.

Your task:
1. Generate Python code that creates synthetic temperature data for 12 months
2. Calculate basic statistics (mean, std, min, max)
3. Create a line plot showing monthly temperature trends
4. Write a brief report describing the temperature patterns

Requirements:
- Use matplotlib for visualization
- Include proper axis labels and title
- Save the plot as 'temperature_analysis.png'
- Provide scientific interpretation in the report
"""
    
    # Initialize the baseline
    # Make sure you have OPENAI_API_KEY set in your environment
    try:
        baseline = GPT5Baseline(model="gpt-4")  # Use gpt-4 if gpt-5 not available
        
        # Run the task
        print("Running example task with GPT-5 baseline...")
        result = baseline.run_task(example_prompt, output_dir="example_output")
        
        if result["success"]:
            print(f"\n✓ Task completed successfully!")
            print(f"Output directory: {result['output_dir']}")
            print(f"Files generated:")
            for file_type, file_path in result['metadata']['files_generated'].items():
                if file_path:
                    print(f"  - {file_type}: {file_path}")
        else:
            print(f"\n✗ Task failed: {result['error']}")
            
    except Exception as e:
        print(f"Error: {e}")
        print("\nMake sure you have:")
        print("1. Set OPENAI_API_KEY environment variable")
        print("2. Installed openai package: pip install openai")

if __name__ == "__main__":
    main()
