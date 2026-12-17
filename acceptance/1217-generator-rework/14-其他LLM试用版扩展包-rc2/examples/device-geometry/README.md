# examples/device-geometry — 新器件几何数据入口示例（v3.1.0-rc2，**mock 示例**）

`inspect-example.json`：对 `examples/minimal-atomic/plan.json` 的 3 个器件（J1=C280940, C1=C14663, R1=C25804）做 `device_tool inspect` 的**示例输出**（由 FakeEda device_library 夹具生成；`_note` 已标注 MOCK，数值仅示意）。
真实使用时该文件由 `device_tool.py inspect` 从**只读器件库 API**（或用户授权的 scratch 空白页）生成。

## 输出结构（节选）

```jsonc
{ "version": "3.1.0-rc2", "status": "OK", "method": "lib",
  "devices": {
    "R1": { "ok": true, "ref": "R1", "lcsc": "C25804", "name": "RES 10k 0603",
            "libraryUuid": "lib-basic", "footprint": "R0603",
            "symbol": {"uuid": "sym-C25804", "libraryUuid": "lib-basic", "name": "SYM_C25804"},
            "local": {"pins": {"1": [-30, -10], "2": [-30, 10]}, "body": [-20, -20, 20, 20], "pinRot": {"1": 180, "2": 180}},
            "plan":  {"x": 240, "y": 210, "rot": 0, "pins": {"1": [210, 200], "2": [210, 220]},
                      "bodies": [220, 190, 260, 230], "pinRot": {"1": 180, "2": 180}} } },
  "blocked": [] }
```

- `local`：**rotation=0** 本地帧 —— 引脚偏移（相对符号锚点）、本体边界、引脚朝外方向。
- `plan`：程序按 part 的 `x/y/rot` 转换后的 plan 坐标（`rot 0:(dx,dy)`、`90:(-dy,dx)`、`180:(-dx,-dy)`、`270:(dy,-dx)`；`pinRot_abs=(pinRot_local+rot)%360`）。
- `blocked[]`：`LCSC_MISSING` / `LCSC_NOT_FOUND` / `DEVICE_NOT_UNIQUE` / `GEOMETRY_INCOMPLETE` / `PIN_DIRECTION_MISSING` / `BODY_MISSING` / `SCRATCH_*` … → 退出码 1；**不猜、不继续**。

## 端到端（mock 验证过；`tests/test_device_tool.py`）

```powershell
cd canonical
# 1) 电气意图 plan：去掉几何后的 minimal-atomic（parts/blocks/targetNetlist/nc/wires/labels/flags）
# 2) inspect（示例用 examples/device-geometry/inspect-example.json 代替真实库输出）
# 3) prepare：把几何写回 plan + 自动批次 + 重算 hash
python plan_tool.py prepare --plan plan.no-geom.json --geometry ..\examples\device-geometry\inspect-example.json --out plan.prepared.json
# 4) validate -> 0 issues；planHash == minimal-atomic 的 225fff95…
```

本示例的 `inspect-example.json` 与 minimal-atomic 的几何**完全一致**：prepare 之后
`pins`/`bodies`/`pinRot` 与原示例逐项相同、`meta.planHash` 回到 `225fff95272b0f63…`、validate 0 issues
（round-trip 校验脚本在工作区、不随包交付；tests 21a–21o 覆盖 prepare/hash/BLOCKED）。

## 真实使用（需要 EDA 会话）

```powershell
python device_tool.py inspect --parts parts.json --out geom.json --cli <lceda-pro.exe> --session <id>
#   或：python plan_tool.py inspect-devices --plan plan.json --out geom.json --cli .. --session ..
#   库 API 不足 + 用户明确授权一个空白 scratch 页时，才可加：--allow-scratch --scratch-page <blank-page-uuid>
python plan_tool.py prepare --plan plan.json --geometry geom.json
```
