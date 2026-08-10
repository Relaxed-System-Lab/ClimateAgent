<!-- Translation mirror of README.md. Update README.md first, then sync this file. -->

# ClimateAgent

[English](README.md) | [**简体中文**](README.zh-CN.md)

**ClimateAgent：面向复杂气候数据科学工作流的多智能体编排系统**

发表于 **Transactions on Machine Learning Research（TMLR），2026**。
[[论文及评审意见](https://openreview.net/forum?id=XLWvXNumGa)]

ClimateAgent 将气候科学问题转化为可执行的工作流：规划分析步骤、获取气候数据、生成并运行 Python 代码、修正失败步骤，最终生成包含可视化结果的报告。

本仓库包含：

- 当前版本的 ClimateAgent 实现；
- 包含 85 个气候分析任务的 **Climate-Agent-Bench-85**；
- 85 份参考报告及其参考图；
- 评估脚本和非智能体 GPT-5 baseline；
- 用于浏览报告示例的可选 Next.js 应用。

## 系统概览

![ClimateAgent 系统概览](docs/assets/climateagent-system-overview.png)

Orchestrate-Agent 负责管理上下文并路由子任务，Plan-Agent 将请求分解为具体步骤，Data-Agent 获取并验证气候数据，Coding-Agent 负责生成、调试和可视化分析代码，最终向用户返回报告。

## 快速导航

| 目标 | 位置 |
| --- | --- |
| 运行主要 ClimateAgent 工作流 | [`app/report-generate/new-approach/`](app/report-generate/new-approach/) |
| 浏览 Climate-Agent-Bench-85 任务 | [`baselines/prompts/`](app/report-generate/new-approach/baselines/prompts/) |
| 查看 85 份参考报告和图片 | [`experiments_reference/`](app/report-generate/new-approach/experiments_reference/) |
| 评估生成的报告和代码 | [`eval_scripts/`](app/report-generate/new-approach/eval_scripts/) |
| 运行非智能体 GPT-5 baseline | [`baselines/gpt-5/`](app/report-generate/new-approach/baselines/gpt-5/) |
| 启动报告浏览器 | [`app/`](app/) |

## Climate-Agent-Bench-85

Benchmark 任务及其参考输出均已提交至本仓库。

| 代码 | 任务领域 | 数量 |
| --- | --- | ---: |
| AR | [大气河（Atmospheric rivers）](docs/benchmark/atmospheric-rivers.md) | 15 |
| DR | [干旱（Drought）](docs/benchmark/drought.md) | 15 |
| EP | [极端降水（Extreme precipitation）](docs/benchmark/extreme-precipitation.md) | 15 |
| HW | [热浪（Heat waves）](docs/benchmark/heat-waves.md) | 10 |
| SST | [海表温度（Sea surface temperature）](docs/benchmark/sea-surface-temperature.md) | 15 |
| TC | [热带气旋（Tropical cyclones）](docs/benchmark/tropical-cyclones.md) | 15 |
|  | **总计** | **85** |

每个任务的 prompt 位于 `baselines/prompts/<DOMAIN>/task<NUMBER>.txt`。对应的参考输出位于 `experiments_reference/task_<DOMAIN>_<NUMBER>/`，包括 `report.md` 和 `image.png`。点击上表中的任务领域链接，可以查看该领域的介绍和完整任务列表。

> 部分 baseline 文件仍使用早期内部名称 **Climate-Workflow-85**。该名称与 TMLR 论文中正式发表的 **Climate-Agent-Bench-85** 指同一个 benchmark。

## 快速开始：运行 ClimateAgent

环境要求：

- Python 3，并已激活 Python 环境；
- OpenAI API key；
- 所选任务需要的数据提供方凭证或访问权限。

从仓库根目录运行：

```bash
cd app/report-generate/new-approach
python -m pip install --upgrade pip
python -m pip install -r ../requirements.txt
```

创建 `app/report-generate/new-approach/.env`：

```dotenv
OPENAI_API_KEY="your-api-key"
```

运行一个 benchmark 任务：

```bash
python main.py --prompt ./baselines/prompts/AR/task1.txt
```

主要入口文件是 `main.py`。它会调用 `agents/orchestrating.py` 中的编排器，协调任务规划、数据获取、程序生成、代码执行、失败重试、可视化和报告生成。

每次运行会创建：

```text
experiments/task_<timestamp>/
├── context.json
├── data/
├── code/
├── code_output/
│   └── final_report.md
└── log/
```

有关任务恢复、上下文消融实验和实验性 Deep Agent 变体，请参阅 [`new-approach` 指南](app/report-generate/new-approach/readme.md)。

## 评估运行结果

生成实验结果后运行：

```bash
cd app/report-generate/new-approach/eval_scripts
python evaluate_system.py \
  --task_dir ../experiments/task_<timestamp> \
  --code-evaluate
```

评估工具支持单次运行评估、批量评估、与参考报告的配对比较、结果聚合和 token 使用量汇总。

## 可选的报告浏览器

Next.js 应用可以渲染仓库中已经提交的 MDX 报告示例。

```bash
pnpm install --frozen-lockfile
pnpm dev
```

打开 [http://localhost:3000](http://localhost:3000)。

## 仓库指南

### 应用与文档

| 文件夹 | 职责 |
| --- | --- |
| [`app/`](app/) | Next.js 应用及 Python 报告生成子系统。 |
| [`app/components/`](app/components/) | 用于导航、报告列表和 MDX 渲染的共享 UI 组件。 |
| [`app/report/`](app/report/) | 报告索引、动态报告页面、MDX 解析工具和已提交的示例文章。 |
| [`app/og/`](app/og/) | Web 应用的动态 Open Graph 图片路由。 |
| [`app/rss/`](app/rss/) | 已发布报告页面的 RSS feed 路由。 |
| [`public/`](public/) | Next.js 应用提供的静态图片。 |
| [`docs/assets/`](docs/assets/) | 当前仓库文档使用的图片。 |
| [`docs/archive/`](docs/archive/) | 为保留历史记录而归档的旧文档。 |

### ClimateAgent 与 benchmark

| 文件夹 | 职责 | 状态 |
| --- | --- | --- |
| [`app/report-generate/new-approach/`](app/report-generate/new-approach/) | 当前报告生成实现和命令行入口。 | **主要实现** |
| [`new-approach/agents/`](app/report-generate/new-approach/agents/) | 编排、规划、ECMWF/CDS 下载、程序生成、可视化、用户数据检查和 token 跟踪。 | **主要实现** |
| [`new-approach/baselines/prompts/`](app/report-generate/new-approach/baselines/prompts/) | 按气候领域划分的 85 个 Climate-Agent-Bench-85 任务 prompt。 | **Benchmark 数据** |
| [`new-approach/experiments_reference/`](app/report-generate/new-approach/experiments_reference/) | 用于评估的 85 份参考报告和图片。 | **参考数据** |
| [`new-approach/eval_scripts/`](app/report-generate/new-approach/eval_scripts/) | 当前的单任务、批量、配对、聚合和 token 使用量评估工具。 | **评估** |
| [`new-approach/baselines/gpt-5/`](app/report-generate/new-approach/baselines/gpt-5/) | 非智能体 best-of-N GPT-5 baseline、benchmark runner、评估辅助工具及保存的 baseline 结果。 | **Baseline** |
| [`new-approach/data_download_agent/`](app/report-generate/new-approach/data_download_agent/) | 当前数据智能体使用的 ECMWF 元数据提取与下载支持，以及独立辅助代码。 | **支持模块** |
| [`new-approach/deep_agent/`](app/report-generate/new-approach/deep_agent/) | 工具驱动的 Deep Agent 兼容层；相关入口和 runner 位于 `new-approach/` 根目录。 | **实验性** |
| [`new-approach/evaluation/`](app/report-generate/new-approach/evaluation/) | 部分极端降水任务已经提交的历史评估快照。 | **历史结果** |
| [`new-approach/data/`](app/report-generate/new-approach/data/) | 本地下载的气候数据工作区；Git 仅跟踪其中的 README。 | **运行时数据** |
| `new-approach/experiments/` | 生成的任务目录、用户提供的运行时数据、代码、报告和 traces。 | **自动生成；Git 忽略** |
| `new-approach/log/` | 运行时规划和执行日志。 | **自动生成；Git 忽略** |
| [`app/report-generate/code/`](app/report-generate/code/) | 早期固定流程的大气河分析脚本。 | **旧版** |
| [`app/report-generate/AR/`](app/report-generate/AR/) | 早期大气河工作流生成的图片。 | **旧版产物** |

NetCDF、GRIB、pickle 和 CSV 输出等原始气候文件已被 `.gitignore` 排除。因此，新的 clone 包含 benchmark prompt 和参考报告，但不包含下载的气候数据集或本地实验结果。

## 引用

如果您使用 ClimateAgent 或 Climate-Agent-Bench-85，请引用：

```bibtex
@article{li2026climateagent,
  title   = {ClimateAgent: Multi-Agent Orchestration for Complex Climate Data Science Workflows},
  author  = {Chenyue Li and Hyeonjae Kim and Wen Deng and Mengxi Jin and HUANG Wen and Mengqian Lu and Binhang Yuan},
  journal = {Transactions on Machine Learning Research},
  issn    = {2835-8856},
  year    = {2026},
  url     = {https://openreview.net/forum?id=XLWvXNumGa}
}
```

## 旧版文档

原根目录 README 描述了入口文件已经不存在的早期原型。该 README 及上文未使用的历史架构图已归档至 [`docs/archive/legacy-readme/`](docs/archive/legacy-readme/)，不应作为当前使用说明。

## 许可证

除 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) 中标明的第三方材料外，本仓库使用 [Apache License 2.0](LICENSE)。
