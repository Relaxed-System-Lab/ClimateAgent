# Tropical cyclones (TC)

[Back to the Climate-Agent-Bench-85 overview](../../README.md#climate-agent-bench-85)

The 15 tropical-cyclone tasks ask the system to build a Python workflow around
a specified IBTrACS storm identifier. Each workflow retrieves and processes
the observed IBTrACS track, downloads ERA5 meteorological fields, detects a
simulated track with TempestExtremes, compares the tracks, and produces a
meteorological map and Markdown report. Some storm identifiers recur so that
the benchmark can test closely related task variants.

## Task list

| Task | Storm | Benchmark assets |
| --- | --- | --- |
| TC-1 | Cyclone Freddy (2023), `2023036S12117`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task1.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_1/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_1/image.png) |
| TC-2 | SID `2023201N13134`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task2.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_2/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_2/image.png) |
| TC-3 | SID `2023279N08157`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task3.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_3/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_3/image.png) |
| TC-4 | SID `2023138N05151`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task4.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_4/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_4/image.png) |
| TC-5 | SID `2022254N24143`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task5.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_5/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_5/image.png) |
| TC-6 | SID `2022239N22150`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task6.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_6/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_6/image.png) |
| TC-7 | SID `2022264N17132`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task7.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_7/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_7/image.png) |
| TC-8 | Cyclone Freddy (2023), `2023036S12117`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task8.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_8/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_8/image.png) |
| TC-9 | SID `2023201N13134`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task9.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_9/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_9/image.png) |
| TC-10 | SID `2023279N08157`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task10.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_10/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_10/image.png) |
| TC-11 | SID `2023138N05151`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task11.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_11/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_11/image.png) |
| TC-12 | SID `2022254N24143`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task12.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_12/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_12/image.png) |
| TC-13 | SID `2022239N22150`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task13.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_13/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_13/image.png) |
| TC-14 | SID `2023234N18128`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task14.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_14/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_14/image.png) |
| TC-15 | SID `2022247N26147`. | [Prompt](../../app/report-generate/new-approach/baselines/prompts/TC/task15.txt) · [Reference report](../../app/report-generate/new-approach/experiments_reference/task_TC_15/report.md) · [Figure](../../app/report-generate/new-approach/experiments_reference/task_TC_15/image.png) |
