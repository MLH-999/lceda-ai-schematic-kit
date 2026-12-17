# examples/device-spec — 核心器件说明书示例（v3.1.0-rc2，**mock 示例**）

`device-spec.json`：`examples/minimal-atomic/plan.json` 的 3 个器件（J1/C1/R1）的**核心器件说明书**示例。
**MOCK**：LCSC 编号/说明书 URL/关键参数都是占位（`_note` 已标）；`verified: false` + `blocked: EXAMPLE_LCSC_UNVERIFIED` → `spec-check` 结果 `status: BLOCKED`（这是“资料未核实”的如实表达，不是校验失败）。

## 结构（`device-spec/1`，schema 见 `canonical/device_spec.schema.json`）

```jsonc
{ "schema": "device-spec/1", "board": "minimal-atomic", "generatedAt": "…",
  "devices": [
    { "ref": "C1", "lcsc": "C14663", "name": "CAP 100nF 0603 (示例)", "manufacturer": "示例厂商",
      "datasheetUrl": "https://example.invalid/datasheet/C14663.pdf",     // 必须是你真的读过的 datasheet URL
      "role": "输入去耦电容（VIN-GND）",
      "keyParams": [ {"name": "capacitance", "value": 100, "unit": "nF", "source": "datasheet p.1（占位，未核实）"} ],
      "pinFunctions": {"1": "VIN", "2": "GND"},                            // 必须覆盖 plan 里该器件的每个引脚
      "selectionRationale": "100nF 高频去耦（示例）", "decoupling": "紧邻 J1 输入",
      "verified": false, "blocked": [ {"id": "EXAMPLE_LCSC_UNVERIFIED", "reason": "…"} ] } ] }
```

## 用法（LLM 写说明书 → 工具校验）

```powershell
cd canonical
python device_tool.py spec-init --plan ..\examples\minimal-atomic\plan.json --out ..\device-spec.json   # 生成模板
#   … LLM 按规格书填写 name/manufacturer/datasheetUrl/role/keyParams/pinFunctions/selectionRationale/verified …
python device_tool.py spec-check --spec ..\device-spec.json --plan ..\examples\minimal-atomic\plan.json
#   exit 0 = 结构/一致性通过（status OK 或 BLOCKED）；exit 1 = INVALID（issues 带 path + fix）
```

`spec-check` 查什么（`device_tool.py::spec_check`）：
- schema=`device-spec/1`；每器件必填 `ref/lcsc/name/manufacturer/datasheetUrl/role/keyParams/pinFunctions/selectionRationale/verified`；
- `lcsc` 形如 `C<digits>`；`datasheetUrl` 是 http(s) URL；`keyParams` 非空且每项有 `name/value/source`；
- `pinFunctions` 覆盖 plan 里该器件的**每个引脚**（`SPEC_PIN_FUNCTION_MISSING`），且不出现 plan 没有的脚；
- `verified=false` 时必须带 `blocked[]`（`SPEC_UNVERIFIED_NO_BLOCKED`）——**资料不足要 BLOCKED，不能猜**；
- 与 plan 对账（给了 `--plan` 时）：每个 plan part 都要有说明书条目（`SPEC_MISSING_REF`）；spec 的 `lcsc` 必须等于 plan part 的 `lcsc`（`SPEC_LCSC_MISMATCH`）；spec 的 `blocked` id 必须出现在 `plan.blocked`（`SPEC_BLOCKED_NOT_IN_PLAN`，这样 gate 才会报 `PASS_WITH_BLOCKED`）。

示例的 `spec-check` 结果：`status=BLOCKED`、`issueCount=0`、`blocked=['EXAMPLE_LCSC_UNVERIFIED']`。
