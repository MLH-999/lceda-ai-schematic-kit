# -*- coding: utf-8 -*-
"""JS stage generators for executor v3 (sub-batched, checkpoint-friendly, no close/open in normal batches).

Design notes
------------
* Every stage returns `fp` = a state fingerprint computed from the actual EDA state (parts+coords+rot,
  flags anchors, wire segments with net names, label anchors). Python side stores it in the checkpoint;
  `00_open` recomputes it to reconcile checkpoint vs actual state.
* Normal batches: write -> save -> waitForAllDocsConsistent -> read back -> netcheck -> DRC/lint -> screenshot.
  They do NOT close/reopen the document.  A full close/reopen is done only at `01_clear_finalize` and
  `05_final_read`, plus as a bounded recovery when a read fails.
* Route work is split into deterministic sub-batches (kinds: wires / flags / labels) of limited size.
"""
import json


def J(x):
    return json.dumps(x, ensure_ascii=False)


def prelude(plan):
    return (
        'var PID=' + J(plan['projectUuid']) + ', SCH=' + J(plan['schematicName']) + ', PAGE=' + J(plan['pageName']) + ', PAGEID=' + J(plan['pageUuid']) + ';\n' + r'''
function sleep(ms){ return new Promise(function(r){ setTimeout(r, ms); }); }
var TB = null;
async function openPage(){
  for(var i=0;i<14;i++){
    try{ var info=await eda.dmt_Project.getCurrentProjectInfo(); if(info && String(info.uuid)===PID) break; }catch(e){}
    try{ await eda.dmt_Project.openProject(PID); }catch(e){}
    await sleep(1500);
  }
  try{ await eda.dmt_Project.waitForReady(); }catch(e){}
  await sleep(300);
  for(var k=0;k<12;k++){
    try{ TB = await eda.dmt_EditorControl.openDocument(PAGEID); }catch(e){}
    await sleep(400);
    try{ var st=await eda.dmt_EditorControl.getDocumentReadyState(PAGEID); if(String(st)==='ready') break; }catch(e){}
  }
  try { await eda.dmt_EditorControl.activateDocument(TB || PAGEID); } catch(e){}
  try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch(e){}
  await sleep(500);
  try{ var cc0=await eda.sch_PrimitiveComponent.getAll(); }catch(e){
    await sleep(1000);
    try{ TB = await eda.dmt_EditorControl.openDocument(PAGEID); }catch(e2){}
    await sleep(600);
    try{ await eda.dmt_EditorControl.activateDocument(TB || PAGEID); }catch(e3){}
    await sleep(800);
  }
}
async function shot(){
  try { await eda.dmt_EditorControl.zoomToAllPrimitives(TB || PAGEID); await sleep(800); var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(TB || PAGEID); if(img && img.arrayBuffer){ var buf = await img.arrayBuffer(); var by = new Uint8Array(buf); var s=''; for(var z=0; z<by.length; z++) s += String.fromCharCode(by[z]); return {size: buf.byteLength, b64: btoa(s)}; } } catch(e){ return {err: String(e && e.message || e).slice(0,120)}; }
  return null;
}
async function readWires(){ var ws = (await eda.sch_PrimitiveWire.getAll()) || []; return ws.map(function(w){ return {id:w.primitiveId, net:w.net, line:w.line}; }); }
async function readParts(){ var cs = (await eda.sch_PrimitiveComponent.getAll()) || []; var out={parts:[], flags:[]}; for(var i=0;i<cs.length;i++){ var t=String(cs[i].componentType||''); if(t==='part') out.parts.push({ref:String(cs[i].designator), x:cs[i].x, y:cs[i].y, rot:cs[i].rotation, id:cs[i].primitiveId}); else if(t==='netflag') out.flags.push({x:cs[i].x, y:cs[i].y, net:cs[i].net||'', id:cs[i].primitiveId}); } return out; }
async function readLabels(){ var ws = await readWires(); var wids={}; for(var i=0;i<ws.length;i++) wids[ws[i].id]=1; var at = (await eda.sch_PrimitiveAttribute.getAll()) || []; var out=[]; for(var k=0;k<at.length;k++){ if(String(at[k].key)==='Name' && at[k].value && wids[at[k].parentPrimitiveId]) out.push({net:String(at[k].value), x:at[k].x, y:at[k].y, id:at[k].primitiveId}); } return out; }
async function readNetlist(){ try{ var nl = JSON.parse(String(await eda.sch_Netlist.getNetlist('JLCEDA'))); var out={}; for(var k in nl.components){ var c=nl.components[k], pr=c.props||{}, d=String(pr.Designator||''); var pm=c.pinInfoMap||{}, row={}; for(var pn in pm) row[String(pm[pn].number)]=String(pm[pn].net||''); out[d]=row; } return out; }catch(e){ return {err:String(e&&e.message||e).slice(0,120)}; } }
async function readLint(){ try{ var l=await edaEsbuildExportName.lintJSON(); var tot=0; for(var z in (l.counts||{})) tot+=l.counts[z]; return {total:tot, counts:l.counts, findings:(l.findings||[]).slice(0,20).map(function(f){return f.rule+'|'+String(f.message||'').slice(0,90);})}; }catch(e){ return {err:String(e&&e.message||e).slice(0,120)}; } }
async function readDrc(){ try{ var d=(await eda.sch_Drc.check(true,false,true))||[]; var rules={}; for(var i=0;i<d.length;i++){ var r=String(d[i].rule||''); rules[r]=(rules[r]||0)+1; } return {total:d.length, rules:rules, detail:d.slice(0,15).map(function(x){return String(x.rule||'')+':'+(x.primitives||[]).map(function(q){return String(q.designator||q.name||'')}).join('|').slice(0,60);})}; }catch(e){ return {err:String(e&&e.message||e).slice(0,120)}; } }
function fnv(s){ var h=2166136261; for(var i=0;i<s.length;i++){ h ^= s.charCodeAt(i); h = Math.imul(h,16777619); } return (h>>>0).toString(16); }
function r1(x){ return Math.round(x*10)/10; }
async function stateFp(){
  var st = await readParts(); var ws = await readWires(); var l = await readLabels();
  var parts = st.parts.map(function(p){return p.ref+'@'+p.x+','+p.y+','+p.rot;}).sort().join(';');
  var fl = st.flags.map(function(f){return f.x+','+f.y;}).sort().join(';');
  var segs=[]; for(var i=0;i<ws.length;i++){ var ln=ws[i].line||[]; var nm=String(ws[i].net||''); for(var k=0;k+3<ln.length;k+=4){ segs.push(nm+':'+r1(ln[k])+','+r1(ln[k+1])+','+r1(ln[k+2])+','+r1(ln[k+3])); } }
  segs.sort();
  var labs = l.map(function(x){return x.net+'@'+r1(x.x)+','+r1(x.y);}).sort().join(';');
  var raw = parts+'|'+fl+'|'+segs.join(';')+'|'+labs;
  return {fp: 'p'+st.parts.length+' f'+st.flags.length+' w'+ws.length+' s'+segs.length+' l'+l.length+' h'+fnv(raw), parts:st.parts.length, flags:st.flags.length, wires:ws.length, segs:segs.length, labels:l.length, partsHash:fnv(parts), segHash:fnv(segs.join(';')), labHash:fnv(labs)};
}
function segsOf(pts){ var out=[]; for(var i=0;i+3<pts.length;i+=2) out.push([[pts[i],pts[i+1]],[pts[i+2],pts[i+3]]]); return out; }
function flatten(wires){ var out=[]; for(var i=0;i<wires.length;i++){ var ln=wires[i].line||[]; for(var k=0;k+3<ln.length;k+=4) out.push([[ln[k],ln[k+1]],[ln[k+2],ln[k+3]]]); } return out; }
function coveredBy(pts, cur){
  var pseg=segsOf(pts);
  for(var i=0;i<pseg.length;i++){
    var a=pseg[i][0], b=pseg[i][1];
    var dx=b[0]-a[0], dy=b[1]-a[1]; if(Math.abs(dx)+Math.abs(dy)<1e-9) continue;
    var iv=[];
    for(var j=0;j<cur.length;j++){
      var c=cur[j][0], d=cur[j][1];
      if(Math.abs(dx)<1e-9){
        if(Math.abs(c[0]-a[0])>0.05 || Math.abs(d[0]-a[0])>0.05) continue;
        var lo=Math.min(c[1],d[1]), hi=Math.max(c[1],d[1]);
        var t0=(lo-a[1])/dy, t1=(hi-a[1])/dy; if(t0>t1){var tt=t0;t0=t1;t1=tt;}
        t0=Math.max(0,t0); t1=Math.min(1,t1); if(t1>t0) iv.push([t0,t1]);
      } else {
        if(Math.abs(c[1]-a[1])>0.05 || Math.abs(d[1]-a[1])>0.05) continue;
        var lo2=Math.min(c[0],d[0]), hi2=Math.max(c[0],d[0]);
        var u0=(lo2-a[0])/dx, u1=(hi2-a[0])/dx; if(u0>u1){var tt2=u0;u0=u1;u1=tt2;}
        u0=Math.max(0,u0); u1=Math.min(1,u1); if(u1>u0) iv.push([u0,u1]);
      }
    }
    if(!iv.length) return false;
    iv.sort(function(x,y){return x[0]-y[0];});
    var cover=0;
    for(var q=0;q<iv.length;q++){ if(iv[q][0] <= cover+0.02){ if(iv[q][1]>cover) cover=iv[q][1]; } }
    if(cover < 0.98) return false;
  }
  return true;
}
function addPinAt(PINS, x, y, acc){ for(var r in PINS){ for(var pn in PINS[r]){ var p=PINS[r][pn]; if(Math.abs(p[0]-x)<0.6 && Math.abs(p[1]-y)<0.6) acc[r+'.'+pn]=1; } } }
''')


def stage_open(plan):
    return prelude(plan) + r'''
await openPage(); await sleep(500);
var st = await readParts(); var ws = await readWires(); var l = await readLabels(); var f = await stateFp();
return {at: new Date().toISOString(), fp:f.fp, counts:{parts:st.parts.length, flags:st.flags.length, wires:ws.length, segs:f.segs, labels:l.length},
        parts:st.parts.map(function(p){return p.ref+'@'+p.x+','+p.y+','+p.rot;}).sort(),
        flags:st.flags.map(function(q){return q.x+','+q.y;}).sort()};
'''


def stage_clear_batch(plan, max_w=8, max_p=4):
    return prelude(plan) + '\nvar MAXW=' + str(max_w) + ', MAXP=' + str(max_p) + ';\n' + r"""
await openPage(); await sleep(200);
var ws = (await eda.sch_PrimitiveWire.getAll()) || [];
var delW=0;
for(var i=0;i<ws.length && i<MAXW;i++){ try{ await eda.sch_PrimitiveWire.delete(ws[i].primitiveId); delW++; }catch(e){} await sleep(40); }
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
var ps = cs.filter(function(c){ var t=String(c.componentType||''); return t==='part'||t==='netflag'; });
var delP=0;
for(var k=0;k<ps.length && k<MAXP;k++){ try{ await eda.sch_PrimitiveComponent.delete(ps[k].primitiveId); delP++; }catch(e){} await sleep(60); }
await sleep(300);
var ws2 = (await eda.sch_PrimitiveWire.getAll()) || [];
var cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var ps2 = cs2.filter(function(c){ var t=String(c.componentType||''); return t==='part'||t==='netflag'; });
return {at:new Date().toISOString(), delW:delW, delP:delP, wiresLeft:ws2.length, partsLeft:ps2.length};
"""


def stage_clear_finalize(plan):
    return prelude(plan) + r'''
await openPage(); await sleep(300);
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.dmt_EditorControl.closeDocument(PAGEID); }catch(e){}
await sleep(1000);
await openPage(); await sleep(1800); try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){} await sleep(400);
var st = await readParts(); var ws2 = await readWires(); var f = await stateFp();
return {at:new Date().toISOString(), cleared: (st.parts.length===0 && st.flags.length===0 && ws2.length===0), parts:st.parts.length, flags:st.flags.length, wires:ws2.length, fp:f.fp, counts:{parts:st.parts.length, flags:st.flags.length, wires:ws2.length}};
'''


def stage_place(plan, batch):
    parts = [p for p in plan['parts'] if p['ref'] in batch['refs']]
    exp_pins = {p['ref']: plan['pins'][p['ref']] for p in parts}
    return prelude(plan) + '\nvar BATCH=' + J(parts) + ';\nvar EXPINS=' + J(exp_pins) + ';\nvar PLANPARTS=' + J(plan['parts']) + ';\n' + r'''
await openPage(); await sleep(250);
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
var have = {}; for(var i=0;i<cs.length;i++){ if(String(cs[i].componentType)==='part') have[String(cs[i].designator)]=cs[i]; }
var added=[], skipped=[], fails=[];
for(var b=0;b<BATCH.length;b++){
  var p=BATCH[b];
  if(have[p.ref]){ skipped.push(p.ref); continue; }
  var dev=null; try{ dev=await eda.lib_Device.getByLcscIds(p.lcsc); }catch(e){}
  if(!dev){ fails.push(p.ref+':noDev'); continue; }
  var ok=false;
  for(var at=0; at<3 && !ok; at++){
    try{ var rr=await eda.sch_SourcePrimitiveComponent.add({projectId:PID, schematicName:SCH, pageName:PAGE, libraryUuid:dev.libraryUuid, name:dev.name, x:p.x, y:p.y, designator:p.ref, rotation:p.rot}); if(rr&&rr.ok) ok=true; }catch(e){ await sleep(300); }
  }
  if(ok) added.push(p.ref); else fails.push(p.ref+':add');
  await sleep(60);
}
await sleep(150);
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){}
await sleep(250);
var st = await readParts(); var byRef = {}; st.parts.forEach(function(q){ byRef[q.ref]=q; });
var pinMismatch = [];
for(var r in EXPINS){
  var c = byRef[r]; if(!c){ pinMismatch.push(r+':missing'); continue; }
  var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.id)) || [];
  var exp = EXPINS[r]; var seen = {};
  for(var q=0;q<ps.length;q++){ var pn=String(ps[q].pinNumber); seen[pn]=1; var e=exp[pn]; if(!e){ pinMismatch.push(r+'.'+pn+':unexpected'); continue; } if(Math.abs(ps[q].x-e[0])>0.51 || Math.abs(ps[q].y-e[1])>0.51) pinMismatch.push(r+'.'+pn+':'+ps[q].x+','+ps[q].y+'!='+e[0]+','+e[1]); }
  for(var k in exp) if(!seen[k]) pinMismatch.push(r+'.'+k+':absent');
}
var coordMismatch=[];
for(var i2=0;i2<PLANPARTS.length;i2++){ var pp=PLANPARTS[i2]; var c2=byRef[pp.ref]; if(c2 && (Math.abs(c2.x-pp.x)>0.51||Math.abs(c2.y-pp.y)>0.51||Number(c2.rot)!==Number(pp.rot))) coordMismatch.push(pp.ref+':'+c2.x+','+c2.y+','+c2.rot); }
var png = await shot();
var f = await stateFp();
return {at:new Date().toISOString(), added:added, skipped:skipped, fails:fails, partsNow:Object.keys(byRef).length, pinMismatch:pinMismatch, coordMismatch:coordMismatch, fp:f.fp, counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}, png:png};
'''


def stage_route_sub(plan, sub):
    """sub: {block, idx, kind:'wires'|'flags'|'labels', items:[...]}"""
    pins = plan['pins']
    return prelude(plan) + '\nvar SUB=' + J({'block': sub['block'], 'idx': sub['idx'], 'kind': sub['kind']}) + ';\nvar ITEMS=' + J(sub['items']) + ';\nvar PINS=' + J(pins) + ';\nvar ROT=' + J(plan.get('pinRot', {})) + ';\nvar TARGET=' + J(plan['targetNetlist']) + ';\n' + r'''
await openPage(); await sleep(250);
var curWires = await readWires(); var cur = flatten(curWires);
var created=[], skipped=[], fails=[];
var touched={};
if(SUB.kind==='wires'){
  for(var w=0; w<ITEMS.length; w++){
    var it=ITEMS[w];
    if(coveredBy(it.pts, cur)){ skipped.push(w); continue; }
    var ok=false, le='';
    for(var at=0; at<4 && !ok; at++){
      try{ var wr = it.net ? await eda.sch_PrimitiveWire.create(it.pts, it.net) : await eda.sch_PrimitiveWire.create(it.pts); ok=true; }catch(e){ le=String(e&&e.message||e).slice(0,60); await sleep(500); }
    }
    if(ok){ created.push(w); var ss=segsOf(it.pts); for(var q=0;q<ss.length;q++) cur.push(ss[q]); }
    else fails.push({i:w, net:it.net, why:it.why, err:le});
    addPinAt(PINS, it.pts[0], it.pts[1], touched); addPinAt(PINS, it.pts[it.pts.length-2], it.pts[it.pts.length-1], touched);
    await sleep(120);
  }
} else if(SUB.kind==='flags'){
  var st0 = await readParts(); var fl = st0.flags.map(function(f){ return [f.x, f.y]; });
  for(var i=0;i<ITEMS.length;i++){
    var fx=ITEMS[i].x, fy=ITEMS[i].y, hit=false;
    for(var j=0;j<fl.length;j++){ if(Math.abs(fl[j][0]-fx)<0.51 && Math.abs(fl[j][1]-fy)<0.51){ hit=true; break; } }
    if(hit){ skipped.push(i); continue; }
    var okF=false;
    for(var at2=0; at2<3 && !okF; at2++){
      try{ var rf=await eda.sch_SourcePrimitiveComponent.addNetFlag({projectId:PID, schematicName:SCH, pageName:PAGE, type:'Ground', net:'GND', x:fx, y:fy, rotation:180}); if(rf&&rf.ok) okF=true; }catch(e){ await sleep(300); }
    }
    if(okF){ created.push(i); fl.push([fx,fy]); addPinAt(PINS, fx, fy, touched); } else fails.push({i:i, x:fx, y:fy});
    await sleep(120);
  }
} else if(SUB.kind==='labels'){
  var labs = await readLabels();
  for(var i3=0;i3<ITEMS.length;i3++){
    var lb=ITEMS[i3]; var xy=PINS[lb.ref][lb.pin];
    var rot=ROT[lb.ref+'.'+lb.pin]||0; var dir={0:[1,0],90:[0,1],180:[-1,0],270:[0,-1]}[rot]||[1,0];
    var ex=xy[0]+30*dir[0], ey=xy[1]+30*dir[1];
    var hit2=false;
    for(var j2=0;j2<labs.length;j2++){ if(labs[j2].net===lb.net && Math.abs(labs[j2].x-ex)<0.8 && Math.abs(labs[j2].y-ey)<0.8){ hit2=true; break; } }
    if(hit2){ skipped.push(i3); touched[lb.ref+'.'+lb.pin]=1; continue; }
    var okL=false;
    for(var at3=0; at3<3 && !okL; at3++){
      try{ var lr=await eda.sch_SourcePrimitiveAttribute.addNetLabel({projectId:PID, schematicName:SCH, pageName:PAGE, net:lb.net, x:xy[0], y:xy[1], rotation:0}); if(lr&&lr.ok) okL=true; }catch(e){ await sleep(300); }
    }
    if(okL) created.push(i3); else fails.push({i:i3, net:lb.net, ref:lb.ref, pin:lb.pin});
    touched[lb.ref+'.'+lb.pin]=1;
    await sleep(100);
  }
}
await sleep(150);
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){}
await sleep(200);
var ws2 = await readWires(); var labs2 = await readLabels(); var st2 = await readParts();
var nl = await readNetlist();
var mismatch=[]; var checked=0;
var pending=[]; for(var k in touched){ checked++; var parts=k.split('.'); var ref=parts[0], pn=parts.slice(1).join('.'); var act=''; try{ act=(nl[ref]||{})[pn]||''; }catch(e){} if(String(act)!==String(TARGET[k]||'')){ if(act==='' || act.charAt(0)==='$') pending.push(k); else mismatch.push(k+' target='+(TARGET[k]||'')+' actual='+act); } }
var drc=await readDrc(); var lint=await readLint();
var png = await shot();
var f = await stateFp();
var segs=0; for(var i4=0;i4<ws2.length;i4++) segs += Math.floor((ws2[i4].line||[]).length/4);
return {at:new Date().toISOString(), kind:SUB.kind, block:SUB.block, idx:SUB.idx, created:created, skipped:skipped, fails:fails, netcheck:{checked:checked, mismatch:mismatch, pending:pending}, drc:drc, lint:lint, fp:f.fp, counts:{parts:st2.parts.length, flags:st2.flags.length, wires:ws2.length, segs:segs, labels:labs2.length}, png:png};
'''


def stage_block_check(plan, keys):
    """Read-only block-level check: compare netlist for pins touched by a route block; DRC/lint."""
    return prelude(plan) + '\nvar KEYS=' + J(list(keys)) + ';\nvar TARGET=' + J(plan['targetNetlist']) + ';\n' + r'''
await openPage(); await sleep(200);
var nl=await readNetlist();
var mismatch=[]; var checked=0;
for(var i=0;i<KEYS.length;i++){
  var k=KEYS[i]; checked++;
  var p=k.split('.'); var ref=p[0], pn=p.slice(1).join('.');
  var act=''; try{ act=(nl[ref]||{})[pn]||''; }catch(e){}
  if(String(act)!==String(TARGET[k]||'')) mismatch.push(k+' target='+(TARGET[k]||'')+' actual='+act);
}
var drc=await readDrc(); var lint=await readLint();
var f=await stateFp();
return {at:new Date().toISOString(), netcheck:{checked:checked, mismatch:mismatch}, drc:drc, lint:lint, fp:f.fp, counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}};
'''


def stage_nc(plan, keys):
    """keys: list of 'ref.pin' strings to set NoConnect."""
    return prelude(plan) + '\nvar NC=' + J(keys) + ';\n' + r'''
await openPage(); await sleep(200);
var st=await readParts(); var byRef={}; st.parts.forEach(function(q){byRef[q.ref]=q;});
var need={}; NC.forEach(function(k){need[k]=1;});
var attrs=(await eda.sch_PrimitiveAttribute.getAll())||[];
var pinIdBy={}; // "ref.pin" -> attr parentPrimitiveId
for(var i=0;i<attrs.length;i++){ if(String(attrs[i].key)!=='Pin Number') continue; var par=String(attrs[i].parentPrimitiveId||''); var ref=null; for(var r in byRef){ if(par.indexOf(byRef[r].id)===0){ ref=r; break; } } if(ref) pinIdBy[ref+'.'+String(attrs[i].value)]=par; }
var done=0, skipped=0, fails=[];
for(var j=0;j<NC.length;j++){
  var k=NC[j]; var pp=k.split('.'); var ref=pp[0], pn=pp.slice(1).join('.');
  var c=byRef[ref]; if(!c){ fails.push(k+':noPart'); continue; }
  var ps=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.id))||[];
  var cur=null; for(var q=0;q<ps.length;q++){ if(String(ps[q].pinNumber)===pn){ cur=ps[q]; break; } }
  if(!cur){ fails.push(k+':noPin'); continue; }
  if(cur.noConnected){ skipped++; continue; }
  var pid=pinIdBy[k];
  if(!pid){ fails.push(k+':noPinId'); continue; }
  var ok=false;
  for(var at=0; at<3 && !ok; at++){ try{ var rn=await eda.sch_SourcePin.setNoConnect({projectId:PID, schematicName:SCH, pageName:PAGE, primitiveId:c.id, pinId:pid, noConnect:true}); if(rn&&rn.ok) ok=true; }catch(e){} }
  if(ok) done++; else fails.push(k+':setFail');
  await sleep(8);
}
await sleep(150);
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){}
await sleep(200);
// read back NC state of the requested keys only
var st2=await readParts(); var byRef2={}; st2.parts.forEach(function(q){byRef2[q.ref]=q;});
var bad=[]; var ncCount=0;
for(var j2=0;j2<NC.length;j2++){
  var k2=NC[j2]; var p2=k2.split('.'); var ref2=p2[0], pn2=p2.slice(1).join('.');
  var c2=byRef2[ref2]; var ps2=c2?(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c2.id))||[]:[];
  var cur2=null; for(var q2=0;q2<ps2.length;q2++){ if(String(ps2[q2].pinNumber)===pn2){ cur2=ps2[q2]; break; } }
  if(cur2 && cur2.noConnected) ncCount++; else bad.push(k2);
}
var f=await stateFp();
return {at:new Date().toISOString(), done:done, skipped:skipped, fails:fails, ncCount:ncCount, bad:bad, fp:f.fp, counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}};
'''


def stage_attr(plan, refs):
    return prelude(plan) + '\nvar ATTRREFS=' + J(list(refs)) + ';\n' + r'''
await openPage(); await sleep(200);
var st=await readParts(); var byRef={}; st.parts.forEach(function(q){byRef[q.ref]=q;});
var changed=0, skipped=0, noValue=[], problems=[];
for(var t=0;t<ATTRREFS.length;t++){
  var ref=ATTRREFS[t]; var c=byRef[ref]; if(!c){ problems.push(ref+':noPart'); continue; }
  var at6=(await eda.sch_PrimitiveAttribute.getAll(c.id))||[];
  var nameA=null, valA=null;
  for(var a=0;a<at6.length;a++){ var kk=String(at6[a].key); if(kk==='Name') nameA=at6[a]; if(kk==='Value') valA=at6[a]; }
  if(!nameA){ problems.push(ref+':noName'); continue; }
  if(!valA){ noValue.push(ref); var needH=(nameA.valueVisible!==false || nameA.keyVisible!==false); if(needH){ try{ await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId,{valueVisible:false,keyVisible:false}); changed++; }catch(e){ problems.push(ref+':modNameFail'); } } else skipped++; await sleep(10); continue; }
  var needName = (String(nameA.value)!==String(valA.value)) || nameA.valueVisible===true || nameA.keyVisible===true;
  var needVal = valA.valueVisible!==true || valA.keyVisible===true;
  if(needName){ try{ await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, {value:String(valA.value), valueVisible:false, keyVisible:false}); changed++; }catch(e){ problems.push(ref+':nameFail'); } }
  if(needVal){ try{ await eda.sch_PrimitiveAttribute.modify(valA.primitiveId, {valueVisible:true, keyVisible:false}); changed++; }catch(e){ problems.push(ref+':valFail'); } }
  if(!needName && !needVal) skipped++;
  await sleep(10);
}
await sleep(150);
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){}
await sleep(200);
// readback of requested refs
var st2=await readParts(); var byRef2={}; st2.parts.forEach(function(q){byRef2[q.ref]=q;});
var viol=[];
for(var t2=0;t2<ATTRREFS.length;t2++){
  var r2=ATTRREFS[t2]; var c2=byRef2[r2]; if(!c2){ viol.push(r2+':missing'); continue; }
  var a7=(await eda.sch_PrimitiveAttribute.getAll(c2.id))||[]; var nA=null, vA=null;
  for(var b=0;b<a7.length;b++){ if(String(a7[b].key)==='Name') nA=a7[b]; if(String(a7[b].key)==='Value') vA=a7[b]; }
  if(!nA){ viol.push(r2+':noName'); continue; }
  if(!vA){ if(nA.valueVisible!==false) viol.push(r2+':nameVisibleNoValue'); continue; }
  if(String(nA.value)!==String(vA.value) || nA.valueVisible!==false || vA.valueVisible!==true) viol.push(r2+':attrMismatch');
}
var f=await stateFp();
return {at:new Date().toISOString(), changed:changed, skipped:skipped, noValue:noValue, problems:problems, violations:viol, fp:f.fp, counts:{parts:f.parts, flags:f.flags, wires:f.wires, segs:f.segs, labels:f.labels}};
'''


def stage_final_read(plan):
    return prelude(plan) + r'''
await openPage(); await sleep(700);
try{ await eda.sch_Document.save(); }catch(e){}
await sleep(200);
try{ await eda.dmt_EditorControl.closeDocument(PAGEID); }catch(e){}
await sleep(900);
await openPage(); await sleep(2000);
try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){} await sleep(400);
var st = await readParts(); var ws = await readWires(); var labels = await readLabels();
var pinsAll = {}; var attrState = {};
for(var i=0;i<st.parts.length;i++){
  var c=st.parts[i];
  var ps=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.id))||[];
  var row={}; for(var q=0;q<ps.length;q++){ row[String(ps[q].pinNumber)]={x:ps[q].x, y:ps[q].y, nc: !!ps[q].noConnected}; }
  pinsAll[c.ref]=row;
  var a8=(await eda.sch_PrimitiveAttribute.getAll(c.id))||[];
  var nA=null, vA=null; for(var b=0;b<a8.length;b++){ if(String(a8[b].key)==='Name') nA=a8[b]; if(String(a8[b].key)==='Value') vA=a8[b]; }
  attrState[c.ref]={name:nA?String(nA.value):null, nameVisible:nA?nA.valueVisible:null, value:vA?String(vA.value):null, valueVisible:vA?vA.valueVisible:null};
}
var drc=await readDrc(); var lint=await readLint(); var nl=await readNetlist();
var texts=null; try{ var sn=await edaEsbuildExportName.snapshot(); texts=(sn.texts||[]).map(function(t){ return {text:String(t.text||''), box:t.box, owner:t.owner||null}; }); }catch(e){ texts={err:String(e&&e.message||e).slice(0,100)}; }
var png=await shot();
var pngExport=null;
try{ var ff=await eda.sch_ManufactureData.getPngFile('final.png',{width:2400}); if(ff){ var bb=await ff.arrayBuffer(); var bv=new Uint8Array(bb); var ssx=''; for(var zi=0; zi<bv.length; zi++) ssx+=String.fromCharCode(bv[zi]); pngExport={size:bv.length, b64:btoa(ssx), type:String(ff.type||''), name:String(ff.name||'')}; } }catch(e){ pngExport={err:String(e&&e.message||e).slice(0,160), size:0}; }
var segs=0; for(var i2=0;i2<ws.length;i2++) segs += Math.floor((ws[i2].line||[]).length/4);
var f = await stateFp();
return {at:new Date().toISOString(), fp:f.fp, parts:st.parts, flags:st.flags, wires:ws, labels:labels, pins:pinsAll, attrs:attrState, drc:drc, lint:lint, netlist:nl, texts:texts, segs:segs, png:png, pngExport:pngExport, counts:{parts:st.parts.length, flags:st.flags.length, wires:ws.length, segs:segs, labels:labels.length}};
'''
