# 13 其他 LLM 试用版扩展包 — v3.1.0-rc1（RC 候选）

> 今晚交付物：**给其他 LLM 用于新电路原理图生成的试用版扩展包**。
> 版本 **`v3.1.0-rc1`**（release candidate）：允许其他 LLM 开始试用；**不得宣称“任意电路、任意模型、所有选型均已验证”**。
> 本轮**只改代码 / 文档 / mock，没有重跑 F407/TPS 真实 EDA、没有刷新旧 gate、没有另起 fresh**。

## 一、如实区分（先看这张表）

| 项 | 状态 | 说明 |
|---|---|---|
| 旧 v3.0.0 双板真实 fresh | ✅ 已通过（**旧证据**） | F407 PASS 17/17（586.7s）、TPS PASS_WITH_BLOCKED 17/17（326.0s）——是 **v3.0.0** 的真机结果，仍是旧版图纸证据；**不是** rc1 的真机证据，本轮没有刷新 |
| 新 v3.1.0-rc1 本轮实际验证到哪一级 | **离线 + mock（FakeEda）** | `tests/test_executor.py` **112 PASS / 0 FAIL**（106 quick + 6 包外）；`run_offline --plan` 5 PASS；release zip 解压到临时目录复跑通过 |
| 通用 `--plan` 入口 | ✅ 通过 **mock** | 最小新 plan（`examples/minimal-atomic`）不改 `config.json` 跑完 FakeEda 全流程 → gate `PASS_WITH_BLOCKED`（declared BLOCKED 保留） |
| 原子任务 / 分层 DRC | ✅ 通过 **mock** | 两脚器件两侧 → 一次本地检查 → 一个检查点；全量 DRC：F407 **12**（11 块+final）、TPS **8**（7 块+final） |
| 页面安全 | ✅ 通过 **mock / CLI** | UUID 不符 / identity 读不到 / 无 `--allow-clear` / 无 checkpoint / 状态被篡改 → 不写不清，`STATE_CONFLICT` 或 `CLEAR_NOT_ALLOWED` |
| **新电路真实 EDA** | ❌ **尚未验证** | 本轮没有真机跑新 plan；`projectUuid/pageUuid` 在示例里是占位；真实执行前必须换成用户授权空白页 UUID |
| TPS 选型 BLOCKED | 7 项保留 | VIN_RANGE / L_DCR / L_COPPER_LOSS / COUT_EFFECTIVE / VOUT_RIPPLE / COUT_RIPPLE_CURRENT / CIN_EFFECTIVE |
| 任意电路 / 任意 LLM 泛化 | 尚待其他 LLM 试用 | 本轮只验证了 F407/TPS 样例 + 一个最小示例的离线/mock |
| 旧 F407/TPS 图纸/plan | 未改 | plan 文件 sha256 与 v3.0.0 相同；电气内容/坐标/网表/NC 未动 |

**结论：P0-A ~ P0-E 全部完成（离线 / mock / 负例 / 包外复跑 / release zip），可以交付为 v3.1.0-rc1 试用候选；新电路真实 EDA 与泛化未验证，按任务书如实标注。**

## 二、怎么用（最短路径）

```powershell
cd canonical
python run_offline.py --plan plan.example.json --out out_example     # 5 PASS / 0 FAIL（不需要 EDA）
python plan_tool.py validate --plan ..\examples\minimal-atomic\plan.json
python plan_tool.py init --board myboard --out ..\myboard-plan.json  # 模板；或 --example 起步
# 用户确认空白页 + 清页权限后（需要 lceda-pro 会话）：
python run_eda.py --plan ..\myboard-plan.json --session <id> --out ..\out-myboard --fresh --allow-clear
```

给其他 LLM 的文档：`canonical/LLM_GUIDE.md`、`canonical/PROMPT.md`、`canonical/plan.schema.json`、`canonical/plan.example.json`、`examples/minimal-atomic/`。
CLI/数据契约：`08-扩展包CLI与数据契约.md`。已知限制：`05-已知限制.md`。修改与问题关闭表：`01-本轮修改与审核问题关闭表.md`。

## 三、P0 完成情况（对照任务书）

| 任务书 | 要求 | 本轮结果 | 证据 |
|---|---|---|---|
| **P0-A** | 器件连接原子任务（非 wires→flags→labels） | ✅ 两脚器件=两侧一个原子（side1→side2→一次本地检查→一个检查点）；IC 按目标网络分组；标签按 net；rail 先写；依赖排序 | `canonical/lib/atomic.py`；`03-通用入口与安全测试/原子任务调用顺序示例.txt` |
| | 分层 DRC（place 无 DRC；原子局部；块一次；final 一次；异常诊断） | ✅ F407 **12** / TPS **8** 次全量 DRC（旧 54 / 25）；原子只做局部检查；异常 → 1 次诊断 DRC + `diagnostic_*.json` | `04-调用次数与性能统计/`；tests 9–10 |
| | 去掉无意义固定等待 | ✅ 去逐对象 sleep；保留等待写明原因/上限 | `canonical/README.md` §2.3 |
| | perf.json 新字段 | ✅ 全量（写/读/total invoke、fullDrcCalls/TriggerStages、atomicTaskCount/checkpointCount、closeOpenCount/timeoutCount/recoveryCount、placeWall/routeWall/blockCheckWall/ncAttrWall/finalWall/totalWall、llmCallsDuringReplay）；`evidence` 区分 mock/real | `04-调用次数与性能统计/perf-*.json` |
| **P0-B** | 通用 `--plan` 入口 | ✅ 任意路径 plan；board/project/schematic/page 取自 plan；不改 `config.json.boards`；旧 `--board` 兼容 | tests 12、13；`03-…/通用入口与安全测试.log` |
| | `--fresh` 必须配 `--allow-clear` + 校验实际页面 UUID | ✅ `CLEAR_NOT_ALLOWED`（0 invoke，连 out 都不建）；pageIdentity 校验；不符/读不到 → `STATE_CONFLICT` | tests 13a–13j |
| | 非 fresh 只续跑；状态不明不清空 | ✅ 无 checkpoint / epoch 不匹配 / 状态不符 → `STATE_CONFLICT`（0 写入） | tests 6g、6j、13e |
| | `--out` 独立，不覆盖 plan/canonical；不写死机器路径 | ✅ 每次 `<out>/<board>/…`；`config.json` cli/session 置空；发布包无审核机器路径（测试 15b 扫描） | tests 12b/12c、15b |
| **P0-C** | 机器可读契约 | ✅ `plan.schema.json`、`plan.example.json`、`LLM_GUIDE.md`、`PROMPT.md`、`08-扩展包CLI与数据契约.md` | 文件 |
| | 校验覆盖 + 精确错误 | ✅ `plan_tool.py validate` / `lib/plancheck.py`：每条 `{code, path, message, fix}`；覆盖 schema/页面标识/位号唯一/LCSC/坐标/rot/pins-bodies-pinRot/targetNetlist/NC/wire-flag-label-batch 覆盖/几何/连通性仿真/planHash/blocked | tests 14a–14d；`03-…/validation-negatives.*` |
| | 其他 LLM 标准工作方式 | ✅ `PROMPT.md` 6 条；`LLM_GUIDE.md` 工作流 + 常见错误修法；`README` §0 最短路径 | 文档 |
| **P0-D** | 修复 5b / 3b 假阳性 | ✅ 5b → 真实 checkpoint 字段断言（tests 6b）；3b → 真断言新目录+旧 out 不变（tests 3b/3c） | `tests/test_executor.py` |
| | 新增 8 类测试 | ✅ 原子任务（8）、分层 DRC（9–10）、覆盖守恒（11）、通用入口（12）、页面安全（13）、校验负例（14）、包外复跑（15）、无 LLM 依赖（16） | `02-离线与mock日志/` |
| **P0-E** | 自包含发布包 | ✅ `13-其他LLM试用版扩展包/` 结构；`canonical/` 自包含；`release/lceda-ai-schematic-kit-v3.1.0-rc1.zip` + `SHA256SUMS.txt` | `release/` |

## 四、测试总数与日志

| 套件 | 结果 | 日志 |
|---|---|---|
| `tests/test_executor.py`（完整，含包外复跑） | **112 PASS / 0 FAIL** | `02-离线与mock日志/test_executor-console.log`、`test_executor-result.json` |
| `run_offline.py --plan plan.example.json` | **5 PASS / 0 FAIL** | `02-离线与mock日志/offline-plan-example.log` |
| 旧样例 `run_offline.py`（干净副本） | 20 PASS / 0 FAIL；带 v3.0 交付回读 22 PASS / 0 FAIL | `02-离线与mock日志/offline-legacy.log` |
| 包外：release zip 解压到临时目录 | 15a–15f 全过（`run_offline --plan`、`plan_tool validate`、`tests --quick`、legacy offline） | `02-离线与mock日志/test_executor-console.log` |
| 校验负例 5 类 | 全部 fail-closed + 精确字段路径 | `03-通用入口与安全测试/validation-negatives.json` |
| 页面安全负例 | 全部不写不清 | `03-通用入口与安全测试/page-safety.log` |

## 五、原子任务调用顺序示例（最小示例，FakeEda mock）

```
00_open                                  # 只读：身份 + 状态指纹
01_clear_00 / 01_clear_finalize          # 仅 --fresh --allow-clear：清空（批量数组删除）
02_place_POWER / 02_place_SIG            # place：只回读+几何，不跑 DRC
03_atom_POWER_00/s0  -> /s1 -> /chk      # J1：side1 标签 VIN@J1.1；side2 导线 J1.2→GND + 地符号；本地检查
03_atom_POWER_01/s0  -> /s1 -> /chk      # C1：side1 标签 VIN@C1.1；side2 导线 C1.2→GND + 地符号；本地检查
03_blockdrc_POWER                        # 功能块完成 → 1 次全量 DRC/lint
03_atom_SIG_00/s0    -> /s1 -> /chk      # R1：side1 标签 VIN@R1.1；side2 标签 SIG@R1.2
03_blockdrc_SIG                          # 1 次全量 DRC/lint
04_attr_00                               # 属性归一（示例无 NC）
05_final_read                            # 全量回读 + 全量 DRC/lint + 截图 + getPngFile 导出
gate -> PASS_WITH_BLOCKED                # 1 条 declared BLOCKED（示例 LCSC 未核实）
```
完整日志（含每步 created/skipped/fp/耗时）见 `03-通用入口与安全测试/原子任务调用顺序示例.txt`。

## 六、DRC 调用计数（mock；`perf.json.counters`）

| | v3.0.0（旧） | v3.1.0-rc1（本轮 mock） | 触发阶段 |
|---|---|---|---|
| F407 全量 DRC | 54 | **12** | 11 个 `03_blockdrc_<block>` + `05_final_read` |
| TPS 全量 DRC | 25 | **8** | 7 个 `03_blockdrc_<block>` + `05_final_read` |
| place | — | **0** | 只回读 + 几何（重叠/越界/重复） |
| 原子任务 | — | **0** | 只做局部检查（网表 / 连通性仿真 / 短路 / 几何 lint） |
| 异常诊断 | — | +1（仅异常） | `diag:<atom stage>`，写 `diagnostic_*.json` |

## 七、调用次数与性能（**mock**，不是真机秒数）

| 项 | F407（mock） | TPS（mock） | 示例（mock） |
|---|---|---|---|
| evidence | mock/fake-eda | mock/fake-eda | mock/fake-eda |
| totalInvokes | 137（write 84 / read 53） | 77（write 46 / read 31） | 18（write 11 / read 7） |
| atomicTaskCount | 40 | 22 | 3 |
| checkpointCount | 74 | 43 | 11 |
| fullDrcCalls | 12 | 8 | 3 |
| closeOpenCount | 2 | 2 | 2 |
| timeout / recovery | 0 / 0 | 0 / 0 | 0 / 0 |
| llmCallsDuringReplay | 0 | 0 | 0 |

> 这些是 FakeEda 的**调用次数**（架构可验证），wall 秒数是 mock 的（~0s），**不得**当作真实 EDA 性能。真机性能要等新电路真机试用时再用 `perf.json.evidence=real-eda` 采。
> 旧 v3.0.0 真机对照（旧证据）：TPS 完整 fresh 837s → 326s；F407 同口径 823s → 281s（见 `12-执行器提速与模型无关扩展包/06-性能对照/`）。

## 八、目录

```
README.md                         本文件
01-本轮修改与审核问题关闭表.md     22 条问题关闭表 + 测试组 + 文件清单
canonical/                        自包含扩展包（run_offline.py / run_eda.py / plan_tool.py / plan.schema.json /
                                  plan.example.json / LLM_GUIDE.md / PROMPT.md / README.md / requirements.txt /
                                  plans/ inputs/ checker/ lib/ examples/minimal-atomic/ config.json）
examples/minimal-atomic/          最小示例 plan + README（= canonical/examples/minimal-atomic）
tests/                            test_executor.py（112 项）、fake_eda.py、fixtures/{readback,plans_v3_hashes.json}
02-离线与mock日志/                完整测试控制台日志 + result json + offline 日志
03-通用入口与安全测试/             通用入口/页面安全/校验负例/原子调用顺序 证据
04-调用次数与性能统计/             perf-*.json + 汇总
05-已知限制.md
08-扩展包CLI与数据契约.md
release/lceda-ai-schematic-kit-v3.1.0-rc1.zip + SHA256SUMS.txt
```

## 九、release

| 项 | 值 |
|---|---|
| 文件 | `release/lceda-ai-schematic-kit-v3.1.0-rc1.zip` |
| 大小 / SHA256 | 见 `release/SHA256SUMS.txt`（同目录） |
| 内容 | `README.md`、`01-…`、`05-…`、`08-…`、`canonical/`、`examples/`、`tests/`（不含 out、截图、过程日志、审核机器路径） |
| 解压复跑 | tests 15a–15f：临时目录解压 → `run_offline --plan`、`plan_tool validate`、`tests --quick`、legacy `run_offline` 全过 |

## 十、未完成项 / 真实 EDA 状态

- **新电路真实 EDA 未验证**（本轮没有真机执行任何新 plan；F407/TPS 也没有重跑）。
- **任意电路 / 任意 LLM 泛化未验证**：只有 F407/TPS 样例（v3.0.0 真机）+ 最小示例（mock）。
- 真机上 v3.1 新增的解析路径（`readDrc` items、`readLint` findings.refs、`pageIdentity`、原子时序）**尚未真机复验**；首次真机试用请保留 `run.log`、`error.json`、`diagnostic_*.json`。
- 其它见 `05-已知限制.md`。
