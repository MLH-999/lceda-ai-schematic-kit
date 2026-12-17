# canonical/ — 原理图生成执行器 v3.1.0-rc1（模型无关 · 给其他 LLM 用的试用版）

> **状态：v3.1.0-rc1（release candidate）**。本轮只做了离线 / mock 验证，**没有重跑真实 EDA**（旧 v3.0.0 的 F407/TPS 真实 fresh 仍是旧版图纸证据，不能当 rc1 的真机证据）。
> 其他 LLM 可以开始试用；**未验证**：新电路真实 EDA 重放、任意电路/任意模型泛化、真实 EDA 上的原子任务时序。

## 0. 其他 AI 从这里开始（最短路径）

```powershell
# 0) 环境：Python 3.11 + Pillow；立创EDA 专业版 + 一个活着的 lceda-pro 会话（只有真机执行才需要）
cd canonical

# 1) 拿一个最小可校验示例，先跑离线校验（不需要 EDA、不需要 LLM）
python run_offline.py --plan plan.example.json --out out_example

# 2) 用模板起一个新 plan，按 plan.schema.json / LLM_GUIDE.md 填
python plan_tool.py init --board myboard --out ..\myboard-plan.json
python plan_tool.py validate --plan ..\myboard-plan.json      # 有错会给出 字段路径 + code + 修法

# 3) 通过后，用户确认空白页与清页权限 → 真机执行（只在这一步需要 EDA 会话）
python run_eda.py --plan ..\myboard-plan.json --session <id> --out ..\out-myboard --fresh --allow-clear
#    之后重放同一 plan（不带 --fresh）只续跑；已完成阶段 0 次 EDA invoke
python run_eda.py --plan ..\myboard-plan.json --session <id> --out ..\out-myboard

# 4) 读结果：<out>/<board>/gate.json、perf.json、checkpoint.json、error.json、shots/05_final_export.png
```

**读什么**：`LLM_GUIDE.md`（怎么生成合法 plan）、`PROMPT.md`（通用提示词）、`plan.schema.json`、`plan.example.json`、`examples/minimal-atomic/`。
**旧样例（兼容入口，不是新电路必需）**：`python run_eda.py --board both --fresh --allow-clear`（f407/tps 样例 plan 在 `plans/`）。

## 1. 两个入口 + 一个工具

| 命令 | 作用 | 退出码 |
|---|---|---|
| `python run_offline.py --plan <plan.json> --out <dir>` | 校验任意 plan：schema/字段、几何、连通性仿真、planHash、atomic 覆盖 | 0 全过；1 有 FAIL |
| `python run_eda.py --plan <plan.json> --session <id> --out <dir> [--fresh --allow-clear] [--timeout s] [--only-final]` | 通用单 plan 执行：原子任务 → 分层 DRC → 最终闸门 | 0 drawing_pass；1 FAIL；2 EDA 不可用 |
| `python plan_tool.py init --board <n> --out <p> [--example]` | 生成模板 / 复制示例（`--example`） | 0 / 1 |
| `python plan_tool.py validate --plan <p> [--json]` | 校验并打印每条 issue：`CODE  字段路径  原因  fix: …` | 0 valid；1 issues |
| `python plan_tool.py hash --plan <p> [--write]` | 重算/写入 `meta.planHash` | 0 |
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

## 3. 页面安全（P0-B）

`00_open` 只读返回 `identity = {projectUuid, pageUuid, pageName, schematicName}`（`eda.dmt_Project.getCurrentProjectInfo()` + `eda.dmt_Schematic.getCurrentSchematicPageInfo()`）。
写任何东西之前：`projectUuid` 与 `pageUuid` 必须与 plan 完全一致，否则 `STATE_CONFLICT`；identity 读不到 → `STATE_CONFLICT`（fail-closed）。
`--fresh` 无 `--allow-clear` → `CLEAR_NOT_ALLOWED`（**0 次 EDA invoke**，连 out 目录都不建）。
非 fresh 且 checkpoint 的 `planHash/executorVersion` 不匹配 → `STATE_CONFLICT`（不再自动清空）。无 checkpoint 的非 fresh → `STATE_CONFLICT`。

## 4. 错误码（`error.json` / `gate_summary.errorCodes`）

`PLAN_INVALID`、`STATE_CONFLICT`、`CLEAR_NOT_ALLOWED`、`CLI_USAGE`、`EDA_CLI_MISSING`、`EDA_UNAVAILABLE`（退出 2）、`EDA_TIMEOUT_NO_PROGRESS`、`ATOM_SIDE_FAILED`、`ATOM_CHECK_FAILED`、`NETLIST_DIFF`、`DRC_LINT_FAIL`、`PLACE_GEOMETRY_FAIL`、`EXECUTION_FAIL`、`SCREENSHOT_FAIL`。

## 5. 目录

```
run_offline.py  run_eda.py  plan_tool.py  config.json  requirements.txt
plan.schema.json  plan.example.json  LLM_GUIDE.md  PROMPT.md  README.md
plans/f407.json  plans/tps.json (+ .sha256)   inputs/ (TPS 计算/文档/手册)   checker/index.js
examples/minimal-atomic/plan.json + README.md
lib/{atomic,localcheck,plancheck,gate,offline,textaudit,jsgen,eda,llmguard}.py
```
依赖：Python 3.11 + **Pillow**（`pip install -r requirements.txt`）；真机执行另需 lceda-pro 会话。核心脚本无网络、无 LLM SDK、无 API Key（`tests` 16a 静态扫描）。

## 6. 已知限制（摘要，详见 `../05-已知限制.md`）

- **新电路真实 EDA 未验证**；rc1 的全部通过项是离线 + FakeEda mock。
- 原子分组与排序完全由 plan 推导：若 plan 的导线/标签几何让某原子的网名来自**更晚**的原子（依赖顺序没被排序规则覆盖），本地检查会 `ATOM_CHECK_FAILED` 并给 `diagnostic_*.json` —— 这是 fail-closed 的设计（不会假通过），遇到时按 `LLM_GUIDE.md` 调整 plan（让命名导线/标签先出现，或把该连接并入同一 route block）。
- 多脚 IC 的功能组按「目标网络」分组，不识别“电源/去耦/接口”的语义（plan 里的 block 划分就是功能组）。
- 真实 EDA 的 `getPngFile`、DRC primitives 文本格式等只在 v3.0.0 的真机上验证过；v3.1 的解析路径（`readDrc` items、`readLint` findings refs）需真机复验。
- TPS 7 项选型 BLOCKED 保留；任意电路/任意模型泛化未验证。
