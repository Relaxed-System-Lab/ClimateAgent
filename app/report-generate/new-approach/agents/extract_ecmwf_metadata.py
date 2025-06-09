import os
import json
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from contextlib import contextmanager
import time
from selenium.webdriver.support.ui import Select

# --- Configuration ---
ORIGINS = {
    'ammc': 'BoM', 'babj': 'CMA', 'lfpw': 'CNRM', 'sbsj': 'CPTEC', 'cwao': 'ECCC', 'ecmf': 'ECMWF',
    'rums': 'HMCR', 'anso': 'IAP-CAS', 'isac': 'ISAC-CNR', 'rjtd': 'JMA', 'rksl': 'KMA', 'kwbc': 'NCEP', 'egrr': 'UKMO'
}
PARAMS = {
    'pressure_level': {
        156: 'Geopotential height',
        133: 'Specific humidity',
        130: 'Temperature',
        131: 'U component of wind',
        132: 'V component of wind',
        135: 'Vertical velocity',
    },
    'surface': {
        165: '10 metre U wind component',
        166: '10 metre V wind component',
        228143: 'Convective precipitation',
        172: 'Land-sea mask',
        121: 'Maximum temperature at 2 metres in the last 6 hours',
        151: 'Mean sea level pressure',
        122: 'Minimum temperature at 2 metres in the last 6 hours',
        228002: 'Orography',
        228144: 'Snowfall water equivalent',
        43: 'Soil type',
        175: 'Surface long-wave (thermal) radiation downwards',
        177: 'Surface net long-wave (thermal) radiation',
        176: 'Surface net short-wave (solar) radiation',
        134: 'Surface pressure',
        174008: 'Surface runoff',
        169: 'Surface short-wave (solar) radiation downwards',
        180: 'Time-integrated eastward turbulent surface stress',
        181: 'Time-integrated northward turbulent surface stress',
        147: 'Time-integrated surface latent heat net flux',
        146: 'Time-integrated surface sensible heat net flux',
        179: 'Top net long-wave (thermal) radiation',
        228228: 'Total Precipitation',
        228205: 'Water runoff and drainage',
    },
    'daily_averaged': {
        168: '2 metre dewpoint temperature',
        167: '2 metre temperature',
        31: 'Sea ice area fraction',
        34: 'Sea surface temperature',
        235: 'Skin temperature',
        228164: 'Total Cloud Cover',
    },
}

REALTIME_URL = "https://apps.ecmwf.int/datasets/data/s2s-realtime-instantaneous-accum-{origin}/levtype={levtype}/type={type}/?param={param}"
REFORECAST_URL = "https://apps.ecmwf.int/datasets/data/s2s-reforecasts-instantaneous-accum-{origin}/levtype={levtype}/type={type}/?param={param}"
DAILY_AVG_REALTIME_URL = "https://apps.ecmwf.int/datasets/data/s2s-realtime-daily-averaged-{origin}/levtype=sfc/type={type}/?param={param}"
DAILY_AVG_REFORECAST_URL = "https://apps.ecmwf.int/datasets/data/s2s-reforecasts-daily-averaged-{origin}/levtype=sfc/type={type}/?param={param}"

OUTDIR = os.path.join(os.path.dirname(__file__), 'ecmwf-metadata')

# --- Helper functions ---
def ensure_dir(path):
    """
    Ensure that a directory exists at the given path. Creates it if it does not exist.
    """
    os.makedirs(path, exist_ok=True)

def extract_options_from_selenium(driver):
    """
    Extracts all relevant options from the ECMWF S2S web interface using Selenium.
    Returns a dictionary of available options (dates, ensemble numbers, steps, params, etc.).
    """
    def get_select_options(name=None):
        try:
            elements = driver.find_elements(By.NAME, name)
            options = []
            for el in elements:
                if el.tag_name == 'select':
                    for opt in el.find_elements(By.TAG_NAME, 'option'):
                        val = opt.get_attribute('value')
                        if val and val != '':
                            options.append(val)
                elif el.tag_name == 'input':
                    val = el.get_attribute('value')
                    if val and el.is_displayed():
                        options.append(val)
            return options
        except Exception:
            return []
    def get_checkbox_options(name=None, only_enabled=True, only_checked=False):
        try:
            elements = driver.find_elements(By.NAME, name)
            result = []
            for el in elements:
                if not el.is_displayed() or el.get_attribute('type') != 'checkbox':
                    continue
                if only_enabled and el.get_attribute('disabled'):
                    continue
                if only_checked and not el.get_attribute('checked'):
                    continue
                result.append(el.get_attribute('value'))
            return result
        except Exception:
            return []
    def get_radio_options(name=None):
        try:
            elements = driver.find_elements(By.NAME, name)
            return [el.get_attribute('value') for el in elements if el.is_displayed() and el.get_attribute('type') == 'radio']
        except Exception:
            return []
    def get_list_options_by_ul_id(ul_id):
        try:
            ul = driver.find_element(By.ID, ul_id)
            return [li.text.strip() for li in ul.find_elements(By.TAG_NAME, 'li')]
        except Exception:
            return []
    # --- Main extraction logic ---
    # Try to extract all relevant options for both pf and cf in a unified way
    realtime_dates = get_select_options('realtime_date')
    model_version_dates = get_select_options('model_date') or get_select_options('model_version_date')
    hindcast_dates = get_list_options_by_ul_id('hindcasts-container') or get_select_options('hindcast_date')
    ensemble_numbers = get_checkbox_options('number', only_enabled=True) or get_select_options('number') or get_radio_options('number')
    try:
        ensemble_numbers = [int(n) for n in ensemble_numbers]
    except Exception:
        pass
    steps = get_checkbox_options('step', only_enabled=True) or get_select_options('step') or get_radio_options('step')
    try:
        steps = [int(s) for s in steps]
    except Exception:
        pass
    params = get_checkbox_options('param', only_enabled=True, only_checked=True)
    try:
        params = [int(p) for p in params]
    except Exception:
        pass
    
    # If there are no checked params at all, return empty result (parameter not provided by the model)
    # Only apply this logic for levtype=sfc
    if params is not None and isinstance(params, list) and len(params) == 0:
        # Try to infer levtype from the URL or context
        current_url = driver.current_url if hasattr(driver, 'current_url') else ''
        if 'levtype=sfc' in current_url:
            print("No parameters selected for levtype=sfc, skipping extraction.", params)
            return {}
    date_year_month = get_select_options('date_year_month') or get_select_options('month')
    levels = get_select_options('level') or get_checkbox_options('level')
    try:
        levels = [int(l) for l in levels]
    except Exception:
        pass
    level_params = get_select_options('levelist-param')
    
    # Compose output
    result = {}
    # if realtime_dates:
    #     result['realtime_dates'] = realtime_dates
    if model_version_dates:
        result['model_version_dates'] = model_version_dates
    if hindcast_dates:
        result['hindcast_dates'] = hindcast_dates
    if ensemble_numbers:
        result['ensemble_numbers'] = ensemble_numbers
    if steps:
        result['steps'] = steps
    if params:
        result['params'] = params
    if date_year_month:
        result['date_year_month'] = date_year_month
    if levels:
        result['levels'] = levels
    if level_params:
        result['level_params'] = level_params
    return result

def save_json(data, path):
    """
    Save a Python object as a JSON file at the specified path.
    """
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def get_levelist_param_combinations(driver):
    """
    For levtype=pl, extract all available (level, param) combinations from the 2D table of checkboxes.
    Returns a list of tuples: [(level, param), ...]
    """
    combos = []
    try:
        # Find all checkboxes with name='levelist-param'
        checkboxes = driver.find_elements(By.NAME, 'levelist-param')
        for cb in checkboxes:
            val = cb.get_attribute('value')
            if val and ';' in val:
                level, param = val.split(';')
                combos.append((level, param))
    except Exception as e:
        print(f"Error extracting levelist-param combinations: {e}")
    return combos

def extract_available_levels_for_param(origin_code, param_code, type_, mode='reforecasts', driver=None):
    """
    For a given origin, pressure-level param, type, and mode, extract available levels from the 2D table (levelist-param).
    mode: 'real_time' or 'reforecasts'.
    Returns a list of levels (as strings) for the given param_code.
    Raises ValueError if the parameter is not a pressure-level param or mode is invalid.
    Accepts an optional Selenium driver for reuse.
    """
    param_type = get_param_type(param_code)
    if param_type != 'pressure_level':
        raise ValueError(f"Parameter {param_code} is not a pressure level parameter.")
    if mode not in ['real_time', 'reforecasts']:
        raise ValueError(f"Invalid mode: {mode}. Must be 'real_time' or 'reforecasts'.")
    levtype = 'pl'
    url_template = REALTIME_URL if mode == 'real_time' else REFORECAST_URL
    url = url_template.format(origin=origin_code, levtype=levtype, type=type_, param=param_code)
    close_driver = False
    if driver is None:
        close_driver = True
        with selenium_driver() as driver:
            driver.get(url)
            wait_for_element(driver, By.NAME, 'levelist-param')
            checkboxes = driver.find_elements(By.NAME, 'levelist-param')
            levels = set()
            for cb in checkboxes:
                val = cb.get_attribute('value')
                if val and ';' in val:
                    level, param = val.split(';')
                    if str(param_code) == str(param):
                        levels.add(level)
            return sorted(levels, key=lambda x: int(x))
    else:
        driver.get(url)
        wait_for_element(driver, By.NAME, 'levelist-param')
        checkboxes = driver.find_elements(By.NAME, 'levelist-param')
        levels = set()
        for cb in checkboxes:
            val = cb.get_attribute('value')
            if val and ';' in val:
                level, param = val.split(';')
                if str(param_code) == str(param):
                    levels.add(level)
        return sorted(levels, key=lambda x: int(x))

@contextmanager
def selenium_driver(headless=True):
    """
    Context manager for Selenium WebDriver. Ensures proper cleanup.
    Usage:
        with selenium_driver() as driver:
            ...
    """
    chrome_options = Options()
    if headless:
        chrome_options.add_argument('--headless')
    chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
    chrome_options.add_argument('--log-level=3')
    driver = None
    try:
        driver = webdriver.Chrome(options=chrome_options)
        yield driver
    finally:
        if driver is not None:
            driver.quit()

def wait_for_element(driver, by, value, timeout=10):
    """
    Wait for an element to be present and visible.
    """
    return WebDriverWait(driver, timeout).until(
        EC.visibility_of_element_located((by, value))
    )

# --- Centralized pressure-level param list ---
PL_PARAM_CODES = set(PARAMS['pressure_level'].keys())

def get_param_type(param_code):
    """
    Return the parameter type group ('pressure_level', 'surface', 'daily_averaged') for a given param_code, or None if not found.
    """
    for group, params in PARAMS.items():
        if int(param_code) in params:
            return group
    return None

def validate_param_and_level(param_code, level=None):
    """
    Centralized input validation for param_code and level.
    Raises ValueError if the combination is invalid.
    """
    param_type = get_param_type(param_code)
    if param_type is None:
        raise ValueError(f"Unknown parameter code: {param_code}")
    if param_type == 'pressure_level' and level is None:
        raise ValueError(f"Pressure level parameter {param_code} requires a level.")
    if param_type != 'pressure_level' and level is not None:
        raise ValueError(f"Parameter {param_code} is not a pressure level parameter, but level was provided.")

def extract_model_version_dates(origin_code, param_code, type_, level=None):
    """
    Given origin, param, type, and optionally level (for pressure-level params), fetch available model version dates.
    If level is provided, will use the levelist-param selection.
    Returns a list of model version dates (strings in YYYY-MM-DD format).
    Raises ValueError for invalid param/level combinations.
    """
    validate_param_and_level(param_code, level)
    param_type = get_param_type(param_code)
    is_pl = int(param_code) in PL_PARAM_CODES
    levtype = 'pl' if is_pl else 'sfc'
    url = REFORECAST_URL.format(origin=origin_code, levtype=levtype, type=type_, param=param_code)
    if is_pl and level is not None:
        url = url.replace('/?param={param}', '') + f'?levelist-param={level};{param_code}'
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
    chrome_options.add_argument('--log-level=3')
    driver = webdriver.Chrome(options=chrome_options)
    try:
        driver.get(url)
        time.sleep(2)
        select_elem = None
        for name in ['model_date', 'model_version_date']:
            try:
                select_elem = driver.find_element(By.NAME, name)
                break
            except Exception:
                continue
        if not select_elem:
            return {}
        # Use JavaScript to set the value and dispatch the change event (as you did in DevTools)
        driver.execute_script("arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('change'));", select_elem, model_version_date)
        # Wait for hindcast dates to update (wait for the first hindcast date to match the selected month/day)
        from selenium.webdriver.support.ui import WebDriverWait
        def hindcast_updated(driver):
            try:
                ul = driver.find_element(By.ID, 'hindcasts-container')
                dates = [li.text.strip() for li in ul.find_elements(By.TAG_NAME, 'li')]
                if not dates:
                    return False
                target_mmdd = str(model_version_date)[5:]
                return any(d[5:] == target_mmdd for d in dates)
            except Exception:
                return False
        WebDriverWait(driver, 10).until(hindcast_updated)
        time.sleep(1)  # Give a little extra time for UI update
        options = extract_options_from_selenium(driver)
        if options:
            options.pop('levelist-param', None)
            options.pop('param', None)
            if outpath is not None:
                save_json(options, outpath)
        return options if options else {}
    finally:
        driver.quit()

def extract_reforecast_metadata_for_model_version(origin_code, param_code, type_, model_version_date, level=None, outpath=None):
    """
    Given origin, param, type, model version date, and optionally level (for pressure-level params), extract all available fields (metadata) for reforecast mode.
    Uses the correct URL for daily averaged, surface, or pressure level variables.
    """
    validate_param_and_level(param_code, level)
    param_type = get_param_type(param_code)
    is_pl = int(param_code) in PL_PARAM_CODES
    # Choose URL based on param_type
    if param_type == 'daily_averaged':
        levtype = 'sfc'
        url = DAILY_AVG_REFORECAST_URL.format(origin=origin_code, type=type_, param=param_code)
    else:
        levtype = 'pl' if is_pl else 'sfc'
        url = REFORECAST_URL.format(origin=origin_code, levtype=levtype, type=type_, param=param_code)
        if is_pl and level is not None:
            url = url.replace('/?param={param}', '') + f'?levelist-param={level};{param_code}'
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
    chrome_options.add_argument('--log-level=3')
    driver = webdriver.Chrome(options=chrome_options)
    try:
        driver.get(url)
        import time
        time.sleep(2)
        select_elem = None
        for name in ['model_date', 'model_version_date']:
            try:
                select_elem = driver.find_element(By.NAME, name)
                break
            except Exception:
                continue
        if not select_elem:
            return {}
        # Use JavaScript to set the value and dispatch the change event (as you did in DevTools)
        driver.execute_script("arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('change'));", select_elem, model_version_date)
        # Wait for hindcast dates to update (wait for the first hindcast date to match the selected month/day)
        from selenium.webdriver.support.ui import WebDriverWait
        def hindcast_updated(driver):
            try:
                ul = driver.find_element(By.ID, 'hindcasts-container')
                dates = [li.text.strip() for li in ul.find_elements(By.TAG_NAME, 'li')]
                if not dates:
                    return False
                target_mmdd = str(model_version_date)[5:]
                return any(d[5:] == target_mmdd for d in dates)
            except Exception:
                return False
        WebDriverWait(driver, 10).until(hindcast_updated)
        time.sleep(1)  # Give a little extra time for UI update
        options = extract_options_from_selenium(driver)
        if options:
            options.pop('levelist-param', None)
            options.pop('param', None)
            if outpath is not None:
                save_json(options, outpath)
        return options if options else {}
    finally:
        driver.quit()

def extract_realtime_metadata_for_model_version(origin_code, param_code, type_, level=None, outpath=None):
    """
    Given origin, param, type, and optionally level (for pressure-level params), extract all available fields (metadata) for real-time mode.
    Uses the correct URL for daily averaged, surface, or pressure level variables.
    """
    validate_param_and_level(param_code, level)
    param_type = get_param_type(param_code)
    is_pl = int(param_code) in PL_PARAM_CODES
    # Choose URL based on param_type
    if param_type == 'daily_averaged':
        levtype = 'sfc'
        url = DAILY_AVG_REALTIME_URL.format(origin=origin_code, type=type_, param=param_code)
    else:
        levtype = 'pl' if is_pl else 'sfc'
        url = REALTIME_URL.format(origin=origin_code, levtype=levtype, type=type_, param=param_code)
        if is_pl and level is not None:
            url = url.replace('/?param={param}', '') + f'?levelist-param={level};{param_code}'
    chrome_options = Options()
    chrome_options.add_argument('--headless')
    chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
    chrome_options.add_argument('--log-level=3')
    driver = webdriver.Chrome(options=chrome_options)
    try:
        driver.get(url)
        time.sleep(2)
        options = extract_options_from_selenium(driver)
        if options:
            options.pop('levelist-param', None)
            options.pop('param', None)
            if outpath:
                save_json(options, outpath)
        return options if options else {}
    finally:
        driver.quit()

