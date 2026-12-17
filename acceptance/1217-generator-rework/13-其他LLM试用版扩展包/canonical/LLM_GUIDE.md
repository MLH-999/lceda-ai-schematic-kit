# LLM_GUIDE — 给其他 LLM 的 plan 生成指南（v3.1.0-rc1）

你是「原理图 plan 生成者」。你只做两件事：**理解需求并做电气决策**、**产出/修改一个合法 plan JSON**。
**不要逐线操作 EDA**；不要自己决定“下一步点哪里”。执行器（`run_eda.py`）是确定性的：它按 plan 切原子任务、写 EDA、回读、分层 DRC、最终闸门。

## 1. 工作流（照做）

1. **理解需求**：读用户的需求、器件规格书/数据手册、已有设计资料。拿不准的**不要猜**。
2. **做电气决策**：选器件（LCSC 编号要可查证）、定目标网络表（每个引脚一个 net 名，或空 = NC）。
3. **写 plan JSON**（字段见 §2；最小示例 `plan.example.json`；schema `plan.schema.json`）。
4. **离线校验**：`python plan_tool.py validate --plan <plan.json>` → 按 `CODE  字段路径` 逐条修，**直到 0 issues**。
   - 修完如果改了内容，记得 `python plan_tool.py hash --plan <plan.json> --write`（或 validate 会提示 `PLAN_HASH_MISMATCH`）。
   - 这一步不需要 EDA，不要为了“试试”去跑真机。
5. **请求用户确认**：目标空白原理图页（`projectUuid`/`pageUuid`/`schematicName`/`pageName`）和**清页权限**（`--allow-clear`）。
6. **真机执行**（用户确认后）：
   `python run_eda.py --plan <plan.json> --session <id> --out <out> --fresh --allow-clear`
7. **读结果**：`<out>/<board>/gate.json`（`status`/`drawing_gate_pass`/`checks[]`/`selection_blocked[]`）、`error.json`（失败时）、`perf.json`。
   - `drawing_gate_pass=false` → **不得宣布成功**；按 `error.json.code` / `checks` 处理。
   - 正常通过 → 不要复盘、不要重画；把 `gate.json` 的结论和 `selection_blocked` 如实转述给用户。
8. 运行中检查通过是程序自动继续的，**不需要你介入**；只有失败（`ATOM_CHECK_FAILED` / `DRC_LINT_FAIL` / `STATE_CONFLICT` …）才需要你看 `error.json` / `diagnostic_*.json`。

## 2. plan JSON 契约（要点）

顶层（全部必填，`plan.schema.json` 有完整定义）：

| 字段 | 说明 |
|---|---|
| `schema` | 固定 `"schematic-plan/1"` |
| `board`, `title` | 名字（`board` 会成为 `<out>/<board>/`） |
| `projectUuid`, `boardName`, `schematicName`, `pageName`, `pageUuid` | 目标页标识。**必须等于用户授权空白页的真实 UUID**（`eda.dmt_Project.getCurrentProjectInfo().uuid`、`eda.dmt_Schematic.getCurrentSchematicPageInfo()`）。不符 → `STATE_CONFLICT`。示例里的 `00000000-…` 是占位，必须替换 |
| `blocks[]` | `{id, refs[], purpose?}` 功能块；`refs` 覆盖所有 part（且每个 part 只属一个 block） |
| `parts[]` | `{ref, lcsc, value, x, y, rot, block}`；`ref` 唯一（`R1/C2/U1/J1…`），`rot∈{0,90,180,270}`，`block` 是 block id |
| `pins` | `{ref: {pinNumber: [x, y]}}` 每个 part 的每个引脚**实际坐标**（10mil 单位，符号在 `(x,y,rot)` 下的引脚位置） |
| `bodies` | `{ref: [x0,y0,x1,y1]}` 器件本体包围盒（重叠/越界/导线穿体检查用） |
| `pinRot` | `{"REF.PIN": 0\|90\|180\|270}` 引脚**朝外**方向；标签的 30 长引线沿此方向。缺省 0=+x。**标签引线不能穿本体**（一般指向本体外侧） |
| `targetNetlist` | `{"REF.PIN": "NET" 或 ""}` **每个引脚都要有**；`""` = 不连接（NC）。这是“先决定目标网络”的单一事实来源 |
| `nc` | 必须**恰好**等于 `targetNetlist` 里值为 `""` 的引脚列表 |
| `wires[]` | `{net?, pts:[x1,y1,x2,y2,...], why?, batch?}` 多段折线；`net` 只在“该网络的第一段”上写（命名导线），分支写 `null`/省略；`batch` = 所属 route block 名 |
| `flags[]` | `{x, y, batch?}` GND 符号锚点（rot 180，向下伸） |
| `labels[]` | `{net, ref, pin, batch?}` 在该引脚上加网标（EDA 会自动生成 30 长引线，沿 `pinRot` 方向） |
| `batches.place[]` | `{name, refs[]}`：**覆盖每个 part 恰好一次**（放置批） |
| `batches.route[]` | `{name, wires[], flags[], labels[]}`：所有 wires/flags/labels 索引**恰好出现一次**（按功能块分组；执行器在此分组内推导原子任务） |
| `blocked[]` | 选型/资料没核实 → `{"id":"...","reason":"..."}`（**不许猜**）；非空 → gate 为 `PASS_WITH_BLOCKED` |
| `meta` | `{schema, board, planHash}`；`planHash` = 去掉 `meta` 后 `json.dumps(sort_keys=True, separators=(',',':'), ensure_ascii=False)` 的 sha256 → `plan_tool.py hash --write` |

### 坐标与几何规则（validate 会查）

- 器件引脚坐标来自符号：写 plan 前必须核对（pins 与真实符号一致；`run_eda` 的 place 批会逐脚比对 `pins`，不符 → `PLAN_INVALID`）。
- 导线必须**从引脚坐标出发/回到引脚坐标**（±0.6 内），或接在其它导线端点上；不允许悬空端点。
- 导线不能穿过器件本体（`bodies`）、不能从引脚中间穿过（必须端点在引脚上）、不能与不同网络重叠。
- `flags` 的锚点要在某条导线的端点（或引脚坐标）上；`flags` 不能压本体/互相重叠。
- 标签 = 该引脚的目标 net；标签的 30 长引线方向由 `pinRot` 决定，别穿本体。
- `plan_tool validate` 会做**连通性仿真**：按几何把导线/标签/地符号连起来，算每个引脚的网名，必须 == `targetNetlist`（`CONNECTIVITY_SIM_DIFF`）。
- `geometry` 问题会带 `wires[i].pts` / `labels[i]` / `bodies.<ref>` 路径。

### 原子任务（执行器自动推导，你只需保证 plan 可推导）

执行器**不**按「所有 wires → 所有 flags → 所有 labels」执行，而是把每个 route block 拆成**器件连接原子任务**：

- **两脚器件**（R/C/L/D…：`pins` 只有 2 个）：它的**两侧**（导线 + 该脚标签 + 线端地符号）是一个原子；先写 side1 再写 side2，两侧都写完才做一次本地检查 → 一个检查点。
- **多脚 IC**：按**目标网络**分组（电源/地/接口组）；只含不落在两脚器件上的导线。
- **标签对**：同一 net 的标签（如 SWIO 的 U1.72 + J1.2）同组写。
- **干线/地符号**：不触引脚的导线按连通分组（先写）。
- 排序：`rail` → 带命名导线的原子 → 标签原子 → 其余（同优先级按 plan 首次出现顺序）。**所以**：
  - 一个网络的“名字”要出现在**该网络最早的那个原子**里（通常写在该网络的第一条导线 `net` 字段，或用一个 label）。不要只把网名放在更晚的原子。
  - 一个两脚器件某一侧若在本 block 没线（连接在别的 block），那一侧就不属于本原子（例：TPS `R1.1→FB` 在 FEEDBACK block，`R1.2→VOUT_5V` 在 SW_VOUT block）。
  - 桥接导线（同接两个两脚器件，如 `R3.2→D1.1`）会属于两个器件的原子（执行时幂等）。
  - 单 invoke ≤ `atomItems`(8) 个图元；超了会自动在同 stage 内拆子步骤。

### 分层 DRC（你不需要手动跑）

- place：无 DRC（只回读+几何）。
- 原子任务：局部网表/连通性/短路/几何 lint（**无全量 DRC**）。
- 每个功能块完成：**1 次**全量 DRC/lint（中间态只允许「未完成 block 的 `CHECKFLOATPIN`/`SHOWDANDLING`/`SHOWFLOATING`」+ 属性未归一前的 `ATTRMATCHCODE`/`TXT-SYM`）。
- 整页完成：全量 DRC=0、lint=0、网表 0 差（**无白名单**）。
- 失败时看 `diagnostic_<stage>.json`（触发原因 + 诊断 DRC）。

## 3. 常见校验错误 → 怎么修

| code | 含义 | 修法 |
|---|---|---|
| `SCHEMA_MISSING_FIELD` / `SCHEMA_FIELD_EMPTY` | 缺字段 / 空 | 按 `plan.schema.json` 补 |
| `PART_REF_DUPLICATE` | 位号重复 | 改唯一位号 |
| `PART_LCSC_MISSING` | 缺 LCSC | 查证后填；查不到 → 加 `blocked` 条目，不要猜 |
| `PINS_MISSING` / `PIN_COORD_INVALID` | 引脚坐标缺/格式错 | 按符号引脚补 `pins.<ref>` |
| `TARGET_NETLIST_PIN_MISSING` / `TARGET_NETLIST_PIN_UNKNOWN` | 目标网表没覆盖所有引脚 / 引用了不存在的脚 | 补/删 `targetNetlist["REF.PIN"]` |
| `NC_MISMATCH` | `nc` ≠ 空网脚 | 把 `nc` 设成 `targetNetlist` 值为 `""` 的脚 |
| `LABEL_NET_MISMATCH` | 标签 net ≠ 该脚 target | 改标签 net 或 target |
| `BATCH_INDEX_OUT_OF_RANGE` / `BATCH_ITEM_DUPLICATE` / `BATCH_COVERAGE_MISSING` | 批索引越界/重复/漏 | 每个 wire/flag/label 恰在一个 route block 里 |
| `PLACE_BATCH_COVERAGE_MISSING` | 放置批漏器件 | 每个 part 恰在一个 place batch |
| `GEOMETRY` | 几何问题（穿体/穿引脚/重叠/悬空…） | 看 message 里的 `wires[i]`/`labels[i]`，改坐标或加连接 |
| `CONNECTIVITY_SIM_DIFF` | 按画出来的几何连，某脚网名 ≠ target | 检查该脚附近导线/标签/地符号 |
| `PLAN_HASH_MISMATCH` | meta.planHash 过期 | `plan_tool.py hash --plan <file> --write` |
| `blocked` 非空 | 选型/资料缺口 | 如实保留 → gate `PASS_WITH_BLOCKED`，不得宣称全 PASS |

## 4. 不许做的事

- 不猜 LCSC/参数/规格；不确定 → `blocked`（或先查资料）。
- 不手改 EDA 页面；不逐线指挥；不在 `validate` 通过前跑真机。
- 不为了让 gate 过而降低目标网表/删检查/改 `gate.json`。
- 不把 `PASS_WITH_BLOCKED` 说成 `PASS`；不把 mock/离线结果说成真机结果。
- 不宣称“任意电路/任意模型已验证”——rc1 只做了离线 + mock 验证；新电路真机请如实记录结果。
