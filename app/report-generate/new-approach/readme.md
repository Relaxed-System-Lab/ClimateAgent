# New Approach: Report Generation (Climate Agent + Deep Agent)

`app/report-generate/new-approach/` is the **recommended** pipeline.

## 1) Install environment

From the repo root:

```bash
cd app/report-generate/new-approach

# (Recommended) create and activate a virtualenv
python -m venv .venv
source .venv/bin/activate
pip install -U pip

# Base dependencies (data/plotting + OpenAI)
pip install -r ../requirements.txt

# Deep agent dependencies (only needed for deep agent runs)
pip install -r requirements.deep_agent.txt
```

> If your system only has `python3`, replace `python` with `python3`.

## 2) Configure `.env`

Create/edit `app/report-generate/new-approach/.env`:

```bash
OPENAI_API_KEY="..."

# Optional (deep agent):
DEEP_AGENT_MODEL="..."
```

## 3) Run climate agent (default)

```bash
cd app/report-generate/new-approach
python main.py --prompt ./baselines/prompts/AR/task1.txt
```

## 4) Run deep agent (experimental)

```bash
cd app/report-generate/new-approach
python deep_native_main.py --prompt ./baselines/prompts/AR/task1.txt

# Optional: override the model for this run
# python deep_native_main.py --prompt ./baselines/prompts/AR/task1.txt --model <model-name>
```

## 5) Tasks + user-provided files

- Task prompts live in: `app/report-generate/new-approach/baselines/prompts/` (e.g. `AR/task1.txt`)
- If a task requires extra files from the user, put them under:
  `app/report-generate/new-approach/experiments/user_provided_data/`

## 6) Evaluation

```bash
cd app/report-generate/new-approach/eval_scripts
python evaluate_system.py --task_dir ../experiments/task_DR_1 --code-evaluate
```

Replace `task_DR_1` with your actual experiment folder name (e.g. `task_YYYYMMDD_HHMMSS` or `task_DR_1_deep_agent`).

## Outputs

Runs write outputs under `app/report-generate/new-approach/experiments/<task_dir>/`. The final report is typically:

- `code_output/final_report.md`
