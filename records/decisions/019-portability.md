# 019　2026-12-29 Windows 可移植性修复与报告材料补强

Windows（非 UTF-8 系统区域、`core.autocrlf=true`）上，未声明编码的文本读取会抛 `UnicodeDecodeError`，且 CRLF 检出会使 [freeze.json](../../output/report/forward/freeze.json) 记录的字节哈希失配。本决定在合并 PR #7 时按顺序编号为 `019`（承接 [017 稳健性复核](017-robustness.md) 与 [018 结论审计](018-conclusion-audit.md)），修复跨平台可移植性并补齐报告口径，**不改变任何研究结论、模型参数或 015 冻结哈希**。

## 一、变更内容

1. **非冻结脚本显式声明 UTF-8**：为 `tools/`（冻结运行入口 `tools/forward/run.py` 除外）、`portal/` 与 `tests/` 中全部文本读写补 `encoding="utf-8"`。在 Linux/macOS 下无行为变化，在 Windows 下 `tools/check.py`、`tools/check_results.py` 与 `portal/build.py` 无需设置 `PYTHONUTF8` 即可直接通过。
2. **统一 LF 行尾 [.gitattributes](../../.gitattributes)**：为全部文本源码、文档、配置与汇总 CSV 显式指定 `text eol=lf`，避免 Windows 检出 CRLF 导致 `freeze.json` 校验失败。
3. **跨平台 CI 矩阵 [.github/workflows/checks.yml](../../.github/workflows/checks.yml)**：增加 `windows-latest`，先在无 `PYTHONUTF8` 条件下运行 `tools/check.py`、`tools/check_results.py` 与 `portal/build.py`，再在 `PYTHONUTF8=1` 下运行 `pytest`。
4. **排序指标复算与口径补强**：新增 [tools/report_ranking.py](../../tools/report_ranking.py) 从公开逐月表复算 [留出期排序统计](../../output/report/forward/holdout/ranking_stats.csv) 与 [开发期排序统计](../../output/report/forward/development/ranking_stats.csv)（含 ICIR、正值月数与分年 IC）；同步修正 `README.md`、`output/presentation/README.md`、`output/REVIEW.md`、`output/report/forward/README.md`、`output/report/forward/diagnostics/README.md` 与 `output/report/models/README.md` 中的口径说明。

## 二、为什么保持 `015` 冻结代码与 `freeze.json` 逐字节不变

PR #7 原方案曾修改 7 个已冻结 `Code/*.py` 文件、`tools/forward/run.py` 及 `output/report/forward/freeze.json`。合入时有意回退了这 9 个冻结文件的改动：

- **严格守住 015 不可变冻结边界**：[output/report/forward/freeze.json](../../output/report/forward/freeze.json) 的 154 项输入 SHA-256 及文件自身哈希（`3e662539...`）保持与 `015` 冻结运行及本地 `runs/baseline`、`Code.verify baseline` 完全一致，避免覆盖或改写既有运行记录。
- **同步规避原提交中的两处缺陷**：原 PR #7 对 `tools/forward/run.py` 误将 `encoding="utf-8"` 传入 `json.dumps()`（Python 3 下运行会抛 `TypeError`），且漏改了 `freeze.json` 中 `tools/forward/run.py` 的对应条目。
- **Windows 使用分工明确**：日常核对文档、汇总与展示构建（`tools/check.py`、`tools/check_results.py`、`portal/build.py`）已原生支持 Windows 无环境变量运行；运行涉及冻结 `Code/` 的 `pytest` 或研究脚本时，在非 UTF-8 区域 Windows 上按 [Code/README.md](../../Code/README.md) 设置 `PYTHONUTF8=1` 即可。

## 三、验收

- [x] `python3 tools/check.py --history` 与 `python3 tools/check_results.py` 通过
- [x] `python3 portal/build.py` 通过（`015` `freeze.json` 全部哈希原样通过）
- [x] `tools/report_ranking.py` 复算结果与 `holdout/ranking_stats.csv`、`development/ranking_stats.csv` 逐字节一致
- [x] 全量 `pytest` 通过（含 016/017/018 测试）
- [ ] 组员复核（待）
