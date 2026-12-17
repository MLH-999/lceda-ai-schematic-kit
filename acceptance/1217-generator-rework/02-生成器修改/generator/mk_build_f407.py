# -*- coding: utf-8 -*-
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = json.load(open(os.path.join(ROOT, '_gen', 'layout_f407.json'), encoding='utf-8'))
B = json.load(open(os.path.join(ROOT, '_gen', 'out', 'p0_baseline.json'), encoding='utf-8'))['value']
nl = json.loads(B['netlistJ'])
target = {}
for k, c in nl['components'].items():
    d = c['props']['Designator']
    for pn, info in c['pinInfoMap'].items():
        target[d + '.' + str(info['number'])] = str(info.get('net') or '')
print('target entries', len(target), 'named', sum(1 for v in target.values() if v))
print('U1 named', sum(1 for k, v in target.items() if k.startswith('U1.') and v), 'U1 NC', sum(1 for k, v in target.items() if k.startswith('U1.') and not v))

tpl = r'''
// F407 v2 generator build — plan-driven: layout_f407.json -> place -> wire -> flag -> label -> NC -> attr -> verify
var LAYOUT = __LAYOUT__;
var TARGET = __TARGET__;
var out = { at: new Date().toISOString(), steps: [], errs: [], pinsMismatch: [], wireFails: [], flagFails: [], labelFails: [], checks: {}, drc: null, drcDetail: [], lint: null, net: null, png: null };
var PID = "3f0bb6039eb44691a6b7562224b2d398", SCH = "Schematic2", PAGE = "P1", PAGEID = "6f568a857b97b2da";
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
async function openPage() {
  try { await eda.dmt_EditorControl.openDocument(PAGEID); } catch (e) {}
  try { await eda.dmt_EditorControl.activateDocument(PAGEID); } catch (e) {}
  try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {}
}
await openPage(); await sleep(1200);

// ---------- 1) clear page
var ws0 = (await eda.sch_PrimitiveWire.getAll()) || [];
for (var i = 0; i < ws0.length; i++) { try { await eda.sch_PrimitiveWire.delete(ws0[i].primitiveId); } catch (e) {} await sleep(55); }
await sleep(400);
var cs0 = (await eda.sch_PrimitiveComponent.getAll()) || [];
for (var i = 0; i < cs0.length; i++) {
  var t0 = String(cs0[i].componentType || "");
  if (t0 === "part" || t0 === "netflag") { try { await eda.sch_PrimitiveComponent.delete(cs0[i].primitiveId); } catch (e) {} await sleep(90); }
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

// ---------- 2) place parts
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
    } catch (e) { out.errs.push("addEx:" + pt.ref + ":" + String(e && e.message || e).slice(0, 50)); await sleep(500); }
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

// ---------- 3) read pins and compare with the plan
var cs1 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var partById = {}, idByRef = {};
for (var c = 0; c < cs1.length; c++) {
  if (String(cs1[c].componentType) !== "part") continue;
  partById[cs1[c].primitiveId] = cs1[c]; idByRef[String(cs1[c].designator)] = cs1[c].primitiveId;
}
out.partCount = Object.keys(idByRef).length;
for (var ref in LAYOUT.pins) {
  var pid = idByRef[ref];
  if (!pid) { out.pinsMismatch.push(ref + ":missing"); continue; }
  var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(pid)) || [];
  var exp = LAYOUT.pins[ref];
  if (ps.length !== Object.keys(exp).length) { out.pinsMismatch.push(ref + ":count " + ps.length + "/" + Object.keys(exp).length); continue; }
  for (var q = 0; q < ps.length; q++) {
    var pn = String(ps[q].pinNumber), e = exp[pn];
    if (!e) { out.pinsMismatch.push(ref + "." + pn + ":unexpected"); continue; }
    if (Math.abs(ps[q].x - e[0]) > 0.51 || Math.abs(ps[q].y - e[1]) > 0.51) out.pinsMismatch.push(ref + "." + pn + ":" + ps[q].x + "," + ps[q].y + "!=" + e[0] + "," + e[1]);
  }
}
out.steps.push({ pinMismatch: out.pinsMismatch.length });
if (out.pinsMismatch.length) return out;

// ---------- 4) wires (order matters: named main first, then branches that follow the net)
var wireIds = [];
for (var w = 0; w < LAYOUT.wires.length; w++) {
  var W = LAYOUT.wires[w], okW = false, lastErr = "";
  for (var at2 = 0; at2 < 4 && !okW; at2++) {
    try {
      var wr = W.net ? await eda.sch_PrimitiveWire.create(W.pts, W.net) : await eda.sch_PrimitiveWire.create(W.pts);
      wireIds.push({ i: w, id: wr && wr.getState_PrimitiveId ? wr.getState_PrimitiveId() : null, net: wr && wr.getState_Net ? wr.getState_Net() : null, want: W.net });
      okW = true;
    } catch (e) { lastErr = String(e && e.message || e).slice(0, 80); await sleep(700); }
  }
  if (!okW) out.wireFails.push({ i: w, net: W.net, why: W.why, err: lastErr });
  await sleep(220);
}
out.steps.push({ wires: wireIds.length, wireFails: out.wireFails.length });
await sleep(500);

// ---------- 5) GND flags
for (var f = 0; f < LAYOUT.flags.length; f++) {
  var fl = LAYOUT.flags[f], okF = false, le = "";
  for (var at3 = 0; at3 < 3 && !okF; at3++) {
    try { var rf = await eda.sch_SourcePrimitiveComponent.addNetFlag({ projectId: PID, schematicName: SCH, pageName: PAGE, type: "Ground", net: "GND", x: fl[0], y: fl[1], rotation: 180 }); if (rf && rf.ok) okF = true; else le = JSON.stringify(rf).slice(0, 60); } catch (e) { le = String(e && e.message || e).slice(0, 60); await sleep(500); }
  }
  if (!okF) out.flagFails.push({ i: f, xy: fl, err: le });
  await sleep(180);
}
out.steps.push({ flags: LAYOUT.flags.length - out.flagFails.length });
await sleep(400);

// ---------- 6) net labels at pins (addNetLabel auto-wire 30 outward)
for (var l = 0; l < LAYOUT.labels.length; l++) {
  var lb = LAYOUT.labels[l];
  var xy = LAYOUT.pins[lb.ref][lb.pin];
  var okL = false, le2 = "";
  for (var at4 = 0; at4 < 3 && !okL; at4++) {
    try { var lr = await eda.sch_SourcePrimitiveAttribute.addNetLabel({ projectId: PID, schematicName: SCH, pageName: PAGE, net: lb.net, x: xy[0], y: xy[1], rotation: 0 }); if (lr && lr.ok) okL = true; else le2 = JSON.stringify(lr).slice(0, 60); } catch (e) { le2 = String(e && e.message || e).slice(0, 60); await sleep(500); }
  }
  if (!okL) out.labelFails.push({ i: l, ref: lb.ref, pin: lb.pin, net: lb.net, err: le2 });
  await sleep(120);
}
out.steps.push({ labels: LAYOUT.labels.length - out.labelFails.length });
await sleep(500);

// ---------- 7) NC on unused U1 pins (target netlist says net == "")
var u1id = idByRef["U1"];
var attrsAll = (await eda.sch_PrimitiveAttribute.getAll()) || [];
var ncDone = 0, ncFail = 0, ncPins = [];
for (var a = 0; a < attrsAll.length; a++) {
  if (String(attrsAll[a].key) !== "Pin Number") continue;
  var par = String(attrsAll[a].parentPrimitiveId || ""), pv = String(attrsAll[a].value);
  if (par.indexOf(u1id) !== 0) continue;
  if (TARGET["U1." + pv]) continue;
  ncPins.push(pv);
  var okN = false;
  for (var at5 = 0; at5 < 3 && !okN; at5++) {
    try { var rn = await eda.sch_SourcePin.setNoConnect({ projectId: PID, schematicName: SCH, pageName: PAGE, primitiveId: u1id, pinId: par, noConnect: true }); if (rn && rn.ok) okN = true; } catch (e) {}
  }
  if (okN) ncDone++; else ncFail++;
  await sleep(8);
}
out.steps.push({ ncDone: ncDone, ncFail: ncFail, ncPins: ncPins });

// ---------- 8) attributes: Name=Value hidden, Value visible
var cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var attrDone = 0;
for (var p2 = 0; p2 < cs2.length; p2++) {
  var cc = cs2[p2]; if (String(cc.componentType) !== "part") continue;
  var at6 = (await eda.sch_PrimitiveAttribute.getAll(cc.primitiveId)) || [];
  var nameA = null, valA = null;
  for (var a2 = 0; a2 < at6.length; a2++) { var kk = String(at6[a2].key); if (kk === "Name") nameA = at6[a2]; if (kk === "Value") valA = at6[a2]; }
  if (nameA && valA && String(nameA.value) !== String(valA.value)) { try { await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, { value: String(valA.value), valueVisible: false, keyVisible: false }); attrDone++; } catch (e) {} }
  else if (nameA) { try { await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, { valueVisible: false, keyVisible: false }); } catch (e) {} }
  if (valA) { try { await eda.sch_PrimitiveAttribute.modify(valA.primitiveId, { valueVisible: true, keyVisible: false }); attrDone++; } catch (e) {} }
  await sleep(18);
}
out.steps.push({ attrDone: attrDone });

// ---------- 9) save -> close -> open -> wait -> verify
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
var segCnt = 0; for (var s3 = 0; s3 < ws3.length; s3++) { var ln = ws3[s3].line || []; segCnt += Math.floor(ln.length / 4); }
out.checks.parts = partCnt; out.checks.wireGroups = ws3.length; out.checks.wireSegs = segCnt; out.checks.flags = flagCnt;

try { var dr = (await eda.sch_Drc.check(true, false, true)) || []; out.drc = dr.length; out.drcDetail = dr.slice(0, 40).map(function (x) { var n = (x.primitives || []).map(function (q) { return String(q.designator || q.name || "").slice(0, 28); }).join("|"); return String(x.rule || "") + ":" + n.slice(0, 120); }); } catch (e) { out.errs.push("drc:" + String(e && e.message || e).slice(0, 100)); }
try {
  var nl2 = JSON.parse(String(await eda.sch_Netlist.getNetlist("JLCEDA")));
  var net = {};
  for (var k in nl2.components) { var c0 = nl2.components[k], pr = c0.props || {}, dd = String(pr.Designator || ""); var pm = c0.pinInfoMap || {}, row = {}; for (var pn in pm) row[String(pm[pn].number)] = { name: String(pm[pn].name || ""), net: String(pm[pn].net || "") }; net[dd] = row; }
  out.net = net;
} catch (e) { out.errs.push("net:" + String(e && e.message || e).slice(0, 100)); }
try { var l = await edaEsbuildExportName.lintJSON(); var tot = 0; for (var z in (l.counts || {})) tot += l.counts[z]; out.lint = { total: tot, counts: l.counts, findings: (l.findings || []).slice(0, 40).map(function (f) { return f.rule + "|" + String(f.message || "").slice(0, 100); }) }; } catch (e) { out.errs.push("lint:" + String(e && e.message || e).slice(0, 100)); }
try { var pp2 = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1id)) || []; out.checks.u1NoConnect = pp2.filter(function (q) { return q.noConnected; }).length; } catch (e) {}
try {
  var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage();
  if (img && img.arrayBuffer) { var buf = await img.arrayBuffer(); out.pngSize = buf.byteLength; var by = new Uint8Array(buf); var s = ""; for (var z2 = 0; z2 < by.length; z2++) s += String.fromCharCode(by[z2]); out.png = btoa(s); }
} catch (e) {}
return out;
'''
tpl = tpl.replace('__LAYOUT__', json.dumps(L, ensure_ascii=False)).replace('__TARGET__', json.dumps(target, ensure_ascii=False))
open(os.path.join(ROOT, '_gen', 'build_f407.js'), 'w', encoding='utf-8').write(tpl)
print('wrote build_f407.js', len(tpl))
