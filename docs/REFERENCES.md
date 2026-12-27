# 资料依据与引用范围

本文件区分课程要求、参考文献和本计划自行提出的设计。文献存在不等于已复现；访问摘要不等于已精读全部正文。后续研究者需记录实际阅读的版本、方法与使用位置。

## 1. 用户提供的课程材料

### 1.1 作业与期末项目提交材料要求初稿.pdf

- 已核对完整3页内容与页面。
- 文件内日期：2026-09-08；标题明确为初稿，具体正式通知仍须核查。
- 第2—3页：小组项目可以自拟、复现并扩展论文，包括量化策略开发；展示与报告分别占课程总评15%、35%；报告6000字以上，附可复现代码/数据、展示文件、README、Git和AI交互记录。
- 成员互评由个人独立提交助教，不放公共材料包。
- 第2页个人作业的15/25/20/20/10/10评分表不属于已公布的小组百分制评分细则。本计划没有将其转写成小组权重。
- SHA-256：304669deebf6413c763a5b8ae3407f386f0c70e4eb7ef925a626488f6d8f4932。

### 1.2 AI_ML_Finance_Student_Projects_2026-11-09.xlsx

- 已梳理分类导航、文献索引和文献详表中的50项参考。
- 本项目重点为文献详表编号01和06；该表是参考入口，不替代论文原文及最新方法版本。
- SHA-256：06f01ed77e1d594861bcdd06e0c931221d51975b7af78447482547708822f8bf。

### 1.3 三份课堂AI纪要

| 文件 | 本计划使用内容 | SHA-256 |
| --- | --- | --- |
| 10-21 面板时间处理与因子定价基础-AI纪要.html | 面板键、滞后、公布时点、收益口径 | 80f918270478d3eeccdbb8f1fe329e9b699055c009b3f5e5c3a5520800ff1a3e |
| 10-28 多因子模型与量化投资框架-AI纪要.html | 特征/因子收益区别、动量、回测和执行、论文扩展 | d4106d4685aed2e590f3203aee5973b72ca7a1fb30ae905999cf38be02eecddd |
| 11-11 量化投资框架与EP因子检验-AI纪要-v2.html | EP评价、IC/ICIR、分期、模型入口与核验 | 9a413ba5310fd393dd2b70e7a10b1999fd630bbf867cf86374683fdf96e8772b |

纪要由AI整理并声明其核对边界，不作为交易制度、产品权限或历史市场数字的唯一权威来源。本计划不从纪要中的口述日期推断正式截止日。

原附件仍在用户提供的位置，本次不复制到仓库、不上传、不写入包含个人账号的绝对来源路径。后续将有使用权限的教学材料放本地资料目录时，按上述文件哈希核对。

## 2. 课程公开仓库

- [economics-finance-ml](https://github.com/Stellar-Nursery/economics-finance-ml)。
- 本地课件目录：../economics-finance-ml。
- 本次记录的课程仓库HEAD：bab97d2e1cd0fbfbda6fa14194ba38a317cb43ed。
- 重点阅读：04数据处理和面板、05-1理论、05-2市场概览、05-3因子评价/组合回测/机器学习入口。
- 05-2公开精简包的README明确其仅为市场概览专用数据子集，缺少完整个股价格历史和历史估值；不能因仓库附有数据包就宣布本项目数据已齐。
- 05-3保留了历史持仓终值不足而暂停完整绩效的案例；本计划沿用“缺证据限制结论”的研究原则，不引用其统计数字作为本项目结果。

原创课件及第三方材料许可分别按仓库说明；研究中适当引用，不把课件重新包装为本组原创。

## 3. 两篇主要研究参考

### R1. Noisy Financial Machine Learning

Federico Maria Bandi、Sofonias Alemu Korsaye、Yinan Su。工作论文，参考记录为2026-10-05稿。

- [SSRN论文页](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7573698)。
- [HKU研究报告摘要](https://www.hkubs.hku.hk/event/noisy-financial-machine-learning/)。
- [作者研究主页](https://www.sofoniaskorsaye.com/)。

本次依据论文信息页、官方报告摘要和作者主页核对研究动机：采用有经济意义的历史均值基准，区分收益水平预测与股票横截面排序。没有在本次声称复核其全部理论证明和完整实证。本项目的六个得分、样本期与统计设计是自拟方案。

后续阅读任务：确认原文历史均值精确定义、训练加权、样本外设计和评价指标；在阅读记录中写明与本项目的不同，不能只引用题目。

### R2. Machine Learning and the Implementable Efficient Frontier

Theis Ingerslev Jensen、Bryan T. Kelly、Semyon Malamud、Lasse Heje Pedersen。The Review of Financial Studies 39(10), 2026, 3035–3078。DOI：10.1093/rfs/hhag022。

- [出版社论文](https://academic.oup.com/rfs/article/39/10/3035/8524346)。
- [作者代码与数据说明](https://github.com/theisij/ml-and-the-implementable-efficient-frontier)。

本次核对论文摘要、框架介绍与结论，以及作者代码README。论文将成本纳入经济目标并学习组合权重；本项目采用得分模型、统一持仓和缓冲规则，借用其成本评价问题，不复现动态最优组合。

代码公开不等于数据和运行资源齐备。作者README注明多类数据及高性能集群执行安排。第 5.1 节成本、样本、风险与换手的后续核对见[方法补读](../records/SOURCES.md)。

## 4. 方法与实现资料

### R3. 模型与信息泄漏

- [scikit-learn Ridge](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html)：核对加权损失、alpha与截距。
- [scikit-learn RandomForestRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestRegressor.html)：核对采样、叶节点计数、随机性与参数定义。
- [Common pitfalls](https://scikit-learn.org/stable/common_pitfalls.html)：核对预处理、特征选择和训练/测试信息边界。

网页stable版本可能更新。实施时固定实际库版本，保存依赖锁，不把本次浏览到的版本号当成已经安装的环境。

### R4. HAC均值推断

Whitney K. Newey、Kenneth D. West，1987，A Simple, Positive Semi-definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix，Econometrica 55(3), 703–708。

- [DOI](https://doi.org/10.2307/1913610)。
- [NBER工作稿页面](https://www.nber.org/papers/t0055)。
- [statsmodels HAC接口](https://www.statsmodels.org/stable/generated/statsmodels.stats.sandwich_covariance.cov_hac.html)。

本计划明确L=4、Bartlett权重、无额外有限样本缩放和渐近正态区间。部分库接口默认use_correction=true，不能未经核对直接沿用默认值；须与实验协议的独立公式一致。

### R5. 多重检验

Sture Holm，1979，A Simple Sequentially Rejective Multiple Test Procedure，Scandinavian Journal of Statistics 6, 65–70。

- [DOI](https://doi.org/10.2307/4615733)。
- [原论文扫描](https://www.ime.usp.br/~abe/lista/pdf4R8xPVzCnX.pdf)。
- [statsmodels多重检验接口](https://www.statsmodels.org/stable/generated/statsmodels.stats.multitest.multipletests.html)。

实现指定Holm，不能误用接口默认的Holm–Sidak。四项主检验的家族和未完成项处理在协议中固定。HAC的有限样本近似限制仍存在，调整不等于消除所有推断问题。

### R6. 动量的研究语境

- [Kenneth French月度动量数据说明入口](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_mom_factor.html)。
- 结合课程05-1/05-3核对形成期、持有期与最近月排除。

本计划用明确日期例子消除m/h编号歧义。形成规则和窗口见数据合同；不声称本项目三特征策略等同于French发布的市场动量因子组合。

## 5. 实施后的文献与证据记录模板

    reference_id:
    full_citation:
    version_date / DOI:
    actual_read_sections:
    research_question:
    data_and_information_timing:
    method_and_objective:
    evaluation_baseline:
    transaction_cost_definition:
    code_data_availability:
    adopted_in_our_project:
    differences_and_limits:
    evidence_link:
    reader:
    reviewed_at:

论文没有公开的内容标为未核实；模型版本、数据权限、交易费率和制度事实需另找直接依据，不从旧摘要外推。

## 6. 本计划自行提出的设计

以下不是老师指定或原论文事实：四项主要比较、六个得分、默认样本分期、550天资料年龄、lambda和树参数网格、20%/30%缓冲、10bp主情景、5档费率、HAC/分块设置、月历完整门槛及目录/验收设计。

这些选择服务于可比较、可复跑的研究，可在数据调查后、正式测试解锁前有依据地修改并冻结。不能把计划中的默认数值写成已证实有效的策略参数。

## 7. 研究方法阅读清单

以下为已讨论的阅读入口。S02 要记录实际读过的版本和方法段落，不能将列入清单等同于已复现。文献 06 继续用于成本与风险讨论，01 作为工作论文补充。

| 问题 | 重点阅读 | 需要核实的差别 |
| --- | --- | --- |
| EP 基准 | [Liu 等，Size and Value in China](https://www.sciencedirect.com/science/article/pii/S0304405X19300625) | 价值因子构造、样本与课堂中性化 EP 的差异 |
| 模型增量 | [Gu 等，Empirical Asset Pricing via Machine Learning](https://academic.oup.com/rfs/article/33/5/2223/5758276) | 特征范围、交互、验证方式和基准 |
| 中国市场与流动性 | [Leippold 等，Machine Learning in the Chinese Stock Market](https://www.sciencedirect.com/science/article/pii/S0304405X21003743) | 可交易范围、流动性度量与成本口径 |
| 换手控制 | [Novy-Marx 与 Velikov，A Taxonomy of Anomalies and Their Trading Costs](https://academic.oup.com/rfs/article-abstract/29/1/104/1844518) | 买入与持有阈值、费用和适用条件，20% 与 30% 为本组设定 |
