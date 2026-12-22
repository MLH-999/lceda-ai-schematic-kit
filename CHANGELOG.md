# CHANGELOG

## 2026-12-22 DSF1214 手持风扇板 PCB 尝试失败，转向直接生成 .epro

- 新增 `acceptance/20261222-dsf1214-fan-pcb-fail/`：TEST04-B 盲测任务书原文、DSF1214 手绘风扇板原理图截图（标签式、不规范）、PCB 半成品截图（器件已摆放、大量飞线未布通）。
- 实验结论：低成本模型直接驱动 EDA 完成多芯片板 PCB 在 120 min 限时内不可行（同会话单芯片 TPS63020 板 RC30.2-TEST2 曾 PASS）；原理图能画完但不符合工程规范。
- 决策：改用"直接生成 .epro 工程文件"的路线，相关 skills 包开发中；本目录为转向决策的实证依据。
- 根 README 增加本次失败实验入口。未做任何制板、电气或实物验证；如实归档，不美化结果。

## 2026-12-21 一主线一支线：RC30.3 效果 + LR2012＋8W PA 半成品

- 主线：新增 `acceptance/20261221-rc30.3-dsf1214/`：RC30.3 联用包 ZIP、独立设计提示词、TPS63020 原理图效果、PCB 顶／底面效果。
- 主线记录用户结论：最新 **DSF1214 合格**；截图标注 `DeepSeek-V4.1-FLASH-1214`、总耗时 1 h 45 min、基本合格。
- 主线 RC30.3 重点：局部地回流、VINA 实际线长、控制地路径、保存重开后的逐脚网表和整工程 closeout；适配双层升降压板可使用 cluster 自动试排。
- 支线：新增 `acceptance/20261221-lr2012-pa8w-branch/`：LR2012＋8W PA 的 P21、P22、P23 原理图最终截图、工程页树截图、手工 PCB 半成品截图和 AI 布线建议。
- 支线状态：原理图已由 AI 完成；PCB 由用户手工绘制中，截图仍有飞线，**尚未做阻抗匹配**；AI 建议包含线宽规则、实际天线网络 `$21N109`、微带等效电感及 JLC04101H-3313A 50Ω 参数。
- 根 README 同步改为一主线一支线入口，并保留“智能三档调速手持风扇控制板”下一步计划。
- 本次提交是工具包、效果和过程稿归档，未在上传机器重新复跑包内测试；不新增带载、温升、效率、EMI、阻抗匹配或实物验证结论。

## 2026-12-18 Kimi 独立复核与优化前后图文成果

- 新增 `docs/KIMI-GUIDED-EVOLUTION.md`：Kimi K3.1 Pro 指导 DeepSeek 的架构演进、F407 初版/最终版、TPS 文字重叠修前/修后、真实 EDA 性能对照与验证边界。
- 新增 `docs/images/evolution/` 5 张真实项目截图，不使用虚构效果图。
- 新增 `acceptance/1217-generator-rework/15-Kimi独立复核与图文成果/`：仓库当前 RC2 ZIP 独立解压复核与 4 份日志；执行器 107、器件工具 53、RC2 流程 41、最小示例 5，全部 0 FAIL（离线 / Mock）。
- 根 README 增加 RC2 易启动、图文对照和独立复核入口；不重复添加已合并的易启动 ZIP。
- 新电路真实 EDA、真实库 API 与其他 LLM 泛化仍待试用；本次提交不修改执行器、Schema 或测试逻辑。


## 2026-12-18 第 6 轮 v3.1.0-rc2（真实料号预检 + 符号几何获取 + 核心器件说明书 + PCB 沙盒意图；仅离线/mock）

- **easystart 文档已合并**（docs-only，来自 lceda-ai-schematic-kit-v3.1.0-rc2-easystart.zip）：新增根目录 START_HERE.md（用户一句话入口）；README.md / canonical/README.md / LLM_GUIDE.md / PROMPT.md / PCB_SANDBOX_INTERFACE.md 增补 3 条试用硬要求（prepare 后再次 spec-check；试用流程 layoutIntent 必填；料号核验边界）；移除 AGENT_START_HERE.md（被 START_HERE.md 取代）。合并后 66 个文件与 easystart zip **逐字节一致**；新 zip sha256 6f5e3672fbd4a9b985cdb2ef366f4624881d61b549c82f2c7fabb9b10006fa40。代码/工具/Schema/测试/示例未变。

- `device_tool.py`（新）：`check-lcsc`、`inspect`（库 API 优先 / 授权 scratch 回退）、`prepare`、`spec-init`、`spec-check`；`plan_tool.py` 增 `inspect-devices`、`prepare`、`check-parts`、`pcb-intent`。
- `lib/devicegeom.py`（rot 变换 0/90/180/270）、`lib/deviceprobe.py`（只读库 API / scratch JS）。
- `device_spec.schema.json`（`device-spec/1`）+ `device_spec.example.json`；`PCB_SANDBOX_INTERFACE.md`（`pcb-intent/1`）；plan 可选 `layoutIntent`。
- `examples/device-geometry/`、`examples/device-spec/`、`examples/pcb-intent/`。
- `tests/test_device_tool.py` 53 PASS、`tests/test_rc2_flow.py` 41 PASS、`test_executor.py` 114 PASS → **208 PASS / 0 FAIL**。
- `release/lceda-ai-schematic-kit-v3.1.0-rc2.zip`。
- 未重跑真实 EDA；新电路真机与泛化未验证；执行器逻辑未改。


## 2026-12-17 第 5 轮 v3.1.0-rc1 其他 LLM 试用版扩展包（executor v3.1.0-rc1，仅离线/mock）

- 通用 `--plan` 入口（run_offline / run_eda / plan_tool init|validate|hash）；`--fresh` 需 `--allow-clear`；pageIdentity 校验；非 fresh 只续跑。
- 原子任务：两脚器件两侧 → 一次本地检查 → 一个检查点；IC 按目标网络；标签按 net；rail 先写；side1 失败不写 side2。
- 分层 DRC：F407 54→12、TPS 25→8 次全量 DRC；原子只做局部检查；异常诊断 +1 次。
- `lib/plancheck.py` + `plan.schema.json` + `plan.example.json` + `LLM_GUIDE.md` + `PROMPT.md` + `examples/minimal-atomic/`。
- perf.json 新字段（write/read/total invokes、fullDrcCalls/TriggerStages、atomicTaskCount/checkpointCount、closeOpen/timeout/recovery、各段 wall、llmCallsDuringReplay、evidence mock|real）。
- tests 112 PASS / 0 FAIL（含包外 zip 解压复跑）；修复 5b/3b 恒真断言。
- release zip：`acceptance/1217-generator-rework/13-其他LLM试用版扩展包/release/lceda-ai-schematic-kit-v3.1.0-rc1.zip`。
- 未重跑真实 EDA；新电路真机与泛化未验证。


## 2026-12-17 第 4 轮执行器提速与模型无关扩展包（executor v3.0.0）

- `run_eda.py`：checkpoint 以 `planHash+executorVersion+stageId+fp` 为准，已完成阶段续跑 **0 invoke**；`00_open` 状态对账（STATE_CONFLICT / partial / inFlight / assumedDone）；`--fresh` 新 run。
- `lib/jsgen.py`：普通批不 close/open（save→wait consistent→回读→netcheck→DRC/lint→截图）；route 子批 ≤4 线/≤2 地/≤2 标签；`stage_block_check` 块级只读检查；`stage_nc`/`stage_attr` 分批；`stateFp()` 状态指纹；`stage_clear_batch` 用 `delete(ids[])` 批量数组删除。
- 超时协议：`REQUEST_TIMEOUT` → 只读探测 → 有进展重发幂等子批 / 连续 2 次无进展 `EDA_TIMEOUT_NO_PROGRESS`。
- `tests/test_executor.py`：31 PASS（FakeEda mock：续跑 0 invoke、planHash 变不跳过、STATE_CONFLICT、超时协议、拆分不改计划、无 LLM 依赖、空帧 gate FAIL）。
- 结果：F407 PASS 17/17、TPS PASS_WITH_BLOCKED 17/17（7 BLOCKED 保留）；单 attempt fresh 586.7s / 326.0s（v2: 837s TPS、F407 同口径 823s→281s）；无操作续跑 1 invoke / 74+36 SKIP。
- 证据目录：`acceptance/1217-generator-rework/12-执行器提速与模型无关扩展包/`。


## 2026-12-17 第 3 轮最终闭环返修

- `generator/repro`：`stage_final_read` 增加 `getPngFile(2400)` 导出（`pngExport` → `shots/05_final_export.png`）；`run_eda.py::_gate()` 用本轮导出图 + PIL `png_nonblank()` 真实计算 `final_nonblank`；空帧 FAIL；`config.timeoutSec=420`。
- TPS 计算 `derivedFacts.UVLO` 成为 UVLO 文案单一来源；docs/plans 统一 `VSTART≈8.52 V / VSTOP≈7.51 V`；`run_offline.py` 加旧措辞/数值断言。
- `run_offline.py --out <dir>` 自动建目录并写 `<dir>/offline_result.json`；README 写清 20 PASS（干净副本）/ 22 PASS（带双图回读）。
- 第 3 轮复跑目录 `1217_final_clean_repro`：`gate_summary.status=PASS_WITH_BLOCKED`、`drawing_pass=true`；F407 PASS 17/17、TPS PASS_WITH_BLOCKED 17/17；BLOCKED 7 条保留。


## 2026-12-17 返修与最终闭环（第二轮）

- 新增 `generator/repro/`：自包含可复现包（canonical plans + inputs + checker v9.16.1 + offline 几何/连通性仿真 + 小批量 EDA 执行器 + 统一闸门）；入口 `run_offline.py`、`run_eda.py --board both --fresh`。
- 新增 `acceptance/1217-generator-rework/06-返修与最终闭环/`：TPS 计算说明书（人读+机读 28 条）、R1 引脚路径纠正、文字重叠修前/修后、独立复跑日志、最终验收表、BLOCKED 明细。
- TPS：C8 x=800→770（消除 10pF×53.6kΩ 文字重叠），7 地符号折回 layout/plan/build；F407：全部 patch 折回 canonical。
- 闸门：F407 PASS（17/17）、TPS PASS_WITH_BLOCKED（17/17；selection BLOCKED 7 条）→ `drawing_pass=true`、`status=PASS_WITH_BLOCKED`。
- 文档：AI-WORKFLOW §8、AI-RULES M15.6（小批量闭环/统一闸门/文字包围盒审计/无 Value 属性符号/标签锚点 pin+30）。

## v9.16.1（2026-12-17，生成器改造）

- 检查器 `js/index.js`：新增 `wireLineSegments()`，修 `getAll().line` 平铺段列表被当折线点链解析的只读 bug（多段实体导线误报 SYM-WIRE）。规则/阈值/只读接口不变。`extension.json` 版本 9.16.1。
- `AI-RULES.md` 新增 M15「先规划，再画图」；`AI-WORKFLOW.md` 重写为新流程（局部实体导线 / 跨区标签 / GND 地符号 / 网表逐脚对比）。
- 新增 `generator/`（计划驱动的生成器：layout_*.py → plans → build_*.js → 离线仿真/回读验证）与 `acceptance/1217-generator-rework/`（F407 A/B 复验 + TPS62933F 新板 全量验收材料）。
- 实测：F407 27 件 / 12 标签 / 18 地符号 / 65 条 WIRE（132 段）/ 76 NC → 网表 0 差异 / DRC 0 / lint 0；TPS62933F 14 件 → 网表 0 差异 / DRC 0 / lint 0。
- 说明：`release/eda-overlap-ext-v9.16.0.zip` 为上一版保存点，未重建；v9.16.1 以源码与验收材料为准。

## v9.16.0 — 2026-12-17 ·「1217 第一成品扩展包」

只读版。

- **findings 删掉 `fix` / `suggestion`**（不再给方向、坐标、建议）
- **删除全部写操作函数 / 写接口**：`applyFix`、`autoFix`、`safeFix`、`resolveOverlap`、`planPortNames`、`triage`
  - 连带删除：`suggestForText`、`scoreTextChecks`、`offendersOf`、`TEXT_MOVABLE_KINDS`、`FIX_FONT_*`
  - 删除 `cli-apply.js`
  - `js/index.js` 不再出现 `.modify(` / `.delete(` / `.create(` / `save(`
- 外部 API 只剩：`lint` / `snapshot` / `describe`
- 新增 `AI-RULES.md`（铁律 M0~M14）、`AI-WORKFLOW.md`、`snippets/free_space_scan.js`、`snippets/small_step_scan.js`
- `AI-接口契约.md` / `README.md` / `extension.json` 同步改为只读
- `test-sim.mjs` 增加 v9.16.0 只读契约断言；`verify_package.py` 增加只读门禁

## v9.15.1（上一版，未入库）

- 有 `applyFix / autoFix / safeFix / resolveOverlap / planPortNames / triage` 等写接口
- findings 带 `fix`（方向、dx/dy、目标坐标）与 `suggestion`
