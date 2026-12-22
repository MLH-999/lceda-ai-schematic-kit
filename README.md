# 立创EDA AI 设计套件 · RC30.3 效果更新

> 让 AI（LLM）在 **立创EDA 专业版** 里完成原理图、PCB 试摆／布线、规则检查与证据闭环的一套工具链和实测记录。
> 资料时间：2026-12-14 ~ 2026-12-21 ｜ 最新联用包：**RC30.3（DSF1214）** ｜ 立创EDA 专业版 4.1.128

## 最新提交：DSF1214 风扇板 PCB 尝试失败与 epro 直生转向（2026-12-22）

- **[失败实验存档](acceptance/20261222-dsf1214-fan-pcb-fail/README.md)**：低成本模型 DeepSeek-V4.1-FLASH-1214 限时独立完成手持风扇控制板（TEST04-B）——原理图勉强完成但不规范（标签式画法），PCB 失败（器件已摆、大量飞线未布通）；同会话单芯片 TPS63020 板曾 PASS，说明多芯片板超出当前直驱 EDA 能力。
- **决策：改用"直接生成 .epro 工程文件"的方式**，相关 skills 包开发中。本实验即为转向的实证依据。
- 未做任何制板或实物验证；失败过程如实归档，含任务书与两张真实截图。

## 上一轮：一主线一支线（2026-12-21）

- **主线 · 工具链效果**：[RC30.3 DSF1214 效果包](acceptance/20261221-rc30.3-dsf1214/README.md)——最新 `LCEDA-RC30.3.zip`、独立设计提示词、原理图与 PCB 顶／底面真实效果截图；用户结论 **DSF1214 合格**。
- **支线 · LR2012＋8W PA 参赛板**：[P21～P23 与 PCB 半成品](acceptance/20261221-lr2012-pa8w-branch/README.md)——AI 已完成原理图，PCB 由用户手工绘制中；AI 提供布线规则、射频网络和阻抗参数建议，当前**尚未做阻抗匹配**。
- 下一步计划：**智能三档调速手持风扇控制板**，继续探索低成本 AI 模型完成真实硬件设计的能力。

> 本提交同时归档“工具链效果”和“参赛板过程稿”。两边都不是制板放行：主线未在上传机器重新复跑包内测试；支线 PCB 仍是半成品，射频、带载、温升、EMI 与实物验证均未完成。

### 主线详情：RC30.3 · DSF1214 合格效果

- 截图标注 `DeepSeek-V4.1-FLASH-1214`、总耗时 **1 h 45 min**、基本合格。
- 当前 RC30.3 ZIP：`acceptance/20261221-rc30.3-dsf1214/LCEDA-RC30.3.zip`，SHA256 `33e3426e321c70f9768bdb347b7814b08e522e18b8a1fc3f392af31ef3a705e8`。

## 上一轮成果：RC2 易启动 + 优化前后图文对照

- **[Kimi K3.1 Pro 指导 DeepSeek：原理图从“网表打印版”到模型无关工具链](docs/KIMI-GUIDED-EVOLUTION.md)**——真实修前/修后截图、质量闸门、速度对照和验证边界。
- **[RC2 一句话使用入口](acceptance/1217-generator-rework/14-其他LLM试用版扩展包-rc2/START_HERE.md)**——规则已封进包内，用户只下电路任务，EDA 写入前单独授权。
- **[Kimi 独立复核记录](acceptance/1217-generator-rework/15-Kimi独立复核与图文成果/README.md)**——仓库 ZIP 独立解压复跑：107 + 53 + 41 + 5 PASS，0 FAIL（离线 / Mock）。
- 历史 RC2 ZIP：`acceptance/1217-generator-rework/14-其他LLM试用版扩展包-rc2/release/lceda-ai-schematic-kit-v3.1.0-rc2.zip`，SHA256 `6f5e3672fbd4a9b985cdb2ef366f4624881d61b549c82f2c7fabb9b10006fa40`。

> 下方保留第一成品扩展包与历史资料。RC2 的新电路真实 EDA 和其他 LLM 泛化仍待试用，不宣称已经全部验证。

---

## ⚠️ 实话实说：现在做到哪一步

**做到的：**
- `lceda-pro invoke --session` 一次跑完：建工程 → 放器件 → 打网络标签 → NC → 属性 → DRC → lint → 截图
- **器件不重叠、DRC 0、lint 0**（五闸门）
- BOM 里每个料号都在立创商城逐条核实（HTTP 200 + 页面标题含型号）

**没做到的 / 不够好的：**
- **不够「人味」**。现在是「标签式」画法：连接全靠网络标签，只有 `addNetLabel` 自动生成的 30 长引线，
  **没有真正的走线、没有信号流分区、没有射频匹配网络** —— 看着像「网表打印版」，不是工程师手画的那种。
- 所以这套目前只能保证「**不出错**」，还保证不了「**像人画的 / 参考设计级**」。
- 离「低成本 LLM 短时间出高质量原理图」还差 **配方 + 生成器 + 网表校验** 三件套，见文末 [Roadmap](#roadmap)。

---

## 里面有什么

| 路径 | 内容 |
|---|---|
| `release/eda-overlap-ext-v9.16.0.zip` | **成品扩展包**（直接导入立创EDA用，61,708 字节） |
| `eda-overlap-ext/` | 扩展源码 + `test-sim.mjs` + `verify_package.py` |
| `docs/铁律-合并版.md` | **铁律 M0~M14**（原 R1~R38 36 条合并为 15 条） |
| `docs/AI-WORKFLOW.md` | 最快画图流程（复用 EDA 会话的 invoke、同页重放 SOP、踩坑表） |
| `docs/AI-接口契约.md` | 只读接口契约（lint / snapshot / describe） |
| `docs/boards/` | 各板 BOM、完成记录、修复记录 |
| `docs/history/` | 交接文档 / 注意事项（过程史料） |
| `docs/保存点-1217第一成品扩展包.md` | 保存点说明 + SHA-256 |
| `images/` | 各板截图 |
| `CHANGELOG.md` | 版本变更 |

### 截图

| | |
|---|---|
| ![STM32F407VET6 系统板](images/STM32F407_FINAL.png) | ![STM32F103C8T6 系统板](images/STM32F103C8T6_系统板.png) |
| **STM32F407VET6 系统板**（27 器件）— DRC 0 / lint 0 | **STM32F103C8T6 系统板**（18 器件）— DRC 0 / lint 0 |
| ![三颗 DCDC](images/三颗DCDC_A3.png) | ![STM32F103 最小系统板 V74](images/STM32F103C8T6_最小系统板_V74.png) |
| **三颗 DCDC 电源板（A3）** — 32 器件 | **STM32F103C8T6 最小系统板 V74** — 当时全绿 |

---

## 快速开始

1. 立创EDA → 扩展管理器 → 导入 `release/eda-overlap-ext-v9.16.0.zip` → **完全退出再重开立创EDA**（扩展 JS 不热更新）。
2. 读 `docs/铁律-合并版.md`（硬约束）+ `docs/AI-WORKFLOW.md`（最快怎么干）。
3. 复用已在跑的 EDA 会话，不重启：
   ```powershell
   lceda-pro session list
   lceda-pro invoke --session <sessionId> --timeout 300000 --code-file build.js
   ```
4. 自己验证（在 `eda-overlap-ext/` 里）：
   ```bash
   node --check js/index.js
   node test-sim.mjs        # ALL ASSERTIONS PASSED
   python verify_package.py # PACKAGE OK
   ```

---

## 扩展包 v9.16.0（只读）

### 包内 10 个文件

| 文件 | 大小 | 说明 |
|---|---:|---|
| `extension.json` | 996 | 清单：name / uuid / version 9.16.0 / entry / 菜单 |
| `js/index.js` | 98,821 | 全部检查逻辑，零依赖，**只读** |
| `AI-RULES.md` | 20,067 | 铁律 M0~M14 完整版（= `docs/铁律-合并版.md`） |
| `AI-WORKFLOW.md` | 8,166 | 最快画图流程 + 同页重放 SOP + 踩坑表 |
| `AI-接口契约.md` | 7,245 | 只读接口契约 |
| `README.md` | 14,516 | 用户向说明、规则判据、已知限制 |
| `cli-lint.js` | 349 | `return await external.figureCheck.lint();` |
| `cli-describe.js` | 361 | `return await external.figureCheck.describe();` |
| `snippets/free_space_scan.js` | 3,070 | 空位搜索（铁律 M9 ①） |
| `snippets/small_step_scan.js` | 1,362 | 小步长扫描（铁律 M9 ②） |

### 外部接口：只有 3 个，全部只读

| 接口 | 作用 |
|---|---|
| `external.figureCheck.lint()` | 扫描当前页 → 问题清单 |
| `snapshot()` | 原始几何数据 `{bodies, wires, texts, netSyms}` |
| `describe()` | 页面结构摘要（器件 / 网络 / 文字） |

`lint()` 返回：

```json
{
  "ok": true, "version": "9.16.0", "summary": "…", "counts": {},
  "findings": [{
    "id": "SYM-SYM#1", "rule": "SYM-SYM", "severity": "BLOCKER",
    "message": "…", "refs": ["U1", "C5"],
    "box": [x1, y1, x2, y2], "anchor": [cx, cy], "textId": null
  }],
  "stats": {}, "textSkipped": false, "rules": {}
}
```

- findings **没有 `fix`、没有 `suggestion`**（v9.16.0 删掉）
- **没有任何写接口**：`applyFix / autoFix / safeFix / resolveOverlap / planPortNames / triage` 全部删除；
  `js/index.js` 里没有 `.modify(` / `.delete(` / `.create(` / `save(`（`verify_package.py` 逐项 grep 门禁）
- 唯一「写」的是画布标记 `generateIndicatorMarkers / removeIndicatorMarkers` —— 只画屏幕标记，不改图纸数据

### 验证

- `node --check js/index.js` → 通过
- `node test-sim.mjs` → **ALL ASSERTIONS PASSED**（含 v9.16.0 只读断言：findings 无 fix/suggestion、无写导出）
- `python verify_package.py` → **PACKAGE OK**（对 zip 内字节做门禁：manifest / 版本 / 7 个只读导出 / 禁止字符串 / 外部注册只有 lint,snapshot,describe / 文档含 M0、缺料、停止规则等）
- F407 实测：内联包内 `js/index.js` 跑 `lintJSON()` → **lint 0**（同时 DRC 0）
- zip 内 `js/index.js` sha256 前 16 位：`dcf9aae8823b9b2c`

> ⚠️ **新包还没重新导入 EDA**：当前运行会话里装的是旧 9.15.1；F407 是用包内 js 内联测的。
> 要真正生效，请重新导入 zip + 完全重启立创EDA。

### v9.16.0 改了什么（相对 9.15.1）

- findings 删掉 `fix` / `suggestion`
- 删掉全部写操作函数与写接口：`applyFix / autoFix / safeFix / resolveOverlap / planPortNames / triage`
  （以及它们用到的 `suggestForText`、`TEXT_MOVABLE_KINDS` 等）
- 删 `cli-apply.js`
- 新增 `AI-RULES.md`（= 铁律）、`AI-WORKFLOW.md`、`snippets/`
- 契约 / README 同步改成「只读」
- 版本 9.15.1 → **9.16.0**

---

## 铁律 M0~M14（摘要）

原 R1~R38（36 条）去重合并为 15 条；全文见 [`docs/铁律-合并版.md`](docs/铁律-合并版.md)。

| # | 一句话 |
|---|---|
| **M0** | 只操作自己新建的工程；用户其他工程只读 |
| **M1** | 先 BOM、逐个上立创商城核实真实料号才允许正式放器件；禁止编造 C 号；**缺料 → 该位号空着**、报告说明 |
| **M2** | 选型严谨：引脚数 / 封装 / 引脚名 / EP 核对；**引脚映射逐脚列全**（漏 `VCAP_1/VCAP_2` 会误 NC → 悬空网络） |
| **M3** | 显示 Designator + Value（`Name.value = Value.value` 并隐藏）；**绝对不许碰位号 / 数值文字的位置或旋转** |
| **M4** | 网络标签只新建、不删 / 不挪 / 不改旋转；`addNetLabel` 打引脚坐标；**加标签前页面必须干净（wires=0、parts=0）**；rotation 参数无效；一根导线只一个标签 |
| **M5** | 源数据层 `sch_SourcePrimitiveComponent.add()`；add 后 save→close→open→wait；**同页重放**（不新建原理图）例外只在「残留两次除不掉」；清空顺序：**先删导线→再删器件→确认 0**；**DRC 要 close→open 后再读** |
| **M6** | 坐标 10 倍数；`sch_PrimitiveWire.create` 端点要 10 栅格；面积 / 安全区 A4 x190~900 y210~640，A3 x210~1400 y230~980 |
| **M7** | 放前占位预检（真实引脚 bbox + 标签宽）；**水平并排阻容间距 ≥110**；有冲突一个都不放 |
| **M8** | 三层校验：几何预检 → **DRC SYM-SYM 为准** → lint 补充 |
| **M9** | 冲突 SOP：①空位搜索（±240，步长 20）→ ②小步长扫描（10/20/30/50/70/100/130/160）→ ③改方案；**连续 2 轮无改善立即停手，总轮次 ≤6，停下要报告** |
| **M10** | 锚定：芯片 > 连接器 > 其它；位移=重叠量×2（真实重叠），对齐 10 栅格 |
| **M11** | 分区布局；同页删除重放；间距以 M7 为准，不追求极限紧凑 |
| **M12** | 不逐步请示，一次干到底；**失败 / 无解必须停手汇报**；改图纸、换方案、换料要问 |
| **M13** | 悬空脚逐个审：该连的连、该 NC 的 NC；**整页重建会冲掉 NC，最终版重打复核** |
| **M14** | **五闸门**：SYM-SYM 0 / OBJECTOUTSIDESHEET 0 / CHECKFLOATPIN 0 / DRC 0 / lint 0；交付物 = BOM + 完成记录（含开始/完成时间）+ 截图；**不编造结果** |

---

## 测试过的板子（实测）

> 复核时间：2026-12-17 02:20 前后，用 `eda-overlap-ext v9.16.0` 的 lint + `sch_Drc.check(true,false,true)` 重跑。
> 旧记录用的是当时的版本（v5.1.0 / v9.15.1），规则有增减、旧板后来也被改动过 —— 以「复核」列为准。

| 板子 | 工程 / 位置 | 规模 | 当时验收 | 2026-12-17 复核 |
|---|---|---|---|---|
| **STM32F407VET6 系统板** | `3f0bb603…` / Board2 / Schematic2 / P1 | 27 器件 · 84 标签 · 76 NC | **DRC 0 · lint 0（v9.16.0）** | ✅ 同左（本次成品） |
| **STM32F103C8T6 系统板**（原理图） | `9f51bb3f…` / Board2 / Schematic2 / P1 | 18 器件 · 55 导线 · 35 NC | DRC 0 · lint 0 | ✅ DRC 0 · lint 0 |
| **三颗 DCDC 电源板（A3）** | 旧工程 `60297119…` / Board2+Board3（两份同内容）/ Schematic3 P2 | 32 器件 · 75 导线 | lint 0（当时记 DRC 0） | lint 0；⚠️ DRC **1** 条 `CHECKFLOATPIN`（C1.1、U1.4、U1.5） |
| **STM32F103C8T6 最小系统板 V74（全绿版）** | 旧工程 Board3 当时态（后来被覆盖） | 18 器件 · 53 标签 · 37 NC | DRC 0 · lint 0（v9.15.1） | ⚠️ 已被后来的 Board3 覆盖，只剩记录 + 截图 |
| **TPS62933 5V/3A DCDC（练手）** | 旧工程早期 Board1 | 14 器件 | 当时 DRC 2 warning（占位料）+ lint 7 | 历史记录 |
| **555 呼吸灯 + 锂电充电** | `de960a4f…` / Board1 / P1 | 25 器件 · 59 导线 | 当时 DRC 0 · lint 0（v5.1.0）· 网表 34/34 | ⚠️ DRC 1 `FLAGTONET` · lint 1 `LBL-ATTR`（v9.16.0 新规则 / 后续改动） |
| **LLCC68** | — | — | **未完成** | 踩了假料号 `C9900005699` 的坑 |

补充：
- 旧工程 `deepseek-DCDC电路练手实验` 里现在还有：MT2492 试验板（只剩 1 个器件，DRC 1 CHECKFLOATPIN）、Board4（空）。
- 无线充电大板 / 555 早期参考页是**用户的真实工程（只读）**，只用来读数据和当 lint 基线，没改过。

---

## 已知问题 / 局限

1. **不够人味**（最重要）：标签式、无走线、无信号流布局、无射频匹配网络；离参考设计级还差得远。
2. 旧板状态漂移：复核数字和当时验收记录不一致（见上表 ⚠️ 行）。
3. 新包尚未重新导入 EDA（当前会话是旧 9.15.1；F407 是内联新 js 验证的）。
4. `verify_package.py` / `test-sim.mjs` 里的路径是 Windows 硬编码（本机 workspace）。
5. 没有网表比对：`DRC 0` 只代表过了 EDA 规则，**不代表电路拓扑和设计意图一致**。
6. lint 规则只查「画法」（重叠类），不查「像人」（信号流、走线正交、去耦距离、命名规范）。
7. `snippets/free_space_scan.js` 仍用固定 65 的保守标签宽度（「按网络名长度」是目标，尚未落地）。

---

## Roadmap（往「像人 + 低成本 LLM 可用」走）

1. **配方库 recipes**：每类电路一个 recipe（参考网表 JSON + 参数化放置/布线脚本 + 布局模板 + 验收标准）。
2. **生成器**：给参数（MCU 型号、引脚表、器件）→ 直接产出坐标 / 旋转 / 走线 / 标签。
3. **检查器升级**：网表比对（生成结果 == 期望网表）+「像人」规则（信号流、去耦贴脚、正交短走线、命名）。
4. **第一个 recipe**：把这次 F407 最小系统沉淀成模板（验证可复现）；再拿 LoRa 参考设计做第二个。

> 一句话：**扩展包是护栏，不是发动机**。现在这套能保证「不出错」，要「短时间高质量」，还得加配方 + 生成器 + 网表校验。

---

## 相关链接

- 参考设计（LoRa，8W 功放板）：https://github.com/MLH-999/LR2012-PA-8W-Lora-Board
- 工具：立创EDA 专业版 4.1.128 · `lceda-pro` CLI


---

## 2026-12-17 生成器改造（v9.16.1）— 先规划再画图 + 双图复验

> 完整验收材料：`acceptance/1217-generator-rework/`（索引 README.md、自审报告、三份计划、生成器源码、截图、网表对比）。
> 生成器源码：`generator/`。检查器：`eda-overlap-ext/js/index.js` 升 **9.16.1**（只修一个多段导线 line 解析 bug，仍只读）。

**改了什么（生成逻辑）**
- 新流程：**Design Intent → Placement Plan → Route Plan** 三份计划先落盘 → 离线几何+连通性仿真（与目标网表逐脚比对）→ EDA 执行器（放置→读引脚→实体导线→地符号→标签→NC→属性）→ 回读 → 网表对比/DRC/lint/截图。
- **局部功能块默认实体导线**（晶振+负载电容、LDO+输入输出电容、复位、BOOT、VCAP、LED、主控去耦）；`addNetLabel` 只用于高扇出电源与远距离接口；**全局 GND 用三横线地符号**。
- 检查器 **v9.16.1**：`wireLineSegments()` 修 `getAll().line` 平铺段列表被当折线点链解析 → 多段实体导线误报 `SYM-WIRE` 的假阳性；不改任何规则/阈值/只读职责。
- 铁律新增 **M15「先规划，再画图」**；`AI-WORKFLOW.md` 重写为新流程（旧逐脚标签流程降为历史/回退）。

**两块板的结果（实测回读）**

| | F407 A/B 复验（同一页重建） | TPS62933F 12V→5V/3A（新工程） |
|---|---|---|
| 工程/页 | `3f0bb603…` Board2/Schematic2/P1 | `42bcbf1f…` Board2/Schematic2/P1（新建） |
| 器件 | 27（同旧版） | 14（全部立创 C 号在 EDA 综合库核实） |
| 标签 | 84 → **12** | 0 |
| 地符号 | 0 → **18** | **7** |
| 导线 | 84 段自动引线 → **65 create / 42 组 / 132 段** | **33 create / 13 组 / 63 段** |
| NC | 76（同旧版） | 1（RT 悬空=500kHz） |
| 网表逐脚对比 | **0 差异 / 160 脚** | **0 差异 / 34 脚** |
| DRC | **0** | **0** |
| lint v9.16.1 | **0** | **0** |

**仍然不够（如实）**：离“工程师手画的参考设计”还有距离——走线是直线/折线拼的，F407 复位/BOOT 绕路；TPS U1 右侧线密、有平面交叉、C8 与 R1 的数值文字贴在一起；布局/走线仍是按板人工设计 + 离线验证（不是自动 place & route）；TPS 的电感 DCR / DC-bias 有效容值待核，效率/温升/环路未实测。详见 `acceptance/1217-generator-rework/05-最终自审/自审报告.md`。


---

## 2026-12-17 返修与最终闭环（第二轮）— 小批量重放 + 统一闸门 + TPS 计算说明书

> 全部材料：`acceptance/1217-generator-rework/06-返修与最终闭环/`；canonical 可复现包：`generator/repro/`（= `06-返修与最终闭环/03-最终生成器/repro/`）。

**改了什么**
- **TPS 计算说明书（人读 + 机读）**：`06-.../02-TPS计算与选型/TPS62933F-计算说明书.md` + `TPS62933F-calculations.json`（28 条：ΔIL / K / Ipeak / IL,rms / Isat/Irms 裕量 / DCR / Pcu / COUT 需求与有效容值 / 纹波 / CIN RMS / 反馈 / UVLO / SS / BST / CFF；每条 formula+inputs+result+requirement+status+assumptions+source）。**发现并记录**：手册 §10.2.2.6 文字（511k/80.7k → 8V/7V）与 Eq.(3)-(5) 复算（8.51/7.51 V）不一致；本设计 511k/80.6k 按公式为 **8.52 / 7.51 V**。DCR：EDA 库属性 17.6 mΩ；Würth 规格书 403 → **BLOCKED**。**选型总状态 BLOCKED（7 条）**，不宣称“选型全部通过”。
- **R1 引脚路径纠正**：R1.2→VOUT_5V、R1.1→FB（文档与 `pinPaths` 断言；源头 `mk_plans.py` 修正并重生成；图/网表本来就对，未改图）。
- **文字重叠**：TPS C8 由 (800,520) 左移 (770,520)（C8 两线 x=770、VOUT 母线起点 785→770）→ snapshot 文字框重叠 **1→0**（`10pF`×`53.6kΩ` 不再重叠）；新增独立 `lib/textaudit.py` 包围盒审计（lint 0 ≠ 无文字重叠）。
- **补丁折回 canonical**：TPS 7 地符号；F407 全部 patch 折回（R2、BOOT0、C14、GND 标签→走线+符号）；`plans/*.json` 为唯一 build 输入（planHash 校验），不再依赖 `tps_fix1.js` / `patch_f407.js`。
- **小批量闭环 + 断点续跑**：`run_offline.py` / `run_eda.py`（阶段 00_open → 01_clear_NN → 02_place_<块> → 03_route_<块> → 04_nc_attrs → 05_final_read → gate；每批 save/close/open/回读/网表/DRC/lint/截图/checkpoint；中间态白名单 CHECKFLOATPIN/SHOWDANDLING/ATTRMATCHCODE/TXT-SYM，最终闸门无白名单）。
- **统一闸门** `lib/gate.py`：netlist diff 0、DRC 0、lint 0、计划 vs 回读一致（器件/坐标/旋转/地符号/标签/导线覆盖+总长/NC/属性）、文字包围盒 0 重叠、本轮截图存在且非空白；`PASS` / `PASS_WITH_BLOCKED` / `FAIL`；退出码 0 仅当 drawing_pass。
- **新空目录独立复跑**：`_repro_fresh/`（包副本）→ run_offline **22 PASS / 0 FAIL** → run_eda 双图重放 → **F407 PASS（17/17 checks）**、**TPS PASS_WITH_BLOCKED（17/17 checks；selection BLOCKED 7 条）**、`gate_summary.status = PASS_WITH_BLOCKED`、drawing_pass=true。

**如实**：`VIN_RANGE`、`L_DCR`、`L_COPPER_LOSS`、`COUT_EFFECTIVE`、`VOUT_RIPPLE`、`COUT_RIPPLE_CURRENT`、`CIN_EFFECTIVE` 仍 BLOCKED（TDK/Würth 官网 403、web_search 401、VIN 范围任务未给）；效率/温升/环路未实测；TPS U1 右侧平面交叉仍在；不是任意网表自动 place & route。

**过程说明（不掩盖）**：重放过程遇到过 `getCurrentRenderedAreaImage` 空帧（桌面锁屏）、会话状态卡死（重启会话后恢复）、`addNetLabel` 重复添加会把锚点移到引脚（已修 skip 判定为 pin+30 方向）、4 个器件无 Value 属性（只隐藏 Name）、`getAll().line` 等坑——全部记录在 `06-.../04-独立复跑日志/` 与 `01-修改清单.md`；最终闸门基于重启会话后的最终回读 + `sch_ManufactureData.getPngFile(2400)` 导出图（桌面锁屏时截图 API 只能给空帧）。


---

## 2026-12-17 第 3 轮最终闭环返修（只修闭环，不重画两张图）

> 证据：`acceptance/1217-generator-rework/06-返修与最终闭环/11-最终闭环返修/`；canonical 包已更新到 `generator/repro/`（= `06-.../03-最终生成器/repro/`）。

- **最终截图导出折回 canonical**：`lib/jsgen.py::stage_final_read` 调 `eda.sch_ManufactureData.getPngFile('final.png',{width:2400})` 返回 `pngExport`；`run_eda.py::stage()` 写 `out/<board>/shots/05_final_export.png`；`_gate()` 用 **本轮** `self.last_export` 作为最终图，并用 PIL 实测 `png_nonblank()`（灰度 stddev>3 且宽≥1200；读不出 → False）把真实 `final_nonblank` 传给 `gate.evaluate()`；空帧 → FAIL / 退出码 1；无手改 gate.json、无硬编码 True。
- **UVLO 数值单一来源**：`TPS62933F-calculations.json → derivedFacts.UVLO`（VSTART 8.52 V / VSTOP 7.51 V）；`mk_plans.py`/`mk_repro_plans.py` 的 `UVLO_EN.purpose` 从它读取；DesignIntent / 分区BOM / 资料核实 / 计算说明书 / plans/tps.json 全部统一成 8.52/7.51（保留“手册示例文字与公式不一致”的说明）；`run_offline.py::check_docs` 增加旧措辞扫描 + 数值一致性断言。
- **离线复现**：`run_offline.py --out <dir>` 自动建目录并把 `offline_result.json` 写进去；干净副本（无回读）**20 PASS / 0 FAIL**；有双图最终回读时 **22 PASS / 0 FAIL**（README 如实写清）。
- **新空目录复跑**：`C:\Users\Administrator\Documents\deepseek-harness\default-workspace\1217_final_clean_repro`；`gate_summary.status = PASS_WITH_BLOCKED`、`drawing_pass=true`：**F407 gate PASS 17/17**、**TPS gate PASS_WITH_BLOCKED 17/17**（7 个 BLOCKED 保留）；网表 0 差 / DRC 0 / lint 0；`05_final_export.png` 2400×1711 非空（F407 510,411 B stddev 36.51；TPS 405,892 B stddev 30.97）。
- **过程如实**：TPS 一次干净 fresh 跑通；F407 fresh 从空页清空→放置→布线到 LDO 由 canonical 完成，后段因本机 EDA 反复卡死（invoke 超时 / DOCUMENT_NOT_ACTIVE）改由同 plan 的小直接 invoke 补齐（`finish_f407_wiring.py`）后再走 canonical 的 `--only-nc-final` / `--only-final` 出 gate；细节与失败日志见 `11-最终闭环返修/README.md`「过程如实」与 `03-EDA复跑日志/`。


---

## 2026-12-17 第 4 轮执行器提速与模型无关扩展包

> 证据：`acceptance/1217-generator-rework/12-执行器提速与模型无关扩展包/`；最新 canonical：`generator/repro/`（= `12-.../canonical/`，executor v3）。

- **检查点真正跳过**：`checkpoint.json` 每阶段记 `planHash + executorVersion(3.0.0) + stageId + fp（状态指纹）+ elapsed + shot/export`；`00_open` 只读对账（一致→续；落后→截断重跑；`partial`/`inFlight`→幂等重跑；其它→`STATE_CONFLICT` 停手不清空）；已完成且 fp 匹配 → `SKIP`，**0 EDA invoke**。`--fresh` 新 run，不混旧 shots/gate。
- **普通批不关/不开**：写入→save→waitForAllDocsConsistent→回读→网表→DRC/lint→截图→checkpoint；close/open 只在 clear-finalize、final-read、读失败兜底。
- **子批**：route ≤4 线/≤2 地/≤2 标签 + 块级只读 check；NC ≤16 脚；属性 ≤8 件（`config.json.batchLimits`）；`05_final_read` 全量回读。中间态白名单只到 route 子批 + 中间态；最终 gate 无白名单。
- **超时协议**：`REQUEST_TIMEOUT` → 等 → 只读 `00_open` 探测 → 有进展重发幂等子批；连续 2 次无进展 → `EDA_TIMEOUT_NO_PROGRESS`（不记 done）。
- **最终 fresh（单 attempt、0 超时）**：F407 **PASS 17/17**（586.7s，77 invokes）；TPS **PASS_WITH_BLOCKED 17/17**（326.0s，39 invokes；7 项选型 BLOCKED 保留）；`gate_summary.status=PASS_WITH_BLOCKED`、`drawing_pass=true`。
- **无操作续跑**：F407 1 invoke（仅 `00_open`）/ 74 阶段 SKIP / 19.9s；TPS 1 invoke / 36 SKIP / 13.6s。
- **性能**：TPS 完整 fresh 837s→326s（2.57×）；F407 同口径 823s→281s（2.93×）；place 22–25s→~5s/批；route 25–30s→~6–8s/批；`04_nc_attrs` 298s/600s 超时→~40s。
- **离线/测试**：干净副本 20 PASS、有回读 22 PASS；`tests/test_executor.py` 31 PASS（FakeEda：续跑 0 invoke、planHash 变不跳过、STATE_CONFLICT、超时协议、拆分不改变计划内容、无 LLM 依赖）。
- **未验证**：未知电路泛化（留待签收后另测）；v3 开发中 `executorVersion` 未随语义递增（已在 `09-未决项.md` 记录）。


---

## 2026-12-17 第 5 轮 v3.1.0-rc1 其他 LLM 试用版扩展包（**只离线/mock，未重跑真实 EDA**）

> 证据：`acceptance/1217-generator-rework/13-其他LLM试用版扩展包/`；最新 canonical：`generator/repro/`（= `13-.../canonical/`，executor **v3.1.0-rc1**）。

- **通用入口**：`run_eda.py --plan <任意 plan.json> --session <id> --out <dir> [--fresh --allow-clear]`；`run_offline.py --plan ... --out ...`；`plan_tool.py init|validate|hash`。旧 `--board f407/tps/both` 仅样例兼容。
- **页面安全**：`--fresh` 必须配 `--allow-clear`（否则 `CLEAR_NOT_ALLOWED`，0 invoke）；写前校验实际打开的 projectUuid+pageUuid（`pageIdentity()`）；不符/读不到 → `STATE_CONFLICT`；非 fresh 只续跑，epoch 不符/无 checkpoint/状态不符 → `STATE_CONFLICT` 不清空。
- **原子任务**（`lib/atomic.py`）：两脚器件 = 两侧（导线+标签+地符号）一个 stage：side1 → side2 → 一次本地检查 → **一个检查点**；side1 失败不写 side2；多脚 IC 按目标网络分组；标签按 net；rail 先写；依赖排序。F407 40 原子 / TPS 22 原子；覆盖守恒。
- **分层 DRC**：place 无 DRC；原子只做局部检查（网表 + 回读几何连通性/短路 + 几何 lint）；每块 1 次全量 DRC/lint；final 1 次（无白名单）；异常 +1 次诊断 DRC + `diagnostic_*.json`。**F407 12 / TPS 8** 次（旧 54 / 25）。
- **契约/文档**：`canonical/plan.schema.json`、`plan.example.json`、`LLM_GUIDE.md`、`PROMPT.md`、`README.md`（§0 其他 AI 最短路径）、`08-扩展包CLI与数据契约.md`、`05-已知限制.md`；`examples/minimal-atomic/`。
- **校验**：`lib/plancheck.py` + `plan_tool validate`：`{code, path, message, fix}`；负例 5 类 fail-closed（缺引脚/重复位号/非法 batch 索引/NC 不一致/hash 错）。
- **测试**：`tests/test_executor.py` **112 PASS / 0 FAIL**（106 quick + 6 包外复跑）；含原子任务/分层 DRC/覆盖守恒/通用入口/页面安全/校验负例/包外 zip 解压复跑/无 LLM 依赖；5b、3b 假阳性已修。
- **release**：`release/lceda-ai-schematic-kit-v3.1.0-rc1.zip`（4.46 MB，48 文件）+ `SHA256SUMS.txt`；解压到临时目录复跑通过、无审核机器路径。
- **如实**：本轮只做离线 + mock（`evidence=mock/fake-eda`）；**新电路真实 EDA 未验证**、任意电路/任意 LLM 泛化未验证；旧 v3.0.0 F407/TPS 真机 fresh 仍是旧证据；TPS 7 项 BLOCKED 保留；F407/TPS plan 电气内容未改（planHash 不变，仅 meta.source 改为中性 `plans/<b>.json`）。


---

## 2026-12-18 第 6 轮 v3.1.0-rc2（真实料号预检 + 符号几何获取 + 核心器件说明书 + PCB 沙盒意图；**只离线/mock，未重跑真实 EDA**）

> 证据：`acceptance/1217-generator-rework/14-其他LLM试用版扩展包-rc2/`；canonical：`generator/repro/`（executor **v3.1.0-rc2**）。rc1（`13-...`）保留未改。

- **新器件几何数据入口**（`device_tool.py` / `plan_tool.py`）：
  - `inspect` / `inspect-devices`：只读 `lib_Device.getByLcscIds(lcsc,undefined,true)` + `lib_Symbol.getGeometry` → name/libraryUuid/footprint + `local`（rot0 pins/body/pinRot）+ `plan`（按 x/y/rot 转换，顺时针 `90:(-dy,dx)`；`pinRot_abs=(local+rot)%360`）；库不足时仅用户授权 scratch 空白页回退（放→读→删→verify empty；不碰正式页）；BLOCKED：`LCSC_MISSING/LCSC_NOT_FOUND/DEVICE_NOT_UNIQUE/GEOMETRY_INCOMPLETE/PIN_DIRECTION_MISSING/BODY_MISSING/SCRATCH_*`。
  - `prepare`：写 pins/bodies/pinRot + 自动 place/route 批 + 重算 `meta.planHash`；BLOCKED 拒绝合并。
  - **真实料号预检**：`check-lcsc` / `check-parts`（只读库 API；`LCSC_FORMAT_INVALID/LCSC_NOT_FOUND/DEVICE_NOT_UNIQUE/LCSC_MISSING` → BLOCKED）。
  - **核心器件说明书** `device-spec/1`：`device_spec.schema.json` + `spec-init` 模板 + `spec-check --spec [--plan]`（必填字段/keyParams.source/pinFunctions 覆盖/verified:false→blocked[]/与 plan 对账；`status OK|BLOCKED|INVALID`）。
  - **PCB 沙盒**：plan 可选 `layoutIntent`（`LAYOUT_INTENT_*` 校验）+ `plan_tool pcb-intent` → `pcb-intent/1`（groups 外围归属 + parts nets/layout + constraints + sourcePlanHash）；`PCB_SANDBOX_INTERFACE.md`。只是意图，不做 PCB 自动布局。
- **流程**：用户需求 → LLM 查资料/选型/写核心器件说明书 → 料号预检 → 符号几何 → prepare 生成 plan → validate → 用户授权空白页 → 执行器画图 → PCB 沙盒读外围归属与布局意图。
- **测试**：`test_executor.py` **114 PASS**（含包外跑 device_tool/rc2_flow）、`test_device_tool.py` **53 PASS**、`test_rc2_flow.py` **41 PASS** → **208 PASS / 0 FAIL**（离线+mock）。**执行器/原子任务/分层 DRC/页面安全未改**（除版本字样）。
- **release**：`release/lceda-ai-schematic-kit-v3.1.0-rc2.zip` + `SHA256SUMS.txt`（解压复跑通过）。
- **如实**：新电路真实 EDA 仍未验证；rc2 仅离线 + mock。
