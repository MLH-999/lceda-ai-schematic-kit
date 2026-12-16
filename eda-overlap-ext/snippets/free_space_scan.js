// ============================================================
// 空位搜索 free-space scan —— R36 ① 强制第一步
// 用途：A 与 B 冲突时，分别扫两者周边可放置的位置
// 用法：把本段拼到 eda-overlap-ext 打包脚本的尾部（前面需已 await 过 getAll）
// ============================================================
var SAFE = { x0: 190, x1: 900, y0: 210, y1: 640 };   // A4 安全区；A3 用 x1:1400,y1:980
var PAD_BODY = 40;    // 本体超出引脚范围的部分
var PAD_LABEL = 25;   // 网络标签外扩余量（与 40 合计约等于 65）

async function readParts() {
  var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
  var P = {};
  for (var i = 0; i < cs.length; i++) {
    var t = String(cs[i].getState_ComponentType ? cs[i].getState_ComponentType() : cs[i].componentType || "");
    if (t !== "part") continue;
    var d = cs[i].getState_Designator ? cs[i].getState_Designator() : null;
    var id = cs[i].getState_PrimitiveId ? cs[i].getState_PrimitiveId() : cs[i].primitiveId;
    var cx = cs[i].getState_X ? cs[i].getState_X() : cs[i].x;
    var cy = cs[i].getState_Y ? cs[i].getState_Y() : cs[i].y;
    var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || [];
    var b = [1e9, 1e9, -1e9, -1e9];
    for (var p = 0; p < ps.length; p++) {
      b[0] = Math.min(b[0], ps[p].x); b[2] = Math.max(b[2], ps[p].x);
      b[1] = Math.min(b[1], ps[p].y); b[3] = Math.max(b[3], ps[p].y);
    }
    P[d] = { id: id, x: cx, y: cy, pinBox: b };
  }
  return P;
}

function occ(b) {
  return [b[0] - PAD_BODY - PAD_LABEL, b[1] - PAD_BODY - PAD_LABEL,
          b[2] + PAD_BODY + PAD_LABEL, b[3] + PAD_BODY + PAD_LABEL];
}
function hit(A, B) {
  return (Math.min(A[2], B[2]) - Math.max(A[0], B[0]) > 0) &&
         (Math.min(A[3], B[3]) - Math.max(A[1], B[1]) > 0);
}
function freeAt(P, des, nx, ny) {
  var s = P[des], dx = nx - s.x, dy = ny - s.y;
  var o = occ([s.pinBox[0] + dx, s.pinBox[1] + dy, s.pinBox[2] + dx, s.pinBox[3] + dy]);
  if (o[0] < SAFE.x0 || o[2] > SAFE.x1 || o[1] < SAFE.y0 || o[3] > SAFE.y1) return false;
  for (var k in P) {
    if (k === des) continue;
    if (hit(o, occ(P[k].pinBox))) return false;
  }
  return true;
}
async function freeSpaceScan(des, range, step) {
  var P = await readParts();
  if (!P[des]) return [];
  range = range || 240; step = step || 20;
  var res = [];
  for (var dx = -range; dx <= range; dx += step) {
    for (var dy = -range; dy <= range; dy += step) {
      if (!dx && !dy) continue;
      var nx = Math.round((P[des].x + dx) / 10) * 10;
      var ny = Math.round((P[des].y + dy) / 10) * 10;
      if (freeAt(P, des, nx, ny)) res.push({ x: nx, y: ny, dx: dx, dy: dy, dist: Math.abs(dx) + Math.abs(dy) });
    }
  }
  res.sort(function (a, b) { return a.dist - b.dist; });
  return res.slice(0, 8);   // 最近的 8 个候选
}
// 使用示例：
//   var a = await freeSpaceScan("U2");
//   var b = await freeSpaceScan("J1");
//   → 谁返回非空且 dist 更小，就挪谁；坐标拿去改 PARTS 表后整页重建
