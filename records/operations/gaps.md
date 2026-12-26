# D02 收益缺口核对与受限交易复算

2026-12-26，起点 adcb757。[登记](../decisions/007-gap-treatment.md) · [结果与公告](../../output/report/gaps/README.md) · [操作索引](gaps.json)。自动核验完成，待组员独立复核。D06 的课堂数据使用与免重复提交规则依据项目发起人本次明确说明，见[数据声明](../../docs/DATA_SOURCES.md)。

## 复算

先按[代码说明](../../Code/README.md)准备同一开发面板、目标与账本。按[样本核查](../reviews/D05/README.md)生成对应队列。以下每步按[记录规则](../README.md)另用新编号包装，本机原队列为 d0503。使用其他编号时替换路径。若自行重跑了基线，给 audit 增加 --targets 指向本地同口径目标。

```bash
py=.venv/bin/python
q=.private/audit/d0503/missing.csv
run=.private/recheck
uv pip install --target "$run/deps" --no-deps baostock==0.9.4
PYTHONPATH="$run/deps" "$py" tools/gaps/download.py "$q" "$run/quotes"
"$py" -m tools.gaps.audit "$q" "$run/quotes" "$run/calc"
PYTHONPATH="$run/deps" "$py" tools/gaps/control.py "$run/calc/controls.csv" "$run/raw"
for f in counts impact paired; do diff "$run/calc/$f.csv" "output/report/gaps/$f.csv"; done
```

BaoStock 日线查询 2020-01-01 至 2023-02-01，字段及逐文件指纹在 quotes/manifest.json。下载中断用原命令追加 --resume，先验已保存文件。新下载可能遇到供应商修订，先比较原始哈希。核算只读截至 202212 的开发信号。保留 cases.csv 的逐条日期与状态、nodes.csv 的边界日价格来源、controls.csv 的对照、monthly.csv 的组合路径和 ledger.parquet 的逐股交易。明细、下载及终端记录留本地。

## 处理与检查

1. gaps-input、deps、quotes、resume、spot 检查字段、安装依赖和取数，第 52 只遇网络解码错误，校验前 51 只后续传，先核主比较。calc1 发现新代码请求后复权却返回未复权。flags、legacy、alias 查证并补取历史代码，逐日验证两代码交易状态及成交量一致，保留原始响应。状态为停牌且成交量空或零时认定停牌。仅有空量、零量均不足以判断。
2. calc2 的布尔检查维度有误，改为检查所有行列。calc3 对九组各 36 个月复算原中位数情景，净值、月收益、换手和现金与已发布表在容差内一致。dist 去重并核对差异分布，control 对超差的 34 条独立下载未复权行情。原始日期、代码、复权标识和后复权清单均检查。超差项留作 D03 复核。
3. calc4 限制到直接涉及的 97 个时点。carry 发现一笔原全池持仓离池后又遇停牌，只限制 97 个时点会提前卖出。恢复对这批股票全部月度边界的检查。calc5 的缩进错误修正后，calc6 与 calc3 的九组汇总和配对表逐字节一致，采用 calc6。逐笔检查冻结、费用和资产守恒，期末暂估另列。publishdata 仅摘取三份汇总。
4. 复核人可从一条连续两月受影响的持仓入手，对照调仓前金额与冻结金额，再按 monthly.csv 独立计算 P3 和 P4。初步核算不能代替成员签字。没有读取正式期信号或重新训练模型。
