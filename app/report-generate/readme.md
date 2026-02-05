## How to Run

Please check `app/report-generate/new-approach/readme.md` for the details of instructions on how to run the report generation pipeline.


### Sequence of program executions (aborted)

 ```shell
 pip install -r requirements.txt # Setup (first time only)
 python download_data.py 2025 01
 python generate_IVT.py --year 2025 --month 01
 python predict_AR.py --year 2025 --month 01
 python visualize_AR_region.py
 python generate_report.py --year 2025 --month 01 --week 1
 ```