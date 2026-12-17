// TPS fix: add GND flag at the output GND rail left end (870,440) to remove the bare wire end (WIRE-DANGLE)
var out = { steps: [], errs: [], checks: {}, drc: null, drcDetail: [], lint: null, net: null, png: null };
var PID = "42bcbf1f6c4744a6b0dc3e1749b7efdd", SCH = "Schematic2", PAGE = "P1", PAGEID = "95dbdc12c9e71ea2";
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
async function openPage() { try { await eda.dmt_EditorControl.openDocument(PAGEID); } catch (e) {} try { await eda.dmt_EditorControl.activateDocument(PAGEID); } catch (e) {} try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {} }
await openPage(); await sleep(1000);
var okF = false;
for (var at = 0; at < 3 && !okF; at++) {
  try { var rf = await eda.sch_SourcePrimitiveComponent.addNetFlag({ projectId: PID, schematicName: SCH, pageName: PAGE, type: "Ground", net: "GND", x: 870, y: 440, rotation: 180 }); okF = rf && rf.ok; out.steps.push(rf); } catch (e) { out.errs.push(String(e && e.message || e).slice(0, 80)); await sleep(500); }
}
await sleep(600);
try { await eda.sch_Document.save(); } catch (e) {}
await sleep(800);
try { await eda.dmt_EditorControl.closeDocument(PAGEID); } catch (e) {}
await sleep(1300);
await openPage(); await sleep(3800);
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
await sleep(900);
var cs3 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var partCnt = 0, flagCnt = 0, u1id = null;
for (var c3 = 0; c3 < cs3.length; c3++) { var t3 = String(cs3[c3].componentType || ""); if (t3 === "part") { partCnt++; if (String(cs3[c3].designator) === "U1") u1id = cs3[c3].primitiveId; } else if (t3 === "netflag") flagCnt++; }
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
