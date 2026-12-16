// ============================================================
// 小步长扫描 small-step scan —— R36 ② 空位搜索无解时必做
// 用途：符号默认文字盒只需挪 5~30 就能与标签分开，逐档试最快
// 纪律：每一档都必须「整页重建 + 复检 lint」，不许连挪几档再看
// ============================================================
// 档位建议：先左右再上下，由小到大
var STEPS = [10, 20, 30, 50, 70, 100, 130, 160];
var DIRS = [[-1, 0], [1, 0], [0, -1], [0, 1]];   // 左、右、下、上

// 伪代码（配合 rebuild 使用）：
// for (dir of DIRS) for (s of STEPS) {
//   nx = base.x + dir[0] * s;  ny = base.y + dir[1] * s;
//   if (!inSafe(nx, ny)) continue;
//   await rebuildAllWith({ <des>: [nx, ny] });     // 整页重建（改 PARTS 表后重跑 place+label+value）
//   var l = await edaEsbuildExportName.lintJSON();
//   if (total(l.counts) === 0) return { x: nx, y: ny, step: s };   // 命中即停
// }
// 全部档位都失败 → 进入 R36 ③（换符号 / 改 A3）

// 注意：
// 1) 旋转器件不能让默认文字翻面（实测 rot 90 ↔ 270 文字位置不变），别浪费轮次
// 2) 每次重建都会重贴全部标签，这符合 R31（标签只新建、不修改）
// 3) 单档耗时约 1.5~3 分钟（含两次 close/open 同步），预算要留够
