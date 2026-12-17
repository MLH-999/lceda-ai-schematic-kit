var out = { at: new Date().toISOString(), checks: {}, drc: null, drcDetail: [], lint: null, net: null, png: null, errs: [] };
var PAGEID = "6f568a857b97b2da";
try { await eda.dmt_EditorControl.openDocument(PAGEID); } catch (e) {}
try { await eda.dmt_EditorControl.activateDocument(PAGEID); } catch (e) {}
try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch (e) {}
await new Promise(function (r) { setTimeout(r, 1500); });
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
var partCnt = 0, flagCnt = 0, u1id = null;
for (var c = 0; c < cs.length; c++) {
  var t = String(cs[c].componentType || "");
  if (t === "part") { partCnt++; if (String(cs[c].designator) === "U1") u1id = cs[c].primitiveId; }
  else if (t === "netflag") flagCnt++;
}
var ws = (await eda.sch_PrimitiveWire.getAll()) || [];
var segs = 0; for (var w = 0; w < ws.length; w++) segs += Math.floor((ws[w].line || []).length / 4);
var at = (await eda.sch_PrimitiveAttribute.getAll()) || [];
var partIds = {}; for (var c2 = 0; c2 < cs.length; c2++) partIds[cs[c2].primitiveId] = 1;
var labels = 0, valVisible = 0, nameShown = 0;
for (var a = 0; a < at.length; a++) {
  if (String(at[a].key) === "Name" && at[a].value && at[a].parentPrimitiveId && !partIds[at[a].parentPrimitiveId]) labels++;
  if (String(at[a].key) === "Value" && at[a].valueVisible) valVisible++;
  if (String(at[a].key) === "Name" && at[a].valueVisible && partIds[at[a].parentPrimitiveId]) nameShown++;
}
var nc = 0;
if (u1id) { var pp = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(u1id)) || []; nc = pp.filter(function (q) { return q.noConnected; }).length; }
out.checks = { parts: partCnt, flags: flagCnt, wireGroups: ws.length, wireSegs: segs, labels: labels, valueVisible: valVisible, partNameVisible: nameShown, u1NoConnect: nc };
try { var dr = (await eda.sch_Drc.check(true, false, true)) || []; out.drc = dr.length; out.drcDetail = dr.slice(0, 40).map(function (x) { var n = (x.primitives || []).map(function (q) { return String(q.designator || q.name || "").slice(0, 28); }).join("|"); return String(x.rule || "") + ":" + n.slice(0, 120); }); } catch (e) { out.errs.push("drc:" + String(e && e.message || e).slice(0, 100)); }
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
