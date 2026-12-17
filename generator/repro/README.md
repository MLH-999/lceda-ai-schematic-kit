# 原理图生成器 · 执行器 v3（canonical，模型无关）

本目录自包含：**计划 + 输入/计算 + 只读检查器 + 离线检查 + 分批 EDA 执行器 + 统一闸门**。
**不依赖任何 LLM / 在线 API**；`run_offline.py` 与 `run_eda.py` 是仅有的两个入口，纯 Python3 + Pillow（+ 本机 lceda-pro CLI）。

> 由第 3 轮 canonical（executor v2）定点改造，执行器语义版本 **`EXECUTOR_VERSION = "3.0.0"`**。
> 计划（plans/）、目标网表、坐标、导线、地符号、标签、NC 均未改变（F407 planHash `d3efab45…`，TPS `6db61803…`）。
> TPS 选型 7 项 BLOCKED 保留（VIN_RANGE / L_DCR / L_COPPER_LOSS / COUT_EFFECTIVE / VOUT_RIPPLE / COUT_RIPPLE_CURRENT / CIN_EFFECTIVE）。

## 两个入口

```powershell
cd <this dir>

python run_offline.py
#  干净副本（无回读）：20 PASS / 0 FAIL → out/offline_result.json
#  已有双图最终回读（run_eda 跑过之后）：22 PASS / 0 FAIL（多 2 条 readback gate）
#  --out <dir> 自动创建；结果写 <dir>/offline_result.json

python run_eda.py --board both --fresh
#  --fresh：建立新 run/checkpoint（清空旧 shots/stages/final_readback/gate.json），清空授权页 → 分批重建 → 回读 → gate
#  退出码 0 仅当 drawing_pass（PASS 或 PASS_WITH_BLOCKED）
#  → <out>/<board>/checkpoint.json, run.log, stages/, shots/, final_readback.json, gate.json, perf.json
#  → <out>/gate_summary.json
```

其它用法：

```powershell
python run_eda.py --board both              # 续跑：已完成阶段直接 SKIP（0 次 invoke）；状态对不上 → STATE_CONFLICT 停手（不自动清空）
python run_eda.py --board both --only-final # 只重做最终回读 + gate（不跳过状态校验：仅用于已完成的图）
python run_eda.py --session <id> --out D:\x\out --timeout 180
```

`config.json`：`cli`（lceda-pro.exe 绝对路径）、`sessionId`（默认会话；可 `--session` / 环境变量 `LCEDA_SESSION` 覆盖）、`timeoutSec`（默认 180）、
`batchLimits`（见下）、`outDir`。**EDA 会话要先活着**：`lceda-pro session list` 中 `status=alive`；否则退出码 2 / `EDA_UNAVAILABLE`。
（`--only-final` 不改变"计算 `final_nonblank`"的规则：仍用本轮 `getPngFile` 导出图实测。）

## 执行器 v3 的 5 个机制

### 1. 检查点真正跳过已完成阶段（`checkpoint.json`）

每个阶段记录：`planHash`、`executorVersion`(3.0.0)、`stageId`、`status`、**状态指纹 `fp`**（parts+坐标+旋转 / 地符号锚点 / 每段导线 net+坐标 / 标签锚点 的 fnv 哈希）、`elapsed`、`shot`/`export` 路径、`at`、必要警告（`kind`/`created`/`skipped`/`counts` 等）。
`checkpoint.json` 另含 `order`（完成顺序）、`cleared`/`clearedFp`、`runId`、`attempts`、`inFlight`、`partial`、`assumedDone`、`finalExport`、`gateStatus`。**每阶段完成后立即原子写**（tmp + `os.replace`）。

续跑（不带 `--fresh`）：

- `00_open` 先只读拿实际 `fp`，与 checkpoint 比对：
  - 等于某已完成阶段的 `fp` → 保留其前缀；其后记录全部作废并从下一阶段继续（**状态落后于检查点 → 回到安全未完成阶段**）；
  - 等于最后记录 → 正常续跑；已完成且 `fp` 仍一致 → **直接 SKIP，不发任何 EDA invoke**（`SKIP ... 0 EDA invoke`）；
  - 等于 `partial.fp`（上一轮某阶段写完但批检失败）→ 从该阶段重跑（幂等）；
  - `inFlight` 阶段存在且实际 `fp` 不在记录中（被 kill 打断）→ 从该 inFlight 阶段重跑（幂等），其之前的阶段记 `assumedDone`（不重跑）；
  - `cleared=false` → 清空阶段被中断 → 继续做幂等清空；
  - 其它任何不一致 → **`STATE_CONFLICT`**：只做了 `00_open` 只读探测，不写、不清空，写 `error.json`，非零退出。
  - checkpoint 的 `planHash`/`executorVersion` 不同 → 视为新 epoch：清空并全量重跑（不会误跳过）。
  - 没有任何 checkpoint 又没 `--fresh` → `STATE_CONFLICT`（不自动清空）。
- `--fresh` 建立新 run：清空 `shots/`、`stages/`，删除旧 `final_readback.json`/`gate.json`/`perf.json`/`error.json`，`attempts` 从 0 开始，**不混入旧 run 的截图/完成状态**。

### 2. 普通批次不关/不开文档；只在三个节点做完整持久化

- **普通批次**：写入 → `sch_Document.save()` → `waitForAllDocsConsistent()` → 回读（当前活动页）→ 网表检查 → DRC/lint → 截图 → checkpoint → 下一批。**不关、不开**。
- **完整 close/reopen**：① `01_clear_finalize`；② `05_final_read`；③ 读取失败时的有限恢复。
- 恢复：`openPage()` 内部自带兜底（`getAll` 失败 → 重开图页再等一次）；单个阶段最多恢复一次；超时另有协议（见 §5）。同一阶段连续无进展 → 停止并 `BLOCKED`。

### 3. 子批拆分（`batchLimits`，可配置）

| 项 | 默认 | 说明 |
|---|---|---|
| `routeWires` | **4** | 每次 route invoke 最多 4 条计划导线 |
| `routeFlags` | **2** | 每次最多 2 个地符号 |
| `routeLabels` | **2** | 每次最多 2 个 `addNetLabel` |
| `ncPins` | **16** | 每次 `setNoConnect` 最多 16 个引脚 |
| `attrParts` | **8** | 每次属性归一化最多 8 个器件 |
| `clearWires` / `clearParts` | 64 / 64 | 清空批：用批量数组 `delete(ids[])`（一次调用删 ≤64 线 / ≤64 件；实测 42 线+45 件 ≈ 0.14s），整页清空只需 1 批 + finalize |

子批 id：`03_route_<block>_<idx>_w|f|l`、`03_check_<block>`（块级只读检查）、`04_nc_<idx>`、`04_attr_<idx>`、`05_final_read`。
按 plan 原顺序（块顺序不变、块内 wires→flags→labels）切分；**不改变 plan 的电气内容/归属/依赖顺序**（`test_subbatch_split` 自动断言：拆分前后 parts/wires/flags/labels/NC/属性覆盖与坐标逐项一致，批 ≤ limits）。
每个子批只回读/检查受影响范围；**功能块结束时** `03_check_<block>` 做块级网表+DRC/lint 检查；**最终** `05_final_read` 做全量 NC/属性/网表/DRC/lint/文字/截图/导出检查（`gate.evaluate` 全量 pin 数 160 / 34、NC 列表、属性逐件）。

### 4. 中间态白名单（只有“未完成的图”允许；最终闸门无白名单）

| 规则 | 适用 | 原因 |
|---|---|---|
| `CHECKFLOATPIN` | 全部中间阶段 | 引脚尚未全部连接 / NC 未打 |
| `SHOWDANDLING` / `SHOWFLOATING` | 全部中间阶段 | 子批增量布线中网络尚未接满 |
| `ATTRMATCHCODE` | 全部中间阶段 | `Name=Value` 在 `04_attr_*` 才归一 |
| `TXT-SYM` | 全部中间阶段 | 属性归一前默认 Name/Value 文字可能压符号（如 D1 的 `KT-0603R`） |
| `WIRE-DANGLE` / `ORPHAN-WIRE` | **仅** route 子批 | 导线端点要等地符号/下一子批才接上（同块后面 flags/labels 才建） |

不在表内的（`ONENETNAME`、`OVERLAPPING`、`LBL-*`、`SYM-*`、`FLAG-WIRE` …）→ 该阶段 `DRC_LINT_FAIL` / `NETLIST_DIFF` 立即停手。
块级检查只用“非 route-only”的那部分表；最终 `gate` 要求 DRC 0 / lint 0。

### 5. 超时恢复协议（`REQUEST_TIMEOUT` / `UNKNOWN_OR_STILL_RUNNING`）

1. 不立即发新写命令；等待有界时间（6s、12s…）后做 **只读 `00_open`** 状态探测；
2. 与上次记录的 `fp` 比较：变了 → 有进展（`no_progress=0`）→ 重发同一幂等阶段（已完成的子项会被 skip）→ 最多 8 次“有进展的超时”；
   没变 → `no_progress+=1`；**连续 2 次无进展** → `EDA_TIMEOUT_NO_PROGRESS`，`error.json` 结构化记录（含 stage、fp、日志）→ 退出码 1；
3. 超时绝不记为成功（checkpoint 不写该 stage 的 done）；`partial` 记录已经产生的 `fp` 以便下次续跑；
4. `EDA_UNAVAILABLE`（会话死/无 JSON）→ 退出码 2；`STATE_CONFLICT` → 退出码 1。

## 目录

```
plans/f407.json, plans/tps.json       canonical 计划（parts/wires/flags/labels/targetNetlist/nc/pins/bodies/pinRot/batches/meta.planHash）
plans/*.sha256                        planHash（去 meta 后 sha256）
inputs/TPS62933F-calculations.json    TPS 计算（28 条 + derivedFacts.UVLO=8.52/7.51 V）
inputs/docs/                          TPS 文档 + TI 手册 PDF（tps62933f.pdf）
checker/index.js                      只读检查器 v9.16.1（只修过 line 多段解析 bug；无写接口）
lib/jsgen.py                          各阶段 invoke 的 JS（prelude/stateFp/子批 stage；不关/不开普通批）
lib/eda.py                            lceda-pro invoke 封装（拼 checker、JSON raw_decode、EdaError.code）
lib/offline.py                        几何、连通性仿真、计划一致性
lib/textaudit.py                      snapshot() 文字包围盒重叠审计
lib/gate.py                           统一最终闸门（PASS / PASS_WITH_BLOCKED / FAIL）
run_offline.py, run_eda.py, config.json
out/                                  运行输出（自动创建）
```

## 统一最终闸门（`lib/gate.py` → `out/<board>/gate.json`）

`drawing_gate_pass` = 全部 `checks[].ok`：
`plan_hash_matches_build_input`、`parts_count`、`parts_coords_rot_match_plan`、`flags_count`、`flags_anchors_match_plan`、`labels_match_plan`、
`wires_cover_plan`、`wire_total_length_match`、`nc_list_matches_plan`、`attrs_name_eq_value_hidden_value_shown`、`netlist_diff_zero`、
`drc_zero`、`lint_zero`、`text_bbox_overlap_zero`、`final_screenshot_exists`、`final_screenshot_nonblank`、`batch_screenshots_exist`。

- 最终图 = **本轮** `05_final_read` 里 `eda.sch_ManufactureData.getPngFile('final.png',{width:2400})` 的导出 → `out/<board>/shots/05_final_export.png`；
  `run_eda.py::_gate()` 用 PIL 实测 `png_nonblank()`（灰度 stddev>3 且宽≥1200；缺图/不可读/无 Pillow → False）并作为 `final_nonblank` 传给 `gate.evaluate()`；空帧 → FAIL + 退出码 1。`gate.json` 记录 `finalExport`/`finalNonblank`。
- gate.json 只由 `run_eda.py::_gate()` 写出；没有手改/没有硬编码 True。
- TPS：`selection_status=BLOCKED`（7 条）→ `status=PASS_WITH_BLOCKED`，不得宣称“电源选型全部通过”。

## 运行环境

- Windows + Python 3.11（任意 python3，如 `python` / `py -3`）+ **Pillow**
- 立创EDA 专业版 4.1.128 已启动且有活着的 `lceda-pro` 会话（`lceda-pro session list` → alive）
- 那个会话里**不需要**预装扩展：只读检查器 `checker/index.js` 由 `lib/eda.py` 在每次 invoke 前拼进代码（`edaEsbuildExportName.lintJSON()/snapshot()`）
- 会话状态漂移（`DOCUMENT_NOT_ACTIVE`、越来越慢）时：`lceda-pro session close <id> --destroy` → `lceda-pro open` 拿新 sessionId → 写 `config.json` 或 `--session`，再 `run_eda.py --board ...` 续跑即可（状态/检查点都在磁盘上）。
