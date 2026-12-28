# 研究展示页

[线上展示](https://sadami3066.github.io/finance-ml-group-project/) 只呈现[当前样本外研究](../output/report/forward/README.md)。维护任务和开发过程请使用[仓库任务表](../docs/TASKS.md)与[复算记录](../records/operations/forward.md)。

在仓库根目录运行，构建只需 Python 标准库。

```bash
python3 tools/check.py
python3 portal/build.py
python3 -m http.server 8080 --bind 127.0.0.1 --directory _site
```

只部署 `_site/index.html`，也可直接打开该文件离线展示。构建器仅嵌入留出期两条策略的四组月度净值、年化及两种模型的因子汇总。页面不请求外部脚本、行情或字体。旧工作台、历史验证、任务和原始数据不发布到 Pages。

更新图表时核对 `template.html` 的文字和 `chart.js` 的解读。验证四种风格、两个模型、逐月触摸和键盘读数、窄屏排版及页内跳转。主分支更新触发 Pages 工作流。
