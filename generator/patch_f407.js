// F407 v2 surgical patch: C7 attrs, C14 GND flag, R2 move + BOOT0, GND labels -> wire+flag, verify.
var out = { steps: [], errs: [], drc: null, drcDetail: [], lint: null, net: null, png: null, checks: {} };
var PID = "3f0bb6039eb44691a6b7562224b2d398", SCH = "Schematic2", PAGE = "P1", PAGEID = "6f568a857b97b2da";
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
async function openPage() { try { await eda.dmt_EditorControl.openDocument(PAGEID); } catch (e) {} try { await eda.dmt_EditorControl.activateDocument(PAGEID); } catch (e) {} try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {} }
await openPage(); await sleep(1200);

var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
var idByRef = {};
for (var c = 0; c < cs.length; c++) if (String(cs[c].componentType) === "part") idByRef[String(cs[c].designator)] = cs[c].primitiveId;

// ---- 1) C7 attrs (was missed in the batch attribute pass)
try {
  var at7 = (await eda.sch_PrimitiveAttribute.getAll(idByRef["C7"])) || [];
  var n7 = null, v7 = null;
  for (var i = 0; i < at7.length; i++) { if (String(at7[i].key) === "Name") n7 = at7[i]; if (String(at7[i].key) === "Value") v7 = at7[i]; }
  if (n7 && v7) {
    await eda.sch_PrimitiveAttribute.modify(n7.primitiveId, { value: String(v7.value), valueVisible: false, keyVisible: false });
    await eda.sch_PrimitiveAttribute.modify(v7.primitiveId, { valueVisible: true, keyVisible: false });
    out.steps.push({ c7fix: String(v7.value) });
  } else out.errs.push("c7 attrs not found");
} catch (e) { out.errs.push("c7:" + String(e && e.message || e).slice(0, 80)); }
await sleep(200);

// ---- 2) remove the 4 GND labels and their auto-wires
var LABEL_IDS = ["50882d0563bb2965", "6e0910a6aab575c1", "b1ce6b767d118329", "b930d6122ae1b79a"];
var LABEL_WIRES = ["fdf0f690f5cf937f", "2f3bc57f35c6b187", "7a32f739f1ad5b20", "2c2a4b5fc176fcb2"];
for (var i = 0; i < LABEL_IDS.length; i++) {
  try { await eda.sch_PrimitiveAttribute.delete(LABEL_IDS[i]); out.steps.push({ delLabel: LABEL_IDS[i] }); } catch (e) { out.errs.push("delLabel:" + LABEL_IDS[i] + ":" + String(e && e.message || e).slice(0, 50)); }
  await sleep(120);
}
for (var i = 0; i < LABEL_WIRES.length; i++) {
  try { await eda.sch_PrimitiveWire.delete(LABEL_WIRES[i]); out.steps.push({ delLabelWire: LABEL_WIRES[i] }); } catch (e) { out.errs.push("delLW:" + LABEL_WIRES[i] + ":" + String(e && e.message || e).slice(0, 50)); }
  await sleep(150);
}
await sleep(400);

// ---- 3) C14 GND flag: delete old flag + wire; new wire & flag at (440,340)
try { await eda.sch_PrimitiveComponent.delete("46fd605f05ee853d"); out.steps.push({ delFlag: "c14" }); } catch (e) { out.errs.push("delC14flag:" + String(e && e.message || e).slice(0, 60)); }
await sleep(250);
try { await eda.sch_PrimitiveWire.delete("1af4aaac3d210b15"); out.steps.push({ delWire: "c14gnd" }); } catch (e) { out.errs.push("delC14wire:" + String(e && e.message || e).slice(0, 60)); }
await sleep(300);

// ---- 4) R2 move: delete old BOOT0 wire + old R2, re-add R2 at (620,340)
try { await eda.sch_PrimitiveWire.delete("66b1c9162dcb8f92"); out.steps.push({ delWire: "boot0old" }); } catch (e) { out.errs.push("delBOOT0:" + String(e && e.message || e).slice(0, 60)); }
await sleep(250);
var r2id = idByRef["R2"];
try { await eda.sch_PrimitiveComponent.delete(r2id); out.steps.push({ delR2: r2id }); } catch (e) { out.errs.push("delR2:" + String(e && e.message || e).slice(0, 60)); }
await sleep(500);
try {
  var devR2 = await eda.lib_Device.getByLcscIds("C50097730");
  var rr = await eda.sch_SourcePrimitiveComponent.add({ projectId: PID, schematicName: SCH, pageName: PAGE, libraryUuid: devR2.libraryUuid, name: devR2.name, x: 620, y: 340, designator: "R2", rotation: 0 });
  out.steps.push({ addR2: rr && rr.ok });
} catch (e) { out.errs.push("addR2:" + String(e && e.message || e).slice(0, 80)); }
await sleep(500);
try { await eda.sch_Document.save(); } catch (e) {}
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await sleep(1200);
await openPage(); await sleep(3800);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(700);
// re-read R2
var cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var r2new = null;
for (var c2 = 0; c2 < cs2.length; c2++) if (String(cs2[c2].componentType) === "part" && String(cs2[c2].designator) === "R2") r2new = cs2[c2];
out.steps.push({ r2: r2new ? [r2new.x, r2new.y, r2new.rotation] : null });
if (!r2new) { out.errs.push("R2 not found after re-add"); return out; }
var r2pins = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(r2new.primitiveId)) || [];
out.steps.push({ r2pins: r2pins.map(function (q) { return String(q.pinNumber) + ":" + q.x + "," + q.y; }) });
// R2 attrs: Name=Value hidden, Value visible
try {
  var atR = (await eda.sch_PrimitiveAttribute.getAll(r2new.primitiveId)) || [];
  var nR = null, vR = null;
  for (var i = 0; i < atR.length; i++) { if (String(atR[i].key) === "Name") nR = atR[i]; if (String(atR[i].key) === "Value") vR = atR[i]; }
  if (nR && vR) { await eda.sch_PrimitiveAttribute.modify(nR.primitiveId, { value: String(vR.value), valueVisible: false, keyVisible: false }); await eda.sch_PrimitiveAttribute.modify(vR.primitiveId, { valueVisible: true, keyVisible: false }); out.steps.push({ r2attr: String(vR.value) }); } else out.errs.push("r2 attrs missing");
} catch (e) { out.errs.push("r2attr:" + String(e && e.message || e).slice(0, 60)); }
await sleep(300);

// ---- 5) new wires + flags
function mk(points, net) { return net ? eda.sch_PrimitiveWire.create(points, net) : eda.sch_PrimitiveWire.create(points); }
var NEWW = [
  { pts: [460, 400, 460, 380, 590, 380, 590, 340, 600, 340], net: "BOOT0", tag: "boot0" },
  { pts: [640, 340, 660, 340], tag: "r2gnd" },
  { pts: [410, 340, 440, 340], tag: "c14gnd" },
  { pts: [1020, 455, 960, 455], tag: "j1gnd" },
  { pts: [1020, 605, 970, 605], tag: "j2gnd2" },
  { pts: [1020, 585, 970, 585], tag: "j2gnd4" },
  { pts: [970, 585, 970, 640], tag: "j2gndrail" }
];
for (var w = 0; w < NEWW.length; w++) {
  var okW = false, le = "";
  for (var at = 0; at < 4 && !okW; at++) {
    try { var wr = await mk(NEWW[w].pts, NEWW[w].net); out.steps.push({ mk: NEWW[w].tag, id: wr && wr.getState_PrimitiveId ? wr.getState_PrimitiveId() : null, net: wr && wr.getState_Net ? wr.getState_Net() : null }); okW = true; } catch (e) { le = String(e && e.message || e).slice(0, 70); await sleep(700); }
  }
  if (!okW) out.errs.push("wire:" + NEWW[w].tag + ":" + le);
  await sleep(260);
}
await sleep(400);
var NEWF = [[660, 340], [440, 340], [960, 455], [970, 640]];
for (var f = 0; f < NEWF.length; f++) {
  var okF = false, le2 = "";
  for (var at2 = 0; at2 < 3 && !okF; at2++) {
    try { var rf = await eda.sch_SourcePrimitiveComponent.addNetFlag({ projectId: PID, schematicName: SCH, pageName: PAGE, type: "Ground", net: "GND", x: NEWF[f][0], y: NEWF[f][1], rotation: 180 }); if (rf && rf.ok) okF = true; else le2 = JSON.stringify(rf).slice(0, 50); } catch (e) { le2 = String(e && e.message || e).slice(0, 50); await sleep(500); }
  }
  if (!okF) out.errs.push("flag:" + NEWF[f] + ":" + le2);
  await sleep(200);
}
await sleep(600);
try { await eda.sch_Document.save(); } catch (e) {}
await sleep(800);
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await sleep(1300);
await openPage(); await sleep(3800);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(900);

// ---- 6) verify
var cs3 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var partCnt = 0, flagCnt = 0, u1id = null;
for (var c3 = 0; c3 < cs3.length; c3++) { var t3 = String(cs3[c3].componentType || ""); if (t3 === "part") { partCnt++; if (String(cs3[c3].designator) === "U1") u1id = cs3[c3].primitiveId; } else if (t3 === "netflag") flagCnt++; }
var ws3 = (await eda.sch_PrimitiveWire.getAll()) || [];
var segs = 0; for (var s = 0; s < ws3.length; s++) segs += Math.floor((ws3[s].line || []).length / 4);
out.checks = { parts: partCnt, flags: flagCnt, wireGroups: ws3.length, wireSegs: segs };
try { var pp = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1id)) || []; out.checks.u1NoConnect = pp.filter(function (q) { return q.noConnected; }).length; } catch (e) {}
try { var dr = (await eda.sch_Drc.check(true, false, true)) || []; out.drc = dr.length; out.drcDetail = dr.slice(0, 30).map(function (x) { var n = (x.primitives || []).map(function (q) { return String(q.designator || q.name || "").slice(0, 26); }).join("|"); return String(x.rule || "") + ":" + n.slice(0, 100); }); } catch (e) { out.errs.push("drc:" + String(e && e.message || e).slice(0, 100)); }
try {
  var nl2 = JSON.parse(String(await eda.sch_Netlist.getNetlist("JLCEDA")));
  var net = {};
  for (var k in nl2.components) { var c0 = nl2.components[k], pr = c0.props || {}, dd = String(pr.Designator || ""); var pm = c0.pinInfoMap || {}, row = {}; for (var pn in pm) row[String(pm[pn].number)] = { name: String(pm[pn].name || ""), net: String(pm[pn].net || "") }; net[dd] = row; }
  out.net = net;
} catch (e) { out.errs.push("net:" + String(e && e.message || e).slice(0, 100)); }
try { var l = await edaEsbuildExportName.lintJSON(); var tot = 0; for (var z in (l.counts || {})) tot += l.counts[z]; out.lint = { total: tot, counts: l.counts, findings: (l.findings || []).slice(0, 30).map(function (f) { return f.rule + "|" + String(f.message || "").slice(0, 110); }) }; } catch (e) { out.errs.push("lint:" + String(e && e.message || e).slice(0, 100)); }
try {
  var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage();
  if (img && img.arrayBuffer) { var buf = await img.arrayBuffer(); out.pngSize = buf.byteLength; var by = new Uint8Array(buf); var s2 = ""; for (var z2 = 0; z2 < by.length; z2++) s2 += String.fromCharCode(by[z2]); out.png = btoa(s2); }
} catch (e) {}
return out;
