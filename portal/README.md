# 维护研究工作台

在仓库根目录用独立的临时环境构建。只需要 Python 3.12 和 Markdown 3.8.2，无需原始数据或模型环境。

```bash
python3 -m venv .venv-site
.venv-site/bin/python -m pip install Markdown==3.8.2
.venv-site/bin/python portal/build.py
.venv-site/bin/python -m http.server 8080 --bind 127.0.0.1 --directory _site
```

打开 http://127.0.0.1:8080/ 。只把生成目录作为服务根目录。离线阅读请把 index.html 和 validation.html 放在同一文件夹。

- 只在 research/tasks.json 更新卡片，字段及依赖由 research/registry.py 校验。执行 python3 research/registry.py --write 刷新仓库清单。成员姓名、Issue 内容、私有链接参数和联系方式均不要写入公开任务。
- 概念手册从 guide.md 生成。协作规范、总纲、V1 实证解读、V2 实验方法和结果分别读取 CONTRIBUTING.md、RESEARCH_PLAN.md、docs/PILOT.md、docs/V2.md、docs/FINDINGS.md。只在这些文档写可公开的内容。使用普通 Markdown 和 HTTPS 链接，避免嵌入 HTML。
- 首页折线图和费用表只读取 output/report/v2/runs/dev2main01 下 paired、monthly_ic、portfolios 的指定数值。基线复核表由 tools/review_baseline.py 从原汇总生成。交互报告来自 output/presentation/v1，不能把 final 或全部 output 目录上传。替换报告前需审查内容并同步修改哈希。禁止将 data、runs、仓库根目录或整个 docs 作为发布路径。
- 合并前检查全页导航、按模块与状态筛选、跨页定位、核读框、搜索、图表及费率切换，确认手机无横向溢出。公开内容 PR 需人工核对，正则检查不能覆盖所有敏感信息。
- Research workspace 在 PR 上构建预览，main 推送后自动部署。Research checks 只在涉及实验代码的 PR 或手动运行时检查合成样本，均不训练模型。
