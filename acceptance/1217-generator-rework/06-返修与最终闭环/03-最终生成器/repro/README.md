# 原理图生成器 — 可独立复现包（canonical，2026-12-17 返修轮）

本目录自包含：**计划 + 输入文档/计算 + 只读检查器 + 离线检查 + EDA 批量执行器 + 统一闸门**。
不依赖原工作目录的 `_gen/` 或 `eda-overlap-ext/`（checker 已随包）。输出目录会自动创建。

## 环境

- Windows + Python 3.11（`C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe` 或任意 python3）
- 立创EDA 专业版 4.1.128 已启动且有**活着**的 `lceda-pro` 会话：`lceda-pro session list` 中 `status=alive`
- `config.json`：`cli` = lceda-pro.exe 路径；`sessionId` = 默认会话（可被 `--session` 或环境变量 `LCEDA_SESSION` 覆盖）；`timeoutSec`=420
- Python 需带 **Pillow**（最终截图的非空判定用 `PIL.Image/ImageStat`；无 Pillow → `png_nonblank()` 返回 False → 闸门 FAIL）
- 会话里不需要预装扩展：**只读检查器 `checker/index.js`（v9.16.1）由 `lib/eda.py` 在每次 invoke 前拼进脚本**（`edaEsbuildExportName.lintJSON()/snapshot()`）。

> 若会话已死：`lceda-pro session close <id> --destroy` → `lceda-pro open` 拿新 sessionId（或直接 `lceda-pro open`）；把新 id 写进 `config.json` 或 `--session`。`run_eda.py` 会 `dmt_Project.openProject(PID)` 自动打开目标工程。
> **注意**：EDA 会话是单窗口前台渲染，跑 EDA 重放时不要同时操作该 EDA 窗口。

## 两个入口

```powershell
cd repro

# 1) 离线（不碰 EDA）：计划 hash/几何/连通性仿真/R1/UVLO 文档一致性断言/TPS 计算复算
python run_offline.py
#   → 干净副本（还没有 EDA 回读）：20 PASS / 0 FAIL，退出码 0；写 out/offline_result.json
#   → 已有双图 final_readback.json 时（run_eda 跑过之后）：22 PASS / 0 FAIL（多 2 条 readback gate 检查）
#   --out <dir> 目录会被自动创建，结果写进 <dir>/offline_result.json

# 2) EDA 双图重放（F407 从空页全量重建 → TPS 从空页全量重建 → 最终回读 → 统一闸门）
python run_eda.py --board both --fresh
#   → 退出码 0 = drawing_pass（gate 为 PASS 或 PASS_WITH_BLOCKED）
#   → out/gate_summary.json、out/f407/gate.json、out/tps/gate.json
```

其它用法：

```powershell
python run_eda.py --board f407 --fresh          # 只跑 F407
python run_eda.py --board both                  # 不带 --fresh：幂等续跑（按 checkpoint 跳过已清空/已放置/已覆盖的线）
python run_eda.py --board both --only-final     # 只重做最终回读+闸门（已搭好的图）
python run_eda.py --session <id> --out D:\x\out # 覆盖会话与输出目录
```

`--fresh` 会**从空页**开始（清空当前页 → 分批放器件 → 每批读引脚 → 分批走线/地符号/标签 → NC+属性 → save/close/open → 最终回读 → gate）。
不带 `--fresh` 时若 `checkpoint.json` 存在且 `planHash` 相同：`cleared=true` 则跳过清空；place 跳过已存在位号；route 跳过「计划段已被现有导线覆盖」的线；flag 按锚点、label 按 net+锚点、NC 按 noConnected、属性按当前值是否合规 → **幂等，可随时重跑续跑**。

## 目录

```
plans/f407.json, plans/tps.json       canonical 计划（parts / wires / flags / labels / targetNetlist / nc / pins / bodies / pinRot / batches / meta.planHash）
plans/*.sha256                        planHash（去 meta 后 sha256）
inputs/TPS62933F-calculations.json    TPS 计算（机读 28 条）
inputs/docs/                          TPS 修正文档 + TI 手册 PDF（tps62933f.pdf）
checker/index.js                      只读检查器 v9.16.1（原 v9.16.0 只修 line 多段解析 bug）
lib/offline.py                        几何、连通性仿真、计划一致性
lib/jsgen.py                          各阶段 invoke 的 JS 生成（含 30 长标签引线模型）
lib/eda.py                            lceda-pro invoke 封装（拼 checker、解析 JSON、超时）
lib/textaudit.py                      snapshot() 文字包围盒重叠审计
lib/gate.py                           统一最终闸门（PASS / PASS_WITH_BLOCKED / FAIL）
run_offline.py, run_eda.py, config.json
out/                                  运行输出（自动创建）：<board>/checkpoint.json、stages/*.json、shots/*.png、run.log、final_readback.json、gate.json；out/gate_summary.json；out/offline_result.json
```

## 计划（plan）字段

- `projectUuid / boardName / schematicName / pageName / pageUuid`
- `parts[] {ref, lcsc, value, x, y, rot, block}`
- `wires[] {net|null, pts:[x,y,...], why, batch}` — `net` 只在每个 WIRE 组第一段给；分支为 null（落在已有导线上自动跟随）
- `flags[] {x, y, batch}` — 地符号锚点（rot180；GND）
- `labels[] {net, ref, pin, batch}` — `addNetLabel` 打在引脚坐标（自动 30 长引线，方向由 pinRot 决定）
- `targetNetlist {"ref.pin": "net"}`；`nc []` 必须 = target 空网名脚
- `pins {ref: {pin: [x,y]}}`、`bodies {ref: [x0,y0,x1,y1]}`、`pinRot {"ref.pin": 0|90|180|270}`
- `batches.place [{name, refs[]}]`、`batches.route [{name, wires[], flags[], labels[]}]`
- `meta.planHash` = 去 meta 后 JSON（sort_keys, 紧凑）的 sha256；`run_eda.py` 启动校验，不一致直接 FAIL。

## 阶段（`run_eda.py` / `out/<board>/run.log`）

| 阶段 | 做什么 | 通过条件 |
|---|---|---|
| `00_open` | 打开工程/图页，读现状（器件/地符号/导线/标签） | — |
| `01_clear_00..NN` + `01_clear_finalize` | 每批删 ≤8 导线 + ≤4 器件/地符号，直到空 → save/close/open → 读回 | `parts=0 flags=0 wires=0`（`cleared=true` 才继续） |
| `02_place_<block>` ×N | 放置该块器件 → save/close/open → 回读 **每脚引脚坐标** vs 计划 `pins`，器件坐标/旋转 vs 计划 → 截图 | pinMismatch / coordMismatch / fails 全空 |
| `03_route_<block>` ×N | create 导线（首段带 net）→ addNetFlag → addNetLabel → save/close/open → DRC/lint/本批相关引脚网表对比 → 截图 | netcheck 0 mismatch；DRC/lint 仅允许**中间态白名单**（见下） |
| `04_nc_attrs` | `setNoConnect` 计划 NC 脚；`Name=Value` 隐藏 + `Value` 显示（无 Value 属性的 IC/连接器符号只隐藏 Name）→ save/close/open → 回读 | ncFail/attrMiss/attrViolations 空；DRC 只允许 SHOWDANDLING；lint 必须 0 |
| `05_final_read` | 全量回读：器件/引脚/属性/导线/标签/地符号/DRC/lint/JLCEDA 网表/snapshot 文本/全页截图 | — |
| gate | `lib/gate.py`：逐项硬检查 | 见下 |

### 中间态（未完成的图）允许的瞬态项 —— 明确白名单（只用于 `03_route_*`，**最终闸门不受影响**）

| 规则 | 为什么允许 | 何时消失 |
|---|---|---|
| `CHECKFLOATPIN` | 引脚尚未全部连接或未打 NC | `04_nc_attrs` 打完 NC |
| `SHOWDANDLING` | 递增布线中网络尚未接完（单脚网络） | 网络接满后 |
| `ATTRMATCHCODE` | `Name=Value` 在 `04_nc_attrs` 统一改 | `04_nc_attrs` |

不在表内的 DRC/lint 项（如 `ONENETNAME`、`OVERLAPPING`、`WIRE-*`、`LBL-*`、`SYM-*`、`FLAG-WIRE`）→ **立即 fail 停止后续写入**。
`04_nc_attrs` 之后只允许 `SHOWDANDLING`（若仍存在）+ lint 必须 0；最终闸门要求 DRC 0 / lint 0（无任何白名单）。

## 统一最终闸门（`lib/gate.py` → `out/<board>/gate.json`）

`drawing_gate_pass` = 以下全部 ok（`checks[].ok`）：
- `plan_hash_matches_build_input` — planHash 一致
- `parts_count` / `parts_coords_rot_match_plan` — 器件数、坐标、旋转 vs 计划
- `flags_count` / `flags_anchors_match_plan` — 地符号数、锚点 vs 计划（TPS 必须 7 / F407 18）
- `labels_match_plan` — addNetLabel 标签落在 引脚+30×方向（pinRot）处，net 对
- `wires_cover_plan` / `wire_total_length_match` — 计划每段导线都被实际导线覆盖，总长一致
- `nc_list_matches_plan` — noConnected 集合 == 计划 NC
- `attrs_name_eq_value_hidden_value_shown` — 有 Value 的件 Name==Value 隐藏、Value 显示；无 Value 的件 Name 隐藏
- `netlist_diff_zero` — `getNetlist("JLCEDA")` 逐脚 vs targetNetlist 0 差
- `drc_zero` / `lint_zero`
- `text_bbox_overlap_zero` — snapshot() 的 part_attr 与网络名文字框两两重叠 = 0（独立于 lint 的审计）
- `final_screenshot_exists` — 本轮 `05_final_read` 阶段由 `eda.sch_ManufactureData.getPngFile('final.png',{width:2400})` 导出、由 `run_eda.py` 落盘的 `shots/05_final_export.png`（不是锁屏时可能为空帧的 `getCurrentRenderedAreaImage`）
- `final_screenshot_nonblank` — `run_eda.py` 用 PIL 对上述导出图实测灰度标准差（>3 且宽≥1200）后传入 `gate.evaluate()`；空帧/缺图/读不出 → False → FAIL；**没有**硬编码 True
- `batch_screenshots_exist` — 各批 `getCurrentRenderedAreaImage` 截图存在（≥3 张）

`status`：全过且选型无 BLOCKED → `PASS`；全过但有 BLOCKED → `PASS_WITH_BLOCKED`；否则 `FAIL`。进程退出码：`drawing_gate_pass` 为真 → 0，否则 1。

> 最终截图来源（2026-12-17 第 3 轮固化）：`05_final_read` 阶段在回读的同时调用 `getPngFile(...,{width:2400})` 导出全页 PNG（2400×1711，约 400–510 KB），写入 `out/<board>/shots/05_final_export.png`；`run_eda.py` 的 `_gate()` 用 `png_nonblank(export)` 的真实结果作为 `final_nonblank` 传入 `gate.evaluate()`（`gate.json` 里记录 `finalExport` / `finalNonblank`）。`getCurrentRenderedAreaImage` 在桌面锁屏时会返回空帧，只能用于窗口可见时的中间批次截图，不能作为最终闸门的通过依据。
TPS 的 `selection_status` = `BLOCKED`（`selection_blocked` 列出 7 个 id）→ 不得宣称“电源选型全部通过”。
