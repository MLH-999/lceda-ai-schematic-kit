# TPS62933F 12V→5V/3A — Design Intent（设计意图）

机器可读：`../02-生成器修改/plans/TPS62933F-design-intent.json`
工程：`TPS62933F 12V转5V3A DCDC 验证`　UUID `42bcbf1f6c4744a6b0dc3e1749b7efdd`　Board2 / Schematic2 / P1 `95dbdc12c9e71ea2`

## 功能块

| 块 id | 位号 | 作用 | 局部网络 |
|---|---|---|---|
| VIN_INPUT | C1, C2, C3 | 12 V 输入去耦（2×10 µF/50 V + 100 nF） | VIN_12V |
| UVLO_EN | R3, R4 | EN 分压：511 kΩ/80.6 kΩ → **VSTART≈8.52 V / VSTOP≈7.51 V**（按手册 Eq.(3)-(5) 复算；手册 §10.2.2.6 示例文字与公式不一致） | EN |
| CONVERTER | U1 | TPS62933FDRLR 3 A 同步降压（FCCM、SS、RT 悬空 500 kHz） | SW, BST, SS, FB |
| BST | C6 | 自举电容 100 nF（BST–SW） | BST, SW |
| SOFT_START | C7 | 软启动电容 33 nF → tSS≈5 ms（SS–GND） | SS |
| INDUCTOR | L1 | 功率电感 6.8 µH（SW → VOUT_5V） | SW, VOUT_5V |
| OUTPUT | C4, C5 | 输出电容 2×22 µF/35 V | VOUT_5V |
| FEEDBACK | R1, R2, C8 | 分压 53.6 k/10.2 k → 5.004 V；CFF 10 pF 跨 R1 | FB, VOUT_5V |

## 电源 / 地 / 关键信号路径

- **VIN_12V**：`VIN_12V` 母线（x=230→520→U1.3）→ C1/C2/C3 上端、R3 上端。网络名直接显示在导线上（截图可见）。
- **功率路径**：U1.5 SW → L1.1；L1.2 → VOUT_5V 母线（y=560）→ C4/C5 上端、R1.2、C8.1。
- **GND**：7 个三横线地符号 —— 输入 GND 母线（C1/C2/C3 下端）、U1.4、R4.2、C7.2、输出 GND 母线（C4/C5 下端，两端各接一个符号）、R2.1。无 GND 文本标签。
- **FB**：U1.8 → FB 节点（R1.1 与 R2.2 的公共点）→ C8.2；**R1.2 接 VOUT_5V 母线**；**R1.1 接 FB**；R2.1 接 GND 符号；R2.2 接 FB。
- **EN**：R3/R4 中点 → U1.2；R3.1 接 VIN_12V 母线；R4.2 接 GND 符号。
- **BST**：U1.6 → C6.1；C6.2 → SW 线（T 接）。
- **SS**：U1.7 → C7.1；C7.2 → GND 符号。

## 未使用引脚与 NC 理由

- **U1.1 RT → NC**：手册 Table 7-1：RT 悬空 = 500 kHz；本设计选 500 kHz（手册 §10.2.2.3 示例同做法）。NC 是“悬空”的正确画法（悬空脚不报 CHECKFLOATPIN）。
- 其余 7 个引脚全部使用；其它 13 个器件两脚全用。

## 功能块归属 / 可读性

- 横向能量流：左（输入/UVLO）→ 中（U1）→ 右（L1/输出/反馈）。
- 所有连接均为实体导线（33 条 WIRE create，合并成 13 个 WIRE 组 / 63 段）；没有 addNetLabel 文本标签。
- 已知视觉取舍：U1 右侧 4 个引脚只隔 10 单位，SS / FB 走线与 BST / VOUT 竖线有平面交叉（无结点，不连通，网表比对 0 差）。C8 已从 (800,520) 左移到 (770,520)，10pF 与 53.6kΩ 文字不再重叠（2026-12-17 返修，见 06-返修与最终闭环）。
