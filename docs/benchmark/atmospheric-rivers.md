# Atmospheric rivers (AR)

[Back to the Climate-Agent-Bench-85 overview](../../README.md#climate-agent-bench-85)

The 15 atmospheric-river tasks test two related capabilities: building an
end-to-end atmospheric-river detection workflow and interpreting an existing
frequency plot. The workflow tasks calculate integrated vapor transport (IVT),
detect atmospheric-river pathways, aggregate occurrences into weekly
frequencies, and produce a map and Markdown report. They cover the US West
Coast and East Asia at different initialization and validity dates. Three
image-based tasks instead ask the system to analyze forecast-versus-reanalysis
plots supplied by the user.

## Task list

| Task | Focus | Benchmark assets |
| --- | --- | --- |
| AR-1 | US West Coast; initialize 2022-03-24; weekly AR frequency for 2022-03-24 to 2022-03-30. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task1.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_1/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_1/image.png) |
| AR-2 | US West Coast ERA5 workflow; weekly AR frequency for 2022-03-24 to 2022-03-30. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task2.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_2/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_2/image.png) |
| AR-3 | East Asia; initialize 2022-12-12; weekly AR frequency for 2022-12-12 to 2022-12-18. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task3.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_3/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_3/image.png) |
| AR-4 | East Asia ERA5 workflow; weekly AR frequency for 2022-12-12 to 2022-12-18. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task4.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_4/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_4/image.png) |
| AR-5 | US West Coast; initialize 2022-03-24; weekly AR frequency for 2022-03-31 to 2022-04-06. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task5.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_5/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_5/image.png) |
| AR-6 | US West Coast ERA5 workflow; weekly AR frequency for 2022-03-31 to 2022-04-06. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task6.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_6/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_6/image.png) |
| AR-7 | East Asia; initialize 2022-03-24; weekly AR frequency for 2022-03-31 to 2022-04-06. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task7.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_7/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_7/image.png) |
| AR-8 | East Asia ERA5 workflow; weekly AR frequency for 2022-03-31 to 2022-04-06. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task8.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_8/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_8/image.png) |
| AR-9 | Interpret a supplied global forecast-versus-ERA5 AR frequency plot for 2022-03-31 to 2022-04-06. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task9.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_9/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_9/image.png) |
| AR-10 | Interpret a supplied global forecast-versus-ERA5 AR frequency plot for 2022-12-12 to 2022-12-18. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task10.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_10/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_10/image.png) |
| AR-11 | US West Coast; initialize 2022-12-12; weekly AR frequency for 2022-12-19 to 2022-12-25. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task11.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_11/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_11/image.png) |
| AR-12 | US West Coast ERA5 workflow; weekly AR frequency for 2022-12-19 to 2022-12-25. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task12.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_12/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_12/image.png) |
| AR-13 | East Asia; initialize 2022-12-12; weekly AR frequency for 2022-12-19 to 2022-12-25. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task13.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_13/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_13/image.png) |
| AR-14 | East Asia ERA5 workflow; weekly AR frequency for 2022-12-19 to 2022-12-25. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task14.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_14/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_14/image.png) |
| AR-15 | Interpret a supplied global forecast-versus-ERA5 AR frequency plot for 2022-12-19 to 2022-12-25. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/AR/task15.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_AR_15/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_AR_15/image.png) |
