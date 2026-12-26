# D01 与 D03 · 2026-12-26

从 374a22d 继续。[事前与追加登记](../decisions/008-provenance.md) · [结果和原始公告链接](../../output/report/provenance/README.md) · [脱敏运行索引](provenance.json)。每次数据查询、训练、复算的命令和输入输出指纹保存在本机。自动检查不等同组员签字。

## 准备与复跑

按[开发基线](../../Code/README.md)和[停牌复核](gaps.md)准备同版输入。以下为底层命令，按[留档说明](../README.md)使用新运行号。替换本机队列和原停牌下载路径。每轮在新目录执行，只对中断下载沿用原目录。供应商更新后必须先检查哈希和覆盖。

```bash
py=.venv/bin/python
out=.private/recheck-sources
g=.private/gaps
queue=.private/audit/d0503/missing.csv
uv pip install --target "$out/deps" --no-deps baostock==0.9.4
PYTHONPATH="$out/deps" "$py" tools/provenance/fetch.py "$out/quotes" "$g/control/exceptions.csv"
"$py" -m tools.provenance.prices "$out/quotes" "$g" "$out/prices"
"$py" tools/provenance/compare.py "$out/prices" "$g" "$out/tencent"
"$py" -m tools.provenance.refit "$out/refit"
"$py" -m tools.provenance.report "$out/refit" "$queue" "$g/quotes" "$out/results"
```

原运行根目录是 .private/provenance，价格输出用 prices1。公开表为 prices1 下 sample、differences，tencent 下 crosscheck，results 下 contrasts、paths、roe。复跑后分别对照同名 CSV。逐股资料不进 Git。

## 核对轨迹

1. scope、roe、examples、delay、casecheck 确定风险范围并与实际入池年度相交。originals、hefei、pages 保存巨潮原件、提取文本、渲染并核对原始表页。资料位置为 docs 与 hefei。原件按报告编号和日期从结果文档中的链接定位，用 pdftotext -layout 和 pdftoppm 复查相应页。日期晚于开发期的更正材料仅用于核对更正前值。
2. fetch 保存历史名单、交易日历、抽样键、未复权及后复权日线、复权因子和逐次查询清单。inspect、prices1、pattern 逐个比对。原清单只含差异超过阈值的案例，分层样本不作此筛选。按键保存 cohort、old 与 coverage。third、triangulate 核对腾讯原价和后复权口径，保留请求、原响应哈希与范围内开盘价。未经验证的来源不覆盖课程收益。
3. fit 按公告中的更正前值校正，不改变原文件。先复算整列原始标准化，修正后再核对 202004 前所有可比候选。默认原基线仍核对全部候选。原年度切分、参数、模型、随机数和组合算法不变。评估从原面板仅读取相同键与收益。joint 核对三个年度的参数、EP 月度结果、月度样本数、324 条修正后中位数交易路径和停牌情景。recheck 另从净值复算 P3、P4。
4. 后续对照使用 results/features.parquet、refit/base/scores.parquet 与 refit/eval。不要把原 dev2main01 作为无泄漏样本。优先核对更新日偏离下一年披露日的记录，保留正常日期的随机对照。并列记录未能获取的原件，不能将缺证直接判作更正。2023 年以后的信号仍封存。
