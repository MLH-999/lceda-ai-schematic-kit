# 交接文档 — 给下一个 DeepSeek 实例

> 生成时间：2026-12-15 08:40（本实例上下文即将耗尽）
> **读这一份就够了。** 下面全是实测结论，不是推测。

---

## 0. 一句话现状

在立创EDA专业版里做 **AI 自动画原理图 + 自动检查**。工具（自研扩展）已到 v9.15.1，
能查 10 类画法问题；**但「电气连通性」目前无法用 API 验证**（见第 5 节），这是最大未解问题。

---

## 1. 环境（必须照抄，否则跑不起来）

```
立创EDA  : G:\工作\JLCDFMApp-setup-x86_64-3.1.6\lceda-pro\lceda-pro.exe   (V4.1.128)
工作目录  : C:\Users\Administrator\Documents\deepseek-harness\default-workspace
Python   : C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe
Node     : C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe
Git      : C:\Users\Administrator\Documents\kimi\Workspaces\BK7258\armino-bash\Armino-Bash\Tools\Git\2.55.0\cmd\git.exe
仓库      : C:\Users\Administrator\Documents\kimi\Workspaces\LR2012+PA（8W）+参赛\LR2012-PA-8W-Lora-Board
           github.com/MLH-999/LR2012-PA-8W-Lora-Board
```

### 调用 CLI 的唯一可行方式（PowerShell 抓不到 stdout）

写 .bat（**必须是 GBK/936 编码**）：

```
@echo off
set ELECTRON_RUN_AS_NODE=
chcp 936 >nul
"<cli>" invoke --session <sid> --timeout 300000 --code-file "<js>" > "<out.txt>" 2>&1
```

然后 `cmd.exe /c "bat"`，再用 Python 读 out.txt 里 `{"ok"...}` 那行 JSON。

**单次 invoke 超时上限 600000 ms。**

### 编辑器起停

- **必须用 `Start-Process` 起常驻 GUI**，用 `cmd /c "open"` 起的会随批处理退出而关闭
- 会话死了用 `session list` 重新拿 id，或重新打开工程

---

## 2. 工程与当前状态

| 工程 | UUID | 状态 |
|---|---|---|
| 555 呼吸灯 | `会话 56a220eb`（现在打开的是 LR2012一级原理图，555 已关） | 原理图完成，画法检查 0 条 |
| deepseek-DCDC电路练手实验 | `602971196b5246a5a7687ab934133ad0` / 页 `c123dc5e5b59982c` | 见下 |
| 无线充电大板（用户真实工程，**只读**） | `会话 2c74baec`（已死） | 不要改 |

### DCDC 工程细节

- 芯片 **TPS62933FDRLR**（SOT-583-8），手册 `C:\Users\Administrator\Desktop\tps62933f.pdf`
- 设计值（全来自手册 10.2 节）：VIN 5.5~30V / VOUT 5V / IOUT 3A / FSW 500kHz（RT 悬空）/ tSS 5ms（Css=33nF）
- VOUT = 0.8×(1+53.6/10.2) ≈ 5.0V
- 引脚：1 RT / 2 EN / 3 VIN / 4 GND / 5 SW / 6 BST / 7 SS / 8 FB
- 14 器件：U1、C1~C8、L1、R1、R2、R6、R7
- 连接表（33 点）：
  ```
  VIN : U1.3 C1.1 C2.1 C3.1 R1.1
  VOUT: L1.2 C6.1 C7.1 C8.1 R6.1
  GND : U1.4 C1.2 C2.2 C3.2 C4.2 C6.2 C7.2 C8.2 R2.2 R7.2
  EN  : U1.2 R1.2 R2.1     BST: U1.6 C5.1
  SW  : U1.5 C5.2 L1.1     SS : U1.7 C4.1
  FB  : U1.8 R6.2 R7.1
  ```
- 画了 1 个分区框 + 标题「DC 电路 5V/3A (TPS62933F)」
- **占位电容（必须换真实料号）**：C1/C2 用 `1206B225K101PB`（实际 2.2µF，不是 10µF）；
  C6/C7 用通用 0805；C3/C4/C5/C8 共用 `C9900021180`

---

## 3. 自研检查工具（eda-overlap-ext）

包：`eda-overlap-ext.zip`（v9.15.1，`PACKAGE OK`）
源码：`eda-overlap-ext/js/index.js`
门禁：`eda-overlap-ext/verify_package.py`（改完必须跑，输出 `PACKAGE OK` 才能交付）
单测：`eda-overlap-ext/test-sim.mjs`（必须 `ALL ASSERTIONS PASSED`）
契约：`AI-接口契约.md`（同时打进包里）

### 启用的规则

| 规则 | 含义 | 阈值 |
|---|---|---|
| `SYM-SYM` | 器件本体重叠 | 相交即报 |
| `SYM-WIRE` | 导线扎进器件本体 | 扎入 > max(3, 本体短边20%) |
| `WIRE-DANGLE` | 导线端点不接引脚（挂了网络名放过） | — |
| `ORPHAN-WIRE` | **两端都不接引脚也不接其它导线**（挂网络名也报） | 容差 2.5 |
| `TXT-SYM` | 位号/型号/网络名压器件本体 | 重叠占比 ≥ 20% 或完整横跨本体 |
| `NET-NAME-OUT-OF-FLAG` | 网络名跑出端口旗标 | 超出 > max(4, 旗标长25%)，GND 旗标豁免 |
| `LBL-LBL` / `LBL-NET` | 网络名互压 / 同名重影 | 占比≥20%；同名且中心错开≥2 |
| `LBL-SYM` / `LBL-PIN` / `LBL-NETSYM` | 网络名压器件/引脚编号/端口图形 | 占比≥20%；压引脚按引脚自身面积算 |
| `FLAG-WIRE` | 网络符号图形压导线 | — |

### 已停用（别再加回来，会制造大量误报）

- `WIRE-PIN-STUB`（5/5 全误报）
- 网络名超出自己旗标 —— **只对 netport 报，netflag 豁免**（GND 旗标名字必在框外）

### 检查器已知缺陷（未修）

标签放在引脚上时，**判定归属靠 SVG 分组**，会把器件内标签排除。`isNetLabelAttr` 标记试过但没生效。
→ 契约文档第 11 节有记录。

---

## 4. API 铁律（今天踩出来的，全是血）

### 🔴🔴 最优先：画布 API 前必须 openDocument + activateDocument

```javascript
const tab = await eda.dmt_EditorControl.openDocument(PAGE_UUID);   // 只打开 ≠ 激活
await eda.dmt_EditorControl.waitForDocumentReady(tab || PAGE_UUID, 30000);
await eda.dmt_EditorControl.activateDocument(tab);                 // 这一步最容易漏
await new Promise(r => setTimeout(r, 1500));                       // 画布重算约 1 秒
```

不激活 → `sch_Net.getAllNets()` / `sch_Netlist.getNetlist()` / 区域查询**静默返回空**，
不报错。上一整轮的误判就是从这里来的。

### 🔴 接口只认最小参数，带可选参数会卡死 600 秒

```javascript
// ✅ 这样 3~70 ms
await eda.sch_PrimitiveRectangle.create(x, y, w, h);
await eda.sch_PrimitiveText.create(x, y, "文字");

// ❌ 这样卡死（带虚线/填充/字号/bold）
await eda.sch_PrimitiveRectangle.create(x,y,w,h, 0, 0, null, null, null, "DASH", null);
await eda.sch_PrimitiveText.create(x,y,"文字", 0, null, null, 13, true);
```

### 🔴 删除必须分批 ≤6 个

一次删 17 个矩形 → 卡死 600 秒。分批 6 个 → 每个 3~60 ms。

### 🔴 矩形坐标系：y 轴向上

```javascript
// 框住 (x0,ymin)-(x1,ymax)，topLeft 传较大的 y
await Rectangle.create(x0, ymax, x1-x0, ymax-ymin);
```

### 🟡 引脚坐标必须取图元层

```javascript
await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)   // 有 pinNumber/x/y
```
`sch_SourcePin.getGeometry()` 对旋转器件差 27 单位，别用。

### 🟡 器件轮廓用 SVG 分组，不用 bodyBBox

`bodyBBox` 对圆弧类符号漂 19 单位。

### 🟡 空引脚打 No-Connect

```javascript
pin.setState_NoConnected(true)      // 引脚图元自带
// 不要用 sch_SourcePin.setNoConnect（要 pinId，格式 <器件ID>-<引脚ID>，拿不到）
```

### 🟡 导线

- `create()` **拒绝斜线**
- 会**自动合并共端点导线**，合并后 `line` 折返、含斜线
- `delete` 永远返回 false，要删父导线

### 🟡 接地符号朝向（实测标定）

`rot: 0 = -y, 90 = -x, 180 = +y, 270 = +x`
`modify({rotation})` 对 netflag **无效**，改朝向必须删掉重建。

### 🟡 网络标签创建

```javascript
await eda.sch_PrimitiveAttribute.createNetLabel(x, y, net)
```
- **正好放引脚坐标 → 返回 false（失败）**
- 偏 12~20 单位 → true，会**自动生成一根导线**
- ⚠️ 但那根导线不一定碰到引脚，**连通性未验证**（见第 5 节）

### 🟡 查询 API 用 `search`，别用 `batchSearchDevices`

```javascript
await eda.lib_Device.search("TPS62933")   // 返回数组，name/footprintName/uuid
```
`batchSearchDevices` 参数是 `{queries:[{wd,limit}]}`，无源件检索质量差（查 10uF 返回 RJ45）。

---

## 5. ✅ 电气连通性怎么验收（已解决，2026-12-15 实测）

> 上一版这里写的是「无法验证」，那是**诊断错了**。真实原因是两个：
> ① 画布 API 没先 `openDocument + activateDocument`；② 数据源是空 PCB。判据本身是有的。

### 唯一可用判据：DRC 的 `CHECKFLOATPIN`

```javascript
// 前置：必须打开并激活图页，否则画布 API 静默给空
const tab = await eda.dmt_EditorControl.openDocument(PAGE_UUID);
await eda.dmt_EditorControl.waitForDocumentReady(tab || PAGE_UUID, 30000);
await eda.dmt_EditorControl.activateDocument(tab);
await new Promise(r => setTimeout(r, 1500));     // 画布重算约 1 秒

const drc = await eda.sch_Drc.check(true, false, true);   // 第三个参数必须 true 才是数组
// 过滤 rule === 'CHECKFLOATPIN'，primitives[].primitiveId 就是悬空引脚
```

引脚 ID → `位号.引脚号`：`sch_PrimitiveComponent.getAllPinsByPrimitiveId(compId)` 返回的对象里
同时带 `primitiveId`（形如 `2754a7f80bc13faf-e5`）和 `pinNumber`，建个映射即可。

**稳定性**：连跑 3 次，结果完全一致（6 条 DRC / 9 个悬空脚）。

**区分度**（关键，证明它不是永远报或永远不报）：
同一个判据跑用户真实工程 **LR2012 P21 页（104 器件）→ `CHECKFLOATPIN` 0 条**；
跑 DCDC 页 → 9 条。判据本身可信。

### 不可用（别再试，全是空）

| 接口 | 实测 |
|---|---|
| `sch_Netlist.getNetlist()` / `('Protel2')` | `components: {}` / 只有头部；原理图侧出不来 |
| `sch_Net.getAllNets()` / `getAllNetsName()` / `getNet()` | `[]` / `[]` / `null`，开文档+激活后**仍然空** |
| `sch_SourceNet.getConnections` | **未实现**，抛 UNSUPPORTED |
| `sch_SourceNetlist.getNetlistInRegion` | **未实现** |
| `sch_SourceDrc.check` | **未实现**（文档写了 `UNCONNECTED_PIN` / `NEAR_BUT_NOT_CONNECTED`，但没实现） |
| `dmt_SourcePcb.*` | **未实现** |

### 要「每脚网络名」只能走 PCB 侧

`pcb_Net.getNetlist()` 里的 `components[ref].pinInfoMap[n].net` 才是带每脚网络的网表。
前提是 PCB 已从原理图同步：先 `openDocument(pcb)` + `activateDocument`，
再 `pcb_Document.importChanges(undefined, true)`。**PCB 空板时该接口同样返回 `components: {}`**。

### 实测结论：DCDC 页现在是断的

9 个引脚悬空（U1.1 RT 是设计意图，其余 8 个是真缺陷）：

| 器件.脚 | 应该连 | 实测 |
|---|---|---|
| U1.1 (RT) | 悬空，FSW=500kHz | ✅ 符合设计 |
| U1.2 (EN) | R1.2 / R2.1 | ❌ 悬空 |
| U1.4 (GND) | GND | ❌ **悬空** |
| R2.2 | GND | ❌ 悬空 |
| C4.2 | GND | ❌ 悬空 |
| C6.2 / C7.2 / C8.2 | GND | ❌ 全悬空 |

即：**GND 网没有接到芯片地和输出电容**，EN 分压也没接上。之前判定「画完了」是错的。

### 为什么会误判（这条最重要）

`createNetLabel` 会自建一根导线，但那根线**常常没搭到引脚上**。
于是图上看得见网络名、DRC 也能报出网络名，**电气上引脚仍是孤岛**。
→「网络名存在」≠「引脚连上了」；**验收只认 `CHECKFLOATPIN` 为空**。

---

## 6. 用户规则（违反了会返工，非常重要）

1. **绝不修改用户真实工程**（LR2012、无线充电大板），只读分析
2. **先 DRC，后画法检查** —— 不重复实现 DRC 规则
3. **发现重叠优先挪器件**，不要拉长导线、不要靠搜索算法补救
4. **不要给"修改建议"**，只报问题与数据
5. **同一操作连续失败两次就停下报告**，不要无限重试
6. **不许编造**料号、ERC/DRC 结果、截图、文件
7. **改一次核对一次**，禁止批量瞎改（今天因为批量删 67 个属性上下文，被骂过）
8. **每一次操作完，顺手处理：器件重叠、空引脚（打 NC）、游离导线（删）**
9. 电源网络（VIN/VOUT）**用网络标号，不用电源符号**
10. 一个功能电路**只画一个框**（不是按 BOM 分组画 8 个）
11. 中文回答；讨厌空话和「已修好」但没验证
12. 明确说过我的错误模式：**用「改布局」去解决「画框」**、**全量重建的惯性**、**按坐标范围删导致删多**

---

## 7. 待办（按优先级）

1. ~~解决连通性验证~~ ✅ 已解决，方法见第 5 节（DRC `CHECKFLOATPIN`）
2. ~~修 DCDC 页的 8 个悬空脚~~ ✅ 已修完（2026-12-15），详见 `DCDC-修复记录.md`
3. **DCDC 页 3 类电容换真实料号**（C1/C2 现在是 2.2µF 占位）
4. 修检查器第 11 节的标签归属缺陷
5. 555 页用 v9.15.1 跑一遍（可能有 ORPHAN-WIRE 新发现）
6. 把今天这些 API 坑写进 `EDA-LLM-注意事项.md`（第 18 节）
7. GitHub 上还是 v5.3.0（全是误报的旧版），本地 v9.15.1 待推送
8. 编辑器现在**必须由用户手动起**：DSH 沙箱禁止写 `%LOCALAPPDATA%\LCEDA-Pro`，
   从沙箱里启动会弹 `can't open file for write !`（把 DSH 文件策略改成 full-access 才行）

---

## 8. 已交付的其他文件

```
EDA-LLM-注意事项.md     17 节规则手册（PCB 摆放见第 17 节）
原理图分区规范.md        分区流程
PCB自动摆放指南.md       官方 autoLayout 实测 −38.2%
AI-接口契约.md          给 LLM 的调用契约（含 fix 字段三条铁律）
定稿-v9.5.0.md          v9.5.0 定稿记录（已过期，现为 v9.15.1）
DCDC-元件清单.md        设计参数 + 引脚表 + 手册出处
DCDC-完成报告.md        33 分钟画完的报告
region_frames.py        折线分区规划
pcb_cluster_place.py    PCB 外围器件绑定分析
```

---

## 9. 给下一个实例的一句话建议

**别急着干活。先用 5 分钟验证「你怎么知道连上了」——今天的全部返工，都是因为把几何位置当成了电气连接。**

---

---

# ⭐ 用户钦定铁律 → 已合并

> **铁律正文统一在 [`铁律-合并版.md`](铁律-合并版.md)**（15 条合并规则 M0~M14 + 原编号对照表）。
> 本文件不再重复维护 R1~R38 的正文，避免三份文档各写一份、改漏。
> 最新一条：**M0 用户其他工程只读**；**M1 先列 BOM、逐个核实真实料号，缺料先留空并在报告里说明**。
