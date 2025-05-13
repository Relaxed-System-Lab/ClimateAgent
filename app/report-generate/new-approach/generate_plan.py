"""
Script to generate a plan for a given task
"""
from plan_utils import load_openai_client, generate_questions, generate_plan, extract_plan

def main():
    # Define the task
    # task = "Generate a scientific summary report Atmospheric River (AR) activity forecasts for Weeks 2 (17-24) of March 2025 over California using outputs from NCEP and ECMWF subseasonal models."
    task = """Generate a scientific summary report on ERA5 precipitation and temperature 
    for North America for Weeks 2 (17-24) of March 2025, composites anomalies by 
    weather regime (given as an array), tests for statistical significance, and 
    plots multi-panel maps with colorbars and stippling for significance."""
    
    # Initialize the OpenAI client
    client = load_openai_client()
    
    # Generate contextual questions
    print("Generating contextual questions...")
    questions = generate_questions(client, task)
    print("\nGenerated Questions:")
    print(questions)
    
    # Generate plan using the questions
    print("\nGenerating plan...")
    plan_text = generate_plan(client, task, questions)
    
    # Extract the plan part
    extracted_plan = extract_plan(plan_text)
    
    print("\nExtracted Plan:")
    print(extracted_plan)
    
    # Optionally save the plan to a file
    with open("generated_plan.txt", "w") as f:
        f.write(extracted_plan)
    
    print("\nPlan saved to 'generated_plan.txt'")

if __name__ == "__main__":
    main()
