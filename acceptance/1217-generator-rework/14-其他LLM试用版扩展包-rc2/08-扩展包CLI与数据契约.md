# 08 扩展包 CLI 与数据契约（v3.1.0-rc2）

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
{ "runId","board","planHash","executorVersion":"3.1.0-rc2","createdAt","updatedAt","status":"running|done|failed|gate_failed",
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
{ "board","executorVersion":"3.1.0-rc2","planHash","fresh","onlyFinal","at",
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

---

## 11. rc2 新增：器件几何入口（device_tool.py / plan_tool.py inspect-devices / prepare）

### 11.1 CLI

| 命令 | 作用 | 退出码 |
|---|---|---|
| device_tool.py inspect --ref R1 --lcsc C25804 [--x 240 --y 210 --rot 0] [--out geom.json] [--session id] [--cli exe] [--method auto|lib|scratch] [--allow-scratch --scratch-page <uuid>] | 查单个器件几何 | 0 OK；1 BLOCKED；2 EDA 不可用/缺 CLI |
| device_tool.py inspect --parts parts.json --out geom.json | 批量（parts.json = [{ref,lcsc,x,y,rot}]） | 同上 |
| plan_tool.py inspect-devices --plan <plan.json> --out <geom.json> [--session --cli --method --allow-scratch --scratch-page] | 对 plan 里所有 part 逐个 inspect | 同上 |
| device_tool.py prepare --plan <p> --geometry <geom> [--out <p>] [--report <r.json>] | 合并几何 + 自动批次 + 重算 hash | 0 已合并；1 BLOCKED（不写 plan） |
| plan_tool.py prepare --plan <p> --geometry <geom> [--out <p>] [--report <r.json>] | 同上（别名） | 同上 |

inspect --x/--y/--rot 缺省 0/0/0；
ot 必须是 0/90/180/270（否则 ROT_INVALID）。inspect 输出既打印到 stdout，也（--out 时）写 JSON 文件。

### 11.2 inspect 输出（geometry document，ersion: 3.1.0-rc2）

`jsonc
{ "version":"3.1.0-rc2", "tool":"device_tool inspect", "status":"OK|BLOCKED", "method":"lib|scratch|mixed|null",
  "devices": {
    "<ref>": { "ok": true, "ref":"R1", "lcsc":"C25804", "x":240,"y":210,"rot":0, "method":"lib",
               "name":"RES 10k 0603", "libraryUuid":"lib-basic", "footprint":"R0603",
               "symbol": {"uuid":"sym-C25804","libraryUuid":"lib-basic","name":"SYM_C25804"},
               "local": {"pins":{"1":[-10,0],"2":[10,0]}, "body":[-5,-8,5,8], "pinRot":{"1":180,"2":0}, "pinName?":{...}},
               "plan":  {"x":240,"y":210,"rot":0, "pins":{"1":[230,210],"2":[250,210]}, "bodies":[235,202,245,218], "pinRot":{"1":180,"2":0}} } },
  "blocked": [ {"ref":"X1","lcsc":"","code":"LCSC_MISSING","reason":"..."} ] }
`
- local = **rotation=0 本地帧**：pins {pin:[dx,dy]} 相对符号锚点；ody [x0,y0,x1,y1] 相对锚点；pinRot {pin:0|90|180|270} 引脚朝外方向（0=+x、90=+y、180=-x、270=-y）。
- plan = 程序按 part x/y/rot 转换：pin_abs=(x+rdx,y+rdy)；ody=旋转后 min/max +(x,y)；pinRot_abs=(pinRot_local+rot)%360。**顺时针（屏幕 y 向下）**：
ot 0:(dx,dy)、90:(-dy,dx)、180:(-dx,-dy)、270:(dy,-dx)。
- ok=false 的设备**没有** local/plan 字段（不产生猜测值）。

### 11.3 采集路径

1. **只读器件库 API（优先，不碰任何页面）**：lib_Device.getByLcscIds(lcsc, undefined, true)（llowMultiMatch=true）→ 0 条 LCSC_NOT_FOUND；>1 条 DEVICE_NOT_UNIQUE（不挑）；1 条 → ssociation.symbol.{uuid,libraryUuid} → lib_Symbol.getGeometry(symbolUuid, libraryUuid) → odyBBox + pins[{pinNumber,x,y,rotation,side,pinName}]。
2. **scratch 空白页回退（仅 --allow-scratch --scratch-page <uuid>，用户明确授权的空白页）**：scratch_open（校验打开的就是该页且 parts==0）→ scratch_place:<lcsc>（放在 (1000,1000) rot0）→ scratch_read（getAllPinsByPrimitiveId + getPrimitivesBBox([id])）→ scratch_cleanup（delete，
emaining==0）→ scratch_verify（重新打开，parts==0）。**正式原理图页从不打开/写入**。非空白页 → SCRATCH_PAGE_NOT_BLANK；页面不符 → SCRATCH_PAGE_MISMATCH；清理/残留 → SCRATCH_CLEANUP_FAILED。
- --method auto（默认）：库 API 够用就用库；库给不出几何（LIB_GEOMETRY_UNAVAILABLE / 几何不完整）才尝试 scratch；--method lib 只用库；--method scratch 直接 scratch（仍需授权）。
- 库 API 判定为 LCSC_NOT_FOUND / DEVICE_NOT_UNIQUE / LCSC_MISSING 时**不走 scratch**（换页也解决不了 → BLOCKED）。

### 11.4 BLOCKED 码（locked[].code；inspect 退出 1）

| code | 含义 |
|---|---|
| LCSC_MISSING | 缺 LCSC（不调 EDA 即 BLOCKED） |
| LCSC_NOT_FOUND | 库查不到该 LCSC |
| DEVICE_NOT_UNIQUE | 该 LCSC 匹配多个器件（candidates 列出；不挑） |
| GEOMETRY_INCOMPLETE | 符号几何无引脚 / 引脚字段不全 |
| PIN_DIRECTION_MISSING / PIN_DIRECTION_INVALID | 引脚方向缺失/非法（库未给 side/
otation） |
| BODY_MISSING | 本体边界缺失/非法 |
| SYMBOL_MISSING | 器件无符号关联（ssociation.symbol 缺） |
| LIB_GEOMETRY_UNAVAILABLE / LIB_API_ERROR | 库几何取不到 / 库 API 抛错（可走授权 scratch） |
| SCRATCH_NOT_AUTHORISED | 库几何不足且未授权 scratch（无 --allow-scratch/--scratch-page） |
| SCRATCH_PAGE_MISMATCH / SCRATCH_PAGE_NOT_BLANK | 打开的 scratch 页不是授权页 / 不是空白页 |
| SCRATCH_PLACE_FAILED / SCRATCH_READ_FAILED / SCRATCH_CLEANUP_FAILED | scratch 放置/回读/清理失败（残留 → 拒绝） |
| ROT_INVALID | 
ot 不是 0/90/180/270 |
| LCSC_MISMATCH | prepare：geometry 的 lcsc ≠ plan part 的 lcsc |
| GEOMETRY_MISSING_FOR_REF | prepare：geometry 里没有该 ref |

### 11.5 prepare（merge）语义

- 输入：--plan（电气意图 plan，可无 pins/bodies/pinRot、可无 atches）+ --geometry（inspect 输出）。
- 对每个 part：取 geometry.devices[ref]；要求 ok=true、lcsc 一致、local 完整 → 	o_plan(local, part.x, part.y, part.rot) → 写 pins[ref]、odies[ref]、pinRot["REF.PIN"]。
- 自动批次（仅当缺失/为空时）：atches.place = 按 lock 分组的 {name, refs}；atches.route = 按 wires/flags/labels 的 atch 字段（缺省 ALL）分组。
- meta.schema/board/planHash 重算：planHash = plancheck.plan_hash(new plan)（去 meta、sort_keys、compact）。
- 任一 blocked / lcsc 不符 / 缺条目 → **返回 (None, report)，不写 plan**（CLI 退出 1）；--report 可写报告 JSON。
- 合并后仍有校验问题（如 wires 还没按新坐标画）→ 照常写出 plan 并打印 alidation.issueCount（退出 0），由 plan_tool validate 继续修。

### 11.6 LLM 边界（rc2）

- **引脚坐标/本体尺寸/引脚方向只能来自 inspect**；LLM 不猜、不手写 pins/bodies/pinRot（除非在 locked 里如实说明）。
- 流程固定：**电气设计与选型 → 器件 inspect → 自动生成几何/layout plan（prepare）→ validate → 用户授权页面后执行 → final 检查与交付**。
- scratch 页也必须由用户明确授权且是空白页；正式页不得用于 inspect。


---

## 12. rc2 另三项：真实料号预检 / 核心器件说明书 / PCB 沙盒意图

### 12.1 CLI

| 命令 | 作用 | 退出码 |
|---|---|---|
| `device_tool.py check-lcsc --lcsc C25804 [--lcsc C14663 ...] [--parts parts.json] [--out r.json] [--session --cli]` | 真实 LCSC 料号预检（只读库 API） | 0 OK；1 BLOCKED；2 EDA 不可用/缺 CLI |
| `plan_tool.py check-parts --plan <plan.json> [--out r.json] [--session --cli]` | 对 plan 的每个 part 做料号预检（按 ref 报） | 同上 |
| `device_tool.py spec-init --plan <plan.json> --out <spec.json>` | 生成 `device-spec/1` 模板（每 part 一条，pinFunctions 预填 plan 的脚） | 0 |
| `device_tool.py spec-check --spec <spec.json> [--plan <plan.json>] [--out report.json]` | 校验说明书（纯离线） | 0 有效（`status: OK|BLOCKED`）；1 `INVALID` |
| `plan_tool.py pcb-intent --plan <plan.json> [--out <intent.json>]` | 导出 `pcb-intent/1`（外围归属 + 布局意图） | 0 |

### 12.2 `check-lcsc` 输出

```jsonc
{ "version":"3.1.0-rc2", "tool":"device_tool check-lcsc", "status":"OK|BLOCKED",
  "results": { "C25804": {"lcsc":"C25804","exists":true,"unique":true,"count":1,"name":"…","libraryUuid":"…","footprint":"…","deviceUuid":"…","code":"OK"} },
  "blocked": [ {"lcsc":"C999999","code":"LCSC_NOT_FOUND","reason":"…"} ] }
```
`code`: `OK` | `LCSC_MISSING` | `LCSC_FORMAT_INVALID` | `LCSC_NOT_FOUND` | `DEVICE_NOT_UNIQUE`（带 `candidates`）| `LIB_API_ERROR`。`plan_tool check-parts` 另加 `byRef` 与 `blocked[].ref`。只读，不碰页面。

### 12.3 `device-spec/1`（`device_spec.schema.json`）

```jsonc
{ "schema":"device-spec/1", "board":"…", "generatedAt":"…",
  "devices": [ { "ref":"C1","lcsc":"C14663","name":"…","manufacturer":"…","datasheetUrl":"https://…",
                 "role":"…", "keyParams":[{"name":"capacitance","value":100,"unit":"nF","source":"datasheet p.1"}],
                 "pinFunctions":{"1":"VIN","2":"GND"}, "selectionRationale":"…", "decoupling":"…", "notes":"…",
                 "verified": false, "blocked":[{"id":"EXAMPLE_LCSC_UNVERIFIED","reason":"…"}] } ] }
```
`spec-check` 规则：必填字段（`SPEC_MISSING_FIELD` / `SPEC_FIELD_EMPTY`）；`lcsc` 形如 `C<digits>`（`SPEC_LCSC_FORMAT`）；`datasheetUrl` http(s)（`SPEC_DATASHEET_URL`）；`keyParams` 非空、每项 `name/value/source`（`SPEC_KEYPARAMS` / `SPEC_KEYPARAM_*`）；`pinFunctions` 覆盖 plan 该器件每个脚（`SPEC_PIN_FUNCTION_MISSING` / `SPEC_PIN_UNKNOWN`）；`verified:false` 必须 `blocked[]`（`SPEC_UNVERIFIED_NO_BLOCKED`）；与 plan 对账：`SPEC_MISSING_REF`（plan part 无说明书）、`SPEC_LCSC_MISMATCH`、`SPEC_BLOCKED_NOT_IN_PLAN`、`SPEC_REF_UNKNOWN`。`status = INVALID（有 issues）| BLOCKED（有 blocked）| OK`；退出码 0 = 有效（含 BLOCKED），1 = INVALID。issue 形如 `{code, path, message, fix}`，`path` 如 `devices[0].datasheetUrl`、`devices[0].pinFunctions.2`。

### 12.4 `layoutIntent`（plan 可选）与 `pcb-intent/1`

```jsonc
// plan.layoutIntent (optional)
{ "groups": {"POWER": {"role":"…","placement":"…","priority":"high","notes":"…"}},
  "parts": {"C1": {"near":["J1.1","J1.2"],"priority":"high","notes":"…"}},
  "constraints": ["VIN 输入回路面积尽量小"] }
```
校验（`plancheck`）：`LAYOUT_INTENT_GROUP_UNKNOWN`（group 非 block id）、`LAYOUT_INTENT_PRIORITY`（非 high/medium/low）、`LAYOUT_INTENT_NEAR_UNKNOWN`（near 非 ref / REF.PIN）、`LAYOUT_INTENT_PART_UNKNOWN`、`LAYOUT_INTENT_*_TYPE`。

`pcb-intent/1`（`PCB_SANDBOX_INTERFACE.md`）：`{schema, board, title, projectUuid, pageUuid, sourcePlanHash, generatedAt, groups:[{block,refs,purpose,role,placement,priority,notes}], parts:[{ref,lcsc,value,x,y,rot,block,nets:{pin:net},layout:{near,priority,notes}}], constraints:[…]}`。**意图**，不是 PCB 布局；`near` 软约束；无 `layoutIntent` 时仍导出（`role=purpose`、`placement=""`、`priority=medium`、`near=[]`）。
