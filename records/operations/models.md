# 过拟合诊断与新增模型复算

2026-12-26，起点 d5f1c1c。见[实验登记](../decisions/009-models.md)、[操作指纹](models.json)和[结果](../../output/report/models/README.md)。B1 诊断和 M1、M2 均为开发期证据。待组员复核，未改变主检验、封存期、人员和任务依赖。

## 如何复算

先按[年报修正流程](provenance.md)准备同版 features、refit 和 results。默认根目录 .private/provenance，其他复现目录在以下三个脚本中均加 --root 传入。使用[研究环境](../../Code/README.md)和新运行目录，按[留档方法](../README.md)分别记录命令、输入、输出和失败。示例只列底层命令。

```bash
py=.venv/bin/python
run=.private/recheck-models
uv pip install --target "$run/deps" --no-deps -r tools/models/requirements.txt
PYTHONPATH="$run/deps" "$py" -m tools.models.fit "$run/fit"
"$py" -m tools.models.evaluate "$run/fit" "$run/eval"
"$py" -m tools.models.tails "$run/eval" "$run/tails"
for f in "$run"/eval/public/*.csv "$run"/tails/*.csv; do diff "$f" "output/report/models/${f##*/}"; done
```

- deps 单独安装 LightGBM 4.6.0。fit01 在训练前因文件行号与筛选后的面板索引不同停止。keys 验证 124,759 条候选键和 82,228 条外层键顺序完全一致。先检查每行股票代码和月份再恢复行号，保留对不匹配的拒绝。fit02 按修正后的数据复算已有候选 IC、Ridge 和森林的逐年选择，并检查预测。森林训练 IC 取修正重训的折记录。新增模型保存 2018–2022 年所有逐股预测和训练月均 IC。
- eval01 在预测落盘后，以早于本年拟合时点的已到期月份选择参数。对 7 个方法、36 个外层月份，逐一用 SciPy 复核秩相关。旧四个方法在普通及缓冲规则、五档费用、三种缺失假设下的交易与原修正后路径核对，10 bp 另核对原停牌路径。逐股目标和账本保存在 .private/models/eval01，公开文件只取 public 的八个汇总表。
- tails01 是查看结果后追加的描述性分解。重新连接目标和已知收益，校验比例之和、命中率和三段收益贡献。fit03 不改设置重训，repeat 验证两次逐股预测文件和训练汇总逐字节一致。登记追加条目不改变此前训练参数。
- 本地完整记录在 .private/operations/models-*。内部明细和正式测试数据均未上传。依赖版本、计算平台或输入变化可能影响复跑，应先定位差异，不覆盖旧运行。

## 独立复核入口

从 candidates.csv 取 201801–201911 的每列均值，按登记规则复算 2020 参数。用 monthly.csv 对照当年所选列。对 trades.csv 的普通持仓按月复合，对照 summary.csv 与 costs.csv。另选一年用同一规则核对后 20% 贡献。复核人自行记录结果，自动检查不代表签字。
