## How to Run (Recommended)

This folder contains **legacy** scripts and notes. Please use the **new pipeline** under:

- `app/report-generate/new-approach/` (docs: `app/report-generate/new-approach/readme.md`)

Entry points:

- Climate agent: `app/report-generate/new-approach/main.py`
- Deep agent (experimental): `app/report-generate/new-approach/deep_native_main.py`

---

## Legacy sequence (deprecated)

Kept for reference only and may be out of date:

```shell
pip install -r requirements.txt # Setup (first time only)
python download_data.py 2025 01
python generate_IVT.py --year 2025 --month 01
python predict_AR.py --year 2025 --month 01
python visualize_AR_region.py
python generate_report.py --year 2025 --month 01 --week 1
```
