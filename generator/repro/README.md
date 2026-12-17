# canonical/ — 原理图生成执行器 v3.1.0-rc2（模型无关 · 给其他 LLM 用的试用版）

> **用户入口在上一级 `START_HERE.md`**：用户只下达一句电路任务；本目录文档是 AI 的包内执行规范，无需用户复制。

> **状态：v3.1.0-rc2（release candidate）**。本轮只做了离线 / mock 验证，**没有重跑真实 EDA**（旧 v3.0.0 的 F407/TPS 真实 fresh 仍是旧版图纸证据，不能当 rc1 的真机证据）。
> 其他 LLM 可以开始试用；**未验证**：新电路真实 EDA 重放、任意电路/任意模型泛化、真实 EDA 上的原子任务时序。

## 0. 其他 AI 从这里开始（最短路径，rc2 统一流程）

```
用户需求
  → LLM 查资料、选型、写核心器件说明书（device_tool.py spec-init → 填 → spec-check；device-spec/1）
  → 工具验证真实 LCSC 料号（device_tool.py check-lcsc / plan_tool.py check-parts）
  → 工具读取符号几何（device_tool.py inspect / plan_tool.py inspect-devices）
  → prepare 生成 plan（plan_tool.py prepare：pins/bodies/pinRot + 自动批次 + 重算 hash）
  → 再次 spec-check 复核说明书（几何生成后的硬要求）
  → validate 全部通过（plan_tool.py validate）
  → 用户授权空白页（run_eda.py --fresh --allow-clear）
  → 执行器画原理图（原子任务 → 分层 DRC → 最终闸门）
  → PCB 沙盒读取外围归属与布局意图（plan_tool.py pcb-intent → pcb-intent/1）
```

```powershell
# 0) 环境：Python 3.11 + Pillow；立创EDA 专业版 + 一个活着的 lceda-pro 会话（只有 inspect/执行 才需要）
cd canonical

# 1) 拿一个最小可校验示例，先跑离线校验（不需要 EDA、不需要 LLM）
python run_offline.py --plan plan.example.json --out out_example

# 2) 电气意图 plan（parts+blocks+targetNetlist+nc+wires/labels/flags；pins/bodies/pinRot 先不填）
python plan_tool.py init --board myboard --out ..\myboard-plan.json

# 3) 器件 inspect：拿真实几何（只读库 API；库不足且用户授权时才用 scratch 空白页）
python plan_tool.py inspect-devices --plan ..\myboard-plan.json --out ..\geom.json
#    或：python device_tool.py inspect --ref R1 --lcsc C25804 --x 240 --y 210 --rot 0 --out ..\geom.json

# 4) prepare：把几何写回 plan（按 x/y/rot 转换）+ 自动生成 place/route 批 + 重算 planHash
python plan_tool.py prepare --plan ..\myboard-plan.json --geometry ..\geom.json

# 5) 几何生成后的说明书复核（prepare 前的校验不能替代；有 issues 不得执行）
python device_tool.py spec-check --spec ..\device-spec.json --plan ..\myboard-plan.json

# 6) validate（有错会给出 字段路径 + code + 修法）
python plan_tool.py validate --plan ..\myboard-plan.json

# 7) 通过后，用户确认空白页与清页权限 → 真机执行（只在这一步需要 EDA 会话）
python run_eda.py --plan ..\myboard-plan.json --session <id> --out ..\out-myboard --fresh --allow-clear
#    之后重放同一 plan（不带 --fresh）只续跑；已完成阶段 0 次 EDA invoke
python run_eda.py --plan ..\myboard-plan.json --session <id> --out ..\out-myboard

# 7) 读结果：<out>/<board>/gate.json、perf.json、checkpoint.json、error.json、shots/05_final_export.png
```

**读什么**：`LLM_GUIDE.md`（怎么生成合法 plan + 器件几何入口）、`PROMPT.md`（通用提示词）、`plan.schema.json`、`plan.example.json`、`examples/minimal-atomic/`、`examples/device-geometry/`。
**旧样例（兼容入口，不是新电路必需）**：`python run_eda.py --board both --fresh --allow-clear`（f407/tps 样例 plan 在 `plans/`）。

## 1. 两个入口 + 一个工具

| 命令 | 作用 | 退出码 |
|---|---|---|
| `python run_offline.py --plan <plan.json> --out <dir>` | 校验任意 plan：schema/字段、几何、连通性仿真、planHash、atomic 覆盖 | 0 全过；1 有 FAIL |
| `python run_eda.py --plan <plan.json> --session <id> --out <dir> [--fresh --allow-clear] [--timeout s] [--only-final]` | 通用单 plan 执行：原子任务 → 分层 DRC → 最终闸门 | 0 drawing_pass；1 FAIL；2 EDA 不可用 |
| `python plan_tool.py init --board <n> --out <p> [--example]` | 生成模板 / 复制示例（`--example`） | 0 / 1 |
| `python plan_tool.py validate --plan <p> [--json]` | 校验并打印每条 issue：`CODE  字段路径  原因  fix: …` | 0 valid；1 issues |
| `python plan_tool.py hash --plan <p> [--write]` | 重算/写入 `meta.planHash` | 0 |
| `python device_tool.py inspect --ref R1 --lcsc C25804 --x .. --y .. --rot 0 [--out geom.json] [--session ..] [--allow-scratch --scratch-page <uuid>]` | 查器件几何（存在性/name/libraryUuid/footprint + rot0 本地 pins/body/pinRot + 按 x/y/rot 的 plan 坐标） | 0 OK；1 BLOCKED；2 EDA 不可用 |
| `python plan_tool.py inspect-devices --plan <plan.json> --out <geom.json>` | 对 plan 里所有 part 逐个 inspect | 同上 |
| `python plan_tool.py prepare --plan <p> --geometry <geom.json> [--out <p>]`（= `device_tool.py prepare`） | 把几何写回 plan（pins/bodies/pinRot）、自动 place/route 批、**重算 planHash**；BLOCKED 时拒绝合并 | 0 已合并；1 BLOCKED |
| `python device_tool.py check-lcsc --lcsc C25804 [--lcsc ...] [--out r.json]` / `plan_tool.py check-parts --plan <p>` | **真实 LCSC 料号预检**（只读库 API：存在？唯一？name/libraryUuid/footprint） | 0 OK；1 BLOCKED；2 EDA 不可用 |
| `python device_tool.py spec-init --plan <p> --out <spec.json>` | **核心器件说明书**模板（`device-spec/1`，LLM 按 datasheet 填） | 0 |
| `python device_tool.py spec-check --spec <spec.json> [--plan <p>]` | 校验说明书：必填字段/参数来源/引脚功能覆盖/`verified`/与 plan 的 lcsc+blocked 对账 | 0 有效（OK 或 BLOCKED）；1 INVALID |
| `python plan_tool.py pcb-intent --plan <p> [--out intent.json]` | **PCB 沙盒**读的「外围归属 + 布局意图」导出（`pcb-intent/1`） | 0 |
| `python tests/test_executor.py [--quick]` | 离线+mock 回归（不连 EDA） | 0 全过 |

- `--board {f407,tps,both}` 是**旧样例兼容入口**（用 `plans/` 里的样例）；新电路用 `--plan`，**不需要改 `config.json.boards`**。
- `--fresh` 单独**不会**清页：必须同时 `--allow-clear`（明确授权）。清页前还会校验「实际打开的项目/页 UUID == plan 的 `projectUuid`/`pageUuid`」，不符或读不到 → `STATE_CONFLICT`，不写不清。
- 不带 `--fresh`：只续跑；状态不明 → `STATE_CONFLICT`，不自动清空。
- `--out` 每个 run 一个目录（`<out>/<board>/`：`checkpoint.json`、`run.log`、`shots/`、`final_readback.json`、`gate.json`、`perf.json`、失败时 `error.json`/`diagnostic_*.json`）。不会覆盖 plan/canonical。
- 会话/CLI 路径：`--session` / `LCEDA_SESSION` / `config.json.sessionId`；`--cli` / `LCEDA_CLI` / `config.json.cli`（**发布包 config.json 里 cli/sessionId 为空**，必须由调用方提供）。

## 2. v3.1 的 4 个机制（对照任务书 P0-A）

### 2.1 器件连接原子任务（`lib/atomic.py`）

不再「全部 wires → 全部 flags → 全部 labels」。每个 route block 被确定性拆成**原子任务**（纯 plan 推导，无 LLM）：

| 原子类型 | 规则 | 例子（F407 / TPS） |
|---|---|---|
| `device2`（两脚器件） | 该器件两侧的必要连接（导线 + 该引脚上的标签 + 导线末端的地符号）合成**一个 stage**；先 side1 再 side2；两脚都写完才做**一次**回读/检查 → **一个检查点** | F407 C13：side1=w0（U1.12→C13.1），side2=w4+flag（C13.2→GND）；TPS C1：side1=w1（C1.1→VIN rail），side2=w6（C1.2→GND rail） |
| `ic-net`（多脚 IC 的功能组） | 该 IC 的引脚按**目标网络**分组（电源/地/接口组）；只含不落在两脚器件上的那些导线 | F407 `U1 3V3 组`（7 条 VDD 线）、`U1 GND 组`（5 条 VSS 线）；TPS `U1 VIN_12V 组`、`U1 EN 组` |
| `label-net` | 同一 net 的标签成对写（如 SWIO 的 U1.72 + J1.2） | F407 SWD `标签 SWIO`（2 个标签） |
| `rail` / `flag` | 不触引脚的干线导线按几何连通分组；孤立地符号单独成组 | F407 DECOUPLING `rail 0`（3V3 干线）、TPS `input GND rail` |

- **排序 = 依赖顺序**：`rail` → 带命名导线的原子（网络名提供者，如 TPS `w11 net=EN`）→ 标签原子 → 其余；同优先级按 plan 首次出现顺序。这样每个原子检查时，它要连的网名/干线已经存在。
- 两脚器件的「桥接线」（同时接两个两脚器件，如 F407 w17 R3.2→D1.1）**属于两个器件原子**（各自两侧都完整）；执行时幂等去重（已覆盖导线 skip）。
- 单次 invoke 图元上限 `batchLimits.atomItems = 8`；原子某侧超过 8 项时拆成**同一 stage 内的多个子步骤**（`/s0`、`/s1` 内的多个 chunk），不会在两侧之间插 DRC 或 LLM。
- **失败语义**：side1 写入失败（`fails` 非空）→ 立即 `ATOM_SIDE_FAILED`，**不写 side2**；超时 → 只读探测对账 → 幂等重发（见 §2.4）；全部侧写完后才做本地检查 → 通过才 `_record_stage`（**一个原子 = 一个检查点**）。
- 覆盖守恒：每个 wire/flag/label 至少属于一个原子（桥接线可属两个），原子内不重复；`tests` 有断言（F407 40 个原子 / TPS 22 个原子；`wires 65/33, flags 18/7, labels 12/0` 全覆盖）。

### 2.2 分层 DRC / lint（`lib/localcheck.py` + `run_eda.py`）

| 层 | 检查内容 | 全量 DRC？ |
|---|---|---|
| place 子批 | 只回读：位号/坐标/旋转 vs plan、引脚坐标 vs plan、**几何**（本体重叠 / 越界 `pageBounds` / 重复） | ❌ 不调用 DRC |
| 原子任务完成 | 本原子受影响引脚：EDA 网表 == targetNetlist；**局部连通性 + 意外短接**（对回读做几何 union-find 仿真，比较每个受影响引脚的仿真网络）；几何 lint（零长、重复段、不同网重叠、导线穿引脚、悬空端点） | ❌ 不调用 DRC |
| 功能块完成 `03_blockdrc_<block>` | 一次完整 DRC + lint + 本块受影响引脚全量网表 | ✅ **每块 1 次** |
| 整页完成 `05_final_read` | 全量网表 / DRC / lint / NC / 属性 / 文字 / 截图 / `getPngFile` 导出；**无白名单** | ✅ 1 次 |
| 异常诊断 | 原子本地检查失败 → 追加 **1 次**诊断 DRC（`diag:<stage>`），写 `diagnostic_<stage>.json`（含触发原因），然后失败停止 | 仅异常 |

**完整 DRC 调用次数**（无异常）：F407 = 11 块 + final = **12**（v3.0.0：54）；TPS = 7 块 + final = **8**（v3.0.0：25）。`perf.json.counters.fullDrcCalls / fullDrcTriggerStages` 记录。

**中间态精确限定**（`localcheck.classify_intermediate`）：块完成时只允许
- DRC `CHECKFLOATPIN` / `SHOWDANDLING` / `SHOWFLOATING`，且其 primitives 里的**位号必须属于尚未完成的 block**（属已完成 block → 失败）；
- DRC `ATTRMATCHCODE` 与 lint `TXT-SYM`：**仅当属性阶段尚未执行**（`attrs_done=False`）；
- 任何其它规则 / 已完成 block 的报错 / 计数对不上 → `DRC_LINT_FAIL` 立即失败。
块级检查与最终 gate **不使用** route-only 白名单；最终 DRC=0、lint=0 才过。

### 2.3 固定等待

- 去掉了逐对象 `sleep(40~150ms)` 循环：写入后只在 `save → waitForAllDocsConsistent` 之后统一回读（API 返回 + 文档一致性判断）。
- 仍保留的等待（有原因、有上限）：`openPage()` 的项目/文档就绪轮询（最多 14×1.5s + 12×0.4s，EDA 异步打开）；`waitForDocumentReady`；`shot()` 的 zoom 后 0.8s 渲染；`sleep(100~150ms)` 在 save 后给文档一致性的余量；超时恢复等待 `4s + 4s×no_progress`（有界，≤2 次无进展即停）。

### 2.4 超时恢复协议

`REQUEST_TIMEOUT`（`UNKNOWN_OR_STILL_RUNNING`）→ 等 4s/8s → 只读 `00_open` 探测 → 状态指纹 `fp` 变了（有进展）→ 重发同一幂等子步骤（已写项 skip）→ 最多 8 次“有进展的超时”；`fp` 连续 2 次不变 → `EDA_TIMEOUT_NO_PROGRESS`（`error.json`，退出 1）；**超时绝不记 done**；`partial` 记录实际 `fp` 供下次续跑。

### 2.5 perf.json（`04-调用次数与性能统计` 有 mock 样例）

```
counters: edaWriteInvokes / edaReadInvokes / totalInvokes
          fullDrcCalls / fullDrcTriggerStages[]
          atomicTaskCount / atomicTaskDone / checkpointCount
          closeOpenCount / timeoutCount / recoveryCount / skippedStages
          llmCallsDuringReplay   (= lib.llmguard.LlmGuard.count(); architecture guard, never called)
wall: totalWall / placeWall / routeWall / blockCheckWall / ncAttrWall / finalWall / clearWall
evidence: "mock/fake-eda" | "real-eda"    ← mock 秒数不得当真机数据用
```
`closeOpenCount`：完整 close→open 只发生在 `01_clear_finalize`、`05_final_read`（各 +1）；普通 place/原子/块级检查不关不开。

### 2.6 器件几何入口（rc2 新增：`device_tool.py` / `lib/devicegeom.py` / `lib/deviceprobe.py`）

**目标**：新器件（新电路）的引脚坐标、本体尺寸、引脚方向**由程序从器件库/授权 scratch 页获取**，LLM 不许猜。

| 步骤 | 命令 | 说明 |
|---|---|---|
| inspect | `device_tool.py inspect --ref R1 --lcsc C25804 --x 240 --y 210 --rot 0 --out geom.json`<br>`plan_tool.py inspect-devices --plan plan.json --out geom.json` | 对每个 part 返回 `{ok, ref, lcsc, name, libraryUuid, footprint, symbol, local:{pins,body,pinRot}, plan:{pins,bodies,pinRot}, method:'lib'|'scratch'}` |
| 读库 API（优先） | `eda.lib_Device.getByLcscIds(lcsc, undefined, true)` → 唯一性；`dev.association.symbol.{uuid,libraryUuid}` → `eda.lib_Symbol.getGeometry(symbolUuid, libraryUuid)` → `bodyBBox` + `pins[{pinNumber,x,y,rotation,side}]` | **只读**，不碰任何页面。`allowMultiMatch=true`：多个匹配 → `DEVICE_NOT_UNIQUE`（不挑） |
| scratch 回退（仅授权） | `--allow-scratch --scratch-page <空白页 uuid>` | 打开该页 → `sch_SourcePrimitiveComponent.add` 放在 (1000,1000) rot0 → `getAllPinsByPrimitiveId` + `sch_Primitive.getPrimitivesBBox([id])` 回读 → `delete` → 重新打开确认 `parts==0`。**不碰正式原理图页**；非空白页 → `SCRATCH_PAGE_NOT_BLANK`；有残留 → `SCRATCH_CLEANUP_FAILED` |
| prepare | `plan_tool.py prepare --plan p.json --geometry geom.json` | 写 `pins`/`bodies`/`pinRot`（按 part 的 x/y/rot 转换）、自动 `batches.place`（按 block）/`batches.route`（按条目 `batch`）、重算 `meta.planHash`；BLOCKED/`LCSC_MISMATCH`/`GEOMETRY_MISSING_FOR_REF` → 拒绝合并（不写 plan） |

**几何数据模型（`local` = rotation 0 本地帧）**：`pins {pin: [dx,dy]}`（相对符号锚点）、`body [x0,y0,x1,y1]`（相对锚点）、`pinRot {pin: 0|90|180|270}`（朝外方向，0=+x、90=+y、180=-x、270=-y；来自库 `side`（LEFT→180/RIGHT→0/TOP→270/BOTTOM→90）或 `rotation`，都没有 → `PIN_DIRECTION_MISSING`，**不猜**）。
**转换（程序做）**：屏幕坐标 y 向下、顺时针：`rot 0:(dx,dy)`、`90:(-dy,dx)`、`180:(-dx,-dy)`、`270:(dy,-dx)`；`pin_abs=(x+rdx,y+rdy)`；`body` 旋转后取 min/max + (x,y)；`pinRot_abs=(pinRot_local+rot)%360`。
**BLOCKED 码**：`LCSC_MISSING`、`LCSC_NOT_FOUND`、`DEVICE_NOT_UNIQUE`、`GEOMETRY_INCOMPLETE`、`PIN_DIRECTION_MISSING`、`BODY_MISSING`、`SYMBOL_MISSING`、`LIB_GEOMETRY_UNAVAILABLE`、`SCRATCH_NOT_AUTHORISED`、`SCRATCH_PAGE_MISMATCH`、`SCRATCH_PAGE_NOT_BLANK`、`SCRATCH_CLEANUP_FAILED`、`SCRATCH_READ_FAILED`、`LCSC_MISMATCH`、`GEOMETRY_MISSING_FOR_REF`、`ROT_INVALID`。

### 2.7 rc2 另两项：真实料号预检 + 核心器件说明书 + PCB 沙盒意图

- **真实 LCSC 料号预检**：`device_tool.py check-lcsc` / `plan_tool.py check-parts`（只读库 API；`LCSC_FORMAT_INVALID` / `LCSC_NOT_FOUND` / `DEVICE_NOT_UNIQUE` / `LCSC_MISSING` → BLOCKED；多匹配不挑）。
- **核心器件说明书** `device-spec/1`（`device_spec.schema.json`、`device_spec.example.json`、`examples/device-spec/`）：`device_tool.py spec-init` 出模板 → LLM 按 datasheet 填 → `spec-check [--plan]`（`SPEC_*` 精确路径；`verified:false` 必须 `blocked[]`；spec blocked id 必须也在 `plan.blocked`）。
- **PCB 沙盒** `pcb-intent/1`（`PCB_SANDBOX_INTERFACE.md`、`examples/pcb-intent/`）：plan 可选 `layoutIntent`（`LAYOUT_INTENT_*` 校验）；`plan_tool.py pcb-intent` 导出 `groups[]`（外围归属：block/refs/role/placement/priority/notes）+ `parts[]`（block/nets/layout）+ `constraints[]` + `sourcePlanHash`。**只是意图，不是 PCB 布局**；本轮不做 PCB 自动布局。

## 3. 页面安全（P0-B）

`00_open` 只读返回 `identity = {projectUuid, pageUuid, pageName, schematicName}`（`eda.dmt_Project.getCurrentProjectInfo()` + `eda.dmt_Schematic.getCurrentSchematicPageInfo()`）。
写任何东西之前：`projectUuid` 与 `pageUuid` 必须与 plan 完全一致，否则 `STATE_CONFLICT`；identity 读不到 → `STATE_CONFLICT`（fail-closed）。
`--fresh` 无 `--allow-clear` → `CLEAR_NOT_ALLOWED`（**0 次 EDA invoke**，连 out 目录都不建）。
非 fresh 且 checkpoint 的 `planHash/executorVersion` 不匹配 → `STATE_CONFLICT`（不再自动清空）。无 checkpoint 的非 fresh → `STATE_CONFLICT`。

## 4. 错误码（`error.json` / `gate_summary.errorCodes`）

`PLAN_INVALID`、`STATE_CONFLICT`、`CLEAR_NOT_ALLOWED`、`CLI_USAGE`、`EDA_CLI_MISSING`、`EDA_UNAVAILABLE`（退出 2）、`EDA_TIMEOUT_NO_PROGRESS`、`ATOM_SIDE_FAILED`、`ATOM_CHECK_FAILED`、`NETLIST_DIFF`、`DRC_LINT_FAIL`、`PLACE_GEOMETRY_FAIL`、`EXECUTION_FAIL`、`SCREENSHOT_FAIL`。

## 5. 目录

```
run_offline.py  run_eda.py  plan_tool.py  device_tool.py  config.json  requirements.txt
device_spec.schema.json  device_spec.example.json  PCB_SANDBOX_INTERFACE.md
plan.schema.json  plan.example.json  LLM_GUIDE.md  PROMPT.md  README.md
plans/f407.json  plans/tps.json (+ .sha256)   inputs/ (TPS 计算/文档/手册)   checker/index.js
examples/{minimal-atomic,device-geometry,device-spec,pcb-intent}/   examples/minimal-atomic/plan.json + README.md
lib/{atomic,localcheck,plancheck,gate,offline,textaudit,jsgen,eda,llmguard,devicegeom,deviceprobe}.py
```
依赖：Python 3.11 + **Pillow**（`pip install -r requirements.txt`）；真机执行另需 lceda-pro 会话。核心脚本无网络、无 LLM SDK、无 API Key（`tests` 16a 静态扫描）。

## 6. 已知限制（摘要，详见 `../05-已知限制.md`）

- **新电路真实 EDA 未验证**；rc1 的全部通过项是离线 + FakeEda mock。
- 原子分组与排序完全由 plan 推导：若 plan 的导线/标签几何让某原子的网名来自**更晚**的原子（依赖顺序没被排序规则覆盖），本地检查会 `ATOM_CHECK_FAILED` 并给 `diagnostic_*.json` —— 这是 fail-closed 的设计（不会假通过），遇到时按 `LLM_GUIDE.md` 调整 plan（让命名导线/标签先出现，或把该连接并入同一 route block）。
- 多脚 IC 的功能组按「目标网络」分组，不识别“电源/去耦/接口”的语义（plan 里的 block 划分就是功能组）。
- 真实 EDA 的 `getPngFile`、DRC primitives 文本格式等只在 v3.0.0 的真机上验证过；v3.1 的解析路径（`readDrc` items、`readLint` findings refs）需真机复验。
- TPS 7 项选型 BLOCKED 保留；任意电路/任意模型泛化未验证。
