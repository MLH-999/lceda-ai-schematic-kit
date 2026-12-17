# 1217 生成器改造验收 — 索引

任务书：`C:\Users\Administrator\Documents\kimi\Workspaces\LR2012+PA（8W）+参赛\DeepSeek-原理图生成器改造与双图复验任务书.md`
执行：2026-12-17（DeepSeek，root lead）　工具：立创EDA 专业版 4.1.128 + `lceda-pro invoke`

## 一眼看结果

| | F407 A/B 复验 | TPS62933F 新增验证 |
|---|---|---|
| 工程 / 页 | `3f0bb603…` Board2/Schematic2/P1 `6f568a857b97b2da` | `42bcbf1f…`（新工程）Board2/Schematic2/P1 `95dbdc12c9e71ea2` |
| 器件 | 27（同旧版） | 14 |
| 标签 addNetLabel | 84 → **12** | 0（全部导线；VIN_12V/VOUT_5V 为导线网络名） |
| 地符号 | 0 → **18** | **7** |
| 导线 | 84 段自动引线 → **65 条 create / 42 组 / 132 段** | **33 条 create / 13 组 / 63 段** |
| NC | 76（同旧版） | 1（U1.1 RT 悬空=500 kHz） |
| 网表逐脚对比 | **0 差异 / 160 脚** | **0 差异 / 34 脚** |
| DRC | **0** | **0** |
| lint v9.16.1 | **0** | **0** |
| 截图 | `03-F407-AB复验/F407-新版-最终截图.png` | `04-TPS62933F-新增验证/TPS62933F-最终截图.png` |

**不足（如实）**：仍不是工程师手画级“人味”；生成器是“计划驱动执行器 + 离线验证”，布局/走线仍是按板人工设计，不是自动 place & route；TPS 有平面交叉与一处数值文字偏挤；TPS 的电感 DCR/DC-bias 有效容值待核、未实测效率温升。详见 `05-最终自审/自审报告.md`。

## 目录

- `01-现状与基线/` — 10:37 只读回读的 F407 基线（27/84/84/76，DRC0/lint0）、旧版截图、旧生成端散装脚本复原、`基线说明.md`
- `02-生成器修改/` — `README.md`（改了什么）、`plans/`（6 份计划 JSON）、`generator/`（layout_*.py、build_*.js、sim、verify…）、`checker/`（v9.16.1 vs 原文件）、`docs-updated/`（修订后的 AI-WORKFLOW / AI-RULES / 铁律-合并版）、料号证据
- `03-F407-AB复验/` — `F407-AB复验报告.md`、新旧截图、局部截图、`POC/`（晶振/LDO/复位三块 POC 截图+日志）、网表对比 JSON、最终回读 JSON、补丁日志
- `04-TPS62933F-新增验证/` — `TPS62933F-资料与选型核实.md`、`TPS62933F-分区BOM.md`、`TPS62933F-DesignIntent.md`、`_research/`（TI 手册 PDF+文本）、截图、网表对比、最终回读、构建日志
- `05-最终自审/` — `自审报告.md`、`文件树.txt`、`复核命令与输出索引.md`

## 最值得先看的 5 个文件

1. `05-最终自审/自审报告.md` — 逐条对照任务书 + 不足
2. `03-F407-AB复验/F407-AB复验报告.md` — A/B 对比 + NC 审核 + POC
3. `04-TPS62933F-新增验证/TPS62933F-资料与选型核实.md` — 数据手册依据 + 计算 + 选型
4. `02-生成器修改/README.md` — 生成逻辑改了什么 + 检查器 bug 修复
5. `02-生成器修改/plans/F407-route-plan.json` — 每条线的 WIRE/LABEL 与理由

## 验证口径

- 网表：`JSON.parse(await sch_Netlist.getNetlist("JLCEDA"))` 的 `components[].pinInfoMap[].net`，逐脚 `ref.pin → net` 与目标比。
- DRC：`sch_Drc.check(true,false,true)`，在 save→close→open→waitForDocumentReady→waitForAllDocsConsistent 之后读。
- lint：`eda-overlap-ext` **v9.16.1**（本轮修了 `line` 多段解析 bug；`index.v9.16.1.js` 拼进 invoke 执行）。
- 截图：`zoomToAllPrimitives(tabId)` + `getCurrentRenderedAreaImage(tabId)`（显式 tabId；窗口最小化时为空帧）。
