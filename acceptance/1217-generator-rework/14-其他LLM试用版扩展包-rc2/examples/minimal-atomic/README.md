# examples/minimal-atomic — 最小原子任务示例（离线 / mock only）

`plan.json`：3 个器件、2 个功能块、6 个引脚、2 条导线、2 个地符号、4 个网标、0 个 NC。
（与 `canonical/plan.example.json` 相同；同内容副本在 `canonical/examples/minimal-atomic/plan.json`。）

| 器件 | 值 | 引脚 → 目标网 |
|---|---|---|
| J1 | 2P 输入端子 | 1→VIN（标签）, 2→GND（导线到地符号） |
| C1 | 100nF | 1→VIN（标签）, 2→GND（导线到地符号） |
| R1 | 10k | 1→VIN（标签）, 2→SIG（标签） |

- 功能块：`POWER`（J1, C1）、`SIG`（R1）
- `blocked`：1 条 `EXAMPLE_LCSC_UNVERIFIED`（示例 LCSC 编号为占位、未核实）→ 执行时 gate 为 **PASS_WITH_BLOCKED**，演示“不许猜”的 BLOCKED 语义。
- `projectUuid` / `pageUuid` 是占位 UUID（`00000000-…`）：**不能直接真机执行**，真实使用必须换成用户授权空白页的真实 UUID 并 `plan_tool.py hash --write`。

## 执行器会把它拆成 3 个原子任务（`03_atom_POWER_00` = J1，`03_atom_POWER_01` = C1，`03_atom_SIG_00` = R1）

每个两脚器件的原子 = **两侧**连续完成 → 一次本地检查 → 一个检查点。以 C1 为例：

```
03_atom_POWER_01/s0  写 side1：标签 VIN@C1.1            (l1)
03_atom_POWER_01/s1  写 side2：导线 C1.2→GND rail + 地符号  (w1, f1)
03_atom_POWER_01/chk 一次只读回读 + 本地检查（网表/连通性/几何）  ← 无全量 DRC
03_atom_POWER_01     记录唯一检查点（sides=2, writes=2）
03_blockdrc_POWER    该功能块完成 → 1 次全量 DRC/lint
```

## 运行（不需要 EDA）

```powershell
cd canonical
python run_offline.py --plan plan.example.json --out out_example
#  5 PASS / 0 FAIL: schema+fields / geometry / connectivity simulation / planHash / atomic coverage

python tests/test_executor.py
#  用 FakeEda 把本示例从空页跑完整流程（mock，不连 EDA）：gate PASS_WITH_BLOCKED
```

真机执行（**先换真实 UUID + 用户确认 + --allow-clear**）：

```powershell
python plan_tool.py validate --plan ..\examples\minimal-atomic\plan.json
python run_eda.py --plan ..\examples\minimal-atomic\plan.json --session <id> --out ..\out-minimal --fresh --allow-clear
```
