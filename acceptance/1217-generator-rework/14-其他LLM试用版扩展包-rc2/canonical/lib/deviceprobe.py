# -*- coding: utf-8 -*-
"""deviceprobe.py — JS builders for `device_tool.py inspect` (v3.1.0-rc2).

Two acquisition paths:

  A. READ-ONLY device library API (preferred; no page is touched):
       eda.lib_Device.getByLcscIds(lcsc, undefined, true)   -> device summary (allowMultiMatch for
                                                                 uniqueness check)
       dev.association.symbol {uuid, libraryUuid}
       eda.lib_Symbol.getGeometry(symbolUuid, libraryUuid)   -> bodyBBox {minX,minY,maxX,maxY},
                                                                 pins [{pinNumber,x,y,rotation,side,...}]
     Everything here is read-only.

  B. SCRATCH fallback (ONLY when the library API cannot give the geometry, and the user explicitly
     authorised a scratch BLANK page): open that page -> place the device at (X0,Y0) rot 0 ->
     read pins via sch_PrimitiveComponent.getAllPinsByPrimitiveId + sch_Primitive.getPrimitivesBBox
     -> delete it -> verify the scratch page is empty again.  The formal schematic page is never
     opened or written by this path.

`device_tool.py` calls these as separate invokes (labels `device_probe:<lcsc>`, `scratch_open`,
`scratch_place:<lcsc>`, `scratch_read`, `scratch_cleanup`, `scratch_verify`) and does the
local/rot conversion in Python (lib/devicegeom.py).
"""
import json

X0, Y0 = 1000, 1000          # scratch placement origin (10mil units, well inside a blank page)
SCRATCH_REF = 'SCRATCH1'


def J(x):
    return json.dumps(x, ensure_ascii=False)


def js_probe_device(lcsc):
    """Read-only library probe. Returns {ok, reason?, name, libraryUuid, footprint, symbol,
    rawPins:[{pinNumber,x,y,rotation,side,pinName}], bodyBBox:[minX,minY,maxX,maxY], errs[]}."""
    return ('var LCSC=' + J(lcsc) + ';\n' + r'''
var out={ok:false, method:'lib', lcsc:LCSC, errs:[]};
if(!LCSC || !String(LCSC).trim()){ out.reason='LCSC_MISSING'; return out; }
var res=null;
try{ res = await eda.lib_Device.getByLcscIds(LCSC, undefined, true); }
catch(e){ out.errs.push('getByLcscIds: '+String(e&&e.message||e).slice(0,140)); out.reason='LIB_API_ERROR'; return out; }
if(res===undefined || res===null){ out.reason='LCSC_NOT_FOUND'; return out; }
var list = Array.isArray(res) ? res : [res];
if(list.length===0){ out.reason='LCSC_NOT_FOUND'; return out; }
if(list.length>1){ out.reason='DEVICE_NOT_UNIQUE'; out.count=list.length; out.candidates=list.map(function(d){ return String((d&&d.name)||''); }).slice(0,10); return out; }
var dev=list[0];
out.name=String(dev.name||''); out.libraryUuid=String(dev.libraryUuid||''); out.deviceUuid=String(dev.uuid||'');
var as=dev.association||{};
var fp=as.footprint||{};
out.footprint=String(fp.name|| (fp.uuid?fp.uuid:'') || as.footprintUuid || '');
var sy=as.symbol||{};
var symUuid=String(sy.uuid||as.symbolUuid||dev.symbolUuid||'');
var symLib=String(sy.libraryUuid||'');
if(!symUuid || !symLib){ out.reason='SYMBOL_MISSING'; out.errs.push('association.symbol uuid/libraryUuid missing'); return out; }
out.symbol={uuid:symUuid, libraryUuid:symLib, name:String(sy.name||'')};
var g=null;
try{ g = await eda.lib_Symbol.getGeometry(symUuid, symLib); }
catch(e){ out.errs.push('getGeometry: '+String(e&&e.message||e).slice(0,140)); }
if(!g){ out.reason='LIB_GEOMETRY_UNAVAILABLE'; return out; }
var bb=g.bodyBBox||null;
out.bodyBBox = (bb && typeof bb.minX==='number' && typeof bb.maxX==='number' && typeof bb.minY==='number' && typeof bb.maxY==='number') ? [bb.minX,bb.minY,bb.maxX,bb.maxY] : null;
var arr=g.pins||[]; var pins=[];
for(var i=0;i<arr.length;i++){
  var p=arr[i]; if(!p) continue;
  pins.push({pinNumber:String(p.pinNumber==null?'':p.pinNumber), x:p.x, y:p.y, rotation:p.rotation, side:String(p.side||''), pinName:String(p.pinName||'')});
}
out.rawPins=pins;
out.ok = true;
return out;
''')


def js_scratch_open(page_uuid):
    return ('var SCRATCH=' + J(page_uuid) + ';\n' + r'''
var out={ok:false, pageUuid:SCRATCH, errs:[]};
if(!SCRATCH){ out.reason='SCRATCH_PAGE_MISSING'; return out; }
try{ await eda.dmt_EditorControl.openDocument(SCRATCH); }catch(e){ out.errs.push('openDocument: '+String(e&&e.message||e).slice(0,120)); }
await sleep(600);
try{ await eda.dmt_EditorControl.waitForDocumentReady(SCRATCH); }catch(e){}
await sleep(400);
var cur=null;
try{ cur = await eda.dmt_Schematic.getCurrentSchematicPageInfo(); }catch(e){ out.errs.push('pageInfo: '+String(e&&e.message||e).slice(0,120)); }
out.pageUuid = cur ? String(cur.uuid||'') : '';
out.pageName = cur ? String(cur.name||'') : '';
var cs=(await eda.sch_PrimitiveComponent.getAll()) || [];
var ps=cs.filter(function(c){ var t=String(c.componentType||''); return t==='part'||t==='netflag'; });
out.parts=ps.length;
out.partRefs=ps.map(function(c){ return String(c.designator||''); }).slice(0,50);
out.ok = (out.pageUuid === SCRATCH);
return out;
''')


def js_scratch_place(lcsc):
    return ('var LCSC=' + J(lcsc) + ', SX=' + str(X0) + ', SY=' + str(Y0) + ', SREF=' + J(SCRATCH_REF) + ';\n' + r'''
var out={ok:false, errs:[]};
var dev=null;
try{ dev = await eda.lib_Device.getByLcscIds(LCSC); }catch(e){ out.errs.push('getByLcscIds: '+String(e&&e.message||e).slice(0,120)); }
if(!dev){ out.reason='LCSC_NOT_FOUND'; return out; }
var pi=null, pg=null, si=null;
try{ pi = await eda.dmt_Project.getCurrentProjectInfo(); }catch(e){}
try{ pg = await eda.dmt_Schematic.getCurrentSchematicPageInfo(); }catch(e){}
try{ if(pg && pg.parentSchematicUuid){ si = await eda.dmt_Schematic.getSchematicInfo(pg.parentSchematicUuid); } }catch(e){}
if(!pi || !pg || !si){ out.reason='SCRATCH_CONTEXT_UNREADABLE'; return out; }
var ctx={projectId:String(pi.uuid||''), schematicName:String(si.name||''), pageName:String(pg.name||'')};
var rr=null;
for(var at=0; at<3 && !rr; at++){
  try{ rr = await eda.sch_SourcePrimitiveComponent.add({projectId:ctx.projectId, schematicName:ctx.schematicName, pageName:ctx.pageName, libraryUuid:String(dev.libraryUuid||''), name:String(dev.name||''), x:SX, y:SY, designator:SREF, rotation:0}); }
  catch(e){ out.errs.push('add: '+String(e&&e.message||e).slice(0,140)); await sleep(250); }
}
if(!rr || !rr.ok){ out.reason='SCRATCH_PLACE_FAILED'; return out; }
await sleep(200);
var cs=(await eda.sch_PrimitiveComponent.getAll()) || [];
var comp=null;
for(var i=0;i<cs.length;i++){ if(String(cs[i].designator||'')===SREF){ comp=cs[i]; break; } }
if(!comp){ out.reason='SCRATCH_PLACE_NOT_FOUND'; return out; }
out.ok=true; out.id=String(comp.primitiveId||''); out.x=comp.x; out.y=comp.y; out.rot=comp.rotation;
return out;
''')


def js_scratch_read():
    return ('var SREF=' + J(SCRATCH_REF) + ';\n' + r'''
var out={ok:false, errs:[]};
var cs=(await eda.sch_PrimitiveComponent.getAll()) || [];
var comp=null;
for(var i=0;i<cs.length;i++){ if(String(cs[i].designator||'')===SREF){ comp=cs[i]; break; } }
if(!comp){ out.reason='SCRATCH_PLACE_NOT_FOUND'; return out; }
var id=String(comp.primitiveId||'');
out.x=comp.x; out.y=comp.y; out.rot=comp.rotation;
var ps=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(id)) || [];
out.pins=ps.map(function(p){ return {pinNumber:String(p.pinNumber==null?'':p.pinNumber), x:p.x, y:p.y, rotation:p.rotation, pinName:String(p.pinName||'')}; });
var bb=null;
try{ bb = await eda.sch_Primitive.getPrimitivesBBox([id]); }catch(e){ out.errs.push('bbox: '+String(e&&e.message||e).slice(0,120)); }
out.bbox = (bb && typeof bb.minX==='number') ? [bb.minX,bb.minY,bb.maxX,bb.maxY] : null;
out.ok = (out.pins.length>0);
return out;
''')


def js_scratch_cleanup():
    return ('var SREF=' + J(SCRATCH_REF) + ';\n' + r'''
var out={ok:false, errs:[]};
var cs=(await eda.sch_PrimitiveComponent.getAll()) || [];
var ids=[]; for(var i=0;i<cs.length;i++){ if(String(cs[i].designator||'')===SREF) ids.push(String(cs[i].primitiveId||'')); }
var deleted=0;
for(var j=0;j<ids.length;j++){ try{ var r=await eda.sch_PrimitiveComponent.delete(ids[j]); if(r!==false) deleted++; }catch(e){ out.errs.push('delete: '+String(e&&e.message||e).slice(0,120)); } }
await sleep(250);
try{ await eda.sch_Document.save(); }catch(e){}
var cs2=(await eda.sch_PrimitiveComponent.getAll()) || [];
var left=cs2.filter(function(c){ var t=String(c.componentType||''); return t==='part'||t==='netflag'; }).length;
out.deleted=deleted; out.remaining=left;
out.ok = (left===0);
return out;
''')


def js_scratch_verify(page_uuid):
    return ('var SCRATCH=' + J(page_uuid) + ';\n' + r'''
var out={ok:false, empty:false, parts:-1, pageUuid:''};
try{ await eda.dmt_EditorControl.openDocument(SCRATCH); }catch(e){}
await sleep(500);
try{ await eda.dmt_EditorControl.waitForDocumentReady(SCRATCH); }catch(e){}
await sleep(300);
try{ var cur=await eda.dmt_Schematic.getCurrentSchematicPageInfo(); out.pageUuid=cur?String(cur.uuid||''):''; }catch(e){}
var cs=(await eda.sch_PrimitiveComponent.getAll()) || [];
out.parts=cs.filter(function(c){ var t=String(c.componentType||''); return t==='part'||t==='netflag'; }).length;
out.empty = (out.parts===0 && out.pageUuid===SCRATCH);
out.ok = out.empty;
return out;
''')


def js_check_lcsc(lcsc):
    """Read-only LCSC part pre-check: exists? unique? name/libraryUuid/footprint. No page touched."""
    return ('var LCSC=' + J(lcsc) + ';\n' + r'''
var out={lcsc:LCSC, exists:false, count:0, unique:false, code:''};
if(!LCSC || !String(LCSC).trim()){ out.code='LCSC_MISSING'; return out; }
var res=null;
try{ res = await eda.lib_Device.getByLcscIds(LCSC, undefined, true); }
catch(e){ out.code='LIB_API_ERROR'; out.err=String(e&&e.message||e).slice(0,160); return out; }
if(res===undefined || res===null){ out.code='LCSC_NOT_FOUND'; return out; }
var list = Array.isArray(res) ? res : [res];
out.count = list.length;
if(list.length===0){ out.code='LCSC_NOT_FOUND'; return out; }
if(list.length>1){ out.exists=true; out.unique=false; out.code='DEVICE_NOT_UNIQUE'; out.candidates=list.map(function(d){ return String((d&&d.name)||''); }).slice(0,10); return out; }
var dev=list[0];
out.exists=true; out.unique=true; out.code='OK';
out.name=String(dev.name||''); out.libraryUuid=String(dev.libraryUuid||''); out.deviceUuid=String(dev.uuid||'');
var as=dev.association||{}; var fp=as.footprint||{};
out.footprint=String(fp.name|| (fp.uuid?fp.uuid:'') || as.footprintUuid || '');
return out;
''')
