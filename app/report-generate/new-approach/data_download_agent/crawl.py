# from selenium import webdriver
# from selenium.webdriver.common.by import By
# from selenium.webdriver.chrome.options import Options
# import time

# url = "https://apps.ecmwf.int/datasets/data/s2s-realtime-instantaneous-accum-ecmf/levtype=pl/type=cf/"

# options = Options()
# options.add_argument("--headless")  # Run in headless mode
# driver = webdriver.Chrome(options=options)
# driver.get(url)

# time.sleep(2)  # Wait for JS to load dropdowns

# def get_select_options(select_name):
#     try:
#         inputs = driver.find_elements(By.NAME, select_name)
#         return [option.get_attribute("value") for option in inputs]
#     except:
#         return []

# months = get_select_options('date_year_month')      # 'date' or similar for months
# steps = get_select_options('step')
# levelsAndParams = get_select_options('levelist-param')

# print("Months:", months)
# print("Steps:", steps)
# print("Level;param:", levelsAndParams)

# driver.quit()
# from selenium import webdriver
# from selenium.webdriver.common.by import By
# from selenium.webdriver.chrome.options import Options
# import time
# import itertools

# # Define options for each component
# s2s_sets = ['realtime', 'reforecasts']
# statistical_processes = ['instantaneous-accum', 'daily-averaged']
# origins = [
#     'ecmf', 'ammc', 'babj', 'lfpw', 'sbsj', 'cwao', 'rums',
#     'anso', 'isac', 'rjtd', 'rksl', 'kwbc', 'egrr'
# ]
# levtypes = ['pt', 'pl', 'sfc']
# types = ['cf', 'pf']

# def construct_url(s2s_set, stat_proc, origin, levtype, forecast_type):
#     return (
#         f"https://apps.ecmwf.int/datasets/data/s2s-{s2s_set}-{stat_proc}-{origin}/"
#         f"levtype={levtype}/type={forecast_type}/"
#     )

# options = Options()
# options.add_argument("--headless")
# options.add_experimental_option('excludeSwitches', ['enable-logging'])
# driver = webdriver.Chrome(options=options)

# def get_select_options(select_name):
#     try:
#         inputs = driver.find_elements(By.NAME, select_name)
#         return [option.get_attribute("value") for option in inputs if option.is_displayed()]
#     except:
#         return []

# # For demonstration, you may want to limit the ranges!
# for s2s_set, stat_proc, origin, levtype, forecast_type in itertools.product(
#     s2s_sets, statistical_processes, origins, levtypes, types
# ):
#     url = construct_url(s2s_set, stat_proc, origin, levtype, forecast_type)
#     print(f"\n---\nURL: {url}")

#     try:
#         driver.get(url)
#         time.sleep(2)  # Wait for JS to load dropdowns

#         months = get_select_options('date_year_month')
#         steps = get_select_options('step')
#         # Adjust for levtype
#         if levtype == 'sf':
#             levelsAndParams = get_select_options('param')
#             print("Months:", months)
#             print("Steps:", steps)
#             print("Params:", levelsAndParams)
#         else:
#             levelsAndParams = get_select_options('levelist-param')
#             print("Months:", months)
#             print("Steps:", steps)
#             print("Level;param:", levelsAndParams)

#     except Exception as e:
#         print(f"Error processing {url}: {e}")

# driver.quit()

import json
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
import time
import itertools

# Define options for each component
s2s_sets = ['realtime']
statistical_processes = ['instantaneous-accum', 'daily-averaged']
origins = [
    # 'ecmf', 'ammc', 'babj', 'lfpw', 'sbsj', 'cwao', 'rums',
    # 'anso', 'isac', 'rjtd', 'rksl', 'kwbc', 'egrr'
    'ecmf', 'anso', 'cwao'
]
levtypes = ['pt', 'pl', 'sfc']
types = ['cf', 'pf']

def construct_url(s2s_set, stat_proc, origin, levtype, forecast_type):
    return (
        f"https://apps.ecmwf.int/datasets/data/s2s-{s2s_set}-{stat_proc}-{origin}/"
        f"levtype={levtype}/type={forecast_type}/"
    )

options = Options()
options.add_argument("--headless")
options.add_experimental_option('excludeSwitches', ['enable-logging'])
driver = webdriver.Chrome(options=options)

def get_select_options(select_name):
    try:
        inputs = driver.find_elements(By.NAME, select_name)
        return [option.get_attribute("value") for option in inputs if option.is_displayed()]
    except:
        return []

results = []

for s2s_set, stat_proc, origin, levtype, forecast_type in itertools.product(
    s2s_sets, statistical_processes, origins, levtypes, types
):
    url = construct_url(s2s_set, stat_proc, origin, levtype, forecast_type)
    print(f"\n---\nURL: {url}")

    try:
        driver.get(url)
        time.sleep(2)  # Wait for JS to load dropdowns

        months = get_select_options('date_year_month')
        steps = get_select_options('step')

        # For 'sfc' (surface) levtype, use 'param' instead of 'levelist-param'
        if levtype == 'sfc':
            params = get_select_options('param')
            # Ignore if all are empty
            if months or steps or params:
                result = {
                    "url": url,
                    "s2s_set": s2s_set,
                    "statistical_process": stat_proc,
                    "origin": origin,
                    "levtype": levtype,
                    "type": forecast_type,
                    "months": months,
                    "steps": steps,
                    "params": params
                }
                results.append(result)
        else:
            level_params = get_select_options('levelist-param')
            # Ignore if all are empty
            if months or steps or level_params:
                result = {
                    "url": url,
                    "s2s_set": s2s_set,
                    "statistical_process": stat_proc,
                    "origin": origin,
                    "levtype": levtype,
                    "type": forecast_type,
                    "months": months,
                    "steps": steps,
                    "level_params": level_params
                }
                results.append(result)
    except Exception as e:
        print(f"Error processing {url}: {e}")

driver.quit()

# Save results to JSON only if results exist
if results:
    with open("results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\nSaved {len(results)} results to results.json")
else:
    print("No non-empty results found.")