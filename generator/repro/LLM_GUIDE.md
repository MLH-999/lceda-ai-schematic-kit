# LLM_GUIDE — 给其他 LLM 的 plan 生成指南（v3.1.0-rc2）

你是「原理图 plan 生成者」。你只做两件事：**理解需求并做电气决策**、**产出/修改一个合法 plan JSON**。
**不要逐线操作 EDA**；不要自己决定“下一步点哪里”。执行器（`run_eda.py`）是确定性的：它按 plan 切原子任务、写 EDA、回读、分层 DRC、最终闸门。
**引脚坐标、本体尺寸、引脚方向一律来自 `device_tool.py inspect`（库 API / 授权 scratch 页回读），不许猜。**

## 1. 工作流（照做）

```
用户需求
  → LLM 查资料、选型、写核心器件说明书（device_tool.py spec-init → 填 → spec-check）
  → 工具验证真实 LCSC 料号（device_tool.py check-lcsc / plan_tool.py check-parts）
  → 工具读取符号几何（device_tool.py inspect / plan_tool.py inspect-devices）
  → prepare 生成 plan（plan_tool.py prepare：pins/bodies/pinRot + 自动批次 + 重算 hash）
  → 再次 spec-check 复核说明书（几何生成后的硬要求）
  → validate 全部通过（plan_tool.py validate）
  → 用户授权空白页（run_eda.py --fresh --allow-clear）
  → 执行器画原理图（原子任务 → 分层 DRC → 最终闸门）
  → PCB 沙盒读取外围归属与布局意图（plan_tool.py pcb-intent → pcb-intent/1）
```

1. **电气设计与选型 + 核心器件说明书**：读需求、规格书/数据手册；定器件（LCSC 可查证）、`blocks`、`targetNetlist`（每脚一个 net 名，或 `""`=NC）、`nc`、连接意图。**同时写核心器件说明书**（`device-spec/1`，见 §3b）：
   ```powershell
   python device_tool.py spec-init --plan plan.json --out device-spec.json      # 模板
   #   LLM 按 datasheet 填 name/manufacturer/datasheetUrl/role/keyParams/pinFunctions/selectionRationale/verified
   python device_tool.py spec-check --spec device-spec.json --plan plan.json    # exit 0 有效（OK|BLOCKED）；1 INVALID
   ```
   查不到的参数/资料**不要猜**：`verified:false` + `blocked:[{id,reason}]`，并把这些 id 也写进 `plan.blocked`（gate 才会 `PASS_WITH_BLOCKED`）。
2. **写“电气意图” plan**（可以还没有 `pins`/`bodies`/`pinRot`；字段见 §2）。
3. **真实 LCSC 料号预检**（只读库 API，不碰页面）：
   ```powershell
   python plan_tool.py check-parts --plan plan.json --out lcsc-check.json
   #  或：python device_tool.py check-lcsc --lcsc C25804 --lcsc C14663 --out lcsc-check.json
   ```
   - `LCSC_FORMAT_INVALID`（不是 `C<digits>`）、`LCSC_NOT_FOUND`、`DEVICE_NOT_UNIQUE`（多匹配，不挑）、`LCSC_MISSING` → `BLOCKED`（退出 1）。查不到 → 换料号或写 `blocked`，**不许猜**。
4. **器件 inspect（符号几何）**（程序去查真实几何，**不是**你填坐标）：
   ```powershell
   python plan_tool.py inspect-devices --plan plan.json --out geom.json
   #  或：python device_tool.py inspect --parts parts.json --out geom.json
   #  单个：python device_tool.py inspect --ref R1 --lcsc C25804 --x 240 --y 210 --rot 0 --out geom.json
   ```
   - 优先**只读器件库 API**（`lib_Device.getByLcscIds` + `lib_Symbol.getGeometry`）——不碰任何页面。
   - 库 API 给不出几何时，只有**用户明确授权的 scratch 空白页**才能临时放置：`--allow-scratch --scratch-page <uuid>`（程序：打开该空白页 → 放器件 → 回读 → 删除 → 重新打开确认 `parts==0`；**不碰正式原理图页**）。
   - 输出 `local`（rotation=0 本地引脚偏移 `pins` / 本体边界 `body` / 引脚朝外方向 `pinRot`）+ `plan`（按 x/y/rot 转换后的 `pins`/`bodies`/`pinRot`）。BLOCKED 码见 §3；**BLOCKED 不许绕过、不许手填坐标继续**。
5. **prepare（自动生成几何/layout plan）**：
   ```powershell
   python plan_tool.py prepare --plan plan.json --geometry geom.json          # 写回 plan.json
   ```
   程序把 `pins`/`bodies`/`pinRot` 写进 plan（按每个 part 的 x/y/rot 转换）、自动生成 `batches.place`/`batches.route`、**重算 `meta.planHash`**。几何 BLOCKED → 拒绝合并、不写 plan。
6. **几何生成后的说明书复核（硬要求）**：再次运行 `python device_tool.py spec-check --spec device-spec.json --plan plan.json`。prepare 前的校验不能替代本次复核；有 issues 不得执行 `run_eda`。
7. **validate**：`python plan_tool.py validate --plan plan.json` → 按 `CODE  字段路径` 逐条修，**直到 0 issues**（改过内容后 `python plan_tool.py hash --plan plan.json --write`）。这一步不需要 EDA。
8. **请求用户确认**：目标空白原理图页（`projectUuid`/`pageUuid`/`schematicName`/`pageName`）与**清页权限**（`--allow-clear`）。
9. **真机执行**（用户确认后）：`python run_eda.py --plan plan.json --session <id> --out <out> --fresh --allow-clear`；之后重放同一 plan 用不带 `--fresh` 的续跑。
10. **final 检查与交付**：读 `<out>/<board>/gate.json`、`error.json`、`perf.json`；`drawing_gate_pass=false` → **不得宣布成功**；`PASS_WITH_BLOCKED` → 如实列出 `selection_blocked`；正常通过不复盘、不重画。
11. **PCB 沙盒读取外围归属与布局意图**（画完之后）：`python plan_tool.py pcb-intent --plan plan.json --out pcb-intent.json` → `pcb-intent/1`（见 §3b 与 `PCB_SANDBOX_INTERFACE.md`）。

## 2. plan JSON 契约（要点）

顶层（全部必填，`plan.schema.json` 有完整定义）：

| 字段 | 说明 |
|---|---|
| `schema` | 固定 `"schematic-plan/1"` |
| `board`, `title` | 名字（`board` 会成为 `<out>/<board>/`） |
| `projectUuid`, `boardName`, `schematicName`, `pageName`, `pageUuid` | 目标页标识。**必须等于用户授权空白页的真实 UUID**。不符 → `STATE_CONFLICT`。示例里的 `00000000-…` 是占位 |
| `blocks[]` | `{id, refs[], purpose?}` 功能块；`refs` 覆盖所有 part（每个 part 只属一个 block） |
| `parts[]` | `{ref, lcsc, value, x, y, rot, block}`；`ref` 唯一，`rot∈{0,90,180,270}` |
| `pins` | `{ref: {pinNumber: [x, y]}}` **由 `device_tool inspect` + `prepare` 写入，不要手写** |
| `bodies` | `{ref: [x0,y0,x1,y1]}` **由 inspect/prepare 写入，不要手写** |
| `pinRot` | `{"REF.PIN": 0\|90\|180\|270}` 引脚**朝外**方向（0=+x,90=+y,180=-x,270=-y）**由 inspect/prepare 写入** |
| `targetNetlist` | `{"REF.PIN": "NET" 或 ""}` **每个引脚都要有**；`""`=NC。先定目标网络 |
| `nc` | 必须**恰好**等于 `targetNetlist` 里值为 `""` 的引脚列表 |
| `wires[]` | `{net?, pts:[x1,y1,x2,y2,...], why?, batch?}` 多段折线；`net` 只在该网络的第一段写（命名导线），分支写 `null`/省略；**pts 用 prepare 后的 `pins` 坐标**；`batch`=所属 route block 名 |
| `flags[]` | `{x, y, batch?}` GND 符号锚点（rot 180，向下伸） |
| `labels[]` | `{net, ref, pin, batch?}` 在该引脚上加网标（EDA 自动生成 30 长引线，沿 `pinRot` 方向） |
| `batches.place[]` | `{name, refs[]}`：**覆盖每个 part 恰好一次**（prepare 可自动生成） |
| `batches.route[]` | `{name, wires[], flags[], labels[]}`：所有 wires/flags/labels 索引**恰好出现一次**（prepare 可按 `batch` 字段自动生成） |
| `blocked[]` | 选型/资料/几何缺口 → `{"id":"...","reason":"..."}`（**不许猜**）；非空 → gate 为 `PASS_WITH_BLOCKED` |
| `meta` | `{schema, board, planHash}`；`planHash` 由 `prepare` / `hash --write` 自动重算 |

## 3. 器件几何（rc2 新增，必须走程序）

```powershell
python device_tool.py inspect --ref R1 --lcsc C25804 --x 240 --y 210 --rot 0 --out geom.json
```
输出（节选）：
```json
{ "status": "OK", "method": "lib",
  "devices": { "R1": { "ok": true, "ref": "R1", "lcsc": "C25804", "name": "RES 10k 0603",
      "libraryUuid": "lib-basic", "footprint": "R0603",
      "symbol": {"uuid": "sym-C25804", "libraryUuid": "lib-basic", "name": "SYM_C25804"},
      "local": { "pins": {"1": [-10, 0], "2": [10, 0]}, "body": [-5, -8, 5, 8], "pinRot": {"1": 180, "2": 0} },
      "plan":  { "x": 240, "y": 210, "rot": 0,
                 "pins": {"1": [230, 210], "2": [250, 210]}, "bodies": [235, 202, 245, 218],
                 "pinRot": {"1": 180, "2": 0} } } },
  "blocked": [] }
```

- **`local` 是 rotation=0 的本地帧**：`pins` = 相对符号锚点的偏移；`body` = 相对锚点的本体边界；`pinRot` = 朝外方向。
- **`plan` 是程序按 `x/y/rot` 转换后的 plan 坐标**：`pins_abs = (x,y) + rot(pin_offset)`；`bodies` = 旋转后包围盒 + (x,y)；`pinRot_abs = (pinRot_local + rot) % 360`。
- 旋转约定（屏幕坐标 y 向下，**顺时针**）：`rot 0:(dx,dy)`、`90:(-dy,dx)`、`180:(-dx,-dy)`、`270:(dy,-dx)`。
- **BLOCKED**（退出码 1，`blocked[]` 里有 `{ref, lcsc, code, reason}`）：`LCSC_MISSING`、`LCSC_NOT_FOUND`、`DEVICE_NOT_UNIQUE`（多个匹配，绝不挑一个）、`GEOMETRY_INCOMPLETE`（无引脚）、`PIN_DIRECTION_MISSING`（库未给 `side`/`rotation`）、`BODY_MISSING`、`SYMBOL_MISSING`、`LIB_GEOMETRY_UNAVAILABLE`（需 scratch 授权）、`SCRATCH_NOT_AUTHORISED`、`SCRATCH_PAGE_MISMATCH`、`SCRATCH_PAGE_NOT_BLANK`、`SCRATCH_CLEANUP_FAILED`（有残留 → 拒绝）。
- **scratch 回退**（仅当库 API 不足 + 用户授权）：`--allow-scratch --scratch-page <blank uuid>`；程序打开该空白页 → 放器件 → 回读 → 删除 → 再打开确认 `parts==0`。**不触碰正式原理图页**；非空白页拒绝放置（`SCRATCH_PAGE_NOT_BLANK`）。
- `prepare` 遇到 BLOCKED / `LCSC_MISMATCH` / `GEOMETRY_MISSING_FOR_REF` → 拒绝合并（不写 plan）。
- 你**不需要也不允许**自己算引脚坐标/本体/方向；如果 inspect 给不出几何 → 写 `blocked` 并告诉用户缺什么，而不是编一个。

## 3b. 真实料号预检 / 核心器件说明书 / PCB 沙盒意图（rc2 三项）

### 3b.1 真实 LCSC 料号预检（只读库 API）
```powershell
python device_tool.py check-lcsc --lcsc C25804 [--lcsc C14663 ...] --out lcsc-check.json
python plan_tool.py check-parts --plan plan.json --out lcsc-check.json
```
输出 `{status:'OK'|'BLOCKED', results:{lcsc:{exists,unique,count,name,libraryUuid,footprint,deviceUuid,code}}, blocked:[{lcsc,code,reason}]}`。
`LCSC_FORMAT_INVALID` / `LCSC_NOT_FOUND` / `DEVICE_NOT_UNIQUE` / `LCSC_MISSING` → BLOCKED（退出 1）。`DEVICE_NOT_UNIQUE` 时 `candidates` 列出候选——**不许自己挑一个**。必须根据数据手册和器件资料核对 MPN、制造商与关键参数，不得静默替换相似料；预检只证明 EDA 库存在且唯一，不证明商城在售或有库存。

### 3b.2 核心器件说明书（`device-spec/1`，schema: `device_spec.schema.json`）
每个器件：`ref/lcsc/name/manufacturer/datasheetUrl/role/keyParams[{name,value,unit?,source}]/pinFunctions{脚:功能}/selectionRationale/verified`（+可选 `decoupling/notes/blocked`）。
- `pinFunctions` 必须覆盖 plan 里该器件的**每个引脚**；`datasheetUrl` 必须是你真读过的 URL；`keyParams[].source` 写来源（datasheet 章节/页码）。
- `verified:false` 必须带 `blocked:[{id,reason}]`；这些 id 必须也在 `plan.blocked`（否则 `SPEC_BLOCKED_NOT_IN_PLAN`）。
- `device_tool.py spec-check --spec <file> [--plan <plan.json>]`：exit 0 = 有效（`status: OK` 或 `BLOCKED`）；exit 1 = `INVALID`（issues 带 `path` 如 `devices[0].datasheetUrl`）。
- 示例：`examples/device-spec/device-spec.json`（mock，`status=BLOCKED`）。

### 3b.3 PCB 沙盒：外围归属 + 布局意图（`pcb-intent/1`，见 `PCB_SANDBOX_INTERFACE.md`）
- `layoutIntent` 在 Schema 中可选以兼容旧 plan，但本试用流程的核心器件及其外围**必须填写**：`{groups:{<block>:{role,placement,priority,notes}}, parts:{<ref>:{near:[ref|"REF.PIN"],priority,notes}}, constraints:[...]}`（`priority∈{high,medium,low}`；validate 会查 `LAYOUT_INTENT_*`）。去耦、反馈、保护等小料应写 `near`、`priority` 和布局原因，不得无理由留空。
- 导出：`python plan_tool.py pcb-intent --plan plan.json --out pcb-intent.json` → `groups[]`（block/refs/role/placement/priority/notes）、`parts[]`（ref/block/nets/layout）、`constraints[]`、`sourcePlanHash`。
- `pcb-intent/1` 是**意图**不是 PCB 布局结果；`near` 是软约束；本轮不做 PCB 自动布局。
- 示例：`examples/pcb-intent/`。

## 4. 坐标与几何规则（validate 会查）

- 导线必须**从引脚坐标出发/回到引脚坐标**（±0.6 内），或接在其它导线端点上；不允许悬空端点。
- 导线不能穿过器件本体（`bodies`）、不能从引脚中间穿过（必须端点在引脚上）、不能与不同网络重叠。
- `flags` 锚点要在某条导线的端点（或引脚坐标）上；不能压本体/互相重叠。
- 标签 = 该引脚的目标 net；30 长引线沿 `pinRot` 方向，别穿本体。
- `plan_tool validate` 做**连通性仿真**：按几何连出来的每个引脚网名必须 == `targetNetlist`（`CONNECTIVITY_SIM_DIFF`）。
- `geometry` 问题带 `wires[i].pts` / `labels[i]` / `bodies.<ref>` 路径。

### 原子任务（执行器自动推导）

- **两脚器件**（`pins` 恰好 2 个）：两侧（导线 + 该脚标签 + 线端地符号）是**一个原子**；side1 → side2 → 一次本地检查 → **一个检查点**。
- **多脚 IC**：按目标网络分组；**标签**按 net；**rail**（不触引脚的导线）先写；排序 = 依赖顺序（rail → 带命名导线的原子 → 标签原子 → 其余）。
- 一个网络的“名字”要出现在该网络**最早**的原子（通常该网第一条导线的 `net`，或一个 label）。
- 两脚器件某侧在本 block 没线（在别的 block）→ 该侧不属于本原子。
- 单 invoke ≤ `atomItems`(8) 个图元，超了在同一 stage 内拆子步骤。

### 分层 DRC（你不需要手动跑）

- place：无 DRC（只回读 + 几何）。
- 原子任务：局部网表 / 连通性仿真 / 短路 / 几何 lint（**无全量 DRC**）。
- 每功能块完成：**1 次**全量 DRC/lint（中间态只允许未完成 block 的 `CHECKFLOATPIN`/`SHOWDANDLING`/`SHOWFLOATING` + 属性未归一前的 `ATTRMATCHCODE`/`TXT-SYM`）。
- 整页完成：全量 DRC=0、lint=0、网表 0 差（**无白名单**）。
- 失败看 `diagnostic_<stage>.json`（触发原因 + 诊断 DRC）。

## 5. 常见校验错误 → 怎么修

| code | 含义 | 修法 |
|---|---|---|
| `SCHEMA_MISSING_FIELD` / `SCHEMA_FIELD_EMPTY` | 缺字段 / 空 | 按 `plan.schema.json` 补 |
| `PART_REF_DUPLICATE` | 位号重复 | 改唯一位号 |
| `PART_LCSC_MISSING` | 缺 LCSC | 查证后填；查不到 → `blocked`，不要猜 |
| `PINS_MISSING` / `PIN_COORD_INVALID` | 引脚坐标缺/格式错 | 跑 `device_tool inspect` + `plan_tool prepare`（**不要手写**） |
| `BODY_MISSING` / `PIN_DIRECTION_MISSING` | 本体/方向缺 | 同上；inspect 报 BLOCKED 就照实告诉用户 |
| `TARGET_NETLIST_PIN_MISSING` / `TARGET_NETLIST_PIN_UNKNOWN` | 目标网表没覆盖所有引脚 / 引用了不存在的脚 | 补/删 `targetNetlist["REF.PIN"]` |
| `NC_MISMATCH` | `nc` ≠ 空网脚 | 把 `nc` 设成 `targetNetlist` 值为 `""` 的脚 |
| `LABEL_NET_MISMATCH` | 标签 net ≠ 该脚 target | 改标签 net 或 target |
| `BATCH_INDEX_OUT_OF_RANGE` / `BATCH_ITEM_DUPLICATE` / `BATCH_COVERAGE_MISSING` | 批索引越界/重复/漏 | 每个 wire/flag/label 恰在一个 route block 里（prepare 可自动生成） |
| `PLACE_BATCH_COVERAGE_MISSING` | 放置批漏器件 | 每个 part 恰在一个 place batch（prepare 可自动生成） |
| `GEOMETRY` | 几何问题（穿体/穿引脚/重叠/悬空…） | 看 message 里的 `wires[i]`/`labels[i]`，改坐标或加连接 |
| `CONNECTIVITY_SIM_DIFF` | 按画出来的几何连，某脚网名 ≠ target | 检查该脚附近导线/标签/地符号 |
| `PLAN_HASH_MISMATCH` | meta.planHash 过期 | `plan_tool.py hash --plan <file> --write`（或重新 prepare） |
| `blocked` 非空 | 选型/资料/几何缺口 | 如实保留 → gate `PASS_WITH_BLOCKED`，不得宣称全 PASS |

## 6. 不许做的事

- 不猜 LCSC/参数/规格/**引脚坐标/本体尺寸/引脚方向**；不确定 → `blocked`（或先查资料/inspect）。
- 不手改 EDA 页面；不逐线指挥；不在 `validate` 通过前跑真机；不触碰未授权的页面（scratch 页也必须是用户明确给的空白页）。
- 不为了让 gate 过而降低目标网表/删检查/改 `gate.json`。
- 不把 `PASS_WITH_BLOCKED` 说成 `PASS`；不把 mock/离线结果说成真机结果。
- 不宣称“任意电路/任意模型已验证”——rc2 只做了离线 + mock 验证；**新电路真实 EDA 仍未验证**。
