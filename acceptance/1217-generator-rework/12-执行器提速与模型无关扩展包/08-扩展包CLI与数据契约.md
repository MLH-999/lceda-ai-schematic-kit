# 08 扩展包 CLI 与数据契约（executor v3）

> 任何 LLM / 人工只提供 **Design Intent / plan / 器件数据**；确定性程序负责计算、检查、EDA 写入、回读、失败恢复、闸门。
> **LLM 不进逐器件/逐导线/逐 NC 执行循环**；核心脚本无 LLM API、无 API Key（`test_static_no_llm`）。

## 1. CLI

| 命令 | 作用 | 退出码 |
|---|---|---|
| `python run_offline.py [--out <dir>]` | 计划 hash、几何、连通性仿真、计划一致性、TPS 计算复算、RPS/UVLO 文档一致性断言；有回读时跑 readback gate | 0 = 全部 PASS；1 = 有 FAIL |
| `python run_eda.py --board {f407,tps,both} [--fresh] [--only-final] [--session <id>] [--out <dir>] [--timeout <s>]` | 分批 EDA 重放 + 统一 gate | 0 = `drawing_pass`（PASS / PASS_WITH_BLOCKED）；1 = FAIL；2 = `EDA_UNAVAILABLE` |
| `python tests/test_executor.py` | 不连接 EDA 的自动化测试（FakeEda 等） | 0 = 全过 |

- `--fresh`：新 run/checkpoint，清空授权页再重建；**不带 `--fresh` 的续跑从 checkpoint 恢复，若状态不符 → `STATE_CONFLICT`，不自动清空**。
- `--only-final`：只做 `05_final_read` + gate（不改变 gate 规则）。
- 环境变量：`LCEDA_SESSION` 覆盖 `config.json.sessionId`；`config.json.cli` 是 lceda-pro.exe 绝对路径；`config.json.timeoutSec`；`config.json.batchLimits`。
- 依赖：Python 3.11 + Pillow（最终图非空判定）；`lceda-pro` CLI 会话 alive；checker 无需预装（`lib/eda.py` 每次 invoke 前拼 `checker/index.js`）。

## 2. 输入：plan JSON（`plans/<board>.json`，schema `schematic-plan/1`）

```
schema, board, title, projectUuid, boardName, schematicName, pageName, pageUuid
blocks[]: {id, refs[], purpose, localNets[]}
parts[]:  {ref, lcsc, value, x, y, rot, block}
wires[]:  {net|null, pts:[x,y,...], why, batch}        # net 仅 WIRE 组首段有；分支 null
flags[]:  {x, y, batch}                                  # GND 符号锚点（rot180）
labels[]: {net, ref, pin, batch}                         # addNetLabel 打在 pin 坐标（自动 30 长引线）
targetNetlist: {"REF.PIN": "NET"|""}
nc: ["REF.PIN", ...]                                     # 必须 == targetNetlist 空网名脚
pins: {ref: {pin: [x,y]}} ; bodies: {ref: [x0,y0,x1,y1]} ; pinRot: {"REF.PIN": 0|90|180|270}
batches: {place:[{name, refs[]}], route:[{name, wires[], flags[], labels[]}]}
meta: {schema, board, planHash, generatedAt, checker, source}
```

- `meta.planHash` = 去 `meta` 后 JSON（`sort_keys=True, separators=(',',':')`）的 sha256；`plans/<board>.sha256` 同值；`run_eda.py` 启动校验，不符 → `plan_invalid`。
- **执行器不改 plan 内容**：`build_stages()` 只按 `batchLimits` 切分，逐项断言拆分前后覆盖/坐标/网络/标签/NC 一致（`test_subbatch_split`）。

## 3. 检查点（`<out>/<board>/checkpoint.json`）

```jsonc
{
 "runId": "R20261217-...", "board": "f407", "planHash": "d3ef…", "executorVersion": "3.0.0",
 "createdAt": "...", "updatedAt": "...", "status": "running|done|failed|gate_failed",
 "attempts": 0, "cleared": true, "clearedFp": "p0 f0 w0 s0 l0 h…",
 "order": ["01_clear_00", "...", "05_final_read"],          // 完成顺序
 "stages": { "<stageId>": {"status":"done","at":"...","elapsed":12.3,"fp":"p14 f7 w13 s63 l7 h…",
                            "shot":"...png","export":null,
                            "kind":"wires|flags|labels|...", "created":4,"skipped":0,"counts":{...}} },
 "inFlight": {"stage":"03_route_SW_VOUT_01_w","at":"..."},   // 进行中的阶段（正常完成后删除）
 "partial":  {"stage":"...","fp":"...","at":"..."},          // 写后批检失败时的实际 fp（下次从该阶段重跑）
 "assumedDone": ["..."],                                     // 被 kill 后 inFlight 之前的阶段（状态已在前方）
 "finalExport": "…/shots/05_final_export.png", "finalFp": "...", "gateStatus": "PASS|PASS_WITH_BLOCKED|FAIL",
 "error": {"code":"…","message":"…","stage":"…","at":"…"}
}
```

### 状态指纹 `fp`（jsgen `stateFp()`）

`fp = "p<parts> f<flags> w<wireGroups> s<segments> l<labels> h<fnv>"`，`h` = fnv1a(规范串)，规范串 =
`parts 排序 "REF@x,y,rot"` + `|` + `flags 排序 "x,y"` + `|` + 每段导线（按 `line` 每 4 元组）`"NET:x1,y1,x2,y2"`（坐标 0.1 网格）排序 + `|` + `labels 排序 "NET@x,y"`。
只反映"画出来的图元"，不含属性/NC/DRC；用于续跑对账与跳批判定。

### 续跑对账（`00_open` 后）

| 实际 `fp` 情况 | 动作 |
|---|---|
| == 某已完成阶段 fp | 保留该前缀，丢弃其后记录，从下一阶段继续 |
| == 最后阶段 fp | 已完成阶段全部 `SKIP`（0 invoke），从第一个未完成阶段继续 |
| == `partial.fp` | 从失败阶段重跑（幂等） |
| 存在 `inFlight` 且不匹配任何记录 | 从 inFlight 阶段重跑（幂等）；其前阶段进 `assumedDone` |
| `cleared=false` | 继续幂等清空 |
| 其它任何 fp | **`STATE_CONFLICT`**：只做 `00_open` 只读探测，不写、不清空；`error.json`；退出 1 |

### 错误码（`error.json` / `gate_summary.errorCodes`）

`PLAN_INVALID`（planHash 不符 / plan 内不一致）、`STATE_CONFLICT`、`EDA_UNAVAILABLE`、`EDA_TIMEOUT_NO_PROGRESS`、`NETLIST_DIFF`、`DRC_LINT_FAIL`、`EXECUTION_FAIL`、`SCREENSHOT_FAIL`。
`EDA_UNAVAILABLE` 在 `main()` 层 → 退出码 2；其余退出码 1。`gate` 失败时 `gate.json` 仍写出，`drawing_gate_pass=false`。

## 4. 阶段列表（`build_stages`）

```
01_clear_NN (≤clearWires 线 + ≤clearParts 件/次) → 01_clear_finalize (save→close→open→wait→回读 cleared + fp)
02_place_<block> (每块一批)                    → 回读每脚坐标 vs plan pins / 坐标旋转 vs plan
对每个 route block:
  03_route_<block>_<i>_w (≤4 wire) → _f (≤2 flag) → _l (≤2 label)  → 每个子批：save→wait→回读→本批 touched netcheck→DRC/lint→截图→fp
  03_check_<block>（只读：该块 touched 引脚全量 netlist 0 差；DRC/lint）
04_nc_<i> (≤16 脚 setNoConnect) → 回读本批 noConnected + ncCount
04_attr_<i> (≤8 件)            → Name=Value 隐藏/Value 显示（无 Value 的件只隐藏 Name）→ 回读本批 violations
05_final_read（save→close→open→wait→consistent）：全量 pins/attrs/wires/labels/NC/DRC/lint/netlist/texts/截图/getPngFile(2400)
gate（lib/gate.py，见 canonical README）
```

## 5. gate.json（`<out>/<board>/gate.json`）

- `status`: `PASS` | `PASS_WITH_BLOCKED` | `FAIL`；`drawing_gate_pass`: bool；`checks[]: {name, ok, detail}`；`selection_status` / `selection_blocked[]`（TPS 7 条 BLOCKED）；`planHash`、`executorVersion`、`at`、`finalExport`、`finalNonblank`。
- `gate_summary.json`: `{at, executorVersion, session, boards, gates{board:{status,drawing_gate_pass,selection_status,selection_blocked,planHash,errorCode,failedStage,failedMessage}}, drawing_pass, status, errorCodes?}`。
- 校验项 17 条（canonical README 列）。`final_screenshot_exists` 要求 `finalExport` 存在且 size>5000；`final_screenshot_nonblank` 来自 `run_eda.py::png_nonblank()` 对导出图的 PIL 实测。

## 6. perf.json（`<out>/<board>/perf.json`）

`{board, executorVersion, planHash, fresh, onlyFinal, at, wallSec, counters:{invokes, skippedStages, timeouts, recoveries, closeOpen, stageDurations{}}, timings{}}`。
`counters.closeOpen` 恒为 0（普通批不关不开；close/open 仅 `01_clear_finalize`/`05_final_read`/恢复 的 JS 内部，不计数）。性能对照见 `06-性能对照.md`。

## 7. 给 LLM / 调用方的边界约定（摘要）

- LLM 只在 **plan 层** 产出/修改：blocks、parts（x/y/rot 来自 plan 或模板）、wires、flags、labels、targetNetlist、nc。**不直接调 EDA**。
- 执行器负责：切批、写入、回读对账、网表/DRC/lint/文字/截图闸门、失败恢复。
- 任一步节 `error.json` 出来，调用方读 `code` 决定：`STATE_CONFLICT` → 看现场（人工/重新规划）；`EDA_UNAVAILABLE` → 重启 EDA 会话后续跑；`EDA_TIMEOUT_NO_PROGRESS` → 看 `partial` 现场再续跑；`NETLIST_DIFF`/`DRC_LINT_FAIL` → 修 plan/生成器。
