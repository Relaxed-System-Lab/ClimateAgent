"""
UserDataInspectAgent: Inspects and documents user-provided data files in ../user_provided_data/.
- Summarizes structure, variables, dimensions, and metadata for NetCDF, GRIB, and CSV files.
- Outputs a Markdown and JSON summary for documentation and downstream use.
"""
import os
import glob
import json
import xarray as xr
import pandas as pd
from .base import BaseAgent
from .logger_utils import get_agent_logger

class UserDataInspectAgent(BaseAgent):
    def __init__(self, user_data_dir="../user_provided_data", output_dir="code_output", log_file="user_data_inspect_agent.log"):
        self.user_data_dir = user_data_dir
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        self.log_dir = os.path.join(self.output_dir, "../log")
        os.makedirs(self.log_dir, exist_ok=True)
        self.logger = get_agent_logger("UserDataInspectAgent", self.log_dir, log_file)

    def log(self, msg, level="info"):
        print(msg)
        getattr(self.logger, level)(msg)

    def inspect(self):
        summary = {}
        md_lines = ["# User-Provided Data Summary\n"]
        for fpath in glob.glob(os.path.join(self.user_data_dir, "**"), recursive=True):
            if os.path.isdir(fpath):
                continue
            fname = os.path.relpath(fpath, self.user_data_dir)
            try:
                if fpath.endswith(('.nc', '.netcdf')):
                    ds = xr.open_dataset(fpath)
                    info = {
                        "type": "NetCDF",
                        "variables": list(ds.data_vars),
                        "dimensions": dict(ds.sizes),
                        "attrs": dict(ds.attrs),
                        "sample": ds[list(ds.data_vars)[0]].values[:5].tolist() if ds.data_vars else None
                    }
                    ds.close()
                elif fpath.endswith(('.grib', '.grb')):
                    ds = xr.open_dataset(fpath, engine="cfgrib")
                    info = {
                        "type": "GRIB",
                        "variables": list(ds.data_vars),
                        "dimensions": dict(ds.sizes),
                        "attrs": dict(ds.attrs),
                        "sample": ds[list(ds.data_vars)[0]].values[:5].tolist() if ds.data_vars else None
                    }
                    ds.close()
                elif fpath.endswith('.csv'):
                    df = pd.read_csv(fpath, nrows=5)
                    info = {
                        "type": "CSV",
                        "columns": list(df.columns),
                        "sample": df.head(5).to_dict(orient="records")
                    }
                else:
                    info = {"type": "Unknown", "note": "File type not recognized for inspection."}
                summary[fname] = info
                md_lines.append(f"## {fname}\n")
                for k, v in info.items():
                    md_lines.append(f"- **{k}**: {json.dumps(v) if not isinstance(v, str) else v}")
                md_lines.append("")
            except Exception as e:
                self.log(f"Failed to inspect {fname}: {e}", level="error")
                summary[fname] = {"error": str(e)}
                md_lines.append(f"## {fname}\n- Error: {e}\n")
        # Write outputs
        md_path = os.path.join(self.output_dir, "user_data_summary.md")
        json_path = os.path.join(self.output_dir, "user_data_summary.json")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md_lines))
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        self.log(f"User data inspection complete. Markdown: {md_path}, JSON: {json_path}")
        return {"markdown": md_path, "json": json_path, "summary": summary}
