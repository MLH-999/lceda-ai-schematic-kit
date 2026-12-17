# 08 扩展包 CLI 与数据契约（v3.1.0-rc1）

> 任何 LLM / 人工只提供 **Design Intent / plan / 器件数据**；确定性程序负责校验、原子任务切分、EDA 写入、回读、分层 DRC、最终闸门。
> **LLM 不进逐器件/逐导线/逐 NC 执行循环**；核心脚本无 LLM API、无网络、无 API Key（`tests` 16a）。

## 1. CLI

| 命令 | 作用 | 退出码 |
|---|---|---|
| `python run_offline.py --plan <plan.json> --out <dir>` | 通用 plan 离线校验：schema/字段、几何、连通性仿真、planHash、atomic 覆盖（5 项） | 0 全过；1 有 FAIL |
| `python run_offline.py [--out <dir>]` | 旧样例（f407/tps）离线检查（20 PASS；有回读 22 PASS） | 0/1 |
| `python run_eda.py --plan <plan.json> --session <id> --out <dir> [--fresh --allow-clear] [--timeout s] [--only-final] [--cli <exe>]` | **通用单 plan 入口**：原子任务 → 分层 DRC → 最终闸门 | 0 drawing_pass（PASS / PASS_WITH_BLOCKED）；1 FAIL；2 EDA 不可用 / 缺 CLI |
| `python run_eda.py --board {f407,tps,both} [--fresh --allow-clear] [--out <dir>]` | 旧样例兼容入口（`plans/`） | 同上 |
| `python plan_tool.py init --board <n> --out <p> [--example] [--force]` | 模板（`_todo` 指引）或示例复制（重命名 board + 重算 hash） | 0/1 |
| `python plan_tool.py validate --plan <p> [--json]` | 打印每条 issue：`CODE  字段路径  message  fix:`；`--json` 输出 `{ok, planHash, stats, issueCount, issues[]}` | 0 valid；1 issues |
| `python plan_tool.py hash --plan <p> [--write]` | 重算 / 写入 `meta.planHash` | 0 |
| `python tests/test_executor.py [--quick]` | 离线 + mock 回归（112 项；`--quick` 跳过包外复跑 → 106 项） | 0/1 |

**参数/环境**：`--session`（否则 `LCEDA_SESSION` 或 `config.json.sessionId`）；`--cli`（否则 `LCEDA_CLI` 或 `config.json.cli`；发布包中两者为空 → `EDA_CLI_MISSING` 退出 2）；`--timeout`（默认 `config.timeoutSec` 180）；`--out`（默认：`--plan` 时 `./out-<board>`；`--board` 时 `canonical/out`）。
**先于 EDA 的 fail-closed 参数检查**：`--fresh` 无 `--allow-clear` → `CLEAR_NOT_ALLOWED`（退出 1，**不建 out、不调 EDA**）；`--allow-clear` 无 `--fresh` → `CLI_USAGE`（2）；无 `--plan`/`--board` → `CLI_USAGE`（2）；`--plan` 读不到/校验不过 → `PLAN_INVALID`（1，打印 issues）。

## 2. plan JSON（`schema: "schematic-plan/1"`，见 `canonical/plan.schema.json`）

```
schema, board, title, projectUuid, boardName, schematicName, pageName, pageUuid
blocks[]   {id, refs[], purpose?, localNets?}
parts[]    {ref, lcsc, value, x, y, rot(0|90|180|270), block}
wires[]    {net? (string|null), pts:[x1,y1,x2,y2,...], why?, batch?}
flags[]    {x, y, batch?}                       # GND 符号锚点（rot 180）
labels[]   {net, ref, pin, batch?}              # addNetLabel 在 pin 上（自动 30 长引线，沿 pinRot）
targetNetlist {"REF.PIN": "NET"|""}             # 每个引脚都有；""=NC（先定目标网络）
nc[]       ["REF.PIN", ...]                     # 必须 == targetNetlist 为 "" 的脚
pins       {ref: {pin: [x,y]}}                  # 符号在该 (x,y,rot) 下的引脚坐标
bodies     {ref: [x0,y0,x1,y1]}                 # 本体包围盒
pinRot     {"REF.PIN": 0|90|180|270}            # 引脚朝外方向（标签引线方向）
batches.place[] {name, refs[]}                  # 覆盖每个 part 恰好一次
batches.route[] {name, wires[], flags[], labels[]}   # 每个索引恰好出现一次
blocked[]  ["id" | {id, reason, kind?}]         # 选型/资料缺口 → gate PASS_WITH_BLOCKED
pageBounds? [x0,y0,x1,y1]                       # 可选；越界检查
meta       {schema, board, planHash, ...}       # planHash = sha256(json.dumps(去 meta, sort_keys, separators=(',',':'), ensure_ascii=False))
```

- 语义规则（JSON Schema 表达不了，由 `plancheck.validate_plan` 查）：blocks refs == parts refs（每个 part 只属一个 block）；pins/bodies 键 == parts refs；pinRot 键为已有引脚；targetNetlist 键 == 全部引脚；`nc` == 空网脚；labels net == 该脚 target；route/place 批索引有效且完整覆盖；`wires[i].batch` == 收录它的 route block；无零长段；几何（本体互不重叠、导线不穿体/不穿引脚、不同网不重叠、导线端点必须落在引脚/其它线/地符号/标签锚点、地符号不压本体）；**连通性仿真**：按几何连出来的每个引脚网名 == targetNetlist；planHash == 重算。
- **每条 issue**：`{"code","path","message","fix"}`；`path` 形如 `parts[3].ref`、`pins.C1`、`targetNetlist.C1.1`、`batches.route[0].wires[0]`、`nc`、`meta.planHash`、`wires[12].pts`、`labels[3]`。

## 3. 原子任务（`lib/atomic.py`，plan → stages）

| 类型 | 生成规则 | 说明 |
|---|---|---|
| `device2` | block 内 `pins` 恰好 2 个的器件 → 一个原子：side1（pin1 侧导线/标签/地符号）+ side2（pin2 侧） | 两侧连续写；side1 失败不写 side2；两侧写完 → 一次 `stage_atom_check` → 一个检查点 |
| `ic-net` | 多脚器件的引脚导线按 **目标网络** 分组（`N:<ref>:<net>`）；仅含不落在两脚器件上的导线 | 功能组 = 目标网络（电源/地/接口） |
| `label-net` | 同 net 标签成组（`L:<net>`） | 例：SWIO 的 U1.72+J1.2 |
| `rail` | 不触引脚的导线按几何连通分组 | **最先写**（骨架） |
| `flag` | 不落在任何导线上的地符号单独成组 | — |

排序（依赖顺序）：`rail` → 带命名导线（`net` 非空）的原子 → 带标签的原子 → 其余；同优先级按 plan 首次出现（`wires`/`labels`/`flags` 索引）。
**桥接线**（同时接两个两脚器件）属于两个器件原子（执行时幂等 skip）。**单 invoke 图元上限** `batchLimits.atomItems=8`（同一 side 超过则同一 stage 内多 chunk；不会在两侧之间插 DRC/LLM）。
阶段 id：`03_atom_<block>_<idx>`；子步骤日志/调用 label：`<stage>/s<side>`（可多个 chunk）、`<stage>/chk`（只读本地检查）、`<stage>/diag`（异常诊断 DRC）。

## 4. 分层 DRC / lint

| 层 | 调用 | 判定 |
|---|---|---|
| place 子批 | 无 DRC | 回读位号/坐标/旋转/引脚 vs plan；`place_geometry_problems`：`BODY_OVERLAP` / `OUT_OF_BOUNDS`（有 `pageBounds` 时）/ `PART_DUPLICATE` → `PLACE_GEOMETRY_FAIL` |
| 原子任务 `/chk` | 无 DRC | `localcheck.local_check`：`NETLIST_MISMATCH`（EDA 网表 vs target）、`CONNECTIVITY_SIM_MISMATCH`（回读几何仿真 vs target；含意外短接）、`SHORT_CONFLICT`、`WIRE_ZERO_LENGTH`、`WIRE_DUPLICATE`、`WIRE_OVERLAP_DIFF_NET`、`SEG_THROUGH_PIN`、`DANGLING_ENDPOINT` → 任一 → `ATOM_CHECK_FAILED`（先追加 1 次诊断 DRC 并写 `diagnostic_<stage>.json`） |
| `03_blockdrc_<block>` | **1 次**全量 `sch_Drc.check` + `lintJSON` + 本块引脚全量网表 | `classify_intermediate`：只允许 `CHECKFLOATPIN`/`SHOWDANDLING`/`SHOWFLOATING`（primitives 位号必须属于**未完成** block）与属性未归一前的 `ATTRMATCHCODE`/`TXT-SYM`；计数必须对得上；否则 `DRC_LINT_FAIL`；网表不符 → `NETLIST_DIFF` |
| `05_final_read` | **1 次**全量 DRC + lint（无白名单） | 全量网表/NC/属性/文字/截图/导出 → `gate.evaluate`（17 checks） |
| 异常诊断 | +1 次全量 DRC（仅异常） | `fullDrcTriggerStages` 里 `diag:<stage>`；`diagnostic_<stage>.json` = `{atom, problems, diagnostic:{trigger, drc, lint}}` |

无异常时的全量 DRC 次数 = route block 数 + 1：**F407 12、TPS 8**（v3.0.0 为 54 / 25）。

## 5. 页面安全 / 清页

- `00_open`（只读）返回 `identity = {projectUuid, pageUuid, pageName, schematicName, schematicUuid}`（`dmt_Project.getCurrentProjectInfo()` + `dmt_Schematic.getCurrentSchematicPageInfo()` + `getSchematicInfo`）。
- 写前：`identity.projectUuid == plan.projectUuid` 且 `identity.pageUuid == plan.pageUuid`；否则 `STATE_CONFLICT`（消息含 open/plan 的 UUID 前缀）；identity 任一为空 → `STATE_CONFLICT (page identity unreadable)`。
- 清页只发生在 `--fresh --allow-clear`（或 `cleared=false` 的续清空）；`--fresh` 无 `--allow-clear` → `CLEAR_NOT_ALLOWED`（0 invoke）。清空 = `sch_PrimitiveWire.delete(ids[])` + `sch_PrimitiveComponent.delete(ids[])` 批量数组删除（≤64/64 每批，1 批 + `01_clear_finalize` 完整 close→open 验证空页 `p0 f0 w0 s0 l0`）。
- 非 fresh 续跑对账：`00_open.fp` == 某已完成阶段 fp → 保留前缀、截断其后重跑；== 最后阶段 → 全部 SKIP（**0 invoke**）；== `partial.fp` → 从失败阶段重跑；有 `inFlight` 且不匹配 → 从 inFlight 阶段重跑（之前阶段 `assumedDone`）；`cleared=false` → 继续清空；**其它 → `STATE_CONFLICT`（只 00_open，不写不清）**；checkpoint epoch（planHash/executorVersion）不符 → `STATE_CONFLICT`（不再自动清空）；无 checkpoint 的非 fresh → `STATE_CONFLICT`。

## 6. checkpoint（`<out>/<board>/checkpoint.json`）

```jsonc
{ "runId","board","planHash","executorVersion":"3.1.0-rc1","createdAt","updatedAt","status":"running|done|failed|gate_failed",
  "attempts":0,"cleared":true,"clearedFp":"p0 f0 w0 s0 l0 h…","order":["01_clear_00",…,"05_final_read"],
  "stages":{"<stageId>":{"status":"done","at","elapsed":12.3,"fp":"p… f… w… s… l… h…","shot":null|"…png","export":null|"…png",
                          "kind":"place|atom|block_drc|nc|attr|final", …额外字段}},
  "inFlight":{"stage","at"},"partial":{"stage","fp","at"},"assumedDone":["…"],
  "finalExport":"…/shots/05_final_export.png","gateStatus":"PASS|PASS_WITH_BLOCKED|FAIL","error":{"code","message","stage","at"} }
```
`fp`（`stateFp()`）= `p<parts> f<flags> w<wireGroups> s<segs> l<labels> h<fnv1a(规范串)>`；规范串 = 排序后的 `REF@x,y,rot` + `x,y` 地符号 + 每段导线 `NET:x1,y1,x2,y2`（0.1 网格）+ `NET@x,y` 标签。只反映“画出来的图元”，不含属性/NC。
原子阶段的额外字段：`atomKey/atomLabel/atomKind/sides/writes[]/checks{netlist,connectivity,geometry}`；块级：`block/checked/drcTotal/lintTotal/allowedIntermediate`。

## 7. 错误码（`error.json`；`gate_summary.errorCodes`）

| code | 退出 | 含义 |
|---|---|---|
| `PLAN_INVALID` | 1 | planHash 不符 / place 回读与 plan 不符（引脚/坐标/旋转） |
| `STATE_CONFLICT` | 1 | 页面 UUID 不符/读不到；无 checkpoint 续跑；epoch 不符；状态与任何 checkpoint 阶段都不匹配 |
| `CLEAR_NOT_ALLOWED` | 1 | `--fresh` 未配 `--allow-clear` |
| `CLI_USAGE` / `EDA_CLI_MISSING` | 2 | 参数错 / 未提供 lceda-pro 路径 |
| `EDA_UNAVAILABLE` | 2 | 无 alive 会话 / 无 JSON / 00_open 失败 / 超时后探测失败 |
| `EDA_TIMEOUT_NO_PROGRESS` | 1 | 超时且连续 2 次只读探测无进展 |
| `ATOM_SIDE_FAILED` | 1 | 原子某侧写入失败（不继续下一侧） |
| `ATOM_CHECK_FAILED` | 1 | 原子本地检查失败（已追加诊断 DRC） |
| `NETLIST_DIFF` / `DRC_LINT_FAIL` | 1 | 块级网表 / DRC-lint 超预期 |
| `PLACE_GEOMETRY_FAIL` | 1 | place 几何（重叠/越界/重复） |
| `EXECUTION_FAIL` / `SCREENSHOT_FAIL` | 1 | 其它阶段失败 / final_readback 缺失 |

## 8. gate.json / gate_summary.json

`gate.json`：`{board,status:"PASS|PASS_WITH_BLOCKED|FAIL",drawing_gate_pass,selection_status:"BLOCKED|PASS|NOT_CHECKED",selection_blocked[],checks[17]{name,ok,detail},planHash,executorVersion,at,finalExport,finalNonblank}`。
17 checks：`plan_hash_matches_build_input, parts_count, parts_coords_rot_match_plan, flags_count, flags_anchors_match_plan, labels_match_plan, wires_cover_plan, wire_total_length_match, nc_list_matches_plan, attrs_name_eq_value_hidden_value_shown, netlist_diff_zero, drc_zero, lint_zero, text_bbox_overlap_zero, final_screenshot_exists, final_screenshot_nonblank, batch_screenshots_exist`。
`blocked` 来源：`plan.blocked[]`（通用 plan）与（tps 时）`inputs/TPS62933F-calculations.json` 的 `BLOCKED` items；非空 → `PASS_WITH_BLOCKED`。
`gate_summary.json`：`{at, executorVersion, session, boards[], evidence, gates{board:{status,drawing_gate_pass,selection_status,selection_blocked,planHash,errorCode,failedStage,failedMessage}}, drawing_pass, status, errorCodes?}`。

## 9. perf.json

```jsonc
{ "board","executorVersion":"3.1.0-rc1","planHash","fresh","onlyFinal","at",
  "evidence":"mock/fake-eda|real-eda",
  "wallSec","totalWall","placeWall","routeWall","blockCheckWall","ncAttrWall","finalWall","clearWall",
  "counters":{ "edaWriteInvokes","edaReadInvokes","totalInvokes","invokes",
               "fullDrcCalls","fullDrcTriggerStages":["03_blockdrc_…","05_final_read", "diag:…"],
               "atomicTaskCount","atomicTaskDone","checkpointCount",
               "closeOpenCount","timeoutCount","recoveryCount","skippedStages",
               "llmCallsDuringReplay" },
  "timings": {"<stageId>": sec, …} }
```
`llmCallsDuringReplay = lib.llmguard.LlmGuard.count()`（架构守卫，重放路径从不调用；`tests` 16a–16c）。

## 10. 给 LLM / 调用方的边界约定

- LLM 只在 **plan 层** 产出/修改（blocks/parts/wires/flags/labels/targetNetlist/nc/blocked）。**不直接调 EDA**，不逐线指挥。
- 调用方/LLM 的循环：`validate → 按 path 修 → validate … → 用户确认页面+清页 → run_eda --fresh --allow-clear → 读 gate.json/error.json`。
- 正常通过（`drawing_gate_pass=true`）→ 程序自动继续，不需要 LLM 复盘；失败 → 按 `error.json.code` / `diagnostic_*.json` 处理：`STATE_CONFLICT`（看现场/重确认页面）、`EDA_UNAVAILABLE`（重启会话后续跑）、`EDA_TIMEOUT_NO_PROGRESS`（看 partial 现场续跑）、`ATOM_CHECK_FAILED`/`DRC_LINT_FAIL`/`NETLIST_DIFF`（修 plan 或生成器）。
