# 立创EDA AI 原理图套件 · 1217 第一成品扩展包

> 让 AI（LLM）在 **立创EDA 专业版** 里画原理图的一套「**只读图面规范检查器 + 铁律 + 工作流 + 实测记录**」。
> 实测时间：2026-12-14 ~ 2026-12-17 ｜ 扩展包版本：**v9.16.0（只读）** ｜ 立创EDA 专业版 4.1.128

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
