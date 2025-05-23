# from ecmwfapi import ECMWFDataServer

# server = ECMWFDataServer()

# # hindcast_dates = [
# #     "2010-03-17", "2011-03-14", "2012-03-19", "2013-03-18",
# #     "2014-03-17", "2015-03-16", "2016-03-14", "2017-03-20",
# #     "2018-03-19", "2019-03-18"
# # ]


# # server.retrieve({
# #     "class":      "s2",
# #     "dataset":    "s2s",
# #     "date":       "2025-03-17",
# #     "expver":     "prod",
# #     "hdate":      "/".join(hindcast_dates),
# #     "levelist":   "850/700/500",
# #     "levtype":    "pl",
# #     "model":      "glob",
# #     "origin":     "ecmf",
# #     "param":      "131/132/133",
# #     "step":       "168/192/216/240/264/288/312/336",
# #     "stream":     "enfh",  # Hindcast stream
# #     "time":       "00:00:00",
# #     "type":       "cf",
# #     "target":     "ecmwf_cf_pl_hc_week2_march.grib"
# # })

# server.retrieve({
#     "class": "s2",
#     "dataset": "s2s",
#     "date": "2025-03-13",
#     "expver": "prod",
#     "levelist": "850/700/500",
#     "levtype": "pl",
#     "model": "glob",
#     "origin": "ecmf",
#     "param": "131",
#     "step": "264/276/288/300/312/324/336/348/360/372/384/396/408/420/432/444/456/468",
#     "stream": "enfo",
#     "time": "00:00:00",
#     "type": "cf",
#     "target": "ecmwf_cf_pl_17-24Mar2025_u.grib",
# })

import requests
import os

# Replace 'your-openai-api-key' with your actual API key
api_key = os.environ.get("OPENAI_API_KEY", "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")
headers = {
    "Authorization": f"Bearer {api_key}",
}

# Endpoint for subscription info (includes hard limit and usage)
url = "https://api.openai.com/v1/dashboard/billing/subscription"
response = requests.get(url, headers=headers)
data = response.json()

# Print important billing info
print(data)