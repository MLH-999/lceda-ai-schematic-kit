# AI 画图工作流（先规划再画图）—— 立创EDA 专业版

> 配合 `AI-RULES.md`（铁律，含新增 **M15 先规划再画图**）与 `AI-接口契约.md`（只读检查接口）使用。
> 2026-12-17 修订（生成器改造）：**局部功能块默认实体导线**；逐引脚 `addNetLabel` 不再是默认主流程。
> 旧流程（全页 addNetLabel + 自动 30 长导线）只作为历史/回退，见文末 §9。

## 0. 一句话

**先落盘 Design Intent / Placement Plan / Route Plan → 离线几何+连通性自检 → 再用 `lceda-pro invoke --session <id> --code-file <脚本>` 按 plan 写图 → 回读 → 网表逐脚对比 → DRC/lint → 截图目视。**

`invoke` 在**已运行**的编辑器进程里执行代码，不重启 EDA。

## 1. 会话命令（不重启 EDA）

```powershell
lceda-pro session list
# → {"sessionId":"...","status":"alive","title":"..."}
lceda-pro invoke --session <id> --timeout 600000 --code-file build.js
```

- 大脚本用 `--code-file`（`--code` 受 Windows 命令行 ~32KB 限制）。
- 脚本是一个 async 函数体，`return {...}` 的结果就是 JSON。
- 只有 `SESSION_DEAD` / `session list` 为空才重启：`lceda-pro open` 拿新 session → `dmt_Project.openProject(UUID)` → `openDocument(pageUuid)` → `waitForDocumentReady`。
- 长任务（>10 min）会 `REQUEST_TIMEOUT` 丢弃返回：**以重开会话后的只读回读为准**。
- **截图要用显式 tabId**：`tb = await openDocument(PAGEID)`；`zoomToAllPrimitives(tb)`；`getCurrentRenderedAreaImage(tb)`。窗口最小化时必得空帧；旧帧可重开会话后再拍。

## 2. 新流程（7 步）

### 2.1 读现状 + 冻结基线（只读）
`getAllSchematicPagesInfo` → 打开目标页 → `getAll()` 器件/引脚/导线/属性 → `sch_Drc.check(true,false,true)` → `lintJSON()` → `sch_Netlist.getNetlist("JLCEDA")` → 截图。
**以回读为准**，不要信旧记录；基线落盘（器件/引脚/导线/网表/DRC/lint）。

### 2.2 三份计划（写 EDA 之前落盘）
- `design-intent.json`：blocks[{id, refs, purpose, localNets}] + 信号路径 + NC 理由。
- `placement-plan.json`：每件 ref/lcsc/x/y/rot/block + 实测 bodies/pins + 策略。
- `route-plan.json`：每条 WIRE 的 net/折线/why；LABEL 清单；地符号清单；WIRE/LABEL 规则。

（本仓库的板级定义在 `layout_*.py`：PARTS/WIRES/FLAGS/LABELS + 引脚偏移 + 本体 bbox；脚本先跑**离线检查**——本体相交、导线穿体、地符号压线、不同网重叠/误触、**连通性仿真与目标网表逐脚比对**——0 问题才允许动 EDA。）

### 2.3 清空（同页重放）
`getAll` 导线逐个 `sch_PrimitiveWire.delete` → 器件/地符号逐个 `sch_PrimitiveComponent.delete` → save → close → open → waitForDocumentReady → **回读确认 wires=0 且 parts=0**。
删除可能很慢/返回 false：要等到回读计数真的为 0 再继续；save 前确认（否则重开会回滚）。

### 2.4 放置
`sch_SourcePrimitiveComponent.add({projectId, schematicName, pageName, libraryUuid, name, x, y, designator, rotation})`
- 只用源数据层；禁用图形层 `sch_PrimitiveComponent.create()`。
- save → close → open → waitForDocumentReady → **读回引脚** `getAllPinsByPrimitiveId(id)`，与计划里的引脚坐标逐脚比对（不符就停，不要盲画）。

### 2.5 连线（WIRE → 地符号 → 标签）
1. **实体导线**：`sch_PrimitiveWire.create(points, net)`；**一组只有第一段传 net**；T 分支不传 net（落在已有导线上自动跟随）。T 落点自动打断/出 junction；十字交叉不连通（可交叉，不能端点落在别网线上）。
2. **地符号**：`sch_SourcePrimitiveComponent.addNetFlag({type:"Ground", net:"GND", x, y, rotation:180})`；锚点离开引脚；导线水平或从 y 小侧进锚点；GND 导线别留裸端点。
3. **文本标签（只给 LABEL 型连接）**：`sch_SourcePrimitiveAttribute.addNetLabel({projectId, schematicName, pageName, net, x: pin.x, y: pin.y})`；**只打在还没有走线的引脚上**（干净引脚，自动 30 长引线 + 文字在 pin 外）；有残留导线时会锚错 → 先清干净。
   - rotation 参数不生效（方向由引脚方向决定）；一根导线只打一个标签；有地符号时不要用 GND 文本标签。
4. **NC**：未用脚 `sch_SourcePin.setNoConnect({projectId, schematicName, pageName, primitiveId, pinId, noConnect:true})`（`pinId` = 该脚 `Pin Number` 属性的 parentPrimitiveId）。
5. **属性**：`Name.value = Value.value` 且隐藏（valueVisible/keyVisible=false）；`Value` 显示（valueVisible=true, keyVisible=false）；**不动 x/y/rotation**。
6. save → close → open → waitForDocumentReady → `waitForAllDocsConsistent` → 回读。

### 2.6 验证（缺一不可）
- 回读计数：器件/地符号/导线组/导线段/标签/NC/Value 可见数。
- **网表逐脚对比**：`JSON.parse(await sch_Netlist.getNetlist("JLCEDA"))` → `components[].pinInfoMap[].net`；与目标网表（基线或设计目标）逐脚比 → **0 差异**。
- `sch_Drc.check(true,false,true)` → 0（含 SYM-SYM/OBJECTOUTSIDESHEET/CHECKFLOATPIN/ATTRMATCHCODE…）。
- `lintJSON()` → 0（v9.16.1；多段实体导线必须用修过 `wireLineSegments` 的版本，否则误报 SYM-WIRE）。
- 截图：`zoomToAllPrimitives(tb)` + `getCurrentRenderedAreaImage(tb)` → 目视（块是否清楚、局部走线是否连贯、标签是否合理、文字是否挤）。
- 有差异/有 lint → 定点修（只改生成器/布局，不手改图）；同一问题两轮无改善就停。

### 2.7 交付
旧/新截图 + 网表对比 + DRC/ERC + lint + 标签/导线数量及变化原因 + NC 逐项审核 + 完整可重复运行脚本 + 运行日志 + 未决/局限。

## 3. 一次 invoke 的骨架

```javascript
// build.js —— 整个文件是一个 async 函数体；用 --code-file 传入
const PID = "工程UUID", SCH = "Schematic2", PAGE = "P1", PAGEID = "图页UUID";
// 0) 清空 → 1) 放置 → save/close/open → 2) 读引脚比对 plan
// 3) for (w of PLAN.wires) await eda.sch_PrimitiveWire.create(w.pts, w.net)  // 首段带 net，分支不带
// 4) for (f of PLAN.flags) await eda.sch_SourcePrimitiveComponent.addNetFlag({...type:"Ground", rotation:180})
// 5) for (l of PLAN.labels) await eda.sch_SourcePrimitiveAttribute.addNetLabel({... x:pin.x, y:pin.y})
// 6) setNoConnect(未用脚) → 7) Name=Value 隐藏/Value 显示
// 8) save → close → open → waitForDocumentReady → waitForAllDocsConsistent
// 9) DRC / lint / getNetlist / 截图 → return
```

## 4. 常见坑（都实测过）

| 现象 | 原因 / 处理 |
|---|---|
| `add` 后 `getAll()` 读不到新器件、DUPLICATE_DESIGNATOR、标签坐标旧 | 缺 close/open 同步 → save → close → open → waitForDocumentReady |
| DRC `ONENETNAME`（“XI、XI”） | 同一 WIRE 组重复传 net → 只有第一段传 net，分支不传 |
| DRC `OVERLAPPIN` | 地符号锚点压在器件引脚上 → 离开引脚用导线连 |
| lint `FLAG-WIRE` | 地符号朝向/进线方向错：rot180 时导线要从 y 小侧或水平进锚点 |
| lint `LBL-GND` | 页面已有地符号时还写 GND 文本标签 → 全改地符号 |
| lint `WIRE-DANGLE`（无网名导线裸端点） | 地符号只给连通、不写 wire.net → 端点必须在引脚/其它导线/地符号锚点上；GND 母线两端都要有落点 |
| lint `SYM-WIRE` 假阳性（多段实体导线穿本体） | 检查器 v9.16.0 的 line 解析 bug → 用 v9.16.1 |
| DRC `ATTRMATCHCODE`（同料号不同值） | 某件 `Name != Value`（属性批改漏了/半刷新）→ 回读找出补改；重开后复测 |
| DRC `CHECKFLOATPIN` 全量 / 半刷新 | save 后立刻跑 DRC → close→open→wait→consistent 后再读 |
| `addNetLabel` 失败 PARAM_INVALID「网络名冲突…导线组」 | 该脚已被残留导线并到别的网 → 清空重放；**不要硬试** |
| 标签锚在引脚上、文字画进器件本体 | 页面有残留导线 → 必须删导线+器件到 0 再重放 |
| 截图返回旧帧/空帧 | 用显式 tabId；窗口最小化必空；重开会话后先 `zoomToAllPrimitives(tb)` 再拍 |
| 编辑器卡死 100~280 秒 | 用了图形层 `sch_PrimitiveComponent.create()` → 禁用 |
| `create failed!` / delete 返回 false | 偶发：重试 + 等待；删除要等到回读计数为 0；save 前确认已生效 |
| 返回 true 但没生效 | 必须回读确认 |
| `verify_package.py` 硬编码路径 | 改测试副本的路径再跑；不要改写原目录/重建原 ZIP |

## 5. 间距 / 栅格（修订）

- 器件中心 10 的倍数；导线端点 = 引脚实测坐标（可为 5 结尾）；拐点 5/10 栅格。
- 间距按**实测本体 bbox + 引脚 + 文字**做几何检查（`layout_*.py` 的 `bodies`/`pins`）。
- 旧“水平阻容 ≥110”**只适用于 addNetLabel 自动 30 长导线场景**；实体导线不套用（本轮去耦列 50 间距、TPS 0603 80 间距均通过）。
- 旧“安全区 A4 x190~900 y210~640”是保守值；实测可到 x=1050 / y=690（y 向上）；避开标题栏（约 x≥440 且 y≤673）。

## 6. 与铁律/契约的分工

- **`AI-RULES.md`**：什么能做、什么绝对不能做；M15 是新的生成流程规则。
- **`AI-WORKFLOW.md`**（本文件）：怎么做、接口怎么调、踩过哪些坑。
- **`AI-接口契约.md`**：只读检查接口 `lint / snapshot / describe` 的返回结构。
- 生成器（plan → EDA 执行器）是独立脚本集（见交付目录 `02-生成器修改/generator/`）；**检查器仍是只读**，不塞生成/自动修复逻辑。

## 7. 旧流程（历史，不再作为默认）

1) 清空 → 2) 放器件 → 3) 每脚 `addNetLabel`（自动 30 长导线 + 标签）→ 4) NC → 5) Name=Value → 6) DRC/lint。
适用：只想要“网表打印版”、完全不做实体走线的应急画法。F407 旧版 84 标签 / 84 自动导线 / 0 手排走线 即此流程产物。
**新任务（含 2026-12-17 起）用 §2 新流程。**

---

## 8. 小批量重放、断点续跑与统一闸门（2026-12-17 返修轮）

- **不再一次 invoke 做整页**：阶段化——`00_open` → `01_clear_NN`（每批删 ≤8 线+≤4 器件直到空）→ `01_clear_finalize` → `02_place_<块>` → `03_route_<块>` → `04_nc_attrs` → `05_final_read` → gate。
- **每批**：写入 → save/close/open → waitForDocumentReady → waitForAllDocsConsistent → 回读 → 本批相关引脚网表对比 → DRC/lint → 截图 → 写 checkpoint（stage 名、planHash、已完成、回读摘要、截图路径、状态）。**不在白名单里的 DRC/lint 立即停手修本批**。
- **中间态白名单**（只用于未完成的图）：`CHECKFLOATPIN`（NC 未打）、`SHOWDANDLING`（网络未接满）、`ATTRMATCHCODE`（Name=Value 未改）；最终闸门无白名单（必须 DRC 0/lint 0）。
- **续跑幂等**：clear 只在未清空时做；place 跳过已存在位号；wire 用「计划段被现有导线覆盖」判定跳过；flag 按锚点、label 按 net+锚点、NC 按 noConnected、属性按当前值是否合规。
- **统一闸门（程序判定，非打印）**：netlist diff=0、DRC=0、lint=0、planHash 一致、器件/坐标/旋转、地符号数与锚点、标签锚点(pin+30 方向)、导线覆盖/总长、NC 集合、属性、**文字包围盒 0 重叠**（`snapshot()` 的 part_attr/网络名，独立于 lint——**lint 0 ≠ 无文字重叠**）、本轮截图存在；任何硬项失败 exit≠0。有选型 BLOCKED → `PASS_WITH_BLOCKED` 且 `selection_status=BLOCKED`，不得宣称“选型全部通过”。
- **检查器 v9.16.1 只在 invoke 前拼进脚本**（`edaEsbuildExportName.lintJSON()/snapshot()`）；忘了拼 → lint/text 拿不到 → 闸门 FAIL（别把 err 当 0）。
- **无 Value 属性的 IC/连接器符号**（U1/U2/D1/J1/J2 在立创库）：只有 `Name` 属性（要隐藏），不能要求 `Name==Value`。
- **标签锚点**：`addNetLabel` 打在引脚上后锚点在 **pin + 30 × 引脚向外方向**（pinRot 表：0→+x、90→+y、180→−x、270→−y）；回读比对时要用这个锚点，不是 pin 本身。`getAll` 的 `Name` 属性在导线上会有两处（addNetLabel 标签 + 导线组网络名），不能把 24 个都当标签数。
- **文字重叠修复**：TPS 的 C8 从 (800,520) 左移到 (770,520)，配套 C8 两线 x=770 与 VOUT 母线起点 770 → snapshot 文字框重叠 1→0（网表 0 差不变）。改坐标必须同步改所有引用该 x 的导线点。
- **交付包**：自包含（plans/inputs/docs/checker/lib/run_offline.py/run_eda.py/config.json），相对路径 + 显式 config；复制到新空目录再跑；输出目录自动建；`--fresh` 从空页，`--only-final` 只重读+闸门，默认幂等续跑。
