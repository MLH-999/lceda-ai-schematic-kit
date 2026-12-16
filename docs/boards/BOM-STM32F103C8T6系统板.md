# BOM — STM32F103C8T6 系统板（原理图 + PCB）

> 建立时间：2026-12-16 20:47:07
> 工程 UUID：9f51bb3f225c4f118552bca9085fc795（新建工程：STM32F103C8T6 系统板）
> 板子：Board2 / Schematic2 / P1 ｜ PCB2
>
> 按 R38/M1：先列 BOM 并逐个在立创商城核实，全部通过后才开始画。

## 核实方法
`GET https://www.lcsc.com/product-detail/<C号>.html` → HTTP 200 且 `<title>` 含该型号 → 通过。

## BOM

| 位号 | 型号 (Manufacturer Part) | 立创C号 | 封装 | 参数 | 用途 | 商城核实 |
|---|---|---|---|---|---|---|
| U1 | STM32F103C8T6 | C8734 | LQFP-48 (7×7) | Cortex-M3 72MHz, 64KB Flash | 主控 | ✅ 通过（ST） |
| U2 | AMS1117-3.3 | C6186 | SOT-223 | 3.3V 1A LDO | 5V→3.3V | ✅ 通过（AMS） |
| C1, C2 | CS1206X5R1E106KNHR | C56112064 | 1206 | 10µF ±10% 25V X5R | 5V 输入 / 3V3 输出电容 | ✅ 通过（HONGYUAN） |
| C3–C7 | 2F01MC104X3M0D0 | C56174830 | 0603 | 100nF ±20% 100V X7R | 去耦 ×4 + NRST 滤波 | ✅ 通过（GYZ） |
| C8, C9 | C0603C220J5GACTU | C2167297 | 0603 | 22pF ±5% 50V C0G | 8MHz 晶振负载电容 | ✅ 通过（KEMET） |
| R1, R2 | TD03H1002DT | C50097730 | 0603 | 10kΩ ±1% | NRST 上拉 / BOOT0 下拉 | ✅ 通过（FH） |
| R3 | ADD03K1001FT | C49238115 | 0603 | 1kΩ ±1% | LED 限流 | ✅ 通过（FH） |
| D1 | KT-0603R | C2286 | 0603 | 红色 LED | 电源指示 | ✅ 通过（KENTO） |
| Y1 | TX32258M4LBDE2T | C5310727 | SMD3225-4P | 8MHz ±10ppm | 高速晶振 | ✅ 通过（Yajingxin） |
| J1, J2 | PZ2.54-1x4PZZ-L11.5 | C54876669 | 插件 2.54mm 1×4P | 4P 排针 | J1 SWD；J2 电源输入 | ✅ 通过（SHOU HAN） |

## 选型说明
- 全部料号均来自立创商城真实在售料号，并已在商城页核实标题/型号一致（无 C990000xxxx 综合库临时码）。
- 余量：10µF/25V 用于 5V 与 3.3V 电源；100nF 耐压 100V；晶振 8MHz 匹配 STM32F103 的 HSE。
- 去耦：C3–C6 分别靠近 U1 的 VDD_1/VDD_2/VDD_3/VDDA；C7 为 NRST 对地滤波。
- LED：KT-0603R 红色，串联 R3 1kΩ 到 3V3。
- 接口：J1 = 3V3 / SWIO(PA13) / SWCK(PA14) / GND；J2 = 5V / GND（其余两脚 NC）。

## 网络
`5V` `3V3` `GND` `NRST` `BOOT0` `XI`(OSC_IN) `XO`(OSC_OUT) `SWIO` `SWCK` `LED`
