# DCDC 原理图修复记录

> 工程：deepseek-DCDC电路练手实验 `602971196b5246a5a7687ab934133ad0` / 图页 P1 `c123dc5e5b59982c`
> 完成时间：2026-12-15 09:1x　已 `sch_Document.save()` = true

## 一、改了什么

| # | 动作 | 对象 | 原因 |
|---|---|---|---|
| 1 | 删 2 根导线 + 10 个标签 | VIN 组 `1e083e6e16d80cbc`、`e6f344636580f7d8` | 导线从 C1/C2/C3 本体上横穿，把每个电容的两个脚短接，且把 pin2 错接到 VIN |
| 2 | 新建 4 根 VIN 桩线 | U1.3 / C1.1 / C2.1 / C3.1 | 只接设计表规定的 VIN 脚 |
| 3 | 新建 11 根桩线 | GND ×10（U1.4、C1.2、C2.2、C3.2、C4.2、C6.2、C7.2、C8.2、R2.2、R7.2）<br>EN ×1（U1.2） | 原来整张图**没有任何 GND 连接**，EN 也没接 |
| 4 | U1.1 (RT) 打 No-Connect | `2754a7f80bc13faf-e5` | RT 悬空 = FSW 500kHz，属设计意图 |
| 5 | 重建 FB / EN 导线组 | `93170d5c3cd8c316`、`e8043851829e5737` | 同一 WIRE 组挂了两份同名标签，触发 `ONENETNAME` |

### 踩到的两个 API 坑（补充进铁律）

- `sch_PrimitiveWire.create(line, net)`：`net` 会自动补一个网络标签，**不要再手动 createNetLabel**，否则一组两个名 → `ONENETNAME`
- 桩线长度必须落 10 单位网格（`650-12=638` 会报 `NETOBJECTONGRID`，`650-10=640` 正常）
- `sch_PrimitiveAttribute.delete(任何参数)` **无效**：签名是无参实例方法，`getAll()` 返回的是纯数据对象、没有方法。
  删标签只能**删它所在的整组导线**（级联删除）再重建

## 二、结果（同一判据复检）

| 指标 | 修复前 | 修复后 |
|---|---|---|
| 悬空引脚 `CHECKFLOATPIN` | 9 | **1**（U1.1 RT，设计意图） |
| DRC 警告总数 | 6 | **2** |
| ├ `ONENETNAME` | 2 | 0 |
| ├ `ATTRMATCHCODE` | 1 | 1（占位料号，未动） |
| └ `CHECKFLOATPIN` | 1 | 1（同上） |
| 图面 `SYM-WIRE`（导线穿器件） | 4 | **0** |
| 图面 `LBL-LBL` | 13 | 15 |
| 图面 `TXT-TXT` | 5 | 6 |
| 图面 `LBL-ATTR` | 13 | 13 |
| 图面 `LBL-PIN` | 2 | 2 |

`LBL-LBL` / `TXT-TXT` 各涨 2 条：新增的 11 个网络名标签落在原有文字旁边。
用 9.5.0 复核时这两类应大幅下降（9.5.0 明确「网络名离导线、引脚编号很近」不算问题，且无 `TXT-TXT` 规则）。

## 三、没解决的

1. **`ATTRMATCHCODE`**：C1/C2 等仍是占位料号（`1206B225K101PB` 实际 2.2µF，不是 10µF），需换真实料号。
2. **无法验证「同名网络是否合并成一个网」**：原理图侧 `sch_Netlist.getNetlist()` 恒返回 `components: {}`，
   `sch_Net.getAllNets()` 恒返回 `[]`。要每脚网络名必须让 PCB 从原理图同步
   （打开 PCB → `pcb_Document.importChanges(undefined, true)` → `pcb_Net.getNetlist()`），
   会在 PCB 里生成 14 个器件。本次**没有动 PCB**。
3. 截图抓不到：窗口持续重绘，`getScreenshot()` 连续 3 次 `WINDOW_CHANGED`。
