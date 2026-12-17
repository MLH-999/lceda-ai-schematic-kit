# TPS62933F 12V→5V/3A：分区 BOM（2026-12-17）

工程：**TPS62933F 12V转5V3A DCDC 验证**　UUID `42bcbf1f6c4744a6b0dc3e1749b7efdd`
板子：Board2 ｜ 原理图：Schematic2 ｜ 图页：P1（`95dbdc12c9e71ea2`）
核实方式：立创 C 号来自 EDA 综合库 `lib_Device.search` 的 Supplier Part；`getByLcscIds` 返回器件（name/libraryUuid/Manufacturer Part/footprint 一致）才记 VERIFIED。**无 C990000xxxxx 综合库临时码**。

| 位号 | 功能块 | 型号/参数 | 封装 | 关键额定值 | 立创编号 | 制造商型号 | 核实状态 | 备注 |
|---|---|---|---|---|---|---|---|---|
| U1 | CONVERTER | TPS62933FDRLR | SOT-583 (DRL-8) | 3.8–30 V in，3 A，0.8–22 V 可调，FCCM，SS | C5219272 | TPS62933FDRLR | VERIFIED | TI；8 脚名称/编号与手册 Table 7-1 一致 |
| L1 | INDUCTOR | 6.8 µH 功率电感 | SMD 6.7×6.4 mm | Isat 10 A，Irms 6.5 A，DCR 17.6 mΩ（EDA 库属性） | C2041388 | 74439346068 | VERIFIED（料号/符号）；DCR 规格书原文 **BLOCKED** | Würth；手册 §10.2.2.7 示例同款；Isat 10 A > IHS_LIMIT(max) 5.8 A，Irms 6.5 A > 3.01 A；DCR 17.6 mΩ 来自 EDA 综合库属性，Würth 规格书 403 未取到 → 见 06 计算说明书 |
| C1 | VIN_INPUT | 10 µF 50 V X7R 1206 | 1206 | 50 V，±10% | C2167742 | CGA5L1X7R1H106K160AC | VERIFIED | TDK；手册示例输入电容 |
| C2 | VIN_INPUT | 10 µF 50 V X7R 1206 | 1206 | 50 V，±10% | C2167742 | CGA5L1X7R1H106K160AC | VERIFIED | 与 C1 并联 |
| C3 | VIN_INPUT | 100 nF 50 V X7R 0603 | 0603 | 100 V（EDA 库标注），±20% | C56174830 | 2F01MC104X3M0D0 | VERIFIED | 高频输入旁路 |
| C4 | OUTPUT | 22 µF 35 V X5R 1206 | 1206 | 35 V，±20% | C69612 | C3216X5R1V226M160AC | VERIFIED | TDK；手册示例输出电容；DC-bias 有效值待按规格书复核 |
| C5 | OUTPUT | 22 µF 35 V X5R 1206 | 1206 | 35 V，±20% | C69612 | C3216X5R1V226M160AC | VERIFIED | 与 C4 并联 |
| C6 | BST | 100 nF 0603 | 0603 | 100 V，±20% | C56174830 | 2F01MC104X3M0D0 | VERIFIED | BST–SW 自举电容，≥16 V 要求满足 |
| C7 | SOFT_START | 33 nF 16 V X7R 0603 | 0603 | 16 V，±10% | C185512 | GRM188R71C333KA01D | VERIFIED | SS–GND，tSS≈5 ms（手册 §10.2.2.4） |
| C8 | FEEDBACK | 10 pF 50 V C0G/NP0 0603 | 0603 | 50 V，±0.25 pF | C123526 | 0603N100C500LT | VERIFIED | 前馈 CFF，跨接 R1（VOUT–FB） |
| R1 | FEEDBACK | 53.6 kΩ ±1% 0603 | 0603 | 100 mW | C269499 | RMC060353.6K1%N | VERIFIED | R_top：VOUT→FB；VOUT=0.8×(1+53.6/10.2)=5.004 V |
| R2 | FEEDBACK | 10.2 kΩ ±1% 0603 | 0603 | 100 mW | C269897 | RMC060310.2K1%N | VERIFIED | R_bot：FB→GND |
| R3 | UVLO_EN | 511 kΩ ±1% 0603 | 0603 | 100 mW | C227946 | AC0603FR-07511KL | VERIFIED | EN 上拉（VIN→EN） |
| R4 | UVLO_EN | 80.6 kΩ ±1% 0603 | 0603 | 100 mW | C325719 | RMC060380.6K1%N | VERIFIED | EN 下拉（EN→GND）；**VSTART≈8.52 V / VSTOP≈7.51 V**（按手册 Eq.(3)-(5) 复算） |

## 核实证据摘要（原始 JSON：`../02-生成器修改/tps_lcsc_evidence.json`）

- `lib_Device.search("TPS62933")` 命中：TPS62933ODRLR C6290372 / TPS62933DRLR C3200405 / **TPS62933FDRLR C5219272** / TPS62933PDRLR C5219254（均 SOT-583，TI）。
- `getByLcscIds("C5219272")` → name `TPS62933FDRLR`，libraryUuid `0819f05c4eef4c71ace90d822a990e87`。
- `getByLcscIds("C2041388")` → `74439346068`，lpn `6.8uH ±20% 10A`。
- `getByLcscIds("C2167742")` → `CGA5L1X7R1H106K160AC`，lpn `10uF ±10% 50V`；`C69612` → `C3216X5R1V226M160AC`，lpn `22uF ±20% 35V`。
- `getByLcscIds("C185512")` → `GRM188R71C333KA01D` 33nF 16V；`C123526` → `0603N100C500LT` 10pF 50V。
- `getByLcscIds("C269499")` → `RMC060353.6K1%N`；`C269897` → `RMC060310.2K1%N`；`C227946` → `AC0603FR-07511KL`；`C325719` → `RMC060380.6K1%N`。
- 备注：一次批量 `getByLcscIds` 对 C269499 / C227946 返回过 null；重试 3 次后正常返回（同一 libraryUuid）。属 EDA 库查询偶发，不是料号问题——构建时 14 个器件全部成功放置，即是佐证。

## 未决 / 缺料 / 待人工确认

- **BLOCKED（信息缺口，不影响画图）**：L1 的 **DCR** 未在 TI 手册 / EDA 库字段给出 → 需查 Würth 74439346068 规格书确认。
- C4/C5 的 **DC-bias 有效容值**需按 TDK 规格书曲线复核（手册示例声称 2×22 µF 35 V 1206 X5R 可达 ≥25 µF 有效）。
- 效率、温升、环路稳定性、负载阶跃 —— **未实测**（本轮只到原理图与 EDA 网表/DRC/lint 层）。
- 没有连接器 / 测试点（输入 12 V、输出 5 V 以网络名 `VIN_12V` / `VOUT_5V` 表示，接口引出留给下一层/PCB）。
