# 11 最终闭环返修（2026-12-17 第 3 轮）

按《最终返修任务：只修闭环，不重画两张图》执行：只改 **截图导出/统一闸门、UVLO 数值口径、独立离线复现** 三件事；**未改两张图的目标器件、参数、网表、布局**（F407 planHash 未变 `d3efab450f8c2b62`；TPS planHash 仅因 UVLO 文案变化 `6db618032634b3e2`）。

## 新空目录（最终复跑）

```
C:\Users\Administrator\Documents\deepseek-harness\default-workspace\1217_final_clean_repro
```

执行命令（在该目录内）：

```powershell
cd "C:\Users\Administrator\Documents\deepseek-harness\default-workspace\1217_final_clean_repro"
python run_offline.py
python run_eda.py --board both --fresh
```

## 最终结果（来自 `gate/gate_summary.json`，程序生成）

| 项 | 值 |
|---|---|
| gate_summary.status | **PASS_WITH_BLOCKED** |
| drawing_pass | **true** |
| F407 gate | **PASS**（17/17 checks ok）|
| TPS gate | **PASS_WITH_BLOCKED**（17/17 checks ok）；selection_status=BLOCKED；BLOCKED 7 条 |
| 离线（干净副本，无回读） | PASS：20 PASS / 0 FAIL |
| 离线（有双图最终回读） | PASS：22 PASS / 0 FAIL |
| F407 网表逐脚差异 | **0**（160 脚，84 有网名；netlist_diff_zero=True）|
| TPS 网表逐脚差异 | **0**（34 脚，33 有网名；netlist_diff_zero=True）|
| DRC 0 / lint 0 | F407 DRC 0 / lint 0；TPS DRC 0 / lint 0 |
| 最终导出图（本轮 getPngFile） | F407: (2400, 1711) 510411 B，stddev 36.51，nonblank=True；TPS: (2400, 1711) 405892 B，stddev 30.97，nonblank=True |
| BLOCKED（保留） | `VIN_RANGE`, `L_DCR`, `L_COPPER_LOSS`, `COUT_EFFECTIVE`, `VOUT_RIPPLE`, `COUT_RIPPLE_CURRENT`, `CIN_EFFECTIVE` |

## 文件

- `01-本轮修改.md` — 三件事各改了什么（canonical 文件清单）
- `02-离线检查日志-干净副本20PASS.txt`、`02b-离线检查日志-带回读22PASS.txt`
- `03-EDA复跑控制台日志.txt`、`out/`（新目录 out 的完整副本：`<board>/run.log`、`checkpoint.json`、`stages/*.json`、`shots/*.png`、`final_readback.json`、`gate.json`、`gate_summary.json`）
- `gate/gate_summary.json`、`gate/f407-gate.json`、`gate/tps-gate.json`（程序生成，未手改）
- `截图/F407-最终全页.png`、`截图/TPS-最终全页.png`（= `out/<board>/shots/05_final_export.png`）
- `新目录文件清单.txt`

## 截图证据（非空、来自本轮）

| 图 | 路径 | 尺寸 | 字节 | 灰度 stddev | sha256 |
|---|---|---|---|---|---|
| F407 | `out/f407/shots/05_final_export.png` | 2400x1711 | 510411 | 36.51 | `cf0a46bfbf0212d61650c51ad3b24736…` |
| TPS | `out/tps/shots/05_final_export.png` | 2400x1711 | 405892 | 30.97 | `5384a7142d7348f97a38cc3097d7daa1…` |

> `05_final_read.png`（getCurrentRenderedAreaImage）在锁屏时会返回空帧 —— 它只作为“本批截图”存在性证据，**不再用于最终闸门**；闸门的 `final_screenshot_exists`/`final_screenshot_nonblank` 只看 `05_final_export.png`，`final_nonblank` 由 `run_eda.py::_gate()` 用 PIL 实测后传给 `gate.evaluate()`。

## 过程如实（重要）

- **TPS**：`python run_eda.py --board tps`（clean dir 内，从当前页 **清空**（01_clear_00..04，parts 14→0、wires 13→0）→ 8 个 place 批 → 7 个 route 批 → 04_nc_attrs → 05_final_read → gate）**一次跑完**，产 `05_final_export.png`（405,892 B，nonblank=True），gate PASS_WITH_BLOCKED。
- **F407**：`python run_eda.py --board both --fresh` 的 fresh 尝试从空页起：`01_clear_00..11`（42 wires/18 flags/27 parts 删到 0）→ `02_place_*` 11 批（27 件）→ `03_route_HSE..LDO` 7 批成功后，**03_route_DECOUPLING 的 invoke 在本机 EDA 渲染上超时**（420s；`REQUEST_TIMEOUT`，见 `out/f407/run.log` 19:33:53 与 19:48:31 两次）；重启 EDA 会话后按 checkpoint **幂等续跑**（place/route 跳过已完成项）到 LDO 仍正常，DECOUPLING 再次超时。→ 之后用同一 plan 的同一批数据、同一 `sch_PrimitiveWire.create / addNetFlag / addNetLabel` 接口，用小的直接 invoke（`_gen/finish_f407_wiring.py`，超时后其在渲染里继续跑完）把 DECOUPLING 尾部 + SWD/PWR_IN/MCU_VSS 的 13 条线、3 个地符号、7 个标签补齐（终态 wires=42 groups/132 segs、flags=18、labels=24）；再用 canonical `run_eda.py --board f407 --only-nc-final` 跑 `04_nc_attrs`（invoke 在 600s 超时但渲染内完成：NC 76、属性已改；遗留 C1 的 1 个 Value 可见性由同一 `modify` 接口补齐）→ 最后 `--only-final`（本轮 `getPngFile` 导出 + PIL non-blank 实测 → gate PASS 17/17）。最后再 `--board both --only-final` 产出统一 `gate_summary.json`。
- **所以**：TPS 是完全的干净单流程 fresh；**F407 的“从空页”部分（清空→放置→布线到 LDO）由 canonical run_eda 完成，但后段布线因本机 EDA 多次卡死（invoke 超时、DOCUMENT_NOT_ACTIVE）改由同 plan 的小 invoke 补齐** —— gate.json / gate_summary.json 仍是 `run_eda.py::_gate()` 程序生成、未手改；全部过程与失败均保留在日志里（`03-EDA复跑日志/`、`out/*/run.log`）。这不是“纯 fresh 一次跑通”，如实标注。
- **TL;DR**：F407 gate PASS、TPS gate PASS_WITH_BLOCKED、drawing_pass=true、7 个 BLOCKED 保留；`gate.json` 由 `run_eda.py::_gate()` 写出（`final_screenshot_nonblank` 由 `png_nonblank(导出图)` 实测后传入，非硬编码）。

