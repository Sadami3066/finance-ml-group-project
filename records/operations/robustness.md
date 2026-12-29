# 017 稳健性复核命令与核对

2026-12-28，按 [017 登记](../decisions/017-robustness.md) 仅读取公开汇总表生成四张补充表。未读取个股数据，未重训或调参，未修改 016 冻结文件；没有新的本地运行号。

## 命令

在仓库根目录执行：

```powershell
$env:PYTHONUTF8 = "1"
.venv\Scripts\python -m tools.forward.robustness --write
.venv\Scripts\python -m tools.forward.robustness --check
.venv\Scripts\python -m pytest -q
.venv\Scripts\python tools\check.py
```

`--write` 生成 `output/report/forward/diagnostics/` 下的 `mechanism_stability.csv`、`mechanism_stability_summary.csv`、`weighting_pairs.csv`、`alpha_intervals.csv`；`--check` 只读重建并与签入表逐字比对。`tools.forward.robustness` 只需要 pandas、numpy、scipy，不读取 `data/` 或 `.private/`。

## 失败与修复

首次 `--write` 的冻结表交叉核对使用过严容差（`rtol=1e-11`），EW 的 `low` 字段因 CSV 的 12 位有效数字舍入产生约 `3.5e-14` 绝对差而失败。将容差调到与 `tools/forward/run.py` 一致的 `rtol=1e-9, atol=1e-12` 后重跑通过；统计口径和数值未改。

## 自动核对

- `weighting_pairs` 的 EW 行与冻结的 `output/report/forward/{development,holdout}/paired.csv` 中 `P3_sim` 的 `mean / wins / tied / without_best / low / high` 一致。
- `mechanism_stability` 的两期索引（feature × quintile）逐个对齐；`mechanism_stability_summary` 由同一宽表计算。
- `alpha_intervals` 核对 `alpha_ann = 12 × alpha`，区间关于 `alpha_ann` 对称；全部 16 行的区间均覆盖 0。
- 干净 LF 检出复核：`python -m pytest -q` 为 97 passed；`python tools/check.py` 报告 79 份文档本地链接通过、24 项任务与基线表通过；`python tools/check_results.py` 通过。
- 以上均为自动核对，独立人工复核待做。
