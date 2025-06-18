from agents.cdsapi_download_agent import CDSAPIDownloadAgent

if __name__ == "__main__":
    # Example task description (replace with your actual task)
    task_description = "Download ERA5 reanalysis data for California for January 2025, variable: total precipitation, daily resolution."
    subtask_idx = 1  # Example subtask index

    agent = CDSAPIDownloadAgent(
        output_dir="./cdsapi_downloads",  # or your preferred output dir
        log_file="cdsapiDownloadAgent.log"
    )
    result = agent.run(task_description, subtask_idx)
    print(result)