
var out = { name2val: 0, valShown: 0, labels: 0, nc: 0, fails: [], symSym: [], outSheet: [], floatPin: [], drcOther: [], drc: null, lint: null, png: null };
var PID = "3f0bb6039eb44691a6b7562224b2d398", SCH = "Schematic2", PAGE = "P1", PAGEID = "6f568a857b97b2da";
try { var tb0 = await eda.dmt_EditorControl.openDocument(PAGEID); try { await eda.dmt_EditorControl.activateDocument(tb0); } catch (e) {} try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {} } catch (e) {}
await new Promise(function (r) { setTimeout(r, 1800); });
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
var B = {};
for (var i = 0; i < cs.length; i++) {
  var t = String(cs[i].getState_ComponentType ? cs[i].getState_ComponentType() : cs[i].componentType || "");
  if (t !== "part") continue;
  var d = cs[i].getState_Designator ? cs[i].getState_Designator() : null;
  if (!d) continue;
  var id = cs[i].getState_PrimitiveId ? cs[i].getState_PrimitiveId() : cs[i].primitiveId;
  var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || [];
  var pl = [];
  for (var p = 0; p < ps.length; p++) pl.push({ num: String(ps[p].pinNumber), name: String(ps[p].pinName || ""), x: ps[p].x, y: ps[p].y });
  B[d] = { id: id, pins: pl };
}
// --- attributes: Name = Value (hidden), Value visible; never touch x/y ---
for (var d2 in B) {
  var at = (await eda.sch_PrimitiveAttribute.getAll(B[d2].id)) || [];
  var nameA = null, valA = null;
  for (var a = 0; a < at.length; a++) {
    var kk = String(at[a].key);
    if (kk === "Name") nameA = at[a];
    if (kk === "Value") valA = at[a];
  }
  if (nameA && valA && String(nameA.value) !== String(valA.value)) {
    try { await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, { value: String(valA.value), valueVisible: false, keyVisible: false }); out.name2val += 1; } catch (e) {}
  } else if (nameA) {
    try { await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, { valueVisible: false, keyVisible: false }); } catch (e) {}
  }
  if (valA) { try { await eda.sch_PrimitiveAttribute.modify(valA.primitiveId, { valueVisible: true, keyVisible: false }); out.valShown += 1; } catch (e) {} }
  await new Promise(function (r) { setTimeout(r, 26); });
}
// --- net plan ---
var plan = [];
var usedU1 = {};
var U1MAP = { "VDD": "3V3", "VDDA": "3V3", "VREF+": "3V3", "VBAT": "3V3", "VSS": "GND", "VSSA": "GND",
  "NRST": "NRST", "BOOT0": "BOOT0", "PH0": "XI", "PH1": "XO", "PC14": "XI32", "PC15": "XO32", "PA13": "SWIO", "PA14": "SWCK" };
for (var u = 0; u < B["U1"].pins.length; u++) {
  var pin = B["U1"].pins[u];
  var net = U1MAP[pin.name];
  if (!net) continue;
  plan.push({ des: "U1", pin: pin.num, net: net, x: pin.x, y: pin.y });
  usedU1[pin.num] = 1;
}
var PMAP = {
  "C1": { "1": "5V", "2": "GND" }, "C2": { "1": "3V3", "2": "GND" },
  "C3": { "1": "3V3", "2": "GND" }, "C4": { "1": "3V3", "2": "GND" }, "C5": { "1": "3V3", "2": "GND" },
  "C6": { "1": "3V3", "2": "GND" }, "C7": { "1": "3V3", "2": "GND" }, "C8": { "1": "3V3", "2": "GND" },
  "C9": { "1": "3V3", "2": "GND" }, "C10": { "1": "3V3", "2": "GND" },
  "C11": { "1": "VCAP1", "2": "GND" }, "C12": { "1": "VCAP2", "2": "GND" },
  "C13": { "1": "XI", "2": "GND" }, "C14": { "1": "XO", "2": "GND" },
  "C15": { "1": "XI32", "2": "GND" }, "C16": { "1": "XO32", "2": "GND" },
  "C17": { "1": "NRST", "2": "GND" },
  "R1": { "1": "3V3", "2": "NRST" }, "R2": { "1": "BOOT0", "2": "GND" }, "R3": { "1": "3V3", "2": "LED" },
  "D1": { "1": "LED", "2": "GND" },
  "Y1": { "1": "XI", "2": "GND", "3": "XO", "4": "GND" }, "Y2": { "1": "XI32", "2": "XO32" },
  "U2": { "1": "GND", "2": "3V3", "3": "5V", "4": "3V3" },
  "J1": { "1": "3V3", "2": "SWIO", "3": "SWCK", "4": "GND" },
  "J2": { "1": "5V", "2": "GND", "3": "3V3", "4": "GND" }
};
for (var dd in PMAP) {
  if (!B[dd]) { out.fails.push("noPart:" + dd); continue; }
  for (var pi = 0; pi < B[dd].pins.length; pi++) {
    var bp = B[dd].pins[pi];
    var nn = PMAP[dd][bp.num];
    if (!nn) { out.fails.push("noNet:" + dd + "." + bp.num); continue; }
    plan.push({ des: dd, pin: bp.num, net: nn, x: bp.x, y: bp.y });
  }
}
// --- add labels ---
for (var q = 0; q < plan.length; q++) {
  var it = plan[q];
  try {
    var lr = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId: PID, schematicName: SCH, pageName: PAGE,
      net: it.net, x: Math.round(it.x), y: Math.round(it.y), rotation: 0 });
    if (lr && lr.ok) out.labels += 1; else out.fails.push("lbl:" + it.des + "." + it.pin);
  } catch (e) { out.fails.push("lblx:" + it.des + "." + it.pin); }
  await new Promise(function (r2) { setTimeout(r2, 28); });
}
// --- NC all unused U1 pins ---
var at2 = (await eda.sch_PrimitiveAttribute.getAll()) || [];
var u1id = B["U1"].id;
for (var y2 = 0; y2 < at2.length; y2++) {
  if (String(at2[y2].key) !== "Pin Number") continue;
  var par = String(at2[y2].parentPrimitiveId || ""), pv = String(at2[y2].value);
  if (par.indexOf(u1id) !== 0) continue;
  if (usedU1[pv]) continue;
  try { var rn = await eda.sch_SourcePin.setNoConnect({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: u1id, pinId: par, noConnect: true }); if (rn && rn.ok) out.nc += 1; else out.fails.push("nc:" + pv); } catch (e) { out.fails.push("ncx:" + pv); }
  await new Promise(function (r3) { setTimeout(r3, 10); });
}
try { await eda.sch_Document.save(); } catch (e) {}
await new Promise(function (r4) { setTimeout(r4, 3000); });
// --- DRC ---
try {
  var dr = await eda.sch_Drc.check(true, false, true) || [];
  out.drc = dr.length;
  for (var q2 = 0; q2 < dr.length; q2++) {
    var rr = String(dr[q2].rule || dr[q2].errorType || "");
    var nms = (dr[q2].primitives || []).map(function (x) { return String(x.name || ""); }).join("|");
    if (rr === "SYM-SYM") out.symSym.push(nms);
    else if (rr === "OBJECTOUTSIDESHEET") out.outSheet.push(nms);
    else if (rr === "CHECKFLOATPIN") out.floatPin.push(nms);
    else out.drcOther.push(rr + ":" + nms.slice(0, 30));
  }
} catch (e) { out.fails.push("drcex"); }
// --- lint (v9.16.0 read-only) ---
try {
  var rr2 = await edaEsbuildExportName.lintJSON();
  var tot = 0; for (var zz in (rr2.counts || {})) tot += rr2.counts[zz];
  out.lint = { total: tot, counts: rr2.counts, list: (rr2.findings || []).slice(0, 20).map(function (f) { return f.rule + "|" + (f.message || "").slice(0, 44); }) };
} catch (e) { out.fails.push("lintex"); }
try {
  var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage();
  if (img && img.arrayBuffer) { var buf = await img.arrayBuffer(); var by = new Uint8Array(buf); var ss = ""; for (var z2 = 0; z2 < by.length; z2++) ss += String.fromCharCode(by[z2]); out.png = btoa(ss); }
} catch (e) {}
return out;
