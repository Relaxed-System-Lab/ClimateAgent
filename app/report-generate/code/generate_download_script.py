from dotenv import load_dotenv
from openai import OpenAI # OpenAI official Python package
import os # Included to Python
from argparse import ArgumentParser
import calendar 
import datetime
import re

load_dotenv()

def get_week_date_range(year, month, week):
    # Get the first day of the month
    first_day_of_month = datetime.date(year, month, 1)
    
    # Calculate the first day of the specified week (Monday)
    first_week_day = first_day_of_month + datetime.timedelta(weeks=week - 1)
    
    # Adjust to find the Monday of that week
    monday = first_week_day - datetime.timedelta(days=first_week_day.weekday())
    
    # Calculate the last day of that week (Sunday)
    sunday = monday + datetime.timedelta(days=6)
    
    # Get month name
    month_name = monday.strftime("%B")
    
    # Format the output
    return f"{month_name} {monday.day} - {sunday.day}, {year}"

def main():
    parser = ArgumentParser(
        prog='raw dataset for AR model',
        description='Input')

    parser.add_argument('year', type=int)   # positional argument
    parser.add_argument('month', type=int)  # positional argument
    parser.add_argument('week', type=int)  # positional argument
    parser.add_argument('--model', default="NCEP", choices=["NCEP", "ECMWF", "IAP-CAS"])  # positional argument

    args = parser.parse_args()

    client = OpenAI(
        api_key=os.getenv("openaikey"))

    response = client.responses.create(
        model="gpt-4.1",
        input=[{
            "role": "user",
            "content": [
                {"type": "input_text", "text": f"""
                Write a Python script using the ecmwf-api-client library (pip install ecmwf-api-client) to download the control forecast (cf) from the ${args.model} model for the week specified by ${get_week_date_range(args.year, args.month, args.week)}. The script should:
                 - Retrieve data for multiple pressure levels and the meteorological parameters: U wind, V wind, and specific humidity.
                 - Use 24-hour intervals, covering the appropriate number of forecast days, at 00 UTC.
                 - Save the resulting GRIB file in the `data` folder.
                Assume the ECMWF API key is configured in `~/.ecmwfapirc`.

                You may use code similar to the following for the data retrieval:

                ```python
                server.retrieve({{
                    "class": "s2",
                    "dataset": "s2s",
                    "date": [date_str],
                    "expver": "prod",
                    "levelist": "200/300/500/700/850/925/1000",
                    "levtype": "pl",
                    "model": "glob",
                    "origin": "ecmf",        # ecmf for ECMWF, anso for IAP-CAS, kwbc for NCEP
                    "param": "131/132/133",
                    "step": [steps],
                    "stream": "enfo",
                    "time": "00:00:00",
                    "type": "cf",
                    "target": "[Model Name]_cf_[yyyymmdd]_[yyyymmdd].grib" # yyyymmdd refers to date rage
                }})
                ```
                
                [Instructions]
                 - Output the complete code in the following format:
                
                ####### CODE START #######
                your code
                ####### CODE END #######
                """}
            ],
        }],
    )

    print(response.output_text)

    pattern = r'```python(.*?)```'
    match = re.findall(pattern, response.output_text, re.DOTALL)

    with open(f'code/gpt-generated/download_${args.model}_${args.year}_${args.month}_week${args.week}.py', 'w') as file:
        # Write a string to the file
        file.write(f"""{match[0]}""")

if __name__ == '__main__':
    main()
# from ecmwfapi import ECMWFDataServer

# server = ECMWFDataServer()

# # Dates for March 10-16, 2025
# dates = [
#     '2025-03-10',
#     '2025-03-11',
#     '2025-03-12',
#     '2025-03-13',
#     '2025-03-14',
#     '2025-03-15',
#     '2025-03-16'
# ]

# # Convert to a slash-separated string as expected by ECMWF API
# date_str = '/'.join(dates)

# # Pressure levels (in hPa)
# levelist = "200/300/500/700/850/925/1000"

# # ECMWF parameter codes:
# # 131 - U wind, 132 - V wind, 133 - Specific humidity
# param = "131/132/133"

# # Steps: 24h increments out to 46 days (ECMWF S2S goes to 46 days = 1104h)
# steps = '/'.join(str(s) for s in range(24, 1105, 24))

# server.retrieve({
#     "class": "s2",
#     "dataset": "s2s",
#     "date": date_str,
#     "expver": "prod",
#     "levelist": levelist,
#     "levtype": "pl",
#     "model": "glob",
#     "origin": "ecmf",        # ECMWF center
#     "param": param,
#     "step": steps,
#     "stream": "enfo",
#     "time": "00:00:00",
#     "type": "cf",
#     "target": "ECMWF_S2S_cf_20250310_20250316.grib"
# })

# print("Download complete!")