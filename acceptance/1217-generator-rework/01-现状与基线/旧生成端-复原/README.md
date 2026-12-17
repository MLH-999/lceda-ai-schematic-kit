# 旧生成端（实际产出旧 F407 的脚本）复原

旧版 F407 不是由某个“生成器”产生的，而是三次 invoke 拼起来：

1. `_f407_clean_reset.js` —— 删光导线→删光器件→重开页面→按硬编码 `PARTS` 表（27 项：位号/LCSC/中心坐标/旋转）放置 → save/close/open → 读引脚。
2. `_f407_lab_tail.js` —— 接在 1 的后面执行：`U1MAP`（U1 脚名→网名）+ `PMAP`（其余 26 件 脚号→网名）拼出 84 条 `plan` → 逐条 `sch_SourcePrimitiveAttribute.addNetLabel({net, x:pin.x, y:pin.y})`（自动 30 长导线 + 标签）→ 76 个未用 U1 脚 `setNoConnect` → 每件 `Name.value=Value.value` 隐藏、`Value` 显示 → save → DRC → lint → 截图。
3. `_f407_final.js` —— 只读：DRC / lint / 计数 / 截图（最终验收）。

`_f407_place.js` 是 1 的前身（只删器件不删导线那次）；`_f407_pins_rot90.json` 是 U1 rot90 的实测引脚（`_f407_clean_reset.js` 的坐标表依据）。

## 旧生成端的问题（本任务要改的）

- **没有“先规划”**：没有 Design Intent / Placement Plan / Route Plan 文件；坐标表就是全部“计划”。
- **逐引脚标签是唯一连接手段**：`addNetLabel` 84 次，导线全是自动 30 长引线，没有一根手排实体走线；连晶振负载电容、LDO 输入输出、复位上拉都靠标签。
- **布局是三条横排 + 一排底**（C3–C12 一行、C13–D1 一行、U2/J1/J2/Y1/Y2 一行、C1/C2 一行），没有功能块分区、没有能量流向。
- “水平阻容间距 ≥110” 是 `addNetLabel` 自动 30 长引线 + 引脚 stub 的碰撞规避，被当成了整页布局规则。
- 特例硬编码：U1 24 脚、`U1MAP`、`PMAP`、坐标、旋转全部写死在脚本里，换一块板（TPS62933F）不能复用。

新生成器见 `../../02-生成器修改/`：先落盘 `design-intent.json` / `placement-plan.json` / `route-plan.json`，再由 `build_*.js` 执行“放置→读引脚→实体导线→地符号→标签→NC→属性→回读→网表对比/DRC/lint/截图”。
