# 14 其他 LLM 试用版扩展包 — **v3.1.0-rc2**（真实料号预检 + 符号几何获取 + 核心器件说明书 + PCB 沙盒意图）

> **易启动入口：先读 `START_HERE.md`。用户只需下达一句电路任务，无需复制长篇提示词。**
> 本易启动版本只补充 Markdown 启动与验收说明；执行器、工具、Schema、测试和电气示例保持 RC2 不变。

> rc2 = rc1 + **新器件几何数据入口**（真实料号预检 `check-lcsc`/`check-parts` → 符号几何 `inspect`/`inspect-devices` → 核心器件说明书 `spec-init`/`spec-check` → `prepare` 生成 plan → `pcb-intent` 给 PCB 沙盒读外围归属与布局意图）。
> 本轮**不重跑 F407/TPS 旧双板、不重构执行器、不刷新旧 gate**；只跑离线和 Mock。**真实 EDA 新电路仍未验证**。

## 一、rc2 新增（对照本轮 6 条）

| # | 要求 | rc2 实现 | 证据 |
|---|---|---|---|
| 1 | `device_tool.py inspect`（或 `plan_tool.py inspect-devices`）：输入 ref/lcsc/x/y/rot，返回存在性、name、libraryUuid、footprint、pins、bodies、pinRot | ✅ 两个入口都有（`inspect --ref --lcsc --x --y --rot`；`inspect --parts parts.json`；`plan_tool inspect-devices --plan`） | tests 18a–18g；`examples/device-geometry/inspect-example.json` |
| 2 | 优先只读器件库 API；库不足时只能在**用户明确授权的 scratch 空白页**临时放置→回读→清理→确认无残留；不得触碰正式原理图页 | ✅ `lib_Device.getByLcscIds(lcsc,undefined,true)` + `lib_Symbol.getGeometry(symbolUuid,libraryUuid)` 只读；不足 → 需 `--allow-scratch --scratch-page <uuid>`：open→place→read→delete→verify empty；非空白页拒绝；**正式页从未打开/写入**（FakeEda 断言） | tests 18f、20a–20l |
| 3 | 输出 rotation=0 本地引脚偏移 + 本体边界，由程序按 x/y/rot 转换到 plan 坐标；LLM 不许猜 | ✅ `local:{pins,body,pinRot}`（rot0）+ `plan:{pins,bodies,pinRot}`（程序转换）；`lib/devicegeom.py`：`rot 0:(dx,dy)`、`90:(-dy,dx)`、`180:(-dx,-dy)`、`270:(dy,-dx)`；`pinRot_abs=(local+rot)%360` | tests 17a–17c、18d/18e/18g |
| 4 | `merge`/`prepare` 把几何写回 plan 并重算 hash；LCSC 查不到/不唯一/几何不完整 → BLOCKED，不静默猜 | ✅ `plan_tool.py prepare` / `device_tool.py prepare`：写 `pins/bodies/pinRot` + 自动 place/route 批 + `meta.planHash` 重算；`LCSC_MISSING`/`LCSC_NOT_FOUND`/`DEVICE_NOT_UNIQUE`/`GEOMETRY_INCOMPLETE`/`PIN_DIRECTION_MISSING`/`BODY_MISSING`/`LCSC_MISMATCH`/`GEOMETRY_MISSING_FOR_REF`/`SCRATCH_*` → BLOCKED（退出 1，**拒绝合并、不写 plan**） | tests 19a–19h、21a–21o |
| 5 | 更新 `LLM_GUIDE.md`、`PROMPT.md`：统一流程为 电气设计与选型 → 器件 inspect → 自动生成几何/layout plan → validate → 用户授权页面后执行 → final 检查与交付 | ✅ 两个文档重写为 rc2 流程（含几何入口、BLOCKED、转换约定、错误修法） | `canonical/LLM_GUIDE.md`、`canonical/PROMPT.md`、`canonical/README.md` §0/§2.6 |
| 6 | FakeEda 自动测试：0/90/180/270 旋转；缺 LCSC / 查不到；几何/引脚方向/本体缺失；scratch 清理无残留；prepare 后 hash 一致 | ✅ `tests/test_device_tool.py` **53 PASS / 0 FAIL** | `02-离线与mock日志/test_device_tool-console.log`、`test_device_tool-result.json` |

## 一b、rc2 三项合并交付（真实料号预检 / 符号几何获取 / 核心器件说明书）+ PCB 沙盒意图

最终流程：**用户需求 → LLM 查资料、选型、写核心器件说明书 → 工具验证真实 LCSC 料号 → 工具读取符号几何 → prepare 生成 plan → validate 全部通过 → 用户授权空白页 → 执行器画原理图 → PCB 沙盒读取外围归属与布局意图**。

| 项 | 实现 | 证据 |
|---|---|---|
| **真实料号预检** | `device_tool.py check-lcsc --lcsc C25804 …` / `plan_tool.py check-parts --plan p.json`：只读库 API `lib_Device.getByLcscIds(lcsc, undefined, true)` → `{exists, unique, count, name, libraryUuid, footprint}`；`LCSC_FORMAT_INVALID`（非 `C<digits>`）/ `LCSC_NOT_FOUND` / `DEVICE_NOT_UNIQUE`（candidates，不挑）/ `LCSC_MISSING` → BLOCKED 退出 1 | tests 23a–23h；`03-…/rc2-three-items.log` |
| **符号几何获取** | `device_tool.py inspect` / `plan_tool.py inspect-devices`（见 §一 6 条）：只读 `lib_Symbol.getGeometry` 优先；库不足 + 用户授权 scratch 空白页回退（放→读→删→确认空）；`local`（rot0）+ `plan`（按 x/y/rot 转换）；BLOCKED 不猜 | tests 17–22 |
| **核心器件说明书** | `device_spec.schema.json`（`device-spec/1`）+ `device_tool.py spec-init`（模板）/ `spec-check --spec --plan`：必填 `name/manufacturer/datasheetUrl/role/keyParams[{name,value,source}]/pinFunctions/selectionRationale/verified`；`pinFunctions` 必须覆盖 plan 每个引脚；`verified:false` 必须带 `blocked[]`；与 plan 对账（缺条目 `SPEC_MISSING_REF`、lcsc 不符 `SPEC_LCSC_MISMATCH`、spec blocked 未进 plan.blocked → `SPEC_BLOCKED_NOT_IN_PLAN`）；`status: OK|BLOCKED|INVALID`，exit 0 有效 / 1 INVALID | `examples/device-spec/`；tests 24a–24m |
| **PCB 沙盒读取** | `plan.schema.json` 新增可选 `layoutIntent`（groups/parts/constraints；`LAYOUT_INTENT_*` 校验）；`plan_tool.py pcb-intent --plan p.json --out intent.json` → `pcb-intent/1`：`groups[]`（block/refs/role/placement/priority/notes）、`parts[]`（ref/block/nets/layout{near,priority,notes}）、`constraints[]`、`sourcePlanHash`；`PCB_SANDBOX_INTERFACE.md` 说明读法。**只是意图，不是 PCB 布局**；本轮不做 PCB 自动布局 | `examples/pcb-intent/`；tests 25a–25k |
| **FakeEda 测试** | `tests/test_rc2_flow.py` **41 PASS / 0 FAIL**（23 料号预检、24 说明书、25 pcb-intent、26 端到端 mock 流程） | `02-离线与mock日志/test_rc2_flow-console.log`、`test_rc2_flow-result.json` |

**合计测试**：`test_executor.py` **114 PASS / 0 FAIL**（rc1 112 + 15g/15h 包外跑 device_tool / rc2_flow）+ `test_device_tool.py` **53 PASS / 0 FAIL** + `test_rc2_flow.py` **41 PASS / 0 FAIL** = **208 PASS / 0 FAIL**（全部离线 + Mock；**无真实 EDA**）。

## 二、如实区分（先看这张表）

| 项 | 状态 | 说明 |
|---|---|---|
| 旧 v3.0.0 双板真实 fresh | ✅ 已通过（**旧证据**） | F407 PASS 17/17、TPS PASS_WITH_BLOCKED 17/17 —— v3.0.0 真机结果，**不是** rc2 真机证据 |
| rc1（v3.1.0-rc1） | ✅ 已验收（离线+mock） | `13-其他LLM试用版扩展包/`；本轮未改其证据 |
| **rc2 本轮实际验证到哪一级** | **离线 + Mock（FakeEda）** | `tests/test_executor.py` **114 PASS / 0 FAIL**（含包外 zip 解压复跑）+ `tests/test_device_tool.py` **53 PASS / 0 FAIL** + `tests/test_rc2_flow.py` **41 PASS / 0 FAIL** = **208 PASS / 0 FAIL**；`run_offline --plan` 5 PASS |
| **新电路真实 EDA** | ❌ **仍未验证** | 本轮没有真机执行任何新 plan；`device_tool inspect` 的真实库 API 返回（`association.symbol` 字段、`lib_Symbol.getGeometry` 的 `side`/`rotation`、scratch 的 bbox 口径）**未真机复验** |
| 旋转约定 | ⚠️ 未真机验证 | 程序按「屏幕 y 向下、顺时针」定义并实现（tests 17 覆盖数学）；若真机 EDA 的 `rotation` 方向相反，需按真机回读校正（见 `05-已知限制.md`） |
| TPS 7 项 BLOCKED | 保留 | VIN_RANGE / L_DCR / L_COPPER_LOSS / COUT_EFFECTIVE / VOUT_RIPPLE / COUT_RIPPLE_CURRENT / CIN_EFFECTIVE |
| 任意电路 / 任意 LLM 泛化 | 尚待试用 | rc2 只验证了最小示例 + 旧样例的离线/mock |

## 三、简明使用示例（rc2 统一流程）

```powershell
cd canonical

# 0) 最小示例离线校验（不需要 EDA）
python run_offline.py --plan plan.example.json --out out_example            # 5 PASS / 0 FAIL

# 1) 电气设计与选型：写“电气意图” plan（parts 的 ref/lcsc/x/y/rot + blocks + targetNetlist + nc + wires/labels/flags；先不填 pins/bodies/pinRot）
python plan_tool.py init --board myboard --out ..\myboard-plan.json

# 2) 器件 inspect —— 几何来自程序（只读库 API 优先；库不足 + 用户授权才用 scratch 空白页）
python plan_tool.py inspect-devices --plan ..\myboard-plan.json --out ..\geom.json
#   单个：python device_tool.py inspect --ref R1 --lcsc C25804 --x 240 --y 210 --rot 0 --out ..\geom-R1.json
#   授权 scratch 回退（仅当库 API 给不出几何）：加 --allow-scratch --scratch-page <blank-page-uuid>

# 3) prepare —— 几何写回 plan + 自动 place/route 批 + 重算 hash
python plan_tool.py prepare --plan ..\myboard-plan.json --geometry ..\geom.json

# 4) validate（按 CODE + 字段路径 修到 0 issues）
python plan_tool.py validate --plan ..\myboard-plan.json

# 5) 用户确认空白页 UUID + 清页权限后执行；final 看 gate.json / error.json / perf.json
python run_eda.py --plan ..\myboard-plan.json --session <id> --out ..\out-myboard --fresh --allow-clear
```

`inspect` 输出（节选，完整见 `examples/device-geometry/inspect-example.json`）：

```json
{"status":"OK","method":"lib","devices":{"R1":{"ok":true,"ref":"R1","lcsc":"C25804","name":"RES 10k 0603",
  "libraryUuid":"lib-basic","footprint":"R0603","symbol":{"uuid":"sym-C25804","libraryUuid":"lib-basic"},
  "local":{"pins":{"1":[-30,-10],"2":[-30,10]},"body":[-20,-20,20,20],"pinRot":{"1":180,"2":180}},
  "plan":{"x":240,"y":210,"rot":0,"pins":{"1":[210,200],"2":[210,220]},"bodies":[220,190,260,230],"pinRot":{"1":180,"2":180}}}},"blocked":[]}
```

- `local` = **rotation=0** 本地帧（引脚偏移相对符号锚点 / 本体边界 / 引脚朝外方向）。
- `plan` = 程序按 `x/y/rot` 转换后的 plan 坐标（`90:(-dy,dx)` 顺时针；`pinRot_abs=(local+rot)%360`）。
- **BLOCKED**（退出 1）：`LCSC_MISSING`、`LCSC_NOT_FOUND`、`DEVICE_NOT_UNIQUE`、`GEOMETRY_INCOMPLETE`、`PIN_DIRECTION_MISSING`、`BODY_MISSING`、`SYMBOL_MISSING`、`LIB_GEOMETRY_UNAVAILABLE`、`SCRATCH_NOT_AUTHORISED`、`SCRATCH_PAGE_MISMATCH`、`SCRATCH_PAGE_NOT_BLANK`、`SCRATCH_CLEANUP_FAILED`、`LCSC_MISMATCH`、`GEOMETRY_MISSING_FOR_REF`。
- **prepare** 遇到 BLOCKED → 拒绝合并、不写 plan（不猜）。
- 示例 round-trip：对 minimal-atomic 去掉几何 → inspect（`examples/device-geometry/inspect-example.json`，mock）→ prepare → `pins/bodies/pinRot` 与原示例逐项相同、`planHash` 回到 `225fff95…`、validate 0 issues。

## 四、测试与日志

| 套件 | 结果 | 日志 |
|---|---|---|
| `tests/test_executor.py`（完整，含包外复跑） | **114 PASS / 0 FAIL** | `02-离线与mock日志/test_executor-console.log`、`test_executor-result.json` |
| `tests/test_device_tool.py`（rc2 新增） | **53 PASS / 0 FAIL** | `02-离线与mock日志/test_device_tool-console.log`、`test_device_tool-result.json` |
| `tests/test_rc2_flow.py`（rc2 新增：料号预检/说明书/pcb-intent/端到端） | **41 PASS / 0 FAIL** | `02-离线与mock日志/test_rc2_flow-console.log`、`test_rc2_flow-result.json` |
| `run_offline.py --plan plan.example.json` | 5 PASS / 0 FAIL | `02-离线与mock日志/offline-plan-example.log` |
| 包外：rc2 zip 解压到临时目录 | `tests --quick`（executor + device_tool）全过；无审核机器路径 | `02-离线与mock日志/test_executor-console.log` 15a–15g |

rc2 新增的 device_tool 测试点：17 旋转数学（4 个角度 × pins/body/pinRot）；18 库 API inspect；19 缺 LCSC / 查不到 / 不唯一 / 无引脚 / 无方向 / 无本体 → BLOCKED；20 scratch 回退（顺序 open→place→read→cleanup→verify、无残留、正式页未动、未授权拒绝、页面不符拒绝、清理失败 BLOCKED）；21 prepare（合并、自动批、hash 重算、幂等、BLOCKED 拒绝、LCSC 不符、缺条目、CLI 退出码）；22 CLI 守卫。

## 五、目录

```
README.md                          本文件
01-本轮修改与审核问题关闭表.md       rc2 6 条关闭表 + 修改文件 + 测试
canonical/                         自包含扩展包（新增 device_tool.py、lib/devicegeom.py、lib/deviceprobe.py、examples/device-geometry/）
examples/minimal-atomic/            最小示例（rc2 未改几何；meta 版本字样更新）
examples/device-geometry/           rc2 新增：inspect 示例输出 + 说明
examples/device-spec/               rc2 新增：核心器件说明书示例（device-spec.json）
examples/pcb-intent/                rc2 新增：plan-with-layout.json + pcb-intent.json（外围归属 + 布局意图）
tests/                              test_executor.py、test_device_tool.py、test_rc2_flow.py、fake_eda.py（rc2 扩展 device_library / scratch / lcsc_check）、fixtures/
02-离线与mock日志/                  test_executor + test_device_tool 控制台日志与 result json
03-通用入口与安全测试/              通用入口 / 页面安全 / 校验负例 / 原子调用顺序 / rc2 几何负例
04-调用次数与性能统计/              perf-*.json + 汇总
05-已知限制.md                      rc2 新增：几何入口未真机复验、旋转约定、scratch bbox 口径 等
08-扩展包CLI与数据契约.md           新增 device_tool / inspect / prepare / geometry 数据契约 / BLOCKED 码
release/lceda-ai-schematic-kit-v3.1.0-rc2.zip + SHA256SUMS.txt
```

## 六、release

| 项 | 值 |
|---|---|
| 文件 | `release/lceda-ai-schematic-kit-v3.1.0-rc2.zip` |
| 大小 / SHA256 | 见 `release/SHA256SUMS.txt` |
| 内容 | `README.md`、`01-…`、`05-…`、`08-…`、`canonical/`、`examples/`、`tests/`（不含 out/截图/过程日志/审核机器路径） |
| 解压复跑 | 临时目录解压 → `run_offline --plan`、`plan_tool validate`、`tests/test_executor.py --quick`、`tests/test_device_tool.py`、`tests/test_rc2_flow.py`、legacy `run_offline` 全过 |

## 七、未完成项 / 真实 EDA 状态（如实）

- **新电路真实 EDA 仍未验证**：rc2 的 `inspect` 真实库 API 字段（`association.symbol`、`lib_Symbol.getGeometry` 的 `bodyBBox`/`pins[].side|rotation`）、scratch 回读（`getAllPinsByPrimitiveId` 的 `rotation` 字段、`getPrimitivesBBox` 是否含引脚外沿）、以及 **旋转方向约定** 均未在真机复验。
- 旧 F407/TPS 未重跑；旧 gate 未刷新；旧 v3.0.0 真机结果仍只作旧版证据。
- 详见 `05-已知限制.md`。
