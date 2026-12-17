# Kimi K3.1 Pro 指导 DeepSeek：原理图从“网表打印版”到模型无关工具链

> 协作分工：**Kimi K3.1 Pro** 负责需求拆解、架构与闭环设计、返修意见、独立复核和易启动入口；**DeepSeek** 负责生成器与工具实现、测试、立创 EDA 执行和交付。
>
> 核心变化不是“让 LLM 更快地逐根画线”，而是：**LLM 负责电气决策，确定性程序负责器件数据、几何、执行、回读和闸门。**

## 一句话看变化

| 维度 | 之前 | 现在 |
|---|---|---|
| 图面表达 | 短引线、网络标签偏多，小料分散，像“网表打印版” | 功能块规划、局部实体导线、GND 符号、跨区标签，去耦和反馈按功能组织 |
| 重叠问题 | 画完后发现文字或器件重叠，再局部补救 | inspect 获取本体几何，plan 离线预检 + EDA 回读复核；文字重叠也纳入验收 |
| 电气理解 | BOM、连接和规则检查为主 | 数据手册、关键计算、核心器件说明书、外围归属与 `pcb-intent/1` 布局意图 |
| 新器件数据 | 引脚坐标、本体尺寸和方向容易靠人工补或猜 | LCSC 预检 + 库符号几何 inspect + prepare 自动写入 plan，缺失则 BLOCKED |
| 执行方式 | 逐批开关页面、频繁全量 DRC，失败后续跑成本高 | checkpoint、原子任务、分层 DRC、幂等续跑、最终统一 gate |
| 使用方式 | 长篇提示词和逐步指挥 | 包内 `START_HERE.md`，用户只下一句电路任务，EDA 写入前单独授权 |

## 1. STM32F407：从短引线分散排列到功能分区与实体连接

| 优化前 | 优化后 |
|---|---|
| ![F407 优化前](images/evolution/f407-before.png) | ![F407 优化后](images/evolution/f407-after.png) |
| 初版：短引线与标签表达较多，去耦等小料分散排列。 | 规划驱动后：功能分区、实体导线、GND 符号、去耦成组，最终回读和 gate 验收。 |

**变化的重点不是“看起来更满”，而是图纸有了可校验的结构：**功能块、目标网表、实体连接和最终回读能够逐脚对账。

最终 F407 证据：27 个器件，160 脚网表 0 差，DRC 0、lint 0，gate `PASS`。第 4 轮执行器单次 fresh 为 **586.7 秒、0 超时、0 恢复**。

## 2. TPS62933F：从文字重叠到同区域清晰可读

| 修前：`10pF` 与 `53.6kΩ` 重叠 | 修后：参数文字分离 |
|---|---|
| ![TPS 文字重叠修前](images/evolution/tps-text-before.png) | ![TPS 文字重叠修后](images/evolution/tps-text-after.png) |

这里只把 C8 从 `x=800` 左移到 `x=770`，消除文字重叠，**没有改变目标器件、电气连接或网表**。修后 34 脚网表仍为 0 差，文字重叠从 1 条降为 0 条。

![TPS62933F 最终原理图](images/evolution/tps-final.png)

TPS 最终 gate 为 `PASS_WITH_BLOCKED`：图纸检查通过，但 7 项电源选型资料仍需核实。**BLOCKED 被保留，没有为了“全绿”而改成 PASS。**

## 3. 速度：从反复开关页面与补线，到一次 fresh 跑通

以下数字来自真实 EDA 的运行日志、`perf.json` 和 `checkpoint.json`，不是估算：

| 真实 EDA 对比项 | 优化前 v2 | 优化后 v3 | 变化 |
|---|---:|---:|---|
| TPS 完整 fresh | 837 s | **326.0 s** | **2.57×** |
| F407 同口径：清空 → 放置 → 布线到 LDO 检查完 | 823 s | **281 s** | **2.93×** |
| F407 完整 fresh 到 gate | 未干净跑通；含超时与补救 | **586.7 s，单 attempt、0 超时** | 从反复补救到一次跑通 |
| F407 无操作续跑 | 约 5 分钟，重复 invoke | **19.9 s，仅 1 次只读 invoke，74 阶段 SKIP** | 已完成阶段不重复执行 |
| TPS 无操作续跑 | 重复 invoke | **13.6 s，仅 1 次只读 invoke，36 阶段 SKIP** | 同上 |

完整口径和分类耗时见[第 4 轮性能对照](../acceptance/1217-generator-rework/12-执行器提速与模型无关扩展包/06-性能对照/06-性能对照.md)。

RC1 又在 Mock 中验证了原子任务与分层 DRC：F407 全量 DRC **54 → 12 次**，TPS **25 → 8 次**。这组数字属于 **Mock 调用次数**，不与上面的真实 EDA 时间混用。

## 4. 工具链：从“模型自己想办法”到固定数据契约

```text
用户需求
→ LLM 查数据手册、选型、写核心器件说明书
→ LCSC 真实料号预检
→ inspect 获取符号引脚 / 本体 / 引脚方向
→ prepare 生成 plan 与几何
→ 再次 spec-check + validate
→ 用户授权真实 EDA 页面
→ 原子执行 + 分层 DRC + 最终 gate
→ 导出 pcb-intent，交给后续 PCB 沙盒
```

### 对低成本 LLM 更友好的地方

- 不让模型逐根决定 EDA 操作；模型主要做电气决策和结构化 plan。
- 引脚坐标、本体尺寸和方向由工具读取，不依赖模型记忆。
- 查不到料号、几何或资料时明确 `BLOCKED`，不静默猜值。
- 正常通过后不重画；失败保留结构化日志，不靠反复刷 PASS。
- `START_HERE.md` 已把启动规则封进包内，用户只需一句任务指令。

## 5. 当前成果与验证边界

- **真实 EDA 已有证据**：F407 / TPS 的旧版 v3.0.0 单次 fresh、网表、DRC、lint、截图和性能记录。
- **RC1 / RC2 新逻辑**：已通过离线与 FakeEda / Mock；RC2 的新电路真实 EDA、真实库 API 返回结构和旋转方向仍待其他 LLM 试用验证。
- **仓库当前 RC2 ZIP**：SHA256 `6f5e3672fbd4a9b985cdb2ef366f4624881d61b549c82f2c7fabb9b10006fa40`。
- **Kimi 独立解压复核**：执行器 107 PASS、器件工具 53 PASS、RC2 流程 41 PASS、最小离线示例 5 PASS，均为 0 FAIL。日志见[独立复核记录](../acceptance/1217-generator-rework/15-Kimi独立复核与图文成果/README.md)。

### 直接使用

- [RC2 易启动入口](../acceptance/1217-generator-rework/14-其他LLM试用版扩展包-rc2/START_HERE.md)
- [RC2 扩展包 ZIP](../acceptance/1217-generator-rework/14-其他LLM试用版扩展包-rc2/release/lceda-ai-schematic-kit-v3.1.0-rc2.zip)
- [RC2 已知限制](../acceptance/1217-generator-rework/14-其他LLM试用版扩展包-rc2/05-已知限制.md)

**这份成果可以交给其他 LLM 开始真实试用，但不宣称任意电路、任意模型或自动 PCB 布局已经验证完成。**
