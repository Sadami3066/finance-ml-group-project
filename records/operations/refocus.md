# 016 研究收口与事后诊断操作记录

2026-12-28，按 [016 收口与诊断方案](../decisions/016-refocus.md) 执行。**不修改 `output/report/forward/freeze.json` 记录的任何冻结代码或原始预测，不对 2023–2025 留出期重新拟合模型。**

## 运行清单与失败修复记录

| 步骤编号 | 目的 | 结果 | 说明 |
| --- | --- | --- | --- |
| `diag-016-01` | 首次运行 `tools.forward.diagnostics`（D1–D4） | **失败（保留原日志）** | EW 10 bp 路径与冻结 `core_monthly.csv` 对账时，最大绝对差为 `4.96e-12`（源于 CSV `%.12g` 12 位有效数字舍入），触发过严的 `atol=1e-12` 断言。 |
| `diag-016-02` | 将 CSV 对账容差调整为与 `tools/forward/run.py` 一致的 `atol=1e-10` 后重跑 | **通过** | 全部 EW 10 bp 路径、EP 四种风格路径与冻结表在 `1e-10` 内一致；生成 14 张汇总表至 `output/report/forward/diagnostics/`。 |
| `sym-dev-01` | 仅限 `<= 202212` 开发面板运行 `tools.study.symmetric`（D5 对称中性化敏感性） | **通过** | 原始逐股预测存于 `.private/sym-dev01/`，3 张公开汇总表写至 `output/report/study/symmetric/`。 |

完整操作元信息与终端日志留在本地 `.private/operations/{diag-016-01,diag-016-02,sym-dev-01}/`，不上传公开仓库。

## 复现命令

前提：本机已具备 `015` 冻结目录 `.private/fwd-dev01`、`.private/fwd-hold01` 及 `.private/provenance/results/features.parquet`。若复跑，请更换新的 `--id` 与临时输出目录，不要覆盖既有运行编号。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=.private/models-deps:.private/forward-deps
.venv/bin/python tools/record.py --id diag-016-repeat \
  --purpose '复算 016 事后诊断（D1-D4）' \
  --input records/decisions/016-refocus.md --input tools/forward/diagnostics.py \
  --output .private/diag-repeat \
  -- .venv/bin/python -m tools.forward.diagnostics --out .private/diag-repeat

.venv/bin/python tools/record.py --id sym-dev-repeat \
  --purpose '复算 016 开发期对称中性化敏感性（D5）' \
  --input records/decisions/016-refocus.md --input tools/study/symmetric.py \
  --output .private/sym-repeat-public \
  -- .venv/bin/python -m tools.study.symmetric .private/sym-repeat-private --out .private/sym-repeat-public --workers 8

.venv/bin/python -m pytest -q tests
.venv/bin/python tools/check.py
```

## 人工复核边界

以上为程序自动计算与单测校验，仍需组员独立复核市值加权账本算术、面板内三因子构造及经济解读。
