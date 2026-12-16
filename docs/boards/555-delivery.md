# 交付报告：555 呼吸灯 + 单节锂电池充电原理图

工程：`deepseekV4.1 FLASH-555呼吸灯 锂电池练习`
工程 UUID：`de960a4f8677404d94094ecc97ec2094`
页：Schematic1 / Board1 / P1

---

## 1. 验证结果汇总

| 项目 | 结果 |
|---|---|
| 原理图 DRC（`sch_Drc.check`，strict 详细模式） | **0 条**（error 0 / warning 0） |
| 画法检查（自研 eda-overlap-ext v5.1.0） | **0 处** |
| 网表电气核对（34 项） | **34 / 34 通过** |
| 网络总数 | 19 个 |
| 器件 | 25 个 |
| 导线 | 63 段 |
| 接地符号 | 17 个 |
| 未使用引脚 No-Connect | 10 个（J1×7、J2×2、SW1×1） |
| 功能块标题字号 | 0.15 英寸（fontSize 15） |

DRC 归零的关键是给未使用引脚设了 No-Connect：
之前 `CHECKFLOATPIN` 报了 J1.A3/A5/A6/A7/A8/A9/0、J2.3/J2.4、SW1.3 共 10 个脚。

---

## 2. 网表核对（34 项全过）

| 检查项 | 结果 |
|---|---|
| Type-C 5V 进充电芯片 VCC | PASS |
| 充电芯片 CE 接 VBUS | PASS |
| CC1 经 R1 下拉 | PASS |
| CC2 经 R2 下拉 | PASS |
| R1/R2 下端接地 | PASS |
| BAT 接电池座 J2 | PASS |
| BAT 接开关输入 | PASS |
| 开关输出到 555 V+ | PASS |
| 开关输出到 555 RESET | PASS |
| 555 GND 接地 | PASS |
| TRIG/TH 短接 | PASS |
| DISCH 接 R4 / R5 | PASS |
| CV 去耦 C4 接地 | PASS |
| 定时电容 C3 | PASS |
| R4 接 VBAT_SW | PASS |
| 基极电阻 R7 | PASS |
| LED 限流 R8 在集电极 | PASS |
| D1 阴极接 R8、阳极接 VBAT_SW | PASS |
| Q1 发射极接地 | PASS |
| CHRG# 接 D2 阴极 | PASS |
| STDBY# 接 D3 阴极 | PASS |
| D2/D3 阳极经 R9/R10 到 VBUS | PASS |
| 输入电容 C1、BAT 电容 C2、555 去耦 C5 | PASS |
| SMOOTH 网络 R6/C6/R7、C6 接地 | PASS |
| U1 TEMP / EP 接地 | PASS |
| PROG 电阻 R3 | PASS |

### 19 个网络

`VBUS`、`GND`、`VBAT`、`VBAT_SW`、`CHRG_N`、`STDBY_N`、`TH_TRIG`、`DISCH`、
`U2_OUT`、`CV_U2`、`SMOOTH`、`Q1_B`、`Q1_C`、`LED_DRV`、
`$1N1026`(CC1–R1)、`$1N1027`(CC2–R2)、`$1N1040`(PROG–R3)、
`$1N1048`(R9–D2)、`$1N1051`(R10–D3)

---

## 3. 器件清单（25 个位号，料号全部核实）

| 位号 | 型号 | 封装 | 立创编号 |
|---|---|---|---|
| U1 | TP4056-42-ESOP8 | ESOP-8 | C16581 |
| U2 | LMC555CMX/NOPB | SOIC-8 | C90760 |
| J1 | TYPE-C 16PIN 5A 143 | SMD | C7431072 |
| J2 | MXXH-2.54-02P-WT1-0-A | SMD 2.54 | C7542096 |
| SW1 | SS12D00G2 | 插件 | C50377146 |
| R1,R2 | RMC06035.1K1%N | 0603 | C269716 |
| R3 | RMC06032.2K1%N | 0603 | C325591 |
| R4,R9,R10 | CR0603J1K00P05Z | 0603 | C881173 |
| R5 | RC0603FR-07150KL | 0603 | C114660 |
| R6,R7 | RC0603FR-0722KL | 0603 | C114065 |
| R8 | RC0603FR-07220RL | 0603 | C107696 |
| C1,C2,C3 | C2012X7S1E106K125AC | 0805 | C2171872 |
| C4 | CC0603X7R50V103KN | 0603 | C53084448 |
| C5 | CC0603X7R50V104KN | 0603 | C53084449 |
| C6 | GRM219R61A226MEA0D | 0805 | C426334 |
| Q1 | MMBT3904_R1_00001 | SOT-23 | C5674102 |
| D1,D2 | APHD1608LSURCK | 0603 | C5265993 |
| D3 | APHD1608LCGCK | 0603 | C5139863 |
| BT1 | 单节锂电（自带保护板） | — | 用户提供 |

**BT1 无板载保护**：本板不含过充/过放/过流器件，必须使用带保护板的成品电池。
原理图上已标注说明。

---

## 4. 关键设计值（与评审一致）

- 充电电流 500 mA：`R_PROG = 1100 / I_BAT = 2.2 kΩ`（TP4056 手册公式，EC 表交叉验算 425/500/575 mA）
- 呼吸周期：`T = 0.693 × (R_A + 2·R_B) × C3 = 0.693 × (1 k + 2×150 k) × 10 µF = 2.09 s`，占空比 50.1%
- LED 电流：4.2 V → 10.0 mA；3.7 V → 7.7 mA；3.0 V → 4.5 mA（R8 = 220 Ω，Vf ≈ 1.8 V）
- 555 供电：LMC555 下限 1.5 V，覆盖 3.0–4.2 V；充放电时间与电源电压无关

---

## 5. 文件

| 文件 | 内容 |
|---|---|
| `555-schematic.png` | 整页截图（2400×1711） |
| `555-netlist.net` | Protel2 网表（19 网络 / 25 器件） |
| `555-breathing-review.md` | 评审报告（资料、BOM、计算、未决项） |
| `555-bom-final.md` | 最终 BOM（料号核实） |
| `EDA-LLM-注意事项.md` | 给其他 LLM 的规则与踩坑记录 |
| `eda-overlap-ext.zip` | 画法检查插件 v5.1.0 |

---

## 6. 未决项 / 人工事项

1. **插件需手动导入**：扩展状态存在 LevelDB，API 无安装入口。
   立创EDA → 设置 → 扩展 → 导入 → 选 `eda-overlap-ext.zip` → 重启。
2. **BT1 由用户提供**：需自带保护板，容量与引出方式自定；J2 为 2.54 mm 贴片座。
3. **PCB 未设计**（本轮范围外）。
4. 提示：TP4056 在 5V/3V 满载时耗散约 1 W，PCB 阶段 ESOP-8 散热焊盘需足够敷铜。
