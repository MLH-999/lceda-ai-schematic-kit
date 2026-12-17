var out = { placed: [], fails: [], pins: {}, centers: {}, count: 0 };
var PID = "3f0bb6039eb44691a6b7562224b2d398", SCH = "Schematic2", PAGE = "P1", PAGEID = "6f568a857b97b2da";
var PARTS = [
  ["C3", "C56174830", 90, 250, 0], ["C4", "C56174830", 200, 250, 0], ["C5", "C56174830", 310, 250, 0],
  ["C6", "C56174830", 420, 250, 0], ["C7", "C56174830", 530, 250, 0], ["C8", "C56174830", 640, 250, 0],
  ["C9", "C54824972", 750, 250, 0], ["C10", "C56174830", 860, 250, 0],
  ["C11", "C5348844", 970, 250, 0], ["C12", "C5348844", 1080, 250, 0],
  ["C13", "C2167297", 90, 320, 0], ["C14", "C2167297", 200, 320, 0],
  ["C15", "C3887738", 310, 320, 0], ["C16", "C3887738", 420, 320, 0],
  ["C17", "C56174830", 530, 320, 0], ["R1", "C50097730", 640, 320, 0],
  ["R2", "C50097730", 750, 320, 0], ["R3", "C49238115", 860, 320, 0], ["D1", "C2286", 970, 320, 0],
  ["U2", "C6186", 140, 590, 0], ["J1", "C54876669", 380, 590, 0], ["J2", "C54876669", 560, 590, 0],
  ["Y1", "C5310727", 760, 590, 90], ["Y2", "C7496559", 940, 590, 0],
  ["C1", "C56112064", 140, 670, 0], ["C2", "C56112064", 320, 670, 0]
];
try { var tb = await eda.dmt_EditorControl.openDocument(PAGEID); try { await eda.dmt_EditorControl.activateDocument(tb); } catch (e) {} try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {} } catch (e) {}
await new Promise(function (r) { setTimeout(r, 1500); });
// ---- 整页重放：先删掉本页所有器件（标签/导线随之消失）----
var cs0 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var deln = 0;
for (var i0 = 0; i0 < cs0.length; i0++) {
  var tt0 = String(cs0[i0].getState_ComponentType ? cs0[i0].getState_ComponentType() : cs0[i0].componentType || "");
  if (tt0 !== "part") continue;
  try { await eda.sch_PrimitiveComponent.delete(cs0[i0].getState_PrimitiveId ? cs0[i0].getState_PrimitiveId() : cs0[i0].primitiveId); deln++; } catch (e) {}
  await new Promise(function (r0) { setTimeout(r0, 100); });
}
out.deleted = deln;
await new Promise(function (r1) { setTimeout(r1, 500); });
try { await eda.sch_Document.save(); } catch (e) {}
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await new Promise(function (r2) { setTimeout(r2, 800); });
try { var tbR = await eda.dmt_EditorControl.openDocument(PAGEID); try { await eda.dmt_EditorControl.activateDocument(tbR); } catch (e) {} } catch (e) {}
await new Promise(function (r3) { setTimeout(r3, 3000); });
try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {}
await new Promise(function (r4) { setTimeout(r4, 800); });
for (var p = 0; p < PARTS.length; p++) {
  var des = PARTS[p][0], cno = PARTS[p][1], x = PARTS[p][2], y = PARTS[p][3], rot = PARTS[p][4];
  var dev = null;
  try { dev = await eda.lib_Device.getByLcscIds(cno); } catch (e) {}
  if (!dev) { out.fails.push(des + ":noDev"); continue; }
  try {
    var rr = await eda.sch_SourcePrimitiveComponent.add({ projectId: PID, schematicName: SCH, pageName: PAGE,
      libraryUuid: dev.libraryUuid, name: dev.name, x: x, y: y, designator: des, rotation: rot });
    if (rr && rr.ok) out.placed.push(des); else out.fails.push(des + ":add");
  } catch (e) { out.fails.push(des + ":ex"); }
  await new Promise(function (r2) { setTimeout(r2, 70); });
}
try { await eda.sch_Document.save(); } catch (e) {}
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await new Promise(function (r3) { setTimeout(r3, 1000); });
try { var tb2 = await eda.dmt_EditorControl.openDocument(PAGEID); try { await eda.dmt_EditorControl.activateDocument(tb2); } catch (e) {} } catch (e) {}
await new Promise(function (r4) { setTimeout(r4, 3500); });
try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {}
await new Promise(function (r5) { setTimeout(r5, 1200); });
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
for (var k = 0; k < cs.length; k++) {
  var t = String(cs[k].getState_ComponentType ? cs[k].getState_ComponentType() : cs[k].componentType || "");
  if (t !== "part") continue;
  out.count += 1;
  var d = cs[k].getState_Designator ? cs[k].getState_Designator() : null;
  var id = cs[k].getState_PrimitiveId ? cs[k].getState_PrimitiveId() : cs[k].primitiveId;
  var cx = Math.round(cs[k].getState_X ? cs[k].getState_X() : cs[k].x), cy = Math.round(cs[k].getState_Y ? cs[k].getState_Y() : cs[k].y);
  out.centers[d] = [cx, cy, cs[k].getState_Rotation ? cs[k].getState_Rotation() : cs[k].rotation];
  var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || [];
  var rows = [];
  for (var q = 0; q < ps.length; q++) rows.push(String(ps[q].pinNumber) + "|" + String(ps[q].pinName || "") + "|" + Math.round(ps[q].x) + "," + Math.round(ps[q].y));
  out.pins[d] = rows;
}
return out;

