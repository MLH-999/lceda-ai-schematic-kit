# PCB 沙盒接口 — `pcb-intent/1`（外围归属 + 布局意图）

> v3.1.0-rc2 的流程末端：执行器画完原理图之后，**PCB 沙盒读取外围归属与布局意图**。
> 本轮**不做 PCB 自动布局**、不做 PCB 工具；只交付**可被 PCB 沙盒读取的意图文件**（`pcb-intent/1`）与生成命令。
> 数据来源 = 已通过 `validate` 的 plan：`blocks`（功能块 → 外围归属）、`layoutIntent`（可选的布局意图）、`targetNetlist`（每脚网络）、`parts`（x/y/rot/lcsc/value）。

## 1. 生成

```powershell
python plan_tool.py pcb-intent --plan plan.json --out pcb-intent.json
#   不写 --out 则打印到 stdout
```

- 不需要 EDA、不需要 LLM。
- 若 plan 没有 `layoutIntent`：仍然导出——`groups[].role = blocks[].purpose`、`placement=""`、`priority="medium"`、`parts[].layout.near=[]`；`constraints=[]`。
- `layoutIntent` 在 Schema 中是 **plan 的可选字段**，用于兼容旧 plan；但易启动试用流程要求核心器件及其外围必须填写，去耦、反馈、保护等小料应写 `near`、`priority` 和布局原因，不得无理由留空。`plan.schema.json` 已定义，`plancheck` 校验：group 键必须是 block id、part 键必须是 ref、`priority∈{high,medium,low}`、`near` 必须是 ref 或 `REF.PIN`、`constraints` 是字符串列表。校验失败 → `plan_tool validate` 报 `LAYOUT_INTENT_*`（带路径，如 `layoutIntent.groups.POWER.priority`）。

## 2. `pcb-intent/1` 结构

```jsonc
{ "schema": "pcb-intent/1",
  "board": "minimal-atomic", "title": "…",
  "projectUuid": "…", "pageUuid": "…",
  "sourcePlanHash": "212c8df3…",            // 生成时的 plan.meta.planHash（可追溯）
  "generatedAt": "2026-12-18T00:05:00",
  "groups": [                                // 外围归属：每个功能块一组（= plan.blocks）
    { "block": "POWER", "refs": ["J1", "C1"], "purpose": "…",
      "role": "电源输入与输入去耦", "placement": "板边左侧：J1 靠板边，C1 紧邻 J1 与 VIN 入口",
      "priority": "high", "notes": "VIN/GND 回路尽量短" } ],
  "parts": [                                 // 每个器件的归属 + 网络 + 布局意图
    { "ref": "C1", "lcsc": "C14663", "value": "100nF", "x": 240, "y": 110, "rot": 0,
      "block": "POWER",                      // 外围归属（哪个功能块）
      "nets": {"1": "VIN", "2": "GND"},      // 该器件每个引脚的目标网络
      "layout": {"near": ["J1.1", "J1.2"], "priority": "high", "notes": "100nF 去耦紧邻 J1 引脚"} } ],
  "constraints": ["VIN 输入回路面积尽量小", "GND 单点汇接"] }
```

## 3. PCB 沙盒怎么读（约定）

| 要读什么 | 字段 | 说明 |
|---|---|---|
| 外围归属（器件属于哪个功能块/外围） | `parts[].block` + `groups[].refs` | 与原理图 `blocks` 一致；`groups[].role/purpose` 给该组的功能角色 |
| 器件网络 | `parts[].nets` | 来自 `targetNetlist`（每脚一个 net，`""` = NC） |
| 布局意图 | `groups[].placement/priority/notes`、`parts[].layout.{near,priority,notes}`、`constraints[]` | `near` 里可以是器件 ref（"靠近该器件"）或 `REF.PIN`（"靠近该引脚"） |
| 身份/追溯 | `board`、`projectUuid`、`pageUuid`、`sourcePlanHash` | 与原理图 plan 对账 |
| 位置参考 | `parts[].x/y/rot` | 原理图坐标（10mil）——仅作“原理图相对位置”参考，不等于 PCB 坐标 |

**约定/边界**：
- `pcb-intent/1` 是**意图**，不是布局结果；PCB 沙盒可据此做分区、就近摆放、回路面积/优先级提示，但不得把它当作已完成的 PCB 布局。
- `near` 是软约束（“靠近”），不是精确坐标；`priority` 是排序提示（high/medium/low）。
- 没有 `layoutIntent` 的 plan → 沙盒只用 `groups`（归属 + purpose）与 `parts[].nets`。
- 本接口**不改变**执行器/闸门；`pcb-intent` 生成失败不影响原理图 gate。
- 示例：`examples/pcb-intent/`（`plan-with-layout.json` + `pcb-intent.json` + README）。
