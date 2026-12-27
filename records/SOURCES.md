# 课程原件与阅读登记

2026-12-23 重新核对三页初稿与文献表。两份原件与早期来源记录 SHA-256 一致，未发现新的正式版。为避免临时文件丢失，原件存于本机 .private/course，不进入 Git 和公开站点。

| ID | 来源与定位 | SHA-256 |
| --- | --- | --- |
| R01 | 2026-09-08 初稿，第 2 页第四部分至第 3 页第五部分 | 304669deebf6413c763a5b8ae3407f386f0c70e4eb7ef925a626488f6d8f4932 |
| R02 | AI_ML_Finance_Student_Projects_2026-11-09.xlsx，文献详表 A5:F5、A10:F10 | 06f01ed77e1d594861bcdd06e0c931221d51975b7af78447482547708822f8bf |
| R03 | 教师 11 月 18 日选刊及避免课程论文重复的聊天截图 | 767d3101937bca35abb74b63ccfae0cf0e7aae17ffc300dfa15ec56c3f3ac4bc |

## 阅读卡队列

教师建议优先经济学顶级及领域期刊、金融 JF、JFE、RFS 等期刊及计算机顶会。优先读与研究问题直接相关的正式发表研究，另查与其他课程论文是否重复。清单未被视作逐篇全文读完。

| 依据 | 研究中如何用 | 当前边界与待办 |
| --- | --- | --- |
| 教师 06 · Jensen、Kelly、Malamud、Pedersen，[Machine Learning and the Implementable Efficient Frontier](https://doi.org/10.1093/rfs/hhag022)，RFS 39(10)，3035–3078 | 说明为什么评价要看相同风险下扣成本的表现 | 已核对清单与摘要，组员需精读权重目标和成本假设，不能写成完整复现 |
| [Gu、Kelly、Xiu，Empirical Asset Pricing via Machine Learning](https://academic.oup.com/rfs/article/33/5/2223/5758276)，RFS 2020 | 作为模型比较与特征建模的正式发表依据 | 已核题录，待读样本划分、基准和评价指标 |
| [Novy-Marx、Velikov，A Taxonomy of Anomalies and Their Trading Costs](https://academic.oup.com/rfs/article-abstract/29/1/104/1844518)，RFS 2016 | 解释新买门槛和保留门槛可以不同 | 依据摘要，待读具体实施假设。20% 和 30% 是组内参数 |
| 教师 01 · Bandi、Korsaye、Su，[Noisy Financial Machine Learning](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7573698) | 解释历史均值和排序基准的区别 | 教师表列作工作论文，定稿前再核最新版本 |

每篇补录实际阅读者、版本、章节或表号、样本和频率、可借用的方法、与本研究不同的约束、对应展示图与报告段落、核对日期。记录模板见 [资料依据](../docs/REFERENCES.md)。

## 2026-12-27 · 主文献阅读卡

以下为本轮辅助阅读，组员尚未签字。样本或参数未见于已读部分时不推测。

| 依据和范围 | 基准、样本与费用 | 采用位置和差别 |
| --- | --- | --- |
| 01　Bandi、Korsaye、Su，[SSRN 2026-10-05 工作论文摘要](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7573698) | 个股收益预测。零预测可能只检验到市场水平变化，文中引入面板历史均值。摘要未核实完整样本起止、权重和费用，不能引用为扣费结论。 | B1、M1。用已到期训练样本先求月均再跨月平均，比较均方误差。这个基准在同月对所有股票相同，无法排序。横截面另用 EP 和 Ridge。保留小样本流动性对照，不将其视作论文分组结果复现。 |
| 06　Jensen 等，[RFS 正式文章，导论及图 1](https://academic.oup.com/rfs/article/39/10/3035/8524346) | 图 1 为 1981–2020 年，比较不同组合方法和投资规模下的扣费前沿。作者区分先预测再静态优化与直接学习动态组合，成本受规模和市场冲击影响。 | P3、P4、P05。先固定预测再对比普通、缓冲，另在同一行业约束下比较两种调仓惩罚。A 股 2020–2022 月度验证，固定比例费用，没有估计冲击和容量，也没有重建动态有效前沿。 |

文献 01 原文样本、权重细节及两篇方法章节仍待组员核对。数据来源和交易可行性由本组独立说明。
