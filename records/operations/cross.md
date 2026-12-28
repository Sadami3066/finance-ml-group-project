# cross01 同池因子扩展

2026-12-27，基于 c92f541 工作区新增脚本。[登记](../decisions/013-cross.md) · [结果](../../output/report/cross/README.md)。先完成 48 次年度拟合，再评价，最后追加行业和规模诊断。未读取正式期信号用于实验。

按[原模型复算说明](models.md)准备研究环境、课堂面板、runs/baseline 和 .private/provenance 下的修正输入。修正 features.parquet 的 SHA256 为 f37531edd23dbf8d8486018bc9d06f45868047c53f9e4dfedc42d1c47a9c2c98，原模型 folds.csv 为 1588d07434f36d0d0b1a08d25e87d3168541becb7d258fab8d9e408480eadd38。LightGBM 4.6.0 安装到独立依赖目录。复算请使用新目录。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH=.private/models-deps
py=.venv/bin/python
run=.private/cross-recheck
"$py" -m tools.study.cross "$run"
"$py" -m tools.study.cross_eval "$run"
"$py" -m tools.study.cross_controls "$run"
for f in "$run"/public/*.csv; do diff "$f" "output/report/cross/$(basename "$f")" || exit 1; done
"$py" -m pytest -q tests
```

原预测在 .private/cross01，拟合日志在 .private/cross01.log。仅复制 public 下五张汇总表。原三因子逐月 IC、换手和净收益已核，全部 576 个模型输入月用 SciPy 另算秩相关，行业控制对照与旧 F2 核对。首次从根目录运行 pytest 同时收集了本地审阅包副本，发生同名模块冲突。pytest.ini 现将默认收集范围限定在 tests。独立组员复核与真实成交仍待完成。
