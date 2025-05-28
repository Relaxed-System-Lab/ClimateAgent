import os
from ecmwf_download_agent import ECMWFDownloadAgent

# Example test script for ECMWFDownloadAgent

def main():
    # Example task description (from your plan)
    task_description = """
**Sub-task 2:** Collect and preprocess subseasonal forecast data for April 2025.
- Download **ensemble forecast** data for April 2025 (week 2: 7-13 April) for:
  - 2-metre temperature (mean, min, max)
  - Total precipitation (accumulated)
  - (Optionally: 850-hPa temp, humidity)
- Extract data for a spatial box centered on Hong Kong (e.g., 21°-23.5°N, 113°-115.5°E).
- Where needed, interpolate model grids to the Hong Kong box.
"""

    # Set output directory for test
    output_dir = os.path.join(os.path.dirname(__file__), "test_output")
    agent = ECMWFDownloadAgent(output_dir=output_dir)
    result = agent.generate_download_code(task_description)
    print("Result status:", result["status"])
    if result["status"] == "OK":
        print("Generated code:\n", result["content"][:1000], "...\n[truncated]")
    else:
        print("Error message:\n", result["content"])

if __name__ == "__main__":
    main()
