import os
import shutil
import subprocess
import sys
from datetime import datetime

def main():
    # Set up test output directory
    test_outdir = os.path.abspath(f"test_agent_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    os.makedirs(test_outdir, exist_ok=True)

    # Example task: both name and code, and a realistic S2S request
    task = (
        "Download ECMWF S2S Week 1 forecast and reforecast for total precipitation (code 228228, surface) "
        "and 2 metre temperature (code 167, daily_averaged) for July 2024 over South Korea."
    )

    # Path to the agent script
    agent_script = os.path.join(os.path.dirname(__file__), "ecmwf_download_agent.py")

    # Run the agent
    print(f"Running agent with output dir: {test_outdir}")
    result = subprocess.run(
        [sys.executable, agent_script, "--task", task, "--outdir", test_outdir],
        capture_output=True,
        text=True
    )

    print("=== AGENT STDOUT ===")
    print(result.stdout)
    print("=== AGENT STDERR ===")
    print(result.stderr)

    # List files in output directory
    print("\n=== Files created in output directory ===")
    for root, dirs, files in os.walk(test_outdir):
        for file in files:
            print(os.path.relpath(os.path.join(root, file), test_outdir))

    # Optionally, clean up after test
    # shutil.rmtree(test_outdir)

if __name__ == "__main__":
    main()