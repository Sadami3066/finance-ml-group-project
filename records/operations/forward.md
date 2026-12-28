# 015 复算与边界

2026-12-28，基于 c92f541 与本地扩展。用户要求推进正式样本外测试，采用[事先登记的课堂面板方案](../decisions/015-forward.md)，没有代签 G0–G4 或放行原始逐笔结算。已接触课堂后期 EP 展示。冻结文件在 [freeze.json](../../output/report/forward/freeze.json)，SHA256 为 3e662539bf084ee0566fbe2602b378504b987f056ab32b958e0b987df754e884。该文件记录参数、代码和输入哈希，不能替代外部时间戳或人工复核。

## 数据与环境

- 按[上轮说明](cross.md)准备 Python 3.12、课堂面板、修正的 ROE 快照、原三因子内层预测和 LightGBM 4.6.0。课堂原件免附，自采明细仅留本地，复现优先使用锁定版本。新增 DuckDB 1.4.3。
- 使用东方财富数据中心 RPT_LICO_FN_CPD 2014–2024 年报。YSTZ 除以 100，MGJYXJJE 除以正 BPS。报告期、公司代码、机构和公告日匹配。已知两期修订的原始新增列未核实，24 个股票月不进扩展池。开发期沿用还原 ROE，后期按年报首次公告日期严格早于信号且年龄不超过 550 天。数据库现行值可能含更正，样本表 revision 是更新时间不早于信号或未知的记录数，不等于已证实的泄漏数。不能称全量原披露版本。
- 日线来自 [A 股历史行情快照](https://huggingface.co/datasets/qinglengfengbao/ashare-market-base/tree/9000debd4042a5438a97e1b3a323156407213b55/base)，仅用 daily 和 valuation 两表。按[说明](https://huggingface.co/datasets/qinglengfengbao/ashare-market-base/blob/9000debd4042a5438a97e1b3a323156407213b55/README.md)成交额单位元、换手率单位百分数。2021 年前后来源有切换，部分成交额经其他行情补全。日线没有成交的日期不补零。近 20 个交易日同时有正数成交额、换手率至少 15 天，取换手均值和成交额均值的自然对数。与原 BaoStock 抽样归档有 32 只、1,855 个股票月可比，1,828 个同时满足金额相对差不超过 1% 且换手差不超过 0.01 个百分点。非完全独立数据源。未取得原始数据再分发许可。
- 先前调研取过一页 2022 年原 ROE 字段，未参与新增宽表的拼接。宽表在独立目录，全部分页验证股票唯一性与数量。若供应商改版或哈希变化，须视为不同输入。

## 复现已有结果

以下命令仅供已取得对应数据的环境复核，不能再把 2023–2025 当作新盲测。用新目录，不覆盖原运行。重取的原文件与 freeze.json 不符时先核对变化，不可宣称同版复算。

```bash
py=.venv/bin/python
uv pip install --target .private/forward-deps duckdb==1.4.3
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=.private/models-deps:.private/forward-deps
"$py" -m tools.forward.facts
rev=9000debd4042a5438a97e1b3a323156407213b55
mkdir -p data/raw/market
for name in daily valuation; do
  path=data/raw/market/$name.parquet
  test -e "$path" || curl -fL "https://huggingface.co/datasets/qinglengfengbao/ashare-market-base/resolve/$rev/base/$name.parquet" -o "$path"
done
dev=.private/forward-repeat-dev
run=.private/forward-repeat
"$py" -m tools.forward.run "$dev" development
"$py" -m tools.forward.run "$run" freeze
"$py" -m tools.forward.run "$run" score --development-panel "$dev/panel.parquet"
"$py" -m tools.forward.run "$run" evaluate
"$py" -m tools.check_forward "$dev" "$dev/audit"
"$py" -m tools.check_forward "$run" "$run/audit"
"$py" -m pytest -q tests
```

开发期在 .private/fwd-dev01 分开拟合。初次向 DuckDB 传 pandas 字符串类型失败，改用 Arrow 后复算。fwd-dev02 使用同一组已存预测补充扩展池风格对照，并核回旧四项逐月差及七因子路径。正式缩限方案使用 .private/fwd-hold01。2026-12-28 12:40:29 上海时间冻结，模型输入仅用截至该年拟合日已退出的标签，2023 年选参验证窗截至 202211，所选参数与预审相同。先生成预测，再评价。每次检查冻结清单，拒绝重复运行同一步骤。操作记录在 .private/operations/fwd-hold01-score 和 fwd-hold01-eval。组员独立复算待办。

## 读表

- development 为 2020–2022，holdout 为 2023–2025。sample 是每月可得性，core_folds 和 extra_folds 记录每年可用训练记录数、最后退出日、拟合日和打分数。core_summary 与 core_monthly 为大池，extra_summary 与 extra_monthly 为四列新增信息完整的子池。后缀 _all 特指大池原结果。池等权没有预测分，IC 空缺。
- R 为 Ridge，RF 为随机森林，GB 为 LightGBM 回归，LM 为 LambdaMART，数字是输入列数。9F 和 9L 各在七列上增加两项基本面或流动性。每年仅使用该年首个信号前已退出的训练收益，训练按月等权。月内缩尾后按总体标准差标准化，EP 沿用课堂处理。月内有分数的全体股票先排序，收益缺失只在评价 IC 时排除。路径以小数存储，net 为复合净年化，ret 为单月净收益。最大回撤含初始净值 1。
- styles 和 extra_styles 分别是两池风格对照，raw 为普通组合，within 为市值五组内各选前 20% 再将所有入选股票等权，组内 IC 等权汇总。exclude_small 在排名时移除最小组。neutral 按月剔除行业虚拟变量和对数市值线性影响。均不使用未来市场分组或更换参数。行业历史版本未核。style_pairs 中 buffer 是两边同时缓冲。
- costs 和 trades 为大池交易压力及主费率明细。execution_audit 统计每月目标名单加总的席位，no_entry_print 和 no_exit_print 为没有正开盘和正成交额行情的席位，可能交叠。不能据此认定停牌，也不代表有交易记录就能按开盘价成交。P3_sim、P4_sim 仅在假设中位数估值下描述，inference 中留空。正式推断只读 inference，paired 和其他配对表仅为描述，均使用左减右。
