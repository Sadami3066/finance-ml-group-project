# 多因子选股的预测能力与投资价值——模型比较、交易成本与换手控制的样本外研究

[工作台](https://sadami3066.github.io/finance-ml-group-project/) · [认领复核](https://sadami3066.github.io/finance-ml-group-project/#tasks/review) · [实验计划](docs/PLAN.md) · [当前结果](output/README.md) · [复现指南](Code/README.md) · [课程要求](docs/REQUIREMENTS.md)

<!-- overview:start -->
## 我们想弄清什么？

**增加因子、换用机器学习，能把股票排得更准吗？如果只买前 20%，扣完交易费用还能多赚多少？**

例如，模型把排名靠后的股票排得更准，前 20% 的名单却没变。预测指标会变好，实际持仓收益可以完全一样。即使选中的股票表现更好，频繁换股也可能抵消收益。因此我们依次比较**排名、持仓、扣费收益和风险**。

## 每个月怎样选股？

1. 在同一批沪深 A 股上，从 EP（盈利相对股价）出发，加入 ROE（盈利能力）和动量（过去涨跌）。EP 使用课堂面板中已调整行业和市值影响的得分。
2. 固定线性模型 Ridge 看新增因子是否有用，再固定三个因子换成随机森林。每年只用此前已到期的收益选参数。Rank IC 衡量当月预测排名与下期收益排名的一致程度。
3. 月末打分，下一交易日开盘等权买入前 20%，持有约一个月。缓冲规则允许仍在前 30% 的旧仓留下，再按排名补足。比较两种规则的换手、净收益和回撤。

## 做到了哪里？

**原基线有 24 条 ROE 使用了后来的更正值。** [还原原始披露后重新训练](https://sadami3066.github.io/finance-ml-group-project/#findings)，四项比较方向未变。以下保留修正前的基线以便复核。特征样本覆盖 2016–2022 年。下表为逐年选参后 2020–2022 年的 36 个月模拟，合计 82,228 条股票月记录。

| 方法 | 月均 Rank IC | 扣费年化收益 | 月均双边换手 | 最大回撤 |
| --- | ---: | ---: | ---: | ---: |
| 单 EP | 0.0292 | 18.51% | 30.31% | −13.30% |
| 三因子等权打分 | −0.0108 | 14.09% | 43.80% | −23.49% |
| 三因子 Ridge | −0.0031 | 13.71% | 46.06% | −22.78% |
| 三因子随机森林 | 0.0152 | 16.31% | 76.13% | −27.45% |
| 随机森林加缓冲 | 0.0152 | 17.01% | 49.95% | −27.30% |
| 全池等权持有 | — | 17.28% | 13.57% | −23.36% |

买卖每侧收费 0.1%，假设全部成交。125 条缺失收益在模拟中以当月可观测收益的中位数代替。缓冲只改变持仓，沿用原排名。全池等权无需打分。

## 结果说明什么？

- **信息与模型。** 单因子 Ridge 的月均 Rank IC 为 0.0292，与直接按 EP 排序相同。加入 ROE 和动量后降至 −0.0031。改用随机森林后回升至 0.0152，在 36 个月中有 23 个月领先三因子 Ridge。
- **投资价值。** 森林比三因子 Ridge 的月净收益平均高 0.225 个百分点，换手和回撤也更高。允许留仓后，换手下降 26.18 个百分点，扣费年化提高约 0.70 个百分点，仍低于全池等权。
- **修正后的模型扩展。** LightGBM 回归的 Rank IC 为 0.0188，高于同口径森林的 0.0151。其毛年化略高于单 EP，但每侧 10 bp 后低于单 EP。LambdaMART 命中更多赢家，也选入更多后 20% 股票。[切换费用并比较模型](https://sadami3066.github.io/finance-ml-group-project/#extension)。
- **结论边界。** 森林相对 Ridge、缓冲相对普通持仓的月净收益差，95% 重抽样区间都包含零。125 条缺失收益都遇到停牌。按停牌限制复算后，两项区间仍包含零。历史财报修订和退出结算待核。

[看完整分析](https://sadami3066.github.io/finance-ml-group-project/#findings) · [复核分年表现](https://sadami3066.github.io/finance-ml-group-project/#baseline) · [调整费用和缺失假设](https://sadami3066.github.io/finance-ml-group-project/#home)

## 接下来做什么？

教师提供的数据可直接使用，提交时声明来源，免附原件。本轮来源核查暂告一段落，保留已知限制。[开发期实验记录](https://sadami3066.github.io/finance-ml-group-project/#study)已汇总主比较、换手分解、行业控制、成本惩罚和日线抽样。[2021 年诊断](https://sadami3066.github.io/finance-ml-group-project/#diagnosis)已核对信号方向、固定模型与实际持仓。组员按[正式测试预审](https://sadami3066.github.io/finance-ml-group-project/#preflight)独立复核。详见[八组实验](https://sadami3066.github.io/finance-ml-group-project/#plan)。**2023–2025 年正式测试仍封存。**

## 三个人怎样开始？

| 方向 | 先独立复核 | 再深入研究 |
| --- | --- | --- |
| 数据与因子 | [D05 核对股票池和缺失数](https://sadami3066.github.io/finance-ml-group-project/#tasks/D05) | 独立行情、财报公告、新因子 |
| 模型与预测 | [M05 复算排名改善](https://sadami3066.github.io/finance-ml-group-project/#tasks/M05) | 过拟合、提升树与排序模型 |
| 组合与交易 | [P03 复算收益和换手](https://sadami3066.github.io/finance-ml-group-project/#tasks/P03) | 交易账本、成本优化与调仓频率 |

先查[任务看板](https://sadami3066.github.io/finance-ml-group-project/#tasks/review)与同编号 Issue，再留言认领。三项都可以用公开汇总表开始。保留输入、处理步骤、结果与局限，交另一位组员复核。
<!-- overview:end -->

## 从哪里入手

| 目标 | 入口 |
| --- | --- |
| 读懂研究 | [研究总纲与资料导航](docs/README.md) · [概念](docs/GUIDE.md) · [文献 01 和 06](docs/REFERENCES.md) · [数据来源](docs/DATA_SOURCES.md) |
| 参与协作 | [任务表](docs/TASKS.md) · [协作规范](CONTRIBUTING.md) · [独立复核模板](records/reviews/README.md) |
| 验证结果 | [六张汇总表](output/tables/) · [复算与训练](Code/README.md) · [配置](configs/) · [测试](tests/) |
| 交付与追溯 | [展示](output/presentation/) · [报告](output/report/) · [留档](records/) · [历史提交](records/HISTORY.md) |
| 维护项目 | [检查工具](tools/) · [工作台](portal/README.md) |

在仓库根目录用 Python 3.12 运行 `python3 tools/check.py`，无需下载行情或安装研究依赖。Git 保存各次修改。原始数据、逐股明细和完整日志分别保存在本地 `data/`、`runs/`、`.private/`，不上传公开仓库。
