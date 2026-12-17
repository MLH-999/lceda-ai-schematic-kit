# 02 生成器修改 — 从“逐脚标签打印器”到“先规划、再画图”

## 一句话

新生成器 = **板级设计规格（块/网表/坐标）→ 三份落盘计划 → 离线几何+连通性仿真 → EDA 执行器（放置→读引脚→实体导线→地符号→标签→NC→属性）→ 回读验证（网表/DRC/lint/截图）**。
本轮两块板（F407 复验、TPS62933F 新板）用的是**同一套执行器逻辑**（`build_*.js` 模板相同，只是 plan 数据不同）。

## 文件

| 文件 | 作用 |
|---|---|
| `plans/F407-design-intent.json` / `TPS62933F-design-intent.json` | **Design Intent**：功能块 id / refs / purpose / localNets / 信号路径 / 未用脚与 NC 理由 |
| `plans/F407-placement-plan.json` / `TPS62933F-placement-plan.json` | **Placement Plan**：每件坐标、旋转、所属块、理由；实测 bodies/pins；策略说明 |
| `plans/F407-route-plan.json` / `TPS62933F-route-plan.json` | **Route Plan**：每条 WIRE 的 net/折线/理由；LABEL 清单；地符号清单；WIRE vs LABEL 规则 |
| `generator/layout_f407.py` / `layout_tps.py` | 板级布局定义（器件表+引脚偏移+本体 bbox+导线折线+地符号）＋**离线检查**：本体相交、导线穿体、地符号压线、不同网导线重叠/误触、**连通性仿真 → 与目标网表逐脚比对** |
| `generator/mk_build_f407.py` / `mk_build_tps.py` / `mk_tps_phase2.py` | 由 layout json 生成 EDA 执行脚本 `build_*.js`（把 plan 嵌进脚本） |
| `generator/build_f407.js` / `build_tps.js` / `tps_phase2.js` | EDA 执行器：清空→放置→save/close/open→读引脚比对计划→create 导线→addNetFlag→addNetLabel→setNoConnect→属性→save/close/open→回读 DRC/lint/网表/截图 |
| `generator/verify_f407.js` | F407 最终只读回读（计数/DRC/lint/网表/截图） |
| `generator/patch_f407.js` | 首轮 build 之后的定点补丁（C7 属性、C14 地符号改位、R2 移位、4 个 GND 标签→走线+符号） |
| `generator/sim_f407.py`、`check2.py` | 离线连通性仿真（0 差异才允许动 EDA）、标签自动线/引脚干扰检查 |
| `generator/run.ps1` | invoke 封装：把 `eda-overlap-ext/js/index.js`（v9.16.1）拼在脚本前 → `lceda-pro invoke --session … --code-file` → 解析 JSON / 解 PNG |
| `checker/index.v9.16.1.js`、`index.v9.16.0.orig.js` | 检查器 v9.16.1 与修改前原文件 |
| `tps_lcsc_evidence.json` | TPS 14 个料号的 EDA 综合库返回证据 |

## 哪些是生成逻辑、哪些只是文档

**生成逻辑（代码）**
1. `layout_*.py`：板级“设计 → 计划”的生成与**离线验证**（几何冲突 + 连通性仿真/目标网表比对）。
2. `mk_build_*.py` → `build_*.js`：真正的 EDA 写图执行器——放置/走线/地符号/标签/NC/属性，全部由 plan 驱动；含重试、回读、网表比对。
3. `eda-overlap-ext/js/index.js` v9.16.1：**只修了一个只读解析 bug**（见下），职责仍是只读 lint/snapshot/describe；**没有**新增写图、自动修复、候选布局接口。
4. `verify_f407.js`：最终验收回读。

**文档（同步修订）**
- `eda-overlap-ext/AI-WORKFLOW.md`、`AI-RULES.md`（也拷到 `docs-updated/`）：把“逐引脚 addNetLabel 默认主流程”改成 **先规划再画图、局部实体导线、标签只用于合适连接、GND 用地符号**；保留旧实测安全约束（清空到 wires=0&&parts=0、save→close→open→waitForDocumentReady、回读、DRC 在重开后读、Name=Value、间距适用场景）。
- 本目录 README、`03/04/05` 报告。

## 检查器 v9.16.1 修了什么（只读解析 bug）

**现象**：POC-HSE 里 3 条实体导线（XI 带 1 个 T 分支、XO 带 1 个 T 分支）明明没有穿过 Y1 本体，lint 却报
`SYM-WIRE 器件压导线：Y1 本体被一段导线穿过 (320,280)-(360,320)（落入 21.9 单位）`。

**根因**：`sch_PrimitiveWire.getAll()` 返回的 `line` 是**平铺的段列表** `[x1,y1,x2,y2, x3,y3,x4,y4, …]`（每 4 个数一段，后一段不接前一段）；`create()` 返回的是嵌套 `[[x1,y1,x2,y2], …]`。
v9.16.0 的 `collectWires()` 与 `runChecks()` 的 `apiSegs` 都按 `k += 2` 滑动（当折线点链），于是把相邻两段的端点误连成**斜线段**（例如 (340,380)→(310,250) 的假斜线正好穿过 Y1 本体 21.9 单位）。

**修法**：新增 `wireLineSegments(line)`：嵌套数组按段取；扁平数组按 4 元组切段（`length%4==0`），并替换 `collectWires()` 与 `apiSegs` 两处解析。**不改任何判定阈值/规则/输出结构**；`EXT_VERSION` 与 `extension.json` version → `9.16.1`。

**验证**：同状态重跑 `lintJSON()` → `counts {}`（SYM-WIRE 消失）；F407 最终 lint 0（132 段实体导线）；TPS 最终 lint 0（63 段）。
diff：`checker/index.v9.16.0.orig.js` → `checker/index.v9.16.1.js`（+1121 字节；`wireLineSegments` 函数 + 两处调用 + 版本号）。

## 本轮踩坑 → 生成器规则（都已固化进代码）

| # | 现象 | 结论/做法 |
|---|---|---|
| 1 | `addNetFlag` 锚点压在器件引脚上 → DRC **OVERLAPPIN** | 地符号必须离开引脚，用导线连过去 |
| 2 | 地符号 rot180 的符号线在锚点 y 增大一侧；导线从 y 大侧进锚点 → lint **FLAG-WIRE** | 导线要**水平**或从 y 小侧进锚点（`layout_*.py` 离线检查 FLAG-WIRE） |
| 3 | `create(pts, 'XI')` 建主段后再 `create(branch, 'XI')` → DRC **ONENETNAME**（XI、XI） | 同一 WIRE 组**只有第一段传 net**；分支不传 net，落在已有导线上自动跟随 |
| 4 | 页面上有地符号时，GND 文本标签 → lint **LBL-GND** 多余 | 全局 GND 一律三横线地符号；不用 GND 标签 |
| 5 | 属性批处理偶发漏改（C7 的 Name 仍是料号）→ DRC **ATTRMATCHCODE** | 属性改完要回读；回读发现 `Name != Value` 的单独补 |
| 6 | 地符号接好后 wire.net 仍是 `""`（flag 只给连通/网表，不给导线 `net` 字段）→ lint **WIRE-DANGLE** 报“无网络名的游离端点” | 无网名的 GND 导线**不能留裸端点**：端点要么在引脚、要么在另一段导线上；TPS 输出 GND 母线左端补了一个地符号（7 个符号） |
| 7 | `save()` 后立刻 DRC 会读到半刷新（ATTRMATCHCODE/floatPin 全量） | close→open→waitForDocumentReady→waitForAllDocsConsistent 再读 |
| 8 | 截图 `getCurrentRenderedAreaImage()` 偶发旧帧/空帧 | 用 `zoomToAllPrimitives(tabId)` + `getCurrentRenderedAreaImage(tabId)`（显式 tabId）；窗口最小化时必空；必要时重开会话后再拍 |
| 9 | invoke 600 s 超时后结果被丢弃 | 长任务以“重开会话后只读回读”为准；最终状态见 `03/04` 的回读 JSON |
| 10 | 多步写操作偶发 `create failed!` / delete 返回 false | 重试 + 等待；删除要等到回读计数真的变 0；save 前确认 |

## 生成器仍没做到的（如实）

- 布局/走线坐标仍是**按板人工设计**（写在 `layout_*.py` 的 PARTS/WIRES 表里，经离线检查），不是从网表自动 place & route；“泛化”体现在：**同一套计划格式 + 同一套执行器/验证器** 能跑新板（TPS），而不是“任意网表一键出图”。
- 没有自动避障布线器；TPS 的 U1 右侧线密度大，有平面交叉（无结点、不连通）。
- 没有“像人”的图面规则库（网络名文字位置由 EDA 自动摆，个别偏挤）。
- 未把生成器接回扩展包（`eda-overlap-ext` 仍是只读检查器；生成器是独立脚本集）。
