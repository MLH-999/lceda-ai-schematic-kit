# CHANGELOG

## v9.16.0 — 2026-12-17 ·「1217 第一成品扩展包」

只读版。

- **findings 删掉 `fix` / `suggestion`**（不再给方向、坐标、建议）
- **删除全部写操作函数 / 写接口**：`applyFix`、`autoFix`、`safeFix`、`resolveOverlap`、`planPortNames`、`triage`
  - 连带删除：`suggestForText`、`scoreTextChecks`、`offendersOf`、`TEXT_MOVABLE_KINDS`、`FIX_FONT_*`
  - 删除 `cli-apply.js`
  - `js/index.js` 不再出现 `.modify(` / `.delete(` / `.create(` / `save(`
- 外部 API 只剩：`lint` / `snapshot` / `describe`
- 新增 `AI-RULES.md`（铁律 M0~M14）、`AI-WORKFLOW.md`、`snippets/free_space_scan.js`、`snippets/small_step_scan.js`
- `AI-接口契约.md` / `README.md` / `extension.json` 同步改为只读
- `test-sim.mjs` 增加 v9.16.0 只读契约断言；`verify_package.py` 增加只读门禁

## v9.15.1（上一版，未入库）

- 有 `applyFix / autoFix / safeFix / resolveOverlap / planPortNames / triage` 等写接口
- findings 带 `fix`（方向、dx/dy、目标坐标）与 `suggestion`
