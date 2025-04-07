from argparse import ArgumentParser
from dotenv import load_dotenv
import os # Included to Python
from openai import OpenAI # OpenAI official Python package
from IPython.display import Audio # Included to Python
import base64
from datetime import datetime

load_dotenv()

client = OpenAI(
    api_key=os.getenv("openaikey"))

parser = ArgumentParser()

parser.add_argument('--year', type=str, required=True, help='The year in 4-digit format (e.g., 2023)')
parser.add_argument('--month', type=str, required=True, help='The month in 2-digit format (e.g., 04)')
parser.add_argument('--week', type=str, required=True, help='The week in 1-digit format (1-4)')

args = parser.parse_args()

year = args.year
month = args.month
week = args.week

# Function to encode the image
def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")
    
# Path to your image
image_path = [f"report-generate/AR/AR_IAP_week_freq_region/AR_frequency_week{week}_{year}-{month}-01.png"]

# Getting the Base64 string
base64_image = [encode_image(path) for path in image_path]

response = client.responses.create(
    model="gpt-4o",
    input=[{
        "role": "user",
        "content": [
            {"type": "input_text", "text": f"""You are a helpful assistant in the center for weather and water extremes.
        Attached is a visualization comparing Atmospheric River (AR) activity forecasts from IAP model. The maps display AR activity forecasts (AR days per week) and anomalies for the period of Week 1 (Jan 1 - Jan 7, 2025) over California. Based on the image, analyze and summarize the forecasted AR activity trends for Northern California, Central California, and Southern California, and provide a concise summary of the model.

        Use the following format (mdx header) for your response (Note that if more than one model predicts similarly, you can merge those predictions to make a report compact):
        
        [Format]
        title: "AR Activity Forecast: (Appropriate Date)
        textContent: (Write 2-3 sentences within 15 words, descriptive analysis explaining how the model forecasts AR activity in Northern, Central, and Southern California, and describe whether the predictions indicate above-normal, near-normal, or below-normal AR activity.)
        summary: (provide a brief summary describing the AR activity over California during this period.)
        
        [Example 1]
        title: "AR Activity Forecast: Feb 17-23"
        textContent: "IAP is forecasting above-normal AR activity over Northern CA, near-normal AR activity over Central CA, and below-normal AR activity over Southern CA during Week 2 (17-23 Feb)"
        summary: "Models predicts below-normal AR activity forecasts over Southern CA during Week 2 (17-23 Feb)"
 
        [Your Task]
        As in examples, write up an interpretation of modeling results for Week {week} of Year {year} month {month} (the given image).
        """},
            {
                "type": "input_image",
                "image_url": f"data:image/jpeg;base64,{base64_image[0]}",
            },
            # {
            #     "type": "input_image",
            #     "image_url": f"data:image/jpeg;base64,{base64_image[1]}",
            # },
        ],
    }],
)

print(f"""---
{response.output_text}
imagePath: {'/' + '/'.join(image_path[0].split('/')[1:])}
publishedAt: {datetime.today().strftime('%Y-%m-%d')}
---
""")

# write a new mdx file in the following format
# ---
# title: "AR Activity Forecast: 11 March 2025"
# publishedAt: "2025-04-05"
# imagePath: "/ar_activity_week2.png"
# textContent: "ECCC and ECMWF generally agree on slightly below-normal AR activity in Northem CA, near-normal to slightly above-normal AR activity in Central CA, and slightly above-normal to above-normal AR activity in Southern CA during Week 2 (17-23 Mar) || NCEP is forecasting below-normal AR activity in Northern CA and slightly below-normal AR activity in Central and Southern CA"
# summary: "ECCC and ECMWF generally agree on AR activity over all of CA during Week 2 (17-23 Mar); NCEP differs, particularly over Central and Southern CA."
# ---

with open(f'report/posts/report-{year}-{month}-week{week}.mdx', 'w') as file:
    # Write a string to the file
    file.write(f"""---
{response.output_text}
imagePath: {'/' + '/'.join(image_path[0].split('/')[1:])}
publishedAt: {datetime.today().strftime('%Y-%m-%d')}
---
""")

