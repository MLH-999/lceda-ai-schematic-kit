var out = { drc: null, rules: {}, lint: null, parts: 0, wires: 0, labels: 0, png: null };
try { var tb = await eda.dmt_EditorControl.openDocument("6f568a857b97b2da"); try { await eda.dmt_EditorControl.activateDocument(tb); } catch (e) {} try { await eda.dmt_EditorControl.waitForDocumentReady("6f568a857b97b2da"); } catch (e) {} } catch (e) {}
await new Promise(function (r) { setTimeout(r, 2000); });
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
for (var k = 0; k < cs.length; k++) { var t = String(cs[k].getState_ComponentType ? cs[k].getState_ComponentType() : cs[k].componentType || ""); if (t === "part") out.parts++; }
var ws = (await eda.sch_PrimitiveWire.getAll()) || []; out.wires = ws.length;
var at = (await eda.sch_PrimitiveAttribute.getAll()) || [];
for (var i = 0; i < at.length; i++) if (String(at[i].key) === "Name" && String(at[i].value) && at[i].parentPrimitiveId) out.labels++;
try { var d = await eda.sch_Drc.check(true, false, true) || []; out.drc = d.length; for (var q = 0; q < d.length; q++) { var rr = String(d[q].rule); out.rules[rr] = (out.rules[rr] || 0) + 1; } } catch (e) {}
try { var l = await edaEsbuildExportName.lintJSON(); var tot = 0; for (var z in (l.counts || {})) tot += l.counts[z]; out.lint = { total: tot, counts: l.counts, version: l.version }; } catch (e) {}
try { var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(); if (img && img.arrayBuffer) { var buf = await img.arrayBuffer(); var by = new Uint8Array(buf); var s = ""; for (var z2 = 0; z2 < by.length; z2++) s += String.fromCharCode(by[z2]); out.png = btoa(s); } } catch (e) {}
return out;
