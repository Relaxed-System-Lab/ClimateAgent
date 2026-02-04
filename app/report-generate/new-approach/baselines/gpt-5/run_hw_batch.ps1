# PowerShell script to run HW tasks 2-10 with GPT-5 baseline
# Usage: .\run_hw_batch.ps1

Write-Host "=== GPT-5 Baseline Batch Runner for HW Tasks 2-10 ===" -ForegroundColor Green
Write-Host ""

# Check if we're in the right directory
if (!(Test-Path "test_gpt5_baseline.py")) {
    Write-Host "Error: Please run this script from the baselines/gpt-5 directory" -ForegroundColor Red
    exit 1
}

# Check if prompts directory exists
if (!(Test-Path "..\prompts\HW")) {
    Write-Host "Error: Prompts directory not found at ..\prompts\HW" -ForegroundColor Red
    exit 1
}

Write-Host "Starting batch run of HW tasks 2-10 with 4 candidates each..." -ForegroundColor Yellow
Write-Host "This will take approximately 30-45 minutes to complete." -ForegroundColor Yellow
Write-Host ""

# Run the batch
$startTime = Get-Date
python batch_runner.py --domain HW --start 2 --end 10 --num_candidates 4

$endTime = Get-Date
$duration = $endTime - $startTime

Write-Host ""
Write-Host "=== Batch Run Completed ===" -ForegroundColor Green
Write-Host "Total execution time: $($duration.ToString('hh\:mm\:ss'))" -ForegroundColor Green
Write-Host ""
Write-Host "Results files:" -ForegroundColor Cyan
Write-Host "  - batch_run_results.json  (detailed results)" -ForegroundColor White
Write-Host "  - batch_run_summary.txt   (human-readable summary)" -ForegroundColor White
Write-Host ""
Write-Host "Individual task results are saved in the 'results' directory" -ForegroundColor Cyan
