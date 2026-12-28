# 研究展示页

[研究首页](https://sadami3066.github.io/finance-ml-group-project/) 按 016 收口方案从三因子主检验（P1–P4）进入[当前研究结果](../output/report/forward/README.md)与[事后金融诊断](../output/report/forward/diagnostics/README.md)，覆盖七因子风格对照、市值加权、三因子 Alpha 与 P2 非线性机制。原 015 十一因子外部日线扩展与 LambdaMART 归档留存于研究仓库。数据与代码页用于查证和复算。

在仓库根目录运行，构建只需 Python 标准库。

```bash
python3 tools/check.py
python3 portal/build.py
python3 -m http.server 8080 --bind 127.0.0.1 --directory _site
```

打开 `http://127.0.0.1:8080/`，也可将 `_site` 中八个 HTML 文件一起复制，离线打开 `index.html`。脚本、样式和展示数据均已内嵌。原始附件、逐股数据与日志不发布。

## 内容与复核

- `template.html` 和 `chart.js` 定义首页，`plot.html` 和 `plot.js` 由首页和风格页共用。各章节正文及交互放在 `pages/` 内。
- `chapters.py` 指定可发布的页面、表名、函数和版本。构建时检查 `schema.json` 的列定义和[冻结清单](../output/report/forward/freeze.json)中的函数所在文件哈希。新增公开内容时需核对来源、列和页面解读。
- 数据页用 `tables.html#holdout/differences` 形式定位表格，支持字段筛选和 CSV 下载。代码页用 `code.html#rank_ic` 形式定位函数。全流程数据条件见[复算记录](../records/operations/forward.md)。
- 用 `python3 -m pytest -q tests/test_showcase.py` 核对页面、链接、汇总与发布范围。发布前在手机和桌面检查目录、四种主比较、逐月读数、模型和风格切换、表格下载、代码定位。主分支更新触发 Pages 工作流。
