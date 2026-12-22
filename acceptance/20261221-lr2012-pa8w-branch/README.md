# LR2012＋8W PA 支线 · P21～P23 与 PCB 半成品（2026-12-21）

本目录保存参赛项目的另一条支线：**LR2012＋8W PA 大功率 LoRa 板**。

- **原理图状态：已由 AI 全权完成**，当前归档 P21～P23 三页最终截图。
- **PCB 状态：用户手工绘制中**，当前截图是半成品。
- **尚未完成：阻抗匹配、整板布通收尾、制造级 DRC/DFM 复核与实物验证。**
- AI 的角色：提供布线规则、射频网络识别、实际天线网络提醒和嘉立创阻抗参数建议；不是当前 PCB 半成品的自动签核。

## 文件

| 文件 | 内容 |
|---|---|
| `LCEDA-pages-P21-P23.png` | 立创 EDA 工程树截图：Schematic1 下包含 P21、P22、P23 |
| `P21_LR2012_EP33_2026-12-14.png` | P21 · LR2012／EP33 页最终截图 |
| `P22_一级PA_2026-12-14.png` | P22 · 一级 PA 页最终截图，含微带等效电感标注 |
| `P23_二级PA_2026-12-14.png` | P23 · 二级 PA 页最终截图 |
| `LR2012-PCB-WIP-no-impedance.png` | 手工绘制中的 PCB；仍有飞线，**尚未做阻抗匹配** |
| `AI-ROUTING-NOTES.md` | AI 辅助画板过程记录：线宽规则、射频网络、微带等效电感与 50Ω 参数 |

## 当前边界

1. P21～P23 是原理图效果截图，不等同于可编辑工程文件归档。
2. PCB 截图为过程稿，截图中仍可见未连接飞线；不能作为制板文件。
3. P22／P23 中的微带等效 3 nH、7 nH、4 nH、2 nH 是匹配设计依据；相关走线不能统一按普通 10 mil 或一概设成 50Ω。
4. 板上有 ANT 丝印，但实际天线网络是 **`$21N109`**；后续规则设置必须按实际网络。
5. 嘉立创截图记录的 JLC04101H-3313A 50Ω 参数为 **W1 = 9.5 mil、D1 = 6.00 mil**；改叠层或板厚后必须重新计算。
6. 射频匹配、功率、热、带载、EMI 与实物距离仍未验证。

## SHA-256

```text
AI-ROUTING-NOTES.md
736abe273956b5b772e178ecfe16166018548bdb884cdf7dd1b29e245dcd78db

LCEDA-pages-P21-P23.png
c8a3303d6cb16c49326d2c1a512ea56732ffeec455082ed8e3093c187df94b35

LR2012-PCB-WIP-no-impedance.png
7d7d5af1ed87ae28e2bce056f6dd74ed2630bd662f83d8c1805714f5611cff4b

P21_LR2012_EP33_2026-12-14.png
d44aa0bfbf9c1c5ec8f62a5ac707acd3a77b3339ad9e797faffcb4e7608636d0

P22_一级PA_2026-12-14.png
aeee274ed5f7ca1fc521851b69d9d453c25a99e8a76e0f0536478da0fde5374e

P23_二级PA_2026-12-14.png
0b322c6d5e3468f8f24ed6dbcc2e85e25d57fc6432e7818969f3bb5305513a0c
```

## 页面截图

### P21 · LR2012／EP33

![P21 LR2012 EP33](P21_LR2012_EP33_2026-12-14.png)

### P22 · 一级 PA

![P22 first-stage PA](P22_一级PA_2026-12-14.png)

### P23 · 二级 PA

![P23 second-stage PA](P23_二级PA_2026-12-14.png)

### PCB 半成品（未做阻抗匹配）

![LR2012 PCB work in progress](LR2012-PCB-WIP-no-impedance.png)
