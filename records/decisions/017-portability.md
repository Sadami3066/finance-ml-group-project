# 017　2026-12-28 Windows 可移植性修复与冻结哈希更新

Windows（GBK 区域、`core.autocrlf=true`）上，仓库自带的核对链路整体崩溃：`tools/check.py`、`pytest` 与 `portal/build.py` 均因未声明编码的文本读取抛 `UnicodeDecodeError`，且 CRLF 检出使 [freeze.json](../../output/report/forward/freeze.json) 记录的文件哈希全部失配。本决定修复可移植性，不改变任何研究口径或数值结果。

## 一、变更内容

1. **显式声明 UTF-8**：`tools/`、`portal/`、`tests/` 与 `Code/` 中全部文本读取/写入（`read_text`、`write_text`、`open`）补 `encoding="utf-8"`。在 Linux/macOS（UTF-8 默认区域）下这些参数为无操作，在 Windows 下由崩溃变为正常。
2. **新增 [.gitattributes](../../.gitattributes)**：文本文件统一 `eol=lf`，任何平台检出均与冻结哈希的计算基线（LF）一致。
3. **更新 `freeze.json`**：仅对本次实际改动过的 7 个 `Code/` 文件重算 SHA-256（见下表），其余 147 项输入哈希不变。旧值在下表留档可查，`015`/`016` 的原始冻结证据按 Git 历史保留。

## 二、冻结哈希变更对照（旧 → 新）

| 文件 | 旧 SHA-256 | 新 SHA-256 |
| --- | --- | --- |
| Code/evaluate.py | abfb61cf064e12e53295965a843683a81b8e251b458fd3e7df359fc6927151fe | 0b1018a4155ef39e64bc0bd099829d5b86ae7389fc260a3b9fafdd418f11cc84 |
| Code/forward_fit.py | b15ea5660d72b8ebb0b3ce28e43a0f0fbebf31d4b8dc8a6973f8f7ab01ae747b | 2d773eb1eeffc823811e2dd2d786f071669391f015770cde3b94bb29925e6b0d |
| Code/models.py | a213ed9c4027e11d9d1de9dc098e064d7764da5dd7ed82250ad3c97009725601 | a81781fd82559ad86fc6df434d570da027add1e9fa4155410b39c8c3bf86aa39 |
| Code/report.py | 763606d3f79e8d85c9e40cd9335883ddf3cd46c1dc01805b7533f327ef2516db | af1ac5b42d0e0458d3392b1e8562f2738646ac4a28e4bef994bb5bb9eb46cb7e |
| Code/sources.py | 51eecb57f21dcc92110bd5028271d7bb3a17b9790b8f9885852395c83184aded | 407c158b4c5dee7dfbb452ee7c8dd2c55cc8791b0a873589ca19405252180f2a |
| Code/train.py | b31052d6fa2322219d5f1e07a4b9dfeab8d71a12b06d349c4b27cf3d69e52305 | e7ab321f4f537b584e0dc9897b17f531fc1995b6ac9bb5c2c8e25abff64de9a6 |
| Code/verify.py | eb1b8c1f16b3e98fb7f409943e8996158f23f6b96aa6315d1960e8546a098eaa | e361745a9f097132e32f8dd72b1b898e2bc537da90f5f4317f9d1bb4f66ba7f9 |

七个文件的变化均为补 `encoding="utf-8"` 参数，无任何计算逻辑、特征口径、参数或输出变化。

## 三、为什么不算破坏冻结

- 冻结的目的是锁定产生留出期结果的**计算逻辑与输入**。本次对 `Code/` 的修改全部是文件 I/O 编码声明，不改一行计算；在冻结运行所在的 Linux 环境下执行结果逐字节不变（同输入、同参数、同输出）。
- 校验口径不变：`portal/build.py` 与 `tools/check_forward` 仍按 `freeze.json` 拒绝任何逻辑改动。
- 若有成员不同意更新，可 revert 本提交：`.gitattributes` 与 `tools/`/`portal/`/`tests/` 的修复独立生效，`Code/` 侧则需以 `PYTHONUTF8=1` 运行（见 [Code/README.md](../../Code/README.md)）。

## 四、验收

- [x] 无 `PYTHONUTF8` 环境下 `python tools/check.py` 通过
- [x] 无 `PYTHONUTF8` 环境下 `python -m pytest -q` 全绿（91 项）
- [x] `python portal/build.py` 通过（冻结哈希校验通过）
- [ ] 组员复核（待）
