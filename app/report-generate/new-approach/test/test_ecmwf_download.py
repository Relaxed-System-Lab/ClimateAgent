"""
Test script for ECMWFDownloadAgent in agents/ecmwf_download.py
"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from agents.ecmwf_download import ECMWFDownloadAgent

def main():
    # Example task description (customize as needed)
    task_description = (
        "Download ECMWF S2S ensemble forecast data for 2-metre temperature and total precipitation "
        "for week 2 of April 2025 (7-13 April) over Hong Kong. Include both control and perturbed forecasts."
    )
    output_dir = os.path.join(os.path.dirname(__file__), "test_output_ecmwf_download")
    os.makedirs(output_dir, exist_ok=True)
    agent = ECMWFDownloadAgent(output_dir=output_dir)
    result = agent.run(task_description)
    print("Result status:", result["status"])
    if result["status"].lower() == "ok":
        print("Generated code path:", result["code_path"])
        print("Code preview:\n", result["content"][:1000], "...\n[truncated]")
    else:
        print("Error:\n", result.get("error", ""))
        print(result.get("traceback", ""))

if __name__ == "__main__":
    main()
