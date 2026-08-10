# Heat waves (HW)

[Back to the Climate-Agent-Bench-85 overview](../../README.md#climate-agent-bench-85)

The 10 heat-wave tasks test humid-heat event detection and visualization for
Southeastern China. Each task reads a provided four-dimensional event array,
converts the requested calendar date to array indices, extracts the binary
event mask, draws the affected area on a regional map, and creates a Markdown
report. The target date changes between tasks; HW-1 and HW-2 intentionally use
the same date with different prompt versions.

## Task list

| Task | Target date | Benchmark assets |
| --- | --- | --- |
| HW-1 | 1979-07-08 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task1.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_1/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_1/image.png) |
| HW-2 | 1979-07-08 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task2.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_2/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_2/image.png) |
| HW-3 | 1980-08-27 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task3.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_3/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_3/image.png) |
| HW-4 | 1979-08-09 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task4.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_4/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_4/image.png) |
| HW-5 | 1981-07-22 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task5.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_5/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_5/image.png) |
| HW-6 | 1985-05-11 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task6.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_6/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_6/image.png) |
| HW-7 | 1988-06-08 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task7.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_7/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_7/image.png) |
| HW-8 | 1996-06-10 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task8.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_8/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_8/image.png) |
| HW-9 | 1997-08-23 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task9.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_9/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_9/image.png) |
| HW-10 | 1998-07-14 | [Prompt](../../app/report-generate/new-approach/baselines/prompts/HW/task10.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_HW_10/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_HW_10/image.png) |
