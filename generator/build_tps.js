
// TPS62933F v1 generator build — plan-driven: layout_tps.json -> place -> wire -> flag -> NC -> attr -> verify
var LAYOUT = {"parts": [{"ref": "U1", "lcsc": "C5219272", "x": 600, "y": 450, "rot": 0, "value": "TPS62933FDRLR"}, {"ref": "L1", "lcsc": "C2041388", "x": 760, "y": 435, "rot": 0, "value": "6.8uH"}, {"ref": "C1", "lcsc": "C2167742", "x": 300, "y": 455, "rot": 180, "value": "10uF/50V"}, {"ref": "C2", "lcsc": "C2167742", "x": 380, "y": 455, "rot": 180, "value": "10uF/50V"}, {"ref": "C3", "lcsc": "C56174830", "x": 460, "y": 455, "rot": 270, "value": "100nF"}, {"ref": "C4", "lcsc": "C69612", "x": 900, "y": 500, "rot": 270, "value": "22uF/35V"}, {"ref": "C5", "lcsc": "C69612", "x": 980, "y": 500, "rot": 270, "value": "22uF/35V"}, {"ref": "C6", "lcsc": "C56174830", "x": 700, "y": 500, "rot": 0, "value": "100nF"}, {"ref": "C7", "lcsc": "C185512", "x": 700, "y": 580, "rot": 0, "value": "33nF"}, {"ref": "C8", "lcsc": "C123526", "x": 800, "y": 520, "rot": 180, "value": "10pF"}, {"ref": "R1", "lcsc": "C269499", "x": 820, "y": 520, "rot": 90, "value": "53.6k"}, {"ref": "R2", "lcsc": "C269897", "x": 820, "y": 440, "rot": 90, "value": "10.2k"}, {"ref": "R3", "lcsc": "C227946", "x": 450, "y": 560, "rot": 90, "value": "511k"}, {"ref": "R4", "lcsc": "C325719", "x": 450, "y": 640, "rot": 90, "value": "80.6k"}], "wires": [{"net": "VIN_12V", "pts": [230, 500, 520, 500, 520, 445, 565, 445], "why": "VIN rail -> U1.3 (VIN)"}, {"net": null, "pts": [300, 475, 300, 500], "why": "C1.1 -> VIN rail"}, {"net": null, "pts": [380, 475, 380, 500], "why": "C2.1 -> VIN rail"}, {"net": null, "pts": [460, 475, 460, 500], "why": "C3.1 -> VIN rail"}, {"net": null, "pts": [450, 540, 450, 500], "why": "R3.1 -> VIN rail"}, {"net": null, "pts": [270, 410, 460, 410], "why": "input GND rail"}, {"net": null, "pts": [300, 435, 300, 410], "why": "C1.2 -> GND rail"}, {"net": null, "pts": [380, 435, 380, 410], "why": "C2.2 -> GND rail"}, {"net": null, "pts": [460, 435, 460, 410], "why": "C3.2 -> GND rail"}, {"net": null, "pts": [270, 410, 270, 430], "why": "GND rail -> flag"}, {"net": null, "pts": [450, 580, 450, 620], "why": "R3.2 - R4.1 (EN node)"}, {"net": "EN", "pts": [450, 600, 540, 600, 540, 455, 565, 455], "why": "EN node -> U1.2"}, {"net": null, "pts": [450, 660, 450, 690], "why": "R4.2 -> GND flag"}, {"net": null, "pts": [565, 435, 540, 435, 540, 410, 500, 410, 500, 430], "why": "U1.4 GND -> flag"}, {"net": "SW", "pts": [635, 435, 735, 435], "why": "U1.5 SW -> L1.1"}, {"net": "BST", "pts": [635, 445, 680, 445, 680, 500], "why": "U1.6 BST -> C6.1"}, {"net": null, "pts": [720, 500, 730, 500, 730, 435], "why": "C6.2 -> SW wire"}, {"net": "SS", "pts": [635, 455, 670, 455, 670, 580, 680, 580], "why": "U1.7 SS -> C7.1"}, {"net": null, "pts": [720, 580, 720, 600], "why": "C7.2 -> GND flag"}, {"net": "VOUT_5V", "pts": [785, 560, 1050, 560], "why": "VOUT rail"}, {"net": null, "pts": [785, 435, 785, 560], "why": "L1.2 -> VOUT rail"}, {"net": null, "pts": [900, 515, 900, 560], "why": "C4.1 -> VOUT rail"}, {"net": null, "pts": [980, 515, 980, 560], "why": "C5.1 -> VOUT rail"}, {"net": null, "pts": [820, 540, 820, 560], "why": "R1.2 -> VOUT rail"}, {"net": null, "pts": [800, 540, 800, 560], "why": "C8.1 -> VOUT rail"}, {"net": null, "pts": [870, 440, 1010, 440], "why": "output GND rail"}, {"net": null, "pts": [900, 485, 900, 440], "why": "C4.2 -> GND rail"}, {"net": null, "pts": [980, 485, 980, 440], "why": "C5.2 -> GND rail"}, {"net": null, "pts": [1010, 440, 1010, 460], "why": "GND rail -> flag"}, {"net": null, "pts": [820, 460, 820, 500], "why": "R2.2 - R1.1 (FB node)"}, {"net": "FB", "pts": [635, 465, 690, 465, 690, 480, 820, 480], "why": "U1.8 FB -> divider node"}, {"net": null, "pts": [800, 500, 800, 480], "why": "C8.2 -> FB node (T on FB branch)"}, {"net": null, "pts": [820, 420, 850, 420, 850, 440], "why": "R2.1 -> GND flag"}], "flags": [[270, 430], [450, 690], [500, 430], [720, 600], [1010, 460], [850, 440]], "labels": [], "pins": {"U1": {"1": [565, 465], "2": [565, 455], "3": [565, 445], "4": [565, 435], "5": [635, 435], "6": [635, 445], "7": [635, 455], "8": [635, 465]}, "L1": {"1": [735, 435], "2": [785, 435]}, "C1": {"1": [300, 475], "2": [300, 435]}, "C2": {"1": [380, 475], "2": [380, 435]}, "C3": {"1": [460, 475], "2": [460, 435]}, "C4": {"1": [900, 515], "2": [900, 485]}, "C5": {"1": [980, 515], "2": [980, 485]}, "C6": {"1": [680, 500], "2": [720, 500]}, "C7": {"1": [680, 580], "2": [720, 580]}, "C8": {"1": [800, 540], "2": [800, 500]}, "R1": {"1": [820, 500], "2": [820, 540]}, "R2": {"1": [820, 420], "2": [820, 460]}, "R3": {"1": [450, 540], "2": [450, 580]}, "R4": {"1": [450, 620], "2": [450, 660]}}, "bodies": {"U1": [575, 425, 625, 475], "L1": [739.75, 428.5, 776.5, 435.52], "C1": [291.5, 444.5, 308.5, 465.5], "C2": [371.5, 444.5, 388.5, 465.5], "C3": [451.5, 444.5, 468.5, 465.5], "C4": [891.5, 494.5, 908.5, 505.5], "C5": [971.5, 494.5, 988.5, 505.5], "C6": [689.5, 491.5, 710.5, 508.5], "C7": [689.5, 571.5, 710.5, 588.5], "C8": [791.5, 509.5, 808.5, 530.5], "R1": [816, 510, 824, 530], "R2": [816, 430, 824, 450], "R3": [446, 550, 454, 570], "R4": [446, 630, 454, 650]}, "target": {"U1.1": "", "U1.2": "EN", "U1.3": "VIN_12V", "U1.4": "GND", "U1.5": "SW", "U1.6": "BST", "U1.7": "SS", "U1.8": "FB", "L1.1": "SW", "L1.2": "VOUT_5V", "C1.1": "VIN_12V", "C1.2": "GND", "C2.1": "VIN_12V", "C2.2": "GND", "C3.1": "VIN_12V", "C3.2": "GND", "C4.1": "VOUT_5V", "C4.2": "GND", "C5.1": "VOUT_5V", "C5.2": "GND", "C6.1": "BST", "C6.2": "SW", "C7.1": "SS", "C7.2": "GND", "C8.1": "VOUT_5V", "C8.2": "FB", "R1.1": "FB", "R1.2": "VOUT_5V", "R2.1": "GND", "R2.2": "FB", "R3.1": "VIN_12V", "R3.2": "EN", "R4.1": "EN", "R4.2": "GND"}};
var TARGET = LAYOUT.target;
var out = { at: new Date().toISOString(), steps: [], errs: [], pinsMismatch: [], wireFails: [], flagFails: [], checks: {}, drc: null, drcDetail: [], lint: null, net: null, png: null };
var PID = "42bcbf1f6c4744a6b0dc3e1749b7efdd", SCH = "Schematic2", PAGE = "P1", PAGEID = "95dbdc12c9e71ea2";
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
async function openPage() {
  try { await eda.dmt_EditorControl.openDocument(PAGEID); } catch (e) {}
  try { await eda.dmt_EditorControl.activateDocument(PAGEID); } catch (e) {}
  try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {}
}
await openPage(); await sleep(1200);
// 1) clear page (probe parts from geometry probing are on this page)
var ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
for (var i = 0; i < ws0.length; i++) { try { await eda.sch_PrimitiveWire.delete(ws0[i].primitiveId); } catch (e) {} await sleep(40); }
await sleep(300);
var cs0 = (await eda.sch_PrimitiveComponent.getAll()) || [];
for (var i = 0; i < cs0.length; i++) {
  var t0 = String(cs0[i].componentType || "");
  if (t0 === "part" || t0 === "netflag") { try { await eda.sch_PrimitiveComponent.delete(cs0[i].primitiveId); } catch (e) {} await sleep(70); }
}
await sleep(500);
try { await eda.sch_Document.save(); } catch (e) {}
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await sleep(1200);
await openPage(); await sleep(3500);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(700);
var csx = (await eda.sch_PrimitiveComponent.getAll()) || [];
var wcx = (await eda.sch_PrimitiveWire.getAll()) || [];
out.afterClear = { parts: csx.filter(function (c) { return c.componentType === "part"; }).length, other: csx.filter(function (c) { return c.componentType !== "part" && c.componentType !== "sheet"; }).length, wires: wcx.length };
out.steps.push({ afterClear: out.afterClear });
if (out.afterClear.parts !== 0 || out.afterClear.wires !== 0) { out.errs.push("page not empty after clear"); return out; }

// 2) place parts
var placed = 0;
for (var p = 0; p < LAYOUT.parts.length; p++) {
  var pt = LAYOUT.parts[p];
  var dev = null;
  try { dev = await eda.lib_Device.getByLcscIds(pt.lcsc); } catch (e) {}
  if (!dev) { out.errs.push("noDev:" + pt.ref); continue; }
  var okAdd = false;
  for (var at = 0; at < 3 && !okAdd; at++) {
    try {
      var rr = await eda.sch_SourcePrimitiveComponent.add({ projectId: PID, schematicName: SCH, pageName: PAGE, libraryUuid: dev.libraryUuid, name: dev.name, x: pt.x, y: pt.y, designator: pt.ref, rotation: pt.rot });
      if (rr && rr.ok) { okAdd = true; placed++; } else out.errs.push("add:" + pt.ref);
    } catch (e) { out.errs.push("addEx:" + pt.ref); await sleep(500); }
  }
  await sleep(70);
}
out.steps.push({ placed: placed });
try { await eda.sch_Document.save(); } catch (e) {}
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await sleep(1200);
await openPage(); await sleep(3800);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(800);

// 3) pins vs plan
var cs1 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var idByRef = {};
for (var c = 0; c < cs1.length; c++) if (String(cs1[c].componentType) === "part") idByRef[String(cs1[c].designator)] = cs1[c].primitiveId;
out.partCount = Object.keys(idByRef).length;
for (var ref in LAYOUT.pins) {
  var pid = idByRef[ref];
  if (!pid) { out.pinsMismatch.push(ref + ":missing"); continue; }
  var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(pid)) || [];
  var exp = LAYOUT.pins[ref];
  if (ps.length !== Object.keys(exp).length) { out.pinsMismatch.push(ref + ":count"); continue; }
  for (var q = 0; q < ps.length; q++) {
    var pn = String(ps[q].pinNumber), e = exp[pn];
    if (!e || Math.abs(ps[q].x - e[0]) > 0.51 || Math.abs(ps[q].y - e[1]) > 0.51) out.pinsMismatch.push(ref + "." + pn + ":" + ps[q].x + "," + ps[q].y + "!=" + (e ? e[0] + "," + e[1] : "?"));
  }
}
out.steps.push({ pinMismatch: out.pinsMismatch.length });
if (out.pinsMismatch.length) return out;

// 4) wires
var wOk = 0;
for (var w = 0; w < LAYOUT.wires.length; w++) {
  var W = LAYOUT.wires[w], okW = false, lastErr = "";
  for (var at2 = 0; at2 < 4 && !okW; at2++) {
    try {
      var wr = W.net ? await eda.sch_PrimitiveWire.create(W.pts, W.net) : await eda.sch_PrimitiveWire.create(W.pts);
      okW = true; wOk++;
    } catch (e) { lastErr = String(e && e.message || e).slice(0, 80); await sleep(700); }
  }
  if (!okW) out.wireFails.push({ i: w, net: W.net, why: W.why, err: lastErr });
  await sleep(220);
}
out.steps.push({ wires: wOk, wireFails: out.wireFails.length });
await sleep(500);

// 5) GND flags
for (var f = 0; f < LAYOUT.flags.length; f++) {
  var fl = LAYOUT.flags[f], okF = false, le = "";
  for (var at3 = 0; at3 < 3 && !okF; at3++) {
    try { var rf = await eda.sch_SourcePrimitiveComponent.addNetFlag({ projectId: PID, schematicName: SCH, pageName: PAGE, type: "Ground", net: "GND", x: fl[0], y: fl[1], rotation: 180 }); if (rf && rf.ok) okF = true; else le = JSON.stringify(rf).slice(0, 60); } catch (e) { le = String(e && e.message || e).slice(0, 60); await sleep(500); }
  }
  if (!okF) out.flagFails.push({ i: f, xy: fl, err: le });
  await sleep(180);
}
out.steps.push({ flags: LAYOUT.flags.length - out.flagFails.length });
await sleep(500);

// 6) NC: U1.1 (RT, float = 500 kHz per datasheet)
var u1id = idByRef["U1"];
var attrsAll = (await eda.sch_PrimitiveAttribute.getAll()) || [];
var ncDone = 0, ncFail = 0;
for (var a = 0; a < attrsAll.length; a++) {
  if (String(attrsAll[a].key) !== "Pin Number") continue;
  var par = String(attrsAll[a].parentPrimitiveId || ""), pv = String(attrsAll[a].value);
  if (par.indexOf(u1id) !== 0) continue;
  if (TARGET["U1." + pv]) continue;
  try { var rn = await eda.sch_SourcePin.setNoConnect({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: u1id, pinId: par, noConnect: true }); if (rn && rn.ok) ncDone++; else ncFail++; } catch (e) { ncFail++; }
  await sleep(15);
}
out.steps.push({ ncDone: ncDone, ncFail: ncFail });

// 7) attributes: Name=Value hidden, Value visible
var cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var attrDone = 0, attrMiss = [];
for (var p2 = 0; p2 < cs2.length; p2++) {
  var cc = cs2[p2]; if (String(cc.componentType) !== "part") continue;
  var at6 = (await eda.sch_PrimitiveAttribute.getAll(cc.primitiveId)) || [];
  var nameA = null, valA = null;
  for (var a2 = 0; a2 < at6.length; a2++) { var kk = String(at6[a2].key); if (kk === "Name") nameA = at6[a2]; if (kk === "Value") valA = at6[a2]; }
  var okN = false, okV = false;
  if (nameA && valA) { try { await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, { value: String(valA.value), valueVisible: false, keyVisible: false }); okN = true; } catch (e) {} }
  else if (nameA) { try { await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, { valueVisible: false, keyVisible: false }); okN = true; } catch (e) {} }
  if (valA) { try { await eda.sch_PrimitiveAttribute.modify(valA.primitiveId, { valueVisible: true, keyVisible: false }); okV = true; } catch (e) {} }
  if (okN || okV) attrDone++; else attrMiss.push(String(cc.designator));
  await sleep(18);
}
out.steps.push({ attrDone: attrDone, attrMiss: attrMiss });

// 8) save -> close -> open -> verify
try { await eda.sch_Document.save(); } catch (e) {}
await sleep(900);
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await sleep(1300);
await openPage(); await sleep(3800);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(900);

var cs3 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var partCnt = 0, flagCnt = 0;
for (var c3 = 0; c3 < cs3.length; c3++) { var t3 = String(cs3[c3].componentType || ""); if (t3 === "part") partCnt++; else if (t3 === "netflag") flagCnt++; }
var ws3 = (await eda.sch_PrimitiveWire.getAll()) || [];
var segs3 = 0; for (var s3 = 0; s3 < ws3.length; s3++) segs3 += Math.floor((ws3[s3].line || []).length / 4);
out.checks = { parts: partCnt, flags: flagCnt, wireGroups: ws3.length, wireSegs: segs3 };
try { var pp = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1id)) || []; out.checks.u1NoConnect = pp.filter(function (q) { return q.noConnected; }).length; } catch (e) {}
try { var dr = (await eda.sch_Drc.check(true, false, true)) || []; out.drc = dr.length; out.drcDetail = dr.slice(0, 30).map(function (x) { var n = (x.primitives || []).map(function (q) { return String(q.designator || q.name || "").slice(0, 26); }).join("|"); return String(x.rule || "") + ":" + n.slice(0, 120); }); } catch (e) { out.errs.push("drc:" + String(e && e.message || e).slice(0, 100)); }
try {
  var nl2 = JSON.parse(String(await eda.sch_Netlist.getNetlist("JLCEDA")));
  var net = {};
  for (var k in nl2.components) { var c0 = nl2.components[k], pr = c0.props || {}, dd = String(pr.Designator || ""); var pm = c0.pinInfoMap || {}, row = {}; for (var pn in pm) row[String(pm[pn].number)] = { name: String(pm[pn].name || ""), net: String(pm[pn].net || "") }; net[dd] = row; }
  out.net = net;
} catch (e) { out.errs.push("net:" + String(e && e.message || e).slice(0, 100)); }
try { var l = await edaEsbuildExportName.lintJSON(); var tot = 0; for (var z in (l.counts || {})) tot += l.counts[z]; out.lint = { total: tot, counts: l.counts, findings: (l.findings || []).slice(0, 40).map(function (f) { return f.rule + "|" + String(f.message || "").slice(0, 110); }) }; } catch (e) { out.errs.push("lint:" + String(e && e.message || e).slice(0, 100)); }
try {
  var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage();
  if (img && img.arrayBuffer) { var buf = await img.arrayBuffer(); out.pngSize = buf.byteLength; var by = new Uint8Array(buf); var s = ""; for (var z2 = 0; z2 < by.length; z2++) s += String.fromCharCode(by[z2]); out.png = btoa(s); }
} catch (e) {}
return out;
