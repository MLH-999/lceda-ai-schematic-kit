# RC2 易启动入口

本版本是 **RC2 + 包内启动说明与补充验收规则**（docs-only easy-start）。
只修改 Markdown 说明文档；执行器、Python 工具、Schema、测试和电气示例均未修改。
基础 RC2 ZIP SHA256：`ba8bcf8c7e98134c1996f6cd2bb02ad916366387f8f97ff4f4f4c87facd25a4b`。

## 用户只需要这样说

把 ZIP 解压到 AI 的工作目录，让 AI 进入本目录，然后发送：

> 完成一套 STM32 最小系统原理图。使用当前工作目录中的立创 EDA AI 原理图扩展包，严格遵循其内置设计流程与验收规范，自主完成器件选型与资料核验、核心器件说明书、符号几何获取、外围归属及 PCB 布局意图，并在几何生成后复核说明书和全部校验；任何真实 EDA 页面写入或清空前，必须获得我的明确授权。最终交付原理图、设计说明、布局意图与校验报告。

换电路时只替换第一句，例如：

> 完成一个 12V 输入、5V/3A 输出的 DCDC 降压原理图。其余要求同上。

**用户不需要再复制长篇规则。**以下内容是给执行任务的 AI 阅读的包内规范。

## AI 启动时必须阅读

1. `canonical/PROMPT.md`
2. `canonical/LLM_GUIDE.md`
3. `canonical/PCB_SANDBOX_INTERFACE.md`
4. `canonical/plan.schema.json`
5. `canonical/device_spec.schema.json`

## 固定执行链

```text
用户需求
→ 查询数据手册、选型、编写核心器件说明书
→ 编写电气意图 plan
→ 真实 LCSC 料号预检
→ inspect 获取符号几何
→ prepare 生成完整 plan
→ 再次 spec-check 复核说明书
→ validate 达到 0 issues
→ 用户授权真实 EDA 页面
→ run_eda 执行
→ final gate 与 pcb-intent 交付
```

## 本易启动版明确内置的补充约束

1. **几何生成后的说明书复核是硬要求**
   - `prepare` 后必须再次运行 `device_tool.py spec-check --spec <device-spec.json> --plan <plan.json>`。
   - 有 issues 不得运行 `run_eda`；不得以 prepare 前的校验代替此次复核。

2. **核心器件及外围的布局意图必须填写**
   - `layoutIntent` 在 Schema 中保持可选，以兼容旧 plan；但在本试用流程中，核心器件及其外围必须填写。
   - 去耦、反馈、保护等小料应写 `near`、`priority` 和布局原因；不得无理由留空。
   - 最后必须导出 `pcb-intent.json`。它只是布局意图，不是已完成的 PCB 布局。

3. **料号核验边界**
   - 必须根据数据手册和器件资料核对 LCSC、MPN、制造商及关键参数。
   - LCSC 预检只证明 EDA 器件库中存在且唯一，不证明商城在售或有库存。
   - 查不到、不确定、无法核实的内容必须写入 `blocked`，不得猜测或静默替换相似料。

4. **几何和页面安全**
   - `pins/bodies/pinRot` 只能由 inspect/prepare 获取，禁止 LLM 猜测或手填。
   - 正式页和 scratch 页的写入、清空分别需要用户明确授权。
   - 未授权不得操作任何真实 EDA 页面。

5. **试用失败处理**
   - 不修改执行器、测试、目标网表或 gate 来刷 PASS；不手工补线，不反复重画。
   - 正常通过后不复盘、不重画。
   - 失败时保留 `run.log`、`error.json`、`diagnostic_*.json`、`checkpoint.json`、`gate.json` 并如实报告。

## 验证级别

RC2 的离线与 Mock 已通过；**新电路真实 EDA、真实库 API 返回结构和旋转方向仍待试用验证**。
不得把 Mock 结果宣称成真实 EDA 结果，也不得宣称任意电路或任意模型均已验证。
