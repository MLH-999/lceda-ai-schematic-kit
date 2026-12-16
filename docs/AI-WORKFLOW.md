# AI 画图工作流（最快路径）—— 立创EDA 专业版

> 配合 `AI-RULES.md`（铁律）与 `AI-接口契约.md`（只读检查接口）使用。
> 目标：**用最少的 EDA 重启/重开，一次 invoke 完成整页原理图**。

## 0. 一句话

**复用已经开着的 EDA 会话：`lceda-pro session list` → `lceda-pro invoke --session <id> --code-file <脚本>`。**

`invoke` 在**已运行**的编辑器进程里执行代码，不重启 EDA、不重新打开工程，所以快。

## 1. 会话命令（不重启 EDA）

```powershell
lceda-pro session list
# → {"sessionId":"d35a419c-...","status":"alive","title":"..."}

lceda-pro invoke --session d35a419c-... --timeout 300000 --code-file build.js
```

- 大脚本用 `--code-file`（`--code` 受 Windows 命令行 ~32KB 限制，会 ENAMETOOLONG）。
- 脚本是一个 async 函数体，`return {...}` 的结果就是 JSON 输出。
- **只有返回 `SESSION_DEAD` 才重启**：启动 `lceda-pro.exe` → `dmt_Project.openProject(工程UUID)` → `dmt_EditorControl.openDocument(页面ID)` → `waitForDocumentReady`。
- 不要每步重启 EDA（重启 + 重开工程要 20~30 秒）。

## 2. 一次 invoke 的骨架（按顺序）

1. **建工程/建板（新任务）**：`dmt_Project.createProject(...)` → `dmt_Board.createBoard()`（自动带 Schematic + Page）
2. **打开图页**：`dmt_EditorControl.openDocument(pageUuid)` → `activateDocument` → `waitForDocumentReady`
3. **清空（如需）**：导线分批删 → 器件分批删 → `save` → close/open → 复核器件数 = 0
4. **放置**：`sch_SourcePrimitiveComponent.add({ projectId, schematicName, pageName, libraryUuid, name, x, y, designator, rotation })`
   - 只用**源数据层**；**禁用图形层 `sch_PrimitiveComponent.create()`**（会卡 100~280 秒）
   - 坐标必须是 10 的整数倍；放之前先做占位预检（见 AI-RULES M7）
5. **关-开同步（关键）**：`sch_Document.save()` → `dmt_EditorControl.closeDocument(pageUuid)` → `openDocument(pageUuid)` → `activateDocument` → `waitForDocumentReady(pageUuid)` → 等 3~4 秒
6. **读引脚**：`sch_PrimitiveComponent.getAllPinsByPrimitiveId(primitiveId)`（pinNumber / pinName / x / y）
7. **打标签**：`sch_SourcePrimitiveAttribute.addNetLabel({ projectId, schematicName, pageName, net, x: pin.x, y: pin.y, rotation })`
   - 打在引脚坐标上（自动生成导线）；**rotation 参数不生效**（实测）：标签方向由引脚方向自动决定（横放器件→水平，竖放器件→竖排）；一根导线只打一个标签
8. **未用脚 NC**：`sch_SourcePin.setNoConnect({ ..., primitiveId, pinId, noConnect: true })`
9. **属性**：Value 显示；Name = Value 的值并隐藏（只改值和可见性，**不动 x/y**）
10. **校验**：`sch_Drc.check(true, false, true)`；`external.figureCheck.lint()`（已装扩展时）或 `edaEsbuildExportName.lintJSON()`（把打包 js 拼进脚本时）
11. **截图**：`dmt_EditorControl.getCurrentRenderedAreaImage()`

## 3. 最快写法（减少往返）

- 整页**一次脚本做完**：放置 → 同步 → 标签 → NC → 属性 → DRC → lint → 截图；不要拆成十几次 invoke。
- 关-开同步每次重建只做 1 次；不要每加一个器件就同步。
- 已装扩展时直接 `external.figureCheck.lint()`，不用把检查器源码拼进脚本。
- 实测：一次 invoke 完成 18 器件 + 55 标签 + 35 NC + DRC + lint，几十秒。
- 需要多次尝试的修复：按 AI-RULES M9 空位搜索/小步长；整页重建一次约 2~4 分钟，**总轮次上限 6 轮**。

## 3.1 不要新建原理图 / 新图页

出错时**不新建原理图、不新建图页**：在**同一张图页**上把器件和导线全删，重新放置元器件（同页重放）。本文的「整页重建」都指这个意思。

例外：删光器件后仍残留网络标号 / 异常信息，**反复两次都除不掉** → 允许**新建一次原理图**，并**删掉旧原理图**。

### 3.1.1 同页重放 SOP（F407 实测教训）

```
① 删全部导线：sch_PrimitiveWire.getAll() → 逐个 sch_PrimitiveWire.delete(primitiveId)
② 删全部器件：sch_PrimitiveComponent.getAll() → 逐个 delete(…)
③ save → closeDocument → openDocument → waitForDocumentReady
④ 回读确认：wires == 0 且 parts == 0（只剩图纸属性）   ← 不确认就重放会出事
⑤ 重新 add 器件（间距 ≥110）→ save → close → open → waitForDocumentReady
⑥ 读引脚 → 加标签 / NC / 属性 → save → close → open → waitForDocumentReady → DRC + lint
```

- **只删器件 ≠ 删干净**：失败的 `addNetLabel` 留下的导线还在（ORPHAN-WIRE）。
  有残留导线时新标签会**锚在引脚上**（文字画进器件本体 → LBL-PIN 36 / SYM-WIRE 16）；干净页面上标签会吸到导线末端（pin 外 30）才对。
- **水平并排的阻容间距 ≥110**：`addNetLabel` 自动拉 30 长导线 + 引脚 stub 30；中心距 100 会顶到相邻引脚线端 → EDA 判「已连到 GND 导线组」→ 标签建失败。
- **DRC 要在 close→open→waitForDocumentReady 之后读**：save 后立刻跑会读到半刷新状态。
- **引脚映射逐脚列全**：漏 `VCAP_1/VCAP_2` 这类特殊脚 → 被误打 NC → 电容悬空网络（SHOWDANDLING）。

## 4. 常见坑（都踩过）

| 现象 | 原因 / 处理 |
|---|---|
| `add` 后 `getAll()` 读不到新器件、报 DUPLICATE_DESIGNATOR、标签坐标旧 | 缺 close/open 同步 → 必须 save → close → open → waitForDocumentReady |
| `addNetLabel` 返回 false / PARAM_INVALID「网络名冲突…导线组」 | 该脚被（残留）导线连到别的网络 → **清空重放**；目标坐标被占 → 挪器件，不改标签 |
| 标签锚在引脚上、文字画进器件本体 | 页面有残留导线 → 必须删导线+器件到 0 再重放 |
| 水平排阻容的标签建不上 | 间距 100 太紧 → 改 ≥110 |
| DRC 报 NETOBJECTONGRID | 坐标不是 10 的整数倍 |
| 图纸尺寸改不了 | `modifySchematicPageTitleBlock` 返回 true 但不生效 → 需 UI 改 |
| 编辑器卡死 100~280 秒 | 用了图形层 `sch_PrimitiveComponent.create()` → 禁用 |
| 截图返回旧帧 | 缓存帧（md5 相同即缓存）→ 重新截图/换接口 |
| 返回 true 但没生效 | 必须**回读确认**（如 Page Size） |
| 改脚本坐标没变化 | `str.replace` 静默失败 → 正则匹配 + 回读校验 |

## 5. 最小示例（build.js 骨架）

```javascript
// build.js —— 整个文件是一个 async 函数体；用 --code-file 传入
const PID = "工程UUID", SCH = "Schematic2", PAGE = "P1", PAGEID = "图页UUID";

// ① 放置
for (const p of PARTS) {
  await eda.sch_SourcePrimitiveComponent.add({
    projectId: PID, schematicName: SCH, pageName: PAGE,
    libraryUuid: p.lib, name: p.name, x: p.x, y: p.y,
    designator: p.des, rotation: p.rot
  });
}
await eda.sch_Document.save();

// ② 关-开同步
await eda.dmt_EditorControl.closeDocument(PAGEID);
await eda.dmt_EditorControl.openDocument(PAGEID);
await eda.dmt_EditorControl.waitForDocumentReady(PAGEID);

// ③ 读引脚 → 打标签（打在引脚坐标上，自动出线）
//    const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id);
//    await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId: PID, schematicName: SCH, pageName: PAGE, net, x: pin.x, y: pin.y, rotation });

// ④ NC、属性显示、DRC、lint 全在同一段里做完
const drc = await eda.sch_Drc.check(true, false, true);
const lint = await edaEsbuildExportName.lintJSON();   // 或 external.figureCheck.lint()
return { drc, lint };
```

## 6. 与铁律的分工

- **`AI-RULES.md`**：什么能做、什么绝对不能做（只挪器件、不动标签/文字、停止规则、BOM 先核实……）
- **`AI-WORKFLOW.md`**（本文件）：怎么做最快、接口怎么调、踩过哪些坑
- **`AI-接口契约.md`**：只读检查接口 `lint / snapshot / describe` 的返回结构

> 调用方 system prompt 建议：「开工前先读 `AI-RULES.md` 和 `AI-WORKFLOW.md` 并遵守」。
