# 开发期审阅与复算 · 2026-12-27

从 40f8cc4 的研究结果出发。[操作摘要](report.json)记录运行时的基线、工作区状态及指纹。没有更换模型、筛选月份或解封正式测试。审阅稿与过程原件留在本机。

## 公开表格核算

在项目根目录运行 `python3 tools/report_check.py`。仅需 Python 标准库。逐月检查 36 个不重复的信号月，核对样本、P1–P4 均值和胜月数、七组普通组合的收益与换手、森林缓冲、同时胜出月份和逐年剔除结果。P1 使用已发布的月差，完整的单因子岭回归得分仅在受控环境内核对。

[样本变化](../../output/report/funnel.csv)中 course、roe、mom 分别统计课堂池、有 ROE、有动量的股票月。后两列独立计数。common 取共同输入，paired 要求收益可见，missing 仍参加选股。codes 是共同输入中不同股票的数量，全期重新去重。105,709 个课堂股票月中，82,228 个同时有三项输入，其中 82,103 个有收益，另有 125 个缺失。

## 复算 41 张表

需要已获许可的本地项目缓存。输入列在 [replay_report.py](../../tools/replay_report.py) 的 INPUTS 和两处行情目录中。原始采集与修订见[数据来源](../../docs/DATA_SOURCES.md)、[财务更正](provenance.md)、[模型](models.md)及[日线](study.md)。本次从已整理的开发期面板、基线拟合记录和历史报价开始，不包含重新联网采集。不要把缓存加入 Git 或公开压缩包。

在已安装 requirements.txt 与 tools/models/requirements.txt 的 Python 3.12 环境中，从仓库根目录执行。只在新的本地临时副本写入受控数据，完成后按数据保管要求处理该副本。

```bash
source .venv/bin/activate
cache="$PWD"
scratch="$(mktemp -d)"
git archive HEAD | tar -x -C "$scratch"
cd "$scratch"
python -m tools.replay_report --cache "$cache"
```

程序拒绝在现有仓库或含数据的目录里写入。它核对样本、重训扩展模型、重建组合、复核主模型并逐文件比对。若输入缺失、环境差异导致结果不同或少生成表格，会停止。此次 41 个 CSV 全部逐字节一致。输入和结果的校验值在临时副本的 `.private/replay/`。报告校样另核对 6 条脚注、目录页码和 23 页排版，未做实体打印或组员独立签字。

正式测试的前提仍见[预审清单](../../docs/PREFLIGHT.md)。运行成功不表示已经完成真实成交验证或人工复核。
