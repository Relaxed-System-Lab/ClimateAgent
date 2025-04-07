Sequence of program executions

 ```shell
 pip install -r requirements.txt # Setup (first time only)
 python download_data.py 2025 01
 python generate_IVT.py --year 2025 --month 01
 python predict_AR.py --year 2025 --month 01
 python visualize_AR_region.py
 python generate_report.py --year 2025 --month 01 --week 1
 ```