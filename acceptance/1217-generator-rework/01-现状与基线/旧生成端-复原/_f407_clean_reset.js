var out = { delW: 0, delP: 0, afterDel: {}, placed: [], fails: [], pins: {}, centers: {}, count: 0 };
var PID = "3f0bb6039eb44691a6b7562224b2d398", SCH = "Schematic2", PAGE = "P1", PAGEID = "6f568a857b97b2da";
var PARTS = [
  ["U1", "C5269943", 585, 450, 90],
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
try { await eda.dmt_Project.openProject(PID); await new Promise(function (r) { setTimeout(r, 3500); }); try { await eda.dmt_Project.waitForReady(); } catch (e) {} } catch (e) {}
try { await eda.dmt_EditorControl.openDocument(PAGEID); await new Promise(function (r) { setTimeout(r, 2500); }); try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {} } catch (e) {}
await new Promise(function (r) { setTimeout(r, 800); });
// 1) delete ALL wires (leftover auto wires included)
var ws = (await eda.sch_PrimitiveWire.getAll()) || [];
for (var i = 0; i < ws.length; i++) {
  try { if (await eda.sch_PrimitiveWire.delete(ws[i].primitiveId)) out.delW++; } catch (e) {}
  await new Promise(function (r) { setTimeout(r, 18); });
}
await new Promise(function (r) { setTimeout(r, 600); });
// 2) delete ALL parts
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
for (var k = 0; k < cs.length; k++) {
  var t = String(cs[k].getState_ComponentType ? cs[k].getState_ComponentType() : cs[k].componentType || "");
  if (t !== "part") continue;
  try { await eda.sch_PrimitiveComponent.delete(cs[k].getState_PrimitiveId ? cs[k].getState_PrimitiveId() : cs[k].primitiveId); out.delP++; } catch (e) {}
  await new Promise(function (r) { setTimeout(r, 90); });
}
await new Promise(function (r) { setTimeout(r, 500); });
try { await eda.sch_Document.save(); } catch (e) {}
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await new Promise(function (r) { setTimeout(r, 900); });
try { await eda.dmt_EditorControl.openDocument(PAGEID); } catch (e) {}
await new Promise(function (r) { setTimeout(r, 3000); });
try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {}
await new Promise(function (r) { setTimeout(r, 800); });
out.afterDel.wires = ((await eda.sch_PrimitiveWire.getAll()) || []).length;
var cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var pc = 0; for (var z = 0; z < cs2.length; z++) { var t2 = String(cs2[z].getState_ComponentType ? cs2[z].getState_ComponentType() : cs2[z].componentType || ""); if (t2 === "part") pc++; }
out.afterDel.parts = pc;
var at = (await eda.sch_PrimitiveAttribute.getAll()) || [];
out.afterDel.attrs = at.length;
// 3) place all 27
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
try { await eda.dmt_EditorControl.openDocument(PAGEID); } catch (e) {}
await new Promise(function (r4) { setTimeout(r4, 3500); });
try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {}
await new Promise(function (r5) { setTimeout(r5, 1200); });
var cs3 = (await eda.sch_PrimitiveComponent.getAll()) || [];
for (var k3 = 0; k3 < cs3.length; k3++) {
  var t3 = String(cs3[k3].getState_ComponentType ? cs3[k3].getState_ComponentType() : cs3[k3].componentType || "");
  if (t3 !== "part") continue;
  out.count += 1;
  var d = cs3[k3].getState_Designator ? cs3[k3].getState_Designator() : null;
  var id = cs3[k3].getState_PrimitiveId ? cs3[k3].getState_PrimitiveId() : cs3[k3].primitiveId;
  out.centers[d] = [Math.round(cs3[k3].getState_X ? cs3[k3].getState_X() : cs3[k3].x), Math.round(cs3[k3].getState_Y ? cs3[k3].getState_Y() : cs3[k3].y)];
  var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || [];
  var rows = [];
  for (var q = 0; q < ps.length; q++) rows.push(String(ps[q].pinNumber) + "|" + String(ps[q].pinName || "") + "|" + Math.round(ps[q].x) + "," + Math.round(ps[q].y));
  out.pins[d] = rows;
}
return out;
