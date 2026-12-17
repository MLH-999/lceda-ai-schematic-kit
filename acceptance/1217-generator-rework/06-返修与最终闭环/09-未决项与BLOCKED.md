# 09 未决项与 BLOCKED（如实）

> 规则：资料无法核实 → 明确 `BLOCKED / 待用户确认`；不得用估算值冒充制造商数据。
> **图纸闸门（网表/DRC/lint/文字/计划一致/截图）是 PASS；电源选型状态是 BLOCKED —— 两者分开报告。**

## A. 选型 BLOCKED（7 条，来自 `TPS62933F-calculations.json`）

| id | 要核实什么 | 现状 / 已尝试 | 需要什么才能解除 |
|---|---|---|---|
| `VIN_RANGE` | VIN min / max | 任务书只给“输入：12V”标称 → 未虚构 min/max；全部计算按 12 V 标称 | 用户确认最小/最大输入电压（决定最坏占空比、电感最坏纹波、输入电容耐压余量） |
| `L_DCR` | Würth **74439346068** 的 DCR 规格书最大值 + 测试条件 | EDA 综合库属性 `DC Resistance(DCR)` = **17.6 mΩ**（立创/嘉立创库，标注制造商 Würth）——但这是库字段，不是规格书原文；`we-online.com/.../74439346068.pdf` 本轮 **HTTP 403 Access Denied**；web_search 接口 401 不可用 | 审核者/用户从 Würth 官网或分销商取得 74439346068 规格书 → 确认 DCR max 与测试条件（如 100 kHz 等） |
| `L_COPPER_LOSS` | Pcu ≈ IL,rms²×DCR | 用 EDA 库 17.6 mΩ 估算 **0.159 W**；因 DCR 未核实 → 标 BLOCKED；且为估算（不含磁芯/开关损耗），不等于效率/温升实测 | 同上；若要效率/温升结论需实测 |
| `COUT_EFFECTIVE` | TDK **C3216X5R1V226M160AC** 在 5 V DC bias 下的单只/合计有效容值（含曲线温度、频率） | TDK 官网 403；立创 datasheet 页为 JS 渲染（只返回标题）；未取得 DC-bias 曲线 → 不能写 PASS；TI 示例“同款”不能代替 | 从 TDK 官网 / SimSurfing 取得该料号 DC-bias 曲线（5 V、25 °C、测试频率/AC 电平） |
| `VOUT_RIPPLE` | 输出纹波 ≤30 mV | 条件估算：Cout_eff=25 µF、ESR=5 mΩ（**均为假设**）→ ΔVOUT_C 8.58 mV + ΔVOUT_ESR 4.29 mV = **12.87 mV**；因输入是假设 → BLOCKED | 有效容值 + ESR 实测/规格书数据 |
| `COUT_RIPPLE_CURRENT` | 电容额定纹波电流能力 ≥ 应用纹波电流 | TDK 规格书未取得 → 无额定纹波电流数据；未用假设替代 | TDK 规格书额定纹波电流（若未给，需要厂商/实测支持） |
| `CIN_EFFECTIVE` | TDK **CGA5L1X7R1H106K160AC** 在 12 V DC bias 下的有效容值 | 同上未取得曲线；TI 示例给的是 24 V 下 3.45 µF/只，不是本设计 12 V 的核验 | TDK 曲线（12 V、25 °C） |

**次要观察（不计 BLOCKED，但审核者应知道）**

1. **手册示例文字 vs 公式不一致**：SLUSEA4D §10.2.2.6 文字称 511 kΩ / 80.7 kΩ → 8.00 V/7.00 V；按同手册 p.21 式(3)–(5) 与参数（Ip=0.7 µA、Ih=1.4 µA、VEN_FALL=1.17 V、VEN_RISE=1.21 V）复算，511 k/80.7 k 得 **8.51 V / 7.51 V**；要 8/7 应为 R1≈516.8 kΩ、R2≈87.4 kΩ。本设计 511 k/80.6 k → **8.52 V / 7.51 V**（以公式复算为准；电阻值未改以保持图纸/网表）。
2. **VIN=12 V 时 K=28.6%**（手册建议 20–60%），不是示例的 40%（示例按 30 V 最坏算）；在建议区间内。
3. **输出电容“2×22 µF 35 V X5R 1206”够不够**：要等 DC-bias 曲线（见上）。TI 示例用同型号并称可满足 ≥25 µF 有效；本设计未自行核验 → BLOCKED。
4. **TPS 图面**：U1 右侧 4 脚仅 10 单位间距 → SS/FB 与 BST/VOUT 走线有平面交叉（无结点=不连通，网表 0 差）；C8 已左移到 x=770 消除 `10pF53.6kΩ` 文字重叠。交叉/紧凑未改（改连接有风险，任务书允许“一并改善”但非必须）。
5. **F407 图面**：复位/BOOT 走线绕行；去耦为规整母线列；不是“工程师手画观感”。
6. **未做**：效率/温升/环路/负载阶跃实测；PCB 布局；任意网表自动 place & route；第三张板测试（P6 建议）。
7. **本轮未把 `eda-overlap-ext.zip` 重新打包**；`eda-overlap-ext/js/index.js` 已在上一轮改为 v9.16.1（本轮未再改检查器规则）；本轮的“文字包围盒重叠”是 **`lib/textaudit.py` 独立只读审计**（基于 snapshot），**未改 lint 规则** → 报告里不会说“lint 已覆盖文字互压”。
8. **环境**：本轮 `web_search` 返回 401（API key 无效）；TDK/Würth/Mouser 403。因此所有外部核实都受此限制；TI 手册 PDF 本地可读（`inputs/docs/tps62933f.pdf`）。


## B. 过程性与环境问题（已解决，记录以备复核）

1. **会话状态漂移**：长时间批量 invoke + 多次 close/open 后出现 `DOCUMENT_NOT_ACTIVE`（openDocument 返回后 readyState 仍 loading）；`session close --destroy` + `lceda-pro open` 新会话后恢复，数据已 save 落盘。最终回读/闸门基于新会话（`3e1a37af-...`）。
2. **`addNetLabel` 重复添加**：若对已有标签的引脚再次 addNetLabel，标签锚点从 pin+30 被挪到 pin 本身（文字压位号 → lint LBL-ATTR）。已修 stage_route 的 label 跳过判定为「net + pin+30 方向」；被挪的那个 3V3 标签已删线删标签后按 addNetLabel 重建（锚点回到 610,300）。
3. **无 Value 属性器件**（U1/U2/D1/J1/J2）：立创库这类符号只有 Name（如 `={Manufacturer Part}`，显示为型号/料号文本）；只隐藏 Name，不要求 Name==Value。首轮 04 误判 attrMiss → 已修；F407 的 D1/J1/J2 的 Name 在最后单独隐藏（3 次 modify），lint TXT-SYM 归零。
4. **`getAll().line` 平铺段**、**gate 长度期望**：`wire_total_length_match` 首版未计入 addNetLabel 自动 30 长引线（12×30=360）→ plan 4830 vs rb 5190；已把 `30×labels` 计入计划总长（F407 5190=5190，TPS 2790=2790）。
5. **offline_result** 首次写到 `_repro_fresh/`（out 目录尚不存在）→ 第 3 轮已修：`run_offline.py --out <dir>` 自动建目录并把结果写进 `<dir>/offline_result.json`。干净副本 20 PASS；有双图 readback 时 22 PASS。
6. **窗口锁屏**：见 08 §7；最终全页用 `getPngFile(2400)` 导出。
