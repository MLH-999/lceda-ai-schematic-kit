# 12 执行器提速与模型无关扩展包（第 4 轮，2026-12-17）

对应《DeepSeek 执行器提速与模型无关扩展包任务书》。
**只改执行器 / 检查点 / 批处理 / 文档 / 扩展包接口**；**未改** F407/TPS 的目标器件、参数、目标网表、坐标、旋转、导线、地符号、标签、NC（`canonical/plans/` 与 `1217_final_clean_repro/plans/` 逐字节相同：F407 planHash `d3efab45…`、TPS `6db61803…`）。UVLO 文案保持 `VSTART≈8.52 V / VSTOP≈7.51 V`。
**最终验收路径未使用** `finish_f407_wiring.py`、人工补线、手改属性或手改 gate.json。

## 结论一览（如实）

| 项 | 结果 | 证据 |
|---|---|---|
| **图纸 gate** | ✅ **通过**：F407 **PASS** 17/17 checks；TPS **PASS_WITH_BLOCKED** 17/17 checks；`drawing_pass=true`；`gate_summary.status=PASS_WITH_BLOCKED` | `07-最终gate/`、`03-*/f407/gate.json`、`04-*/tps/gate.json` |
| **canonical 完整 fresh** | ✅ **通过**：两板各 **1 次 `--fresh` 单 attempt 跑完**（`attempt=0`、0 timeout、0 恢复、0 assumedDone），从空页（`p0 f0 w0 s0 l0`）→ 27 件 → 42 线/132 段/18 地符号/24 标签 → NC → 属性 → 最终回读 → gate | `03-F407完整fresh/`、`04-TPS完整fresh/`、`07-最终gate/run_console.log` |
| **无操作续跑** | ✅ **通过**：`run_eda.py --board both`（无 `--fresh`）→ F407 仅 **1 次 invoke**（`00_open` 只读）、**74 阶段 SKIP**、19.9s；TPS 仅 1 次 invoke、**36 阶段 SKIP**、13.6s；gate 仍 PASS / PASS_WITH_BLOCKED | `05-无操作续跑/` |
| **性能提升** | TPS 完整 fresh **837s → 326s ≈ 2.6×**；F407 同口径（清空→放置→布线到 LDO 检查完）**823s → 281s ≈ 2.9×**；单批 place 22–25s → **~5s**、route 25–30s → **~6–8s**；`04_nc_attrs` 298s/600s 超时 → 拆成 NC 5 批 + 属性 4 批 ≈ **40s** | `06-性能对照/06-性能对照.md/.json` |
| **TPS 选型 BLOCKED** | 保留 **7 条**：VIN_RANGE、L_DCR、L_COPPER_LOSS、COUT_EFFECTIVE、VOUT_RIPPLE、COUT_RIPPLE_CURRENT、CIN_EFFECTIVE（`selection_status=BLOCKED`，未改成 PASS） | `04-TPS完整fresh/tps/gate.json` |
| **未知电路泛化** | ❌ **尚未验证**（第三张未知电路留到执行器签收后另测，本轮不宣称） | `09-未决项.md` |
| 离线检查 | 干净副本 **20 PASS / 0 FAIL**；有双图回读 **22 PASS / 0 FAIL**；mock 自动测试 **31 PASS / 0 FAIL** | `02-离线测试日志/`、`canonical/run_offline.py` |
| 最终截图 | 本轮 `getPngFile(2400)` 导出：F407 2400×1711 / 510,411 B；TPS 2400×1711 / 405,892 B；PIL 实测 nonblank=True；空帧/缺图 → gate FAIL | `07-最终gate/F407-最终全页.png`、`TPS-最终全页.png`、`gate.json.finalNonblank` |

## 新空目录（最终 fresh 的现场）

```
C:\Users\Administrator\Documents\deepseek-harness\default-workspace\1217生成器改造验收\12-执行器提速与模型无关扩展包\canonical
```

执行（在该目录内，`config.json` 里配好 `sessionId` 或 `--session`）：

```powershell
python run_offline.py                 # 20 PASS（干净副本）/ 22 PASS（有回读）
python run_eda.py --board both --fresh --out ..\03-F407完整fresh   # 本次 F407 的 out；TPS 用 ..\04-TPS完整fresh
# 或一次跑两板：python run_eda.py --board both --fresh --out <dir>  → <dir>/gate_summary.json
python run_eda.py --board both --out <已有 out>                     # 无操作续跑：只 00_open 1 次 invoke，其余全 SKIP
python tests/test_executor.py         # 不连 EDA 的 mock/离线回归：31 PASS / 0 FAIL
```

> 本轮最终 fresh 是**一条命令** `run_eda.py --board both --fresh --out _final_fresh_out`：F407 `22:34:39 → 22:44:26 GATE PASS`，TPS `22:44:26 → 22:49:52 GATE PASS_WITH_BLOCKED`；退出码 0。结果原样拷贝到 `03-F407完整fresh/f407/`、`04-TPS完整fresh/tps/`，`gate_summary.json` 在 `07-最终gate/`。

## 5 个必改 → 做了什么

| 任务书必改 | 实现 | 验证 |
|---|---|---|
| **1 检查点真正跳过已完成阶段** | `checkpoint.json` 每阶段记 `planHash`/`executorVersion=3.0.0`/`stageId`/`status`/**`fp`（状态指纹）**/`elapsed`/`shot`/`export`/`at` + 必要字段；每阶段完成立即原子写；`00_open` 用实际 `fp` 对账（一致→从第一个未完成继续；落后→截断重跑；`partial.fp`/`inFlight`→从该幂等阶段重跑；`cleared=false`→续清空；其它→**`STATE_CONFLICT`** 只读探测后停手，不清空）；已完成且 fp 匹配 → **`SKIP`，0 EDA invoke**；`--fresh` 清空旧 shots/stages/final_readback/gate/perf/error、`attempts=0`、不混旧 run | `05-无操作续跑/`（1 invoke / 74+36 SKIP）；`tests` 5a–5g、6a–6d |
| **2 普通批不关/不开** | `stage_place`/`stage_route_sub`/`stage_nc`/`stage_attr`：写入 → `save()` → `waitForAllDocsConsistent()` → 当前页回读 → 网表 → DRC/lint → 截图 → checkpoint；**不 close/open**。close/open 只在 `01_clear_finalize`、`05_final_read`、读失败兜底（`openPage` 一次重开）。`perf.counters.closeOpen=0` | 日志无 "stage … done" 的 close/open 段；单批 5–8s（v2 22–30s）；`tests` |
| **3 拆大布线批 / NC / 属性** | `batchLimits`：routeWires=4、routeFlags=2、routeLabels=2、ncPins=16、attrParts=8（可配）；route 块切 `_w/_f/_l` 子批 + `03_check_<block>` 块级只读检查；NC 切 `04_nc_00..04`（16/16/16/16/12）；属性切 `04_attr_00..03`（8/8/8/3）；`05_final_read` 全量回读 NC 列表 + 属性逐件；子批只回读/检查受影响引脚；白名单只到 route 子批（`WIRE-DANGLE`/`ORPHAN-WIRE`）+ 中间态（`CHECKFLOATPIN`/`SHOWDANDLING`/`SHOWFLOATING`/`ATTRMATCHCODE`/`TXT-SYM`），**最终 gate 无白名单** | 日志：`nc 04_nc_00 done=16 …`×5、`attr 04_attr_00 changed=15 …`×4、`check LDO pins=8 mismatch=0`；`tests` 8（拆分前后覆盖/坐标逐项一致） |
| **3b 超时恢复协议** | `REQUEST_TIMEOUT` → 等 6s/12s → 只读 `00_open` 探测 → fp 变了（有进展）→ 重发同一幂等子批（已完成子项 skip）→ 最多 8 次有进展的超时；fp 没变 → 连续 2 次 → **`EDA_TIMEOUT_NO_PROGRESS`** + `error.json` + 退出 1；超时绝不记 done；`partial` 记录实际 fp 供下次续跑 | `tests` 7a–7d（1 次超时→探测→重试成功；连续无进展→BLOCKED；不记 done；探测 ≤4 次） |
| **4 模型无关扩展包核心** | 纯 Python3 + Pillow；无 LLM API/Key（`tests` 9 静态搜索 `deepseek/kimi/openai/...` 无命中）；确定性流程；输入只有 `plans/` + `inputs/`；`--session`/`LCEDA_SESSION`/`config.json`；结构化错误码；CLI/数据契约文档 | `08-扩展包CLI与数据契约.md`；`canonical/README.md` |

## 最终 fresh 的数字（来自 `perf.json` / `checkpoint.json`）

| | F407 | TPS |
|---|---|---|
| 用时 wall | **586.7s**（9.8 min） | **326.0s**（5.4 min） |
| invokes | 77 | 39 |
| attempts / fresh | 0 / True | 0 / True |
| timeouts / recoveries | 0 / 0 | 0 / 0 |
| stages（含 clear 2） | 76 | 38 |
| clear | 1 批 42 线 + 45 件（20.1s）+ finalize | 1 批 13 线 + 21 件（~10s）+ finalize |
| place 批 | 11 批，4.6–6.2s（均 5.1s） | 8 批，4.4–6.7s（均 4.9s） |
| route 子批 | 42 批，5.5–22.9s（均 8.1s） | 17 批，5.1–16.4s（均 9.7s） |
| 块级 check | 11 批，均 5.6s | 7 批，均 6.1s |
| NC | 5 批，均 12.3s（76 脚） | 1 批 10.1s（1 脚） |
| 属性 | 4 批，均 5.5s（27 件） | 2 批，均 11.1s（14 件） |
| final 回读+导出 | 13.1s | 20.9s |
| gate | **PASS** 17/17 | **PASS_WITH_BLOCKED** 17/17，7 BLOCKED |

（v2 对照：TPS 完整 fresh 837s；F407 同口径 clear→LDO 823s，且 v2 的 F407 fresh 在 DECOUPLING 420s 超时 ×2、之后靠小 invoke 补线才到 PASS。详见 `06-性能对照/`。）

## 目录

```
README.md                         本文件
01-修改清单.md                    逐条对照任务书必改 → 改了什么文件
canonical/                        自包含扩展包（plans/ inputs/ checker/ lib/ run_offline.py run_eda.py config.json README.md）
tests/                            test_executor.py（FakeEda + 离线/mock 回归，31 PASS）+ fixtures/readback（交付回读快照）
02-离线测试日志/                  test_executor-console.log、test_executor-result.json
03-F407完整fresh/                 f407/{checkpoint.json, run.log, stages/, shots/, final_readback.json, gate.json, perf.json}
04-TPS完整fresh/                  tps/{同上}
05-无操作续跑/                    out/{f407,tps}/…（无 --fresh 续跑的 out 副本）+ run_console.log
06-性能对照/                      06-性能对照.md、06-性能对照.json
07-最终gate/                      gate_summary.json、f407-gate.json、tps-gate.json、f407-perf.json、tps-perf.json、run_console.log、F407-最终全页.png、TPS-最终全页.png
08-扩展包CLI与数据契约.md        CLI / plan schema / fp 定义 / checkpoint schema / gate 输出 / 错误码 / perf / LLM 边界
09-未决项.md                      BLOCKED 7 项、未知电路未验证、残留限制
10-过程记录/                      v3 开发中真机试错与中断续跑的现场（非最终验收路径，保留以示如实）：
                                   03-F407-首次尝试-中断续跑/、04-TPS-首次尝试-中断续跑/、05-负例-空目录续跑/（STATE_CONFLICT）
```

## 过程如实（必读）

1. **最终 fresh 是单 attempt 干净跑通的**：`_final_fresh_out` 里 `attempt=0`、`timeouts=0`、`assumedDone=[]`、`inFlight=None`、`partial=None`；F407 77 invokes / TPS 39 invokes；`--fresh` 从清空（`p0 f0 w0 s0 l0`）重建。**没有用** `finish_f407_wiring.py`，没有手工补线/改属性/改 gate。
2. **v3 是边跑边修出来的**：`10-过程记录/` 保留了开发期的失败与恢复现场——第一版 v3 在真机上暴露了 6 个问题（清空逐条 delete 太慢 → 改批量数组 delete；子批临时网名 `$…` 误报网表差 → 视为 pending；`WIRE-DANGLE`/`ORPHAN-WIRE`/`SHOWFLOATING` 中间态未入白名单；`block_check` 传参错；被 kill 后状态超前 → 加 `inFlight`/`partial`/`assumedDone` 对账；`_fail` 在 ck=None 时崩）。期间 EDA 会话越跑越慢（clear 批 24s→179s），重启会话后续跑多次。这些是**过程**，不是最终证据；最终证据是上面的单次 fresh。
3. **一处瑕疵**：开发中改了执行器语义但没有同步 bump `executorVersion`（始终 3.0.0），旧 checkpoint 记录被复用（`fp` 校验与 `assumedDone` 兜底）；最终 fresh 是新 out 目录、新 checkpoint，不受影响。下一轮应把 `executorVersion` 与语义变更绑定。
4. **清空批的 `batchLimits` 默认 64/64**（不是 8/4）：`sch_PrimitiveWire.delete(ids[])` 批量数组删除后，一次删 42 线+45 件 ≈ 0.14s，整页清空 1 批 + finalize（20s）；route/NC/属性仍严格按任务书建议上限（4/2/2/16/8）。这属于清空批，不是电气子批。
5. **TPS 的 7 项 BLOCKED 是选型数据缺失**（非执行器问题），原样保留，未改 PASS。
6. **未知电路泛化未验证**；本轮不宣称“任意电路/任意模型已可用”。
7. 离线干净副本 20 PASS / 有回读 22 PASS 的口径未变；`tests` 31 PASS 是 mock/离线回归，不替代真机 fresh。
