# GPT-5 Baseline for Climate-Workflow-85

This directory contains the GPT-5 baseline implementation for evaluating the Climate-Workflow-85 benchmark. This baseline represents the **non-agentic** approach described in the paper, using **best-of-N sampling** with **execution validation** for fair comparison with ClimateAgent.

## Key Features

### 🎯 Non-Agentic Design with Execution

- **Direct prompt-to-LLM**: No iterative feedback or multi-agent coordination
- **Code execution**: Generated code is actually run to produce outputs
- **Report generation**: Code creates `report.md` files just like ClimateAgent
- **Fair comparison**: Same workflow (code → execution → report) as the agentic system

### 🔄 Best-of-N Sampling Strategy

- **5 candidates per task**: Generates multiple code solutions
- **First-success wins**: Executes in order, stops at first successful candidate
- **Robust evaluation**: Accounts for GPT's stochastic nature
- **Performance boost**: Shows baseline's best potential performance

### 📊 Comprehensive Evaluation Metrics

- **Execution Rate**: % of tasks where at least one candidate runs successfully
- **Code Quality**: Syntax, logic, scientific validity (evaluated separately)
- **Report Quality**: Generated `report.md` files compared with golden references
- **Scientific Accuracy**: Correctness of analysis methodology and results

## Files

- `test_gpt5_baseline.py` - Enhanced baseline with multi-candidate execution
- `run_benchmark.py` - Batch runner for evaluating all benchmark tasks
- `example_usage.py` - Simple example demonstrating the approach
- `README.md` - This file

## Setup

1. **Install dependencies:**

   ```bash
   pip install openai
   ```

2. **Set your OpenAI API key:**

   ```bash
   # Option 1: Environment variable (recommended)
   export OPENAI_API_KEY="your-api-key-here"

   # Option 2: Pass as command line argument
   python test_gpt5_baseline.py --prompt ../prompts/AR/task1.txt --api_key "your-api-key-here"
   ```

## Usage

### Single Task Execution

Run a single task from the benchmark:

```bash
# Basic usage with 5 candidates (default)
python test_gpt5_baseline.py --prompt ../prompts/AR/task1.txt

# Specify output directory and number of candidates
python test_gpt5_baseline.py --prompt ../prompts/AR/task1.txt --output_dir results/ar_task1 --num_candidates 3

# Use different model
python test_gpt5_baseline.py --prompt ../prompts/AR/task1.txt --model gpt-4

# Single candidate (no best-of-N sampling)
python test_gpt5_baseline.py --prompt ../prompts/AR/task1.txt --num_candidates 1
```

### Benchmark Evaluation

Run the full benchmark or subsets:

```bash
# Run all tasks (85 total) - WARNING: This will be expensive!
python run_benchmark.py

# Run specific domains
python run_benchmark.py --domains AR DR EP

# Run specific tasks across all domains
python run_benchmark.py --tasks 1 2 3

# Run limited number of tasks per domain (for testing)
python run_benchmark.py --max_tasks_per_domain 2

# Dry run to see what would be executed
python run_benchmark.py --dry_run

# Combine filters
python run_benchmark.py --domains AR EP --tasks 1 2 --max_tasks_per_domain 5
```

### Example Script

See `example_usage.py` for a simple programmatic example.

## Output Structure

Each task execution creates a comprehensive output directory with all candidates:

```
results/
├── gpt5_task_20250823_143022/
│   ├── original_prompt.txt          # Original task prompt
│   ├── task_results.json           # Overall task results and statistics
│   ├── successful_code.py          # Code from successful candidate (if any)
│   ├── report.md                   # Generated report (if successful)
│   ├── image.png                   # Generated visualizations (if any)
│   ├── candidate_0/                # First candidate
│   │   ├── generated_code.py       # Generated Python code
│   │   ├── generation_metadata.json # Generation details (tokens, etc.)
│   │   ├── execution_results.json  # Execution outcome
│   │   └── [output files]          # Files created by this candidate
│   ├── candidate_1/                # Second candidate
│   │   └── ...
│   └── candidate_4/                # Fifth candidate
│       └── ...
```

Benchmark runs create a hierarchical structure:

```
results/
├── gpt5_benchmark_20250823_143022/
│   ├── AR/
│   │   ├── task1/                  # Same structure as above
│   │   ├── task2/
│   │   └── ...
│   ├── DR/
│   │   └── ...
│   └── benchmark_results.json      # Overall benchmark statistics
```

## Key Features

### 1. Enhanced Non-Agentic Design

- Direct prompt-to-LLM interaction with execution validation
- Best-of-N sampling for robust performance measurement
- Real code execution matching ClimateAgent's workflow
- Generated reports via code execution, not direct text generation

### 2. Execution-Based Evaluation

- **Code Generation**: Multiple candidates with temperature sampling
- **Execution Validation**: Actually runs the generated Python code
- **Output Collection**: Gathers `report.md`, visualizations, and data files
- **Success Metrics**: Tracks execution rate and output completeness

### 3. Fair Comparison Framework

- **Same Workflow**: Code → Execute → Report (matches ClimateAgent)
- **Same Environment**: Uses identical execution sandboxing (600s timeout)
- **Same Outputs**: Produces `report.md` files for quality comparison
- **Scientific Validity**: Evaluates actual analysis results, not just code quality

### 4. Comprehensive Statistics

- **Execution Rate**: % tasks with successful code execution
- **Generation Success**: % candidates that generate valid code
- **Report Generation**: % tasks producing complete reports
- **Token Usage**: Complete cost tracking across all candidates

## Expected Performance

Based on the paper's findings, the GPT-5 baseline is expected to:

- **Lower TaskScore** compared to agentic approaches
- **Incomplete code snippets** and syntactic errors
- **Hallucinated functions** specific to climate analysis
- **Scientifically invalid results** due to incorrect data handling
- **~XX% success rate** on functional correctness

This baseline establishes the foundational performance level that demonstrates the value of agentic execution frameworks.

## Cost Estimation

**Warning:** Running the full benchmark (85 tasks) will incur significant API costs. Based on typical task complexity:

- **Single task:** ~$X.XX (estimated)
- **Full benchmark:** ~$XXX (estimated)
- **Token usage:** ~X,XXX tokens per task on average

Use `--dry_run` and `--max_tasks_per_domain` for cost-controlled testing.

## Troubleshooting

### Common Issues

1. **API Key Error:**

   ```
   ValueError: OpenAI API key must be provided
   ```

   Solution: Set `OPENAI_API_KEY` environment variable or use `--api_key` parameter.

2. **Rate Limiting:**

   ```
   openai.RateLimitError: Rate limit exceeded
   ```

   Solution: The benchmark runner includes automatic delays. For custom usage, add delays between requests.

3. **Model Not Found:**
   ```
   openai.NotFoundError: Model 'gpt-5' not found
   ```
   Solution: Use `--model gpt-4` or other available models if GPT-5 is not yet available.

### Debug Mode

For debugging, examine these files in the output directory:

- `raw_response.txt` - Full model response
- `metadata.json` - Execution details
- `error.json` - Error information (if failed)

## Integration with Paper Evaluation

The output format is designed to integrate with the paper's evaluation framework:

1. **Code Quality Assessment:** Use `generated_code.py` files
2. **Report Quality Assessment:** Use `generated_report.md` files
3. **Efficiency Metrics:** Extract from `metadata.json` files
4. **Success Rate Calculation:** Parse `benchmark_results.json`

## Next Steps

After running the baseline:

1. **Compare with ClimateAgent results** using the same evaluation metrics
2. **Analyze failure modes** from generated code and reports
3. **Calculate TaskScore** using the paper's evaluation protocol
4. **Generate performance tables** for the paper results section
