# From Selection to Revision: Writer Control in AI-Assisted English Argumentative Writing

Analysis code, summary tables, figures, and documentation for the term paper *From Selection to Revision: Writer Control in AI-Assisted English Argumentative Writing* (Group 54-G4, Academic English).

本仓库包含课程期末论文的实验分析代码、依赖配置、汇总结果表、可视化图表及方法说明。原始 CoAuthor 日志数据（约 1.2 GB）、本地 Python 运行环境、中间检查点与 processed CSV 数据文件未纳入版本控制，可通过脚本从公开镜像重新下载并复现。

## Repository Structure

```text
coauthor-writer-control/
├── scripts/                    # Data acquisition, log replay, stats, modeling, plotting, and verification
│   ├── acquire.py              # Original CoAuthor download script (legacy)
│   ├── acquire_mirror.py       # Pinned mirror download with Git blob hash verification
│   ├── preprocess.py           # Quill UTF-16 event replay and feature extraction (base)
│   ├── analyze.py              # Stage uptake analysis, GEE models, and writer-grouped prediction
│   ├── render_results.py       # Figures 01–07 and offline report generation
│   ├── extend_extract.py       # Post-acceptance provenance tracking and within-set candidate extraction
│   ├── extension_stats.py      # Kaplan–Meier survival, fixed-window edits, and paired stage contrasts
│   ├── choice_model.py         # Stratified conditional logistic regression with writer bootstrap
│   ├── extend_choice.py        # Within-set candidate choice modeling and prediction
│   ├── extend_render.py        # Figures 08–15 generation
│   ├── verify_replay.mjs       # Independent Node.js log replay cross-check
│   ├── test_parser.py          # Parser unit tests
│   ├── test_extensions.py      # Extension unit tests
│   ├── verify_outputs.py       # Base output verification checks
│   ├── verify_extensions.py    # Extension verification checks
│   ├── run_all.sh              # End-to-end base + extension pipeline
│   └── run_extensions.sh       # Extension pipeline only
├── results/
│   ├── figures/                # Figures 01–07 (PNG/SVG) and captions.md
│   ├── tables/                 # Base statistical tables, GEE coefficients, and OOF predictions
│   └── summary.json            # Compact summary metrics
├── extensions/
│   ├── results/
│   │   ├── figures/            # Figures 08–15 (PNG/SVG) and captions.md
│   │   └── tables/             # Retention, survival, paired-stage, and conditional choice tables
│   └── reports/
│       └── 加强实验结果说明.md
├── reports/
│   ├── 实验方案与指标定义.md
│   └── 实验结果说明.md
├── runtime/
│   └── versions.json           # Environment package versions snapshot
└── requirements.txt            # Python dependencies (Python 3.12)
```

## Key Dataset & Sample Summary

Source dataset: CoAuthor English argumentative writing logs (Lee et al., 2022).

- 615 argumentative writing sessions across 47 distinct adult writer IDs (584 sessions with displayed suggestion menus).
- 6,345 valid displayed suggestion sets (U1), of which 4,645 had at least one selected candidate (4,649 insertions).
- 4,350 multi-candidate sets with 18,300 candidates for within-set choice analysis (U2).
- 4,317 insertions observable for at least 60 seconds after insertion (U3).
- Independent Python and JavaScript (`scripts/verify_replay.mjs`) implementations replayed 1,069,788 events and matched final text across all 615 sessions.

All findings are observational and exploratory analyses of historical logs and should not be interpreted as causal effects on writing quality or English proficiency.

## Reproduction

### 1. Environment Setup

Python 3.12 and Node.js (for `verify_replay.mjs`) are recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Acquire CoAuthor Raw Logs

Raw logs are excluded from this repository. Use the pinned mirror downloader:

```bash
python3 scripts/acquire_mirror.py
```

### 3. Run the Full Pipeline

```bash
bash scripts/run_all.sh
```

To run only the extension analyses (after base preprocessing):

```bash
bash scripts/run_extensions.sh
```

You can override the executables via environment variables:

```bash
EXPERIMENT_PYTHON=/path/to/python3 EXPERIMENT_NODE=/path/to/node bash scripts/run_all.sh
```

### Notes

- Parsing and prediction steps save checkpoints by input hash and analysis version so repeated runs reuse cached results.
- `scripts/qa_browser.py` and `scripts/qa_extensions.py` require a local Chrome/Playwright setup for HTML verification.
- The 150-candidate contextual language audit was conducted prior to excluding temporal uses of `thus far`; statistical models and tables included here reflect the rerun after that correction.
- All summary CSV files use UTF-8 with BOM (`utf-8-sig`). Proportions are stored in `[0, 1]`.

## Citation

If you use the CoAuthor dataset, please cite:

- Lee, M., Liang, P., & Yang, Q. (2022). CoAuthor: Designing a human-AI collaborative writing dataset for exploring language model capabilities. *Proceedings of the 2022 CHI Conference on Human Factors in Computing Systems*.
