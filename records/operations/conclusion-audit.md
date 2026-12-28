# 018 结论稳健性审计命令与核对

2026-12-28，按 [018 登记](../decisions/018-conclusion-audit.md) 只读公开汇总表生成五张表。未读取个股数据，未训练模型，未修改 016/017 冻结文件；无新的本地运行号。

## 命令

在仓库根目录执行：

```powershell
$env:PYTHONUTF8 = "1"
.venv\Scripts\python -m tools.forward.conclusion_audit --write
.venv\Scripts\python -m tools.forward.conclusion_audit --check
.venv\Scripts\python -m pytest -q tests\test_conclusion_audit.py
```

`--write` 生成 `output/report/forward/robustness/` 下的五张表；`--check` 只读重建并逐字比对。

## 自动核对

- `p2_time_stability` 的 `full_holdout` 行与冻结 `holdout/inference.csv` 的 P2 均值、HAC SE、z、p 一致（容差 `1e-10` 相对 / `1e-12` 绝对）。
- `alpha_fdr` 保留原表全部 256 行并追加 `q_norm`、`q_t`；`alpha_fdr_summary` 的分母为每期 128 行。
- `cost_decay` 的 10 bp RF3 CAGR 与 `weighting_summary.csv` 一致；EW/VW 在费率网格上 RF3−R3 的年化差都保持正，但 VW 的 0→50 bp 保留比例只有约 14.6%。
- 本轮首次 `--write` 与 `--check` 均一次通过；新增 6 项测试通过；干净 LF 检出完整 `python -m pytest -q` 为 97 passed，`tools/check.py` 报 80 份文档本地链接通过、`tools/check_results.py` 通过。以上均为自动核对，独立人工复核待做。
