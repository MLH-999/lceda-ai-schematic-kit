# 立创EDA 自动画原理图 —— 问题记录与自动解决手册

> 生成时间：2026-12-16 02:46:29
> 适用版本：lceda-pro 4.1.128 / lint v9.15.1 / API 扩展 eda-overlap-ext
> 本文目的：把这次踩过的所有坑变成**可自动执行的流程**，下次不再靠人盯

---

## 一、最终是怎么解决的（STM32 最小系统板 全绿）

### 起点
```
器件 18、DRC 0、无本体重叠、无越界、无悬空
但画法检查 3 条：U2 与 J1 之间标签互压 + U2 的 3V3 压住 C7 的位号
```

### 解法（两步，全程只挪元器件，位号/数值从未改动）

**第 1 步：空位搜索 → 挪 J1**
```
测得 U2@750,600 与 J1@860,600 标签互压
扫描双方周边 ±240（20 步长）:
   U2 可用位置: (790,500) 位移140、(810,500) 位移160
   J1 可用位置: (840,500) 位移120、(820,500) 位移140、(800,500) 位移160
判定: J1 周边空位多且更近 → 挪 J1 到 (800,500)
整页重建（器件删光重放，标签一次性新建）
结果: 画法 3 条 → 1 条
```

**第 2 步：小步长扫描 → 挪 C7**
```
剩余 1 条: U2 左侧 pin2(VOUT) 的 "3V3" 标签压住 C7 的位号文字 (x≈655)
先试 C7 旋转 270° → 无效（符号默认文字位置不随 rotation 翻面）
再试 C7 左移 30 单位: x 640 → 610
整页重建
结果: 画法 1 条 → 0 条
```

### 最终验收（全部为零）
```
DRC 0 / SYM-SYM 0 / OBJECTOUTSIDESHEET 0 / CHECKFLOATPIN 0 / lint 0
器件 18、标签 53、NC 37、数值显示 13
```

---

## 二、这次遇到的困难（20 条，按性质分类）

### A. API 层（7 条）

| # | 现象 | 根因 | 解法 |
|---|---|---|---|
| 1 | `add` 报 DUPLICATE_DESIGNATOR 但 `getAll()` 查不到 | `add` 只写源数据，编辑器视图未同步 | `save` → `closeDocument` → `openDocument` → `waitForDocumentReady` 后再读 |
| 2 | 清空后重放，只放进 6/18 个 | 删除未提交就 add，位号仍占用 | 清空后必须 close/open 同步，并复核数量=0 再放 |
| 3 | `wire.create` 大部分失败 | 端点必须在 10 栅格；LQFP 引脚是小数(455.6) | 引脚在整 10 坐标时可用引出线；否则只能标签贴引脚 |
| 4 | `addNetLabel` 返回 false | 目标坐标已被占用 | 挪器件腾位置；不要改标签 |
| 5 | CLI 报 `SESSION_DEAD` | 渲染进程崩溃 | 重启 lceda-pro → `dmt_Project.openProject(工程UUID)` → `openDocument` → `waitForDocumentReady` |
| 6 | Page Size 改不了 | `modifySchematicPageTitleBlock` 返回 true 但不生效 | 必须用户在 UI 改图纸尺寸 |
| 7 | 截图偶发 WINDOW_CHANGED / 返回旧帧 | 窗口尺寸抖动 / 接口缓存 | 重试 + 用 md5 判断是否同一帧 |

### B. 器件属性（3 条）

| # | 现象 | 根因 | 解法 |
|---|---|---|---|
| 8 | DRC 报 ATTRMATCHCODE | 立创库 `Name` 的模板是 `{Value}`，实例里 Name 却是料号 | `Name.value := Value.value` 并隐藏 Name |
| 9 | 图上没有容值 | 电容/电阻 `Value` 默认 `valueVisible=false` | 显式 `modify(Value, {valueVisible:true, keyVisible:false})` |
| 10 | LCSC Part Name 与 Manufacturer Part 不一致 | 综合库属性不规范 | 换料（用实测干净的 C 号）或对齐字段 |

### C. 布局（5 条）

| # | 现象 | 根因 | 解法 |
|---|---|---|---|
| 11 | 电容压进芯片符号内部 | 用**引脚包围盒**当本体，LQFP 本体比引脚范围大 | 以 DRC 的 `SYM-SYM` 为准 |
| 12 | 两器件不叠但标签互压 | 未把**标签外扩约 65** 计入占位 | 占位盒 = 引脚bbox + 本体补足 + 65 |
| 13 | 密集引脚(10 间距)放不下标签 | 文字高 12 > 引脚间距 10 | 引出线错位 / 换符号 / 放大图纸 |
| 14 | 一次把器件推到图框外 | 把「间距不足」当成「真实重叠」用了 ×2 公式 | 真实重叠：位移=重叠×2；间距不足：位移=所需−当前+余量 |
| 15 | 旋转器件不能让文字翻面 | 符号默认文字位置固定 | 只能平移器件让开 |

### D. 我自己的流程错误（5 条，最该改）

| # | 错误 | 后果 | 纪律 |
|---|---|---|---|
| 16 | `str.replace()` 坐标替换未校验 | 静默失败，两轮"改了位置没变化" | 替换后必须回读打印原值/新值 |
| 17 | 先清空、后准备数据 | 料号搜到 0 个，板子被清空 | 先准备并落盘确认，再清空 |
| 18 | 修复脚本 `moved=0` 当成已处理 | 空转两轮 | 处理数为 0 即判据错误，立即停 |
| 19 | 预检失败后仍跑后续脚本 | 在脏页面上继续，画法炸到 21 条 | 预检失败 = 硬停 + 上报 |
| 20 | 反复"放完再修" | 一处修好、另一处挤爆，循环数小时 | 先预检再放，放完只做校验不返工 |

---

## 三、自动解决流程（照着跑即可）

### 阶段 0：会话守卫
```javascript
// 每次开工先确认会话活着
try { await eda.sch_PrimitiveComponent.getAll(); }
catch (e) {
  if (/SESSION_DEAD/.test(String(e))) {
    // 重启 lceda-pro → dmt_Project.openProject(UUID) → openDocument(PAGEID) → waitForDocumentReady
  }
}
```

### 阶段 1：算占位盒（核心公式）
```javascript
function occBox(pinBox, kind) {
  var pad = 40;            // 本体超出引脚范围的部分
  var lbl = 65;            // 网络标签外扩
  return [pinBox[0]-pad-lbl, pinBox[1]-pad-lbl, pinBox[2]+pad+lbl, pinBox[3]+pad+lbl];
}
// 芯片 LQFP-48: pinBox 实测约 170x230 → occBox 约 340x430
// 0603 阻容(横): pinBox 约 80x0  → occBox 约 240x130
// 4P 排针:      pinBox 约 40x10 → occBox 约 200x140
```

### 阶段 2：预检（放之前）
```javascript
function precheck(list) {           // list = [{des,x,y,kind}]
  for (每对 i<j) if (矩形相交) return {ok:false, why:"OVERLAP "+i+"~"+j};
  for (每个) if (occBox 超出 SAFE) return {ok:false, why:"OUT_OF_SHEET "+des};
  return {ok:true};
}
// ok=false → 一个都不放，结束并报告（R33）
```

### 阶段 3：放置 + 同步
```
清空（导线→器件，分批，每批≤14）
save → closeDocument → openDocument → waitForDocumentReady
复核器件数 == 0
按坐标放置 → 缺的自动补，最多 3 轮
再次 close/open 同步
```

### 阶段 4：属性（只改值/可见性，绝不改坐标）
```javascript
Name.value := Value.value;  Name 隐藏
Value.valueVisible := true; Value 坐标不动
```

### 阶段 5：建网（一次性）
```
按引脚名/位号映射表 addNetLabel(引脚坐标, 朝向)
未用脚 setNoConnect
以上完成后，标签不再做任何写操作（R31）
```

### 阶段 6：全量验收（五闸门）
```javascript
var d = await eda.sch_Drc.check(true,false,true);
gate1 = count(d,"SYM-SYM") === 0;
gate2 = count(d,"OBJECTOUTSIDESHEET") === 0;
gate3 = count(d,"CHECKFLOATPIN") === 0;
gate4 = d.length === 0;
var l = await edaEsbuildExportName.lintJSON();
gate5 = total(l.counts) === 0;
```

### 阶段 7：自动修复循环（只在闸门未过时执行）
```
loop (最多 6 轮):
  1) 读 lint + DRC 的冲突矩形
  2) 判定冲突双方属于哪两个器件
  3) 对双方分别做「周边空位扫描」（±240，20 步长）
  4) 谁有空位就挪谁（空位多/位移短者优先）；都没有空位则做「小步长扫描」（10/30）
  5) 整页重建（不能只挪器件留旧标签）
  6) 回到阶段 6
  7) 连续两轮无改善 → 停手报告（多为图纸尺寸不足，建议改 A3）
```

### 阶段 8：交付前核对
```
位号 ✓  数值 ✓  网络 ✓  NC ✓  五闸门 ✓  截图人工看一眼 ✓
```

---

## 四、坐标基线（本板已验证可用，A4）

```
图纸 A4  安全区 x 190~900 , y 210~640
U1  STM32F103C8T6   (535,400)
U2  AMS1117-3.3     (750,600)
J1  Header 4P       (800,500)   ← 空位搜索得来
J2  Header 4P       (750,380)
C1 10uF (420,600)  C2 10uF (530,600)  C7 100nF (610,600)  ← 小步长得来
C3 (200,600)  C4 (310,600)  C8 (200,490)  C9 (310,490)
R1 (200,380)  R2 (310,380)  C5 (200,270)  C6 (310,270)
D1 (750,270)  R3 (860,380)  Y1 (860,270)
```

---

## 五、一句话总结

**先算占位、再放器件；放完只验收不返工；冲突只挪器件、先搜空位再挪；标签和文字一律不碰；主断言淘宝在 DRC 的 SYM-SYM，而不是自己算的包围盒。**

---

## 六、【强制】以后每次都必须用这两个算法（R36）

```
冲突处理顺序（不可跳步）：
  ① 空位搜索  → snippets/free_space_scan.js
  ② 小步长扫描 → snippets/small_step_scan.js
  ③ 换符号 / 改 A3（仅当 ①② 都无解）
```

- ① 决定「挪谁」：双方都扫，谁有空位且更近就挪谁
- ② 决定「挪多少」：10/20/30… 逐档试，每档整页重建 + 复检
- 两者都已固化为可执行脚本，放在 `snippets/` 目录
- 纪律：先搜再动、每档复检、两轮无改善即升级到 ③

---

## 七、R37 料号必须来自立创商城并回商城核实

```
① 用 EDA 搜到候选 → 取 Supplier Part (C号)
② HTTP GET https://www.lcsc.com/product-detail/<C号>.html
   200 且标题/正文含该型号 → 通过
   "Page Not Found" → 弃用
③ 拿不到真实 C 号 → 换料 / 如实上报
④ 禁止把 C990000xxxxx（综合库临时码）当商城料号
```

教训：LLCC68 第一个搜索结果的 C 号 `C9900005699` 在商城是 Page Not Found。

---

## 八、R38【最高优先级】先 BOM + 核实真实料号，再画图

任何 AI 画板前必须先出 BOM，逐个核实后再动 EDA：
```
位号 | 型号 | 立创C号 | 封装 | 参数 | 用途 | 商城核实
```
核实：`GET https://www.lcsc.com/product-detail/<C号>.html` → 200 且 title 含该型号才通过；
Page Not Found / 型号不符 → 弃用；禁止 C990000xxxxx 综合库临时码。
LLCC68 教训：搜索首条 `C9900005699` 商城 Page Not Found；真料 `LLCC68IMLTRT` = C5120261。

> 全部铁律已合并到 `铁律-合并版.md`（M1~M15 + 原编号对照）。
