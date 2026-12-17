# examples/pcb-intent — PCB 沙盒读取「外围归属 + 布局意图」示例（v3.1.0-rc2）

- `plan-with-layout.json`：`examples/minimal-atomic/plan.json` + 可选字段 `layoutIntent`（groups / parts / constraints），已重算 `meta.planHash`（`212c8df3…`，validate 0 issues）。
- `pcb-intent.json`：`python plan_tool.py pcb-intent --plan plan-with-layout.json --out pcb-intent.json` 的输出（`schema: pcb-intent/1`）。
- 接口说明：`canonical/PCB_SANDBOX_INTERFACE.md`。

## 生成

```powershell
cd canonical
python plan_tool.py pcb-intent --plan ..\examples\pcb-intent\plan-with-layout.json --out ..\pcb-intent.json
```

## 读法（PCB 沙盒）

| 读什么 | 字段 |
|---|---|
| 外围归属（哪个功能块/外围） | `parts[].block`、`groups[].{block,refs,role,purpose}` |
| 器件网络 | `parts[].nets`（每脚 net；`""`=NC） |
| 布局意图 | `groups[].{placement,priority,notes}`、`parts[].layout.{near,priority,notes}`、`constraints[]` |
| 追溯 | `board`、`projectUuid`、`pageUuid`、`sourcePlanHash` |

- `near` = 软约束（ref 或 `REF.PIN`）；`priority` = high/medium/low 排序提示；**不是 PCB 坐标**。
- 无 `layoutIntent` 的 plan 也能导出（`role=purpose`、`placement=""`、`priority="medium"`、`near=[]`）。
- 本轮**不做 PCB 自动布局**；`pcb-intent/1` 只是给 PCB 沙盒读的“意图”，不代表布局已完成。
