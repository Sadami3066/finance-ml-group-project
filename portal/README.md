# 维护研究工作台

在仓库根目录用独立的临时环境构建。只需要 Python 3.12 和 Markdown 3.8.2，无需原始数据或模型环境。

```bash
python3 -m venv .venv-site
.venv-site/bin/python -m pip install Markdown==3.8.2
.venv-site/bin/python portal/build.py
.venv-site/bin/python -m http.server 8080 --bind 127.0.0.1 --directory _site
```

打开 http://127.0.0.1:8080/ 。只把生成目录作为服务根目录。离线阅读请把 index.html 和 validation.html 放在同一文件夹。

| 工作台内容 | 修改位置 |
| --- | --- |
| 回顾和下一步 | 根目录 README 的 overview 标记内，两处共用。主表按公开汇总校验 |
| 看板与任务表 | `docs/tasks.json`，执行 `python3 tools/tasks.py --write` 刷新 |
| 研究总纲、计划、概念、初次验证 | `docs/` 中的 README、PLAN、GUIDE、PILOT |
| 当前结果和复核表 | `output/README.md` 与 `output/REVIEW.md`，后者用 `python3 tools/review_baseline.py --write` 生成 |
| 2021 年诊断、正式测试预审 | `output/report/diagnosis/README.md`、`docs/PREFLIGHT.md` |
| 开发期实验记录 | `output/report/study/README.md`，仅含汇总及复核链接 |
| 排名、费用与缺失情景 | `output/tables/` 中的 paired、monthly_ic、portfolios |
| 协作规范和历史交互报告 | `CONTRIBUTING.md` 与 `portal/validation.html`。后者已冻结，整段选参仅供对照 |

提交前执行 `python3 tools/check.py`。使用普通 Markdown，核对所有公开字段和链接。只发布 `_site/` 中两个文件，不能整目录发布仓库、数据或输出。禁止上传成员信息、逐股数据、私有记录或令牌。保留已有地址，如 `#plan`、`#tasks/D05` 和 `#results`。

- 合并前检查全页导航、按模块与状态筛选、跨页定位、核读框、搜索、图表及费率切换，确认手机无横向溢出。公开内容 PR 需人工核对，正则检查不能覆盖所有敏感信息。
- Research workspace 在 PR 上构建预览，main 推送后自动部署。Research checks 在相关 PR 或手动运行时检查测试样本和公开结果。两者均不训练模型。
