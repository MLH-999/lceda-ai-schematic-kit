# AI 接口契约（eext-figure-overlap）

> 面向「把本扩展接入自己 LLM」的开发者。
> 对应版本：**v9.16.0**　最后更新：2026-12-17

---

## 0. 一句话

**本扩展只读：只报问题与数据，不改图、不给修改建议。**
怎么改、改哪个器件，由调用方按自己的设计规则决定（见 `AI-RULES.md`）。

---

## 1. 接口一览（全部只读）

| 接口 | 作用 | 是否写入图纸 |
|---|---|---|
| `lint()` | 扫描当前页，返回问题清单 | ❌ 只读 |
| `snapshot()` | 返回器件本体框、文字包围盒等原始几何数据 | ❌ 只读 |
| `describe()` | 返回器件、网络、文字统计与结构摘要 | ❌ 只读 |

调用方式（外部脚本 / MCP）：

```javascript
const r = await eda.sys_ExternalApi.call("figureCheck", "lint", {});
```

**本版本没有写接口。** 历史上曾有 `applyFix` / `autoFix` / `safeFix` /
`resolveOverlap` / `planPortNames` / `triage`，均已在 v9.16.0 移除。
扩展内不再包含任何对图纸的写调用。

---

## 2. `lint()` 返回结构

```javascript
{
  ok: true,
  version: "9.16.0",
  summary: "1 处问题（器件 67 / 导线 304 / 文字 429）",
  counts: { "SYM-SYM": 1 },              // 按规则计数
  findings: [
    {
      id:       "SYM-SYM#1",
      rule:     "SYM-SYM",
      severity: "BLOCKER",              // BLOCKER | WARN
      message:  "器件重叠：U1 与 C5 本体相交 (…)(已覆盖 …%)",
      refs:     ["U1", "C5"],
      box:      [x1, y1, x2, y2],       // 问题区域（图纸坐标）
      anchor:   [cx, cy],               // 区域中心
      textId:   null                    // 涉及的文字图元 id（可能为 null）
    }
  ],
  stats: { bodies, bodiesFromSvg, bodiesMissing, wires, texts },
  rules: { checks, thresholds, notes },
  textSkipped: false
}
```

**findings 里没有 `fix`，也没有 `suggestion`。** 调用方不要期待工具给出方向或坐标。

- **顺序确定**：先 BLOCKER 再按位置，同一页重跑结果完全一致（可回归、可 diff）
- **`severity`** 区分 BLOCKER / WARN，可以只处理 BLOCKER
- **`version`** 是运行中的模块版本；低于你装的版本说明没重启

### 规则码

| 规则 | 含义 |
|---|---|
| `SYM-SYM` | 器件本体重叠 |
| `SYM-WIRE` | 导线扎进/穿过器件本体 |
| `TXT-SYM` | 文字压器件本体 |
| `TXT-NET` | 文字压网络符号 |
| `LBL-SYM` / `LBL-PIN` / `LBL-ATTR` / `LBL-LBL` / `LBL-NET` / `LBL-NETSYM` / `LBL-GND` | 网络名压器件 / 引脚文字 / 位号值 / 互压 / 压网络符号名 / 压网络符号图形 / 多余 GND 名 |
| `TXT-TXT` | 任意两段非引脚文字重叠 |
| `WIRE-DANGLE` / `ORPHAN-WIRE` | 游离导线 |
| `FLAG-WIRE` | 网络符号图形压导线 |
| `ATTR-PIN` | 位号/值文字压引脚文字 |
| `NET-NAME-OVER-NET` | 网络名压到别的网络符号 |

---

## 3. `snapshot()` 返回

```javascript
{ bodies: [ { ref, box, ... } ], wires: [ ... ], texts: [ { id, text, box, ... } ], netSyms: [ ... ] }
```

纯数据，供调用方自己做几何计算（例如空位搜索）。

## 4. `describe()` 返回

页面结构：器件（含外框与来源）、网络、以及**全部文字及其坐标**。

```javascript
{ "textId": "91724fcbd346ceb2", "text": "400nF/NC/插件电容",
  "box": [870,595,932,600], "fontSize": 7.0, "rotation": 0, "owner": "part" }
```

`owner` 取 `pin` / `part` / `netsym` / `free`。

---

## 5. 调用方怎么用（推荐流程）

```javascript
// 1) 只读扫描
const { findings, counts } = await call("figureCheck", "lint", {});
// 2) 按 AI-RULES.md 处理：只挪元器件；标签 / 位号 / 数值文字不动
// 3) 改完重新 lint；同一问题连续 2 轮无改善 → 停手报告给人（总轮次上限 6）
```

### 冲突处理建议（供调用方参考，扩展不执行）
1. **空位搜索**：对冲突双方各扫周边 ±240（步长 20），谁旁边有空位就挪谁。
2. **小步长扫描**：10/20/30/50/70/100/130/160 逐档试探，每档重建后复检。
3. **改方案**：换符号 / 改图纸尺寸。
4. **停止规则**：同一问题连续 2 轮无改善立即停手；总轮次上限 6 轮。

> 完整铁律见 `AI-RULES.md`。

---

## 6. 检查覆盖范围

| 规则 | 含义 | 判定依据 |
|---|---|---|
| `SYM-SYM` | 器件本体重叠 | 两个本体框相交 |
| `SYM-WIRE` | 导线扎进/穿过器件本体 | 扎入深度 > max(3, 本体短边 20%) |
| `WIRE-DANGLE` / `ORPHAN-WIRE` | 游离导线 | 端点既不接引脚也不接命名网络 |
| `TXT-SYM` | 位号/型号/网络名压器件本体 | 重叠占比 ≥ 20%，**或**文字完整横跨本体 |
| `TXT-NET` | 文字压网络符号 | 横穿或竖穿符号 80% 以上跨度，压入 ≥1.5 单位 |
| `TXT-TXT` | 任意两段非引脚文字重叠 | 重叠 > 35% |
| `LBL-LBL` | 两个网络名重叠 | 重叠占比 ≥ 20% |
| `LBL-NET` | 同名网络名重影 | 同名且中心错开 ≥ 2 单位 |
| `LBL-SYM` / `LBL-PIN` / `LBL-ATTR` / `LBL-NETSYM` | 网络名压器件/引脚编号/位号值/网络符号图形 | 相交即报（容差 0.6） |
| `FLAG-WIRE` | 网络符号图形压导线 | 符号图形与导线相交 |
| `NET-NAME-OVER-NET` | 网络名压到别的网络符号 | 重叠判定 |
| `ATTR-PIN` | 位号/值文字压引脚文字 | 重叠判定 |
| `LBL-GND` | 已有接地符号却又标 GND 网络名 | 重复 |

---

## 7. 明确「不算问题」的情况（不会报，别去改）

- 网络名放在端口旗标里面 / 边上
- 网络名离导线、引脚编号很近（贴边）
- GND 旗标名字在方框外 —— 立创 GND 符号固定画法
- 引脚名 / 引脚编号画在器件本体内部
- 导线端点接在引脚连接点上
- 同一位置重复渲染（中心距 < 2 单位）
- 单端器件（测试点）压导线 / 两个测试点相邻

---

## 8. 已知限制

| 限制 | 说明 |
|---|---|
| 只查当前打开的那一页 | 其他页不扫描 |
| 不查电气 | 电气连通性由立创EDA 自带 DRC 负责 |
| 部分器件无外框 | 无 SVG 分组且 `getGeometry` 无 `bodyBBox` 时该器件不参与检查（`bodiesMissing` 会列出） |
| `TXT-WIRE` 默认关闭 | 立创默认把型号/网络名摆在引脚导线上，属默认布局 |
| 文字与属性 id 的映射非 100% | `textId` 可能为 null |

---

## 9. 实测基线（回归用）

| 工程 | 页 | 期望问题数 |
|---|---|---|
| 555 呼吸灯 | `Schematic1` | 0～2 |
| 无线充电大板 | `1_Sheet_2` | 100～130 |

---

## 10. 设计原则

1. **只读**：不修改任何图元、网表或工程数据。
2. **不猜**：只报告实测几何得出的问题；不给方向、不给坐标、不给建议。
3. **不判分**：判断权在调用方 / 人。
4. **可回归**：同一页重跑结果完全一致。

---

## 11. 铁律怎么告诉其他 AI

- 包内 `AI-RULES.md` 是给调用方 AI 读的硬约束（只挪元器件、不动标签/文字、空位搜索、小步长、停止规则）。
- 建议调用方在 **system prompt 里显式要求**：「画板前先读 `AI-RULES.md`，遵守其中全部规则」。
- 仅靠工具不够：工具只报问题，不会阻止 AI 去挪文字；规则必须由调用方带入。
