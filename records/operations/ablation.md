# 七因子删除与缓冲对照复算

2026-12-27，基于 c92f541 与本地 013 扩展。[登记](../decisions/014-ablation.md) · [结果](../../output/report/ablation/README.md)。沿用[上轮环境和输入](cross.md)，另需 .private/provenance/results/nodes.csv（SHA256 为 e3bcafb8686136d8182f0f56a0e682180b400920561324799a6ea707f1b9106a）。逐股数据不随公开表分发。

本次拟合目录 .private/ablation01，进度日志 .private/ablation01.log。按年并行执行 4 种模型 × 8 组输入 × 3 年。拟合直接运行，未通过操作记录器，预测指纹在评价步骤登记。保存预测前未按新增结果改动模型。以下示例请使用新运行号。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=.private/models-deps
py=.venv/bin/python
fit=.private/removal-repeat
out=.private/removal-eval-repeat
"$py" -m tools.study.cross "$fit" --ablation
"$py" -m tools.study.ablation "$fit" "$out"
for f in "$out"/public/*.csv; do diff "$f" "output/report/ablation/$(basename "$f")" || exit 1; done
"$py" -m pytest -q tests
"$py" tools/check.py
```

四种完整输入的普通组合与 013 逐月核对。EP 两种策略与既有理想成交和已知停牌路径核对。所有删列和完整模型的 IC 同时用平均秩计算与 SciPy 核对。独立组员复核另记。

评价记录在 .private/operations/ablation-eval01，公开表取自 .private/ablation-eval01/public。观察结果后另做规模诊断，记录在 .private/operations/ablation-size01。执行测试前还需复算两张市值表，在上面比较 CSV 的步骤前执行以下命令。

```bash
"$py" -m tools.study.size_mix "$fit" .private/size-repeat
for f in .private/size-repeat/*.csv; do diff "$f" "output/report/ablation/$(basename "$f")" || exit 1; done
```
