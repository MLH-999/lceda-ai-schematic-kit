var out = { info: {}, png: null, lint: null };
var PAGEID = "95dbdc12c9e71ea2";
var tb = null;
try { tb = await eda.dmt_EditorControl.openDocument(PAGEID); } catch (e) {}
try { out.info.act = await eda.dmt_EditorControl.activateDocument(tb); } catch (e) {}
try { await eda.dmt_EditorControl.waitForDocumentReady(tb); } catch (e) {}
await new Promise(function (r) { setTimeout(r, 1200); });
try { await eda.dmt_EditorControl.removeIndicatorMarkers(); out.info.markers = "removed"; } catch (e) {}
try { out.info.zoom = await eda.dmt_EditorControl.zoomToAllPrimitives(tb); } catch (e) { out.info.zoomErr = String(e && e.message || e); }
await new Promise(function (r) { setTimeout(r, 2500); });
try { var l = await edaEsbuildExportName.lintJSON(); var tot = 0; for (var z in (l.counts || {})) tot += l.counts[z]; out.lint = { total: tot, counts: l.counts }; } catch (e) {}
try { await eda.dmt_EditorControl.removeIndicatorMarkers(); } catch (e) {}
await new Promise(function (r) { setTimeout(r, 800); });
try {
  var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(tb);
  if (img && img.arrayBuffer) { var buf = await img.arrayBuffer(); out.info.size = buf.byteLength; var by = new Uint8Array(buf); var s = ""; for (var z2 = 0; z2 < by.length; z2++) s += String.fromCharCode(by[z2]); out.png = btoa(s); }
} catch (e) { out.info.e = String(e && e.message || e); }
return out;
