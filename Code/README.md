# 如何复现

当前研究从[样本外复算流程](../records/operations/forward.md)进入。本页保留基础环境和上游数据准备。

所有命令在仓库根目录执行。原基线来自 `dev2main01`，沿用 `dev2fit01/base` 的预测。**仅复核已发布数字，执行第一节即可。** 后两节使用本地数据，不读取正式测试表现。

**后续研究先按[年报修正步骤](../records/operations/provenance.md)重训。** 以下命令用于复现原始比较，其中 24 行 ROE 含后续更正值。修正输入和输出与原始文件分开保存。

[提升树回归与排序扩展的复现步骤](../records/operations/models.md)单独安装 LightGBM，沿用修正后的开发面板。

## 1. 复核公开结果

`python3 tools/check.py` 只用标准库，核对入口、任务、基线复核表和 README 数值。进一步复算年度选参、收益和换手需要研究依赖，参考环境为 Python 3.12.14。以下示例使用 uv，也可用 `python3 -m venv .venv` 和 `.venv/bin/python -m pip install -r requirements.txt`。

Windows 下把 `.venv/bin/python` 换成 `.venv\Scripts\python.exe`。仓库按 [.gitattributes](../.gitattributes) 固定 LF 行尾以保持 `freeze.json` 字节哈希一致；全部非冻结脚本（`tools/check.py`、`tools/check_results.py`、`portal/build.py` 等）已显式声明 UTF-8，在 Windows 下无需 `PYTHONUTF8` 即可直接运行。为保持 `015` 冻结哈希逐字节不变，`Code/` 与 `tools/forward/run.py` 未做编码改动（见[019 可移植性决定](../records/decisions/019-portability.md)），在非 UTF-8 区域的 Windows 上运行 `pytest` 或 `Code.*` 仍需设置 `PYTHONUTF8=1`。

```bash
uv venv --python 3.12
uv pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python tools/check_results.py
```

已有 `.venv` 可跳过建环境。检查读取[六张汇总表](../output/tables/)，计算口径见[当前结果](../output/README.md)。正式留档按[操作记录](../records/README.md)包装命令。

### Windows PowerShell

在仓库根目录执行。`tools\check.py` 与 `tools\check_results.py` 不依赖 `PYTHONUTF8`，但运行 `pytest`（会导入保持冻结的 `Code/` 模块）在非 UTF-8 区域下需先设置 `PYTHONUTF8=1`。旧克隆若是 CRLF 检出，需要重新检出（如 `git add --renormalize` 之外的干净重检出）以通过 `freeze.json` 哈希检查。

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
$env:PYTHONUTF8 = "1"
.venv\Scripts\python -m pytest -q
.venv\Scripts\python tools\check_results.py
.venv\Scripts\python tools\check.py
```

## 2. 首次建立本地基准

数据为老师提供的 ML3、ML4 或 ML5 面板与东方财富 2013–2021 年年报。课堂数据可直接用于小组，核对[声明与文件版本](../docs/DATA_SOURCES.md)。已有同版 `data/raw` 跳过取数。已有 `runs/baseline` 可直接运行 `.venv/bin/python -m Code.verify baseline`，通过后从第 3 节继续。

以下示例用于干净目录。准备有权限的课堂 ZIP 或 `ep_ml_panel.parquet`，把文件放进被忽略的 `data/`，设置仓库相对路径，例如 `PANEL=data/course.zip`。取数命令会联网获取未缓存年报。保存原始响应和元数据，对照[历史输入指纹](https://github.com/Sadami3066/finance-ml-group-project/blob/c788cdd4bc89cf92df7720eaccf5518111dcbc98/output/report/v1/evidence/input_sha256.csv)。供应商修订可能导致无法复现同一批数据。

```bash
py=.venv/bin/python
: "${PANEL:?请先设置PANEL相对路径}"
"$py" tools/record.py --id source01 --purpose 准备输入 --input Code/sources.py --input "$PANEL" --output data/raw -- "$py" -m Code.sources --panel "$PANEL" --annual
"$py" tools/record.py --id train01 --purpose 构建共同池和候选 --input Code --input configs --input requirements.txt --input data/raw --output runs/baseline -- "$py" -m Code.train baseline --workers 6
"$py" tools/record.py --id eval01 --purpose 核算初次结果 --input runs/baseline --input Code --input configs --output runs/baseline/evaluation -- "$py" -m Code.evaluate baseline
"$py" tools/record.py --id verify01 --purpose 校验初次结果 --input runs/baseline/evaluation/checksums.json -- "$py" -m Code.verify baseline
```

这里的 `baseline` 是后续脚本读取的输入名。首次验证采用整段选参，结果仅作历史对照。想重建[初次交互报告](../records/archive/validation.html)，另运行 `.venv/bin/python -m Code.report baseline runs/baseline/report.html`，目标文件须不存在。

## 3. 重现当前逐年结果

使用 `runs/baseline/features.parquet` 和 `candidates.parquet`。特征指纹必须与 [development.yaml](../configs/development.yaml) 一致，不能放宽校验来绕过数据版本差异。[research_spec.yaml](../configs/research_spec.yaml) 是正式方案草案，开发代码只读取其中的模型、持仓、成本和比较定义；其中 `run_enabled` 仍为 false。2023–2025 留出期已按 [015 登记](../records/decisions/015-forward.md) 通过 [tools/forward](../records/operations/forward.md) 运行并冻结，不能再用本节的开发流程重新开启同一测试。

```bash
py=.venv/bin/python
"$py" tools/record.py --id fit02 --purpose 逐年选参 --input Code --input configs --input requirements.txt --input runs/baseline/features.parquet --input runs/baseline/candidates.parquet --output runs/fit02 -- "$py" -m Code.forward_fit fit02 --workers 6
"$py" tools/record.py --id eval02 --purpose 复核排名与收益 --input Code --input configs --input runs/fit02 --input runs/baseline/features.parquet --output runs/eval02 -- "$py" -m Code.forward_eval fit02 eval02
"$py" tools/record.py --id check02 --purpose 检查汇总 --input runs/eval02/aggregate --input tools/check_results.py -- "$py" tools/check_results.py runs/eval02/aggregate
diff -r output/tables runs/eval02/aggregate
```

复跑时换用新的步骤号和拟合、评价运行名，只用英文字母和数字。若需重建基准，请在独立干净目录执行，保留已有输入、失败现场和记录。逐股结果仅留本地，核实差异后再更新允许公开的汇总。

## 从哪些文件开始

| 模块 | 入口 | 产物 |
|---|---|---|
| 数据 | Code/sources.py 和 Code/panel.py | 原始文件及校验、development.parquet、features.parquet、coverage.csv |
| 选股 | Code/train.py 和 Code/models.py | 年度拟合记录、候选得分、选择结果、scores.parquet |
| 逐年选参 | Code/forward_fit.py 和 Code/forward_eval.py | 年度选择、预测、配对差和组合情景 |
| 组合 | Code/portfolio.py | 理想目标、交易、净值及成本网格 |
| 验证 | Code/evaluate.py、Code/verify.py、Code/report.py | 分月 IC、预测误差、分组收益、缺失清单和离线报告 |

初次验证目录为 `runs/baseline/`。逐股结果及原始输入仅保存在本机，Git 只保留代码、方案和汇总结果。缺失收益逐股清单见 `runs/baseline/evaluation/missing_labels.csv`，其中组合列仅列出受影响的选股策略，POOL_EW_only 表示仅涉及同池等权基准。逐年验证的持仓可能与初次验证不同，须按当次目标持仓重新关联缺失记录。未调查前不推断缺失原因。
