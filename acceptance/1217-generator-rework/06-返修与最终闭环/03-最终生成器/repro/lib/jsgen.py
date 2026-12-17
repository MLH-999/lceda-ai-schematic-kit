# -*- coding: utf-8 -*-
"""JS stage generators for the batch/resumable EDA replay."""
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
  await sleep(400);
  for(var k=0;k<12;k++){
    try{ TB = await eda.dmt_EditorControl.openDocument(PAGEID); }catch(e){}
    await sleep(500);
    try{ var st=await eda.dmt_EditorControl.getDocumentReadyState(PAGEID); if(String(st)==='ready') break; }catch(e){}
  }
  try { await eda.dmt_EditorControl.activateDocument(TB || PAGEID); } catch(e){}
  try { await eda.dmt_EditorControl.waitForDocumentReady(PAGEID); } catch(e){}
  await sleep(1000);
  // 兜底：万一 getAll 还报 DOCUMENT_NOT_ACTIVE，重开一次图页再等（不要用 openDocument 返回 token 去查 readyState）
  try{ var cc0=await eda.sch_PrimitiveComponent.getAll(); }catch(e){
    await sleep(1200);
    try{ TB = await eda.dmt_EditorControl.openDocument(PAGEID); }catch(e2){}
    await sleep(700);
    try{ await eda.dmt_EditorControl.activateDocument(TB || PAGEID); }catch(e3){}
    await sleep(900);
  }
}
async function shot(){
  try { await eda.dmt_EditorControl.zoomToAllPrimitives(TB || PAGEID); await sleep(1200); var img = await eda.dmt_EditorControl.getCurrentRenderedAreaImage(TB || PAGEID); if(img && img.arrayBuffer){ var buf = await img.arrayBuffer(); var by = new Uint8Array(buf); var s=''; for(var z=0; z<by.length; z++) s += String.fromCharCode(by[z]); return {size: buf.byteLength, b64: btoa(s)}; } } catch(e){ return {err: String(e && e.message || e).slice(0,120)}; }
  return null;
}
async function readWires(){ var ws = (await eda.sch_PrimitiveWire.getAll()) || []; return ws.map(function(w){ return {id:w.primitiveId, net:w.net, line:w.line}; }); }
async function readParts(){ var cs = (await eda.sch_PrimitiveComponent.getAll()) || []; var out={parts:[], flags:[]}; for(var i=0;i<cs.length;i++){ var t=String(cs[i].componentType||''); if(t==='part') out.parts.push({ref:String(cs[i].designator), x:cs[i].x, y:cs[i].y, rot:cs[i].rotation, id:cs[i].primitiveId}); else if(t==='netflag') out.flags.push({x:cs[i].x, y:cs[i].y, net:cs[i].net||'', id:cs[i].primitiveId}); } return out; }
async function readLabels(){ var ws = await readWires(); var wids={}; for(var i=0;i<ws.length;i++) wids[ws[i].id]=1; var at = (await eda.sch_PrimitiveAttribute.getAll()) || []; var out=[]; for(var k=0;k<at.length;k++){ if(String(at[k].key)==='Name' && at[k].value && wids[at[k].parentPrimitiveId]) out.push({net:String(at[k].value), x:at[k].x, y:at[k].y, id:at[k].primitiveId}); } return out; }
async function readNetlist(){ try{ var nl = JSON.parse(String(await eda.sch_Netlist.getNetlist('JLCEDA'))); var out={}; for(var k in nl.components){ var c=nl.components[k], pr=c.props||{}, d=String(pr.Designator||''); var pm=c.pinInfoMap||{}, row={}; for(var pn in pm) row[String(pm[pn].number)]=String(pm[pn].net||''); out[d]=row; } return out; }catch(e){ return {err:String(e&&e.message||e).slice(0,120)}; } }
async function readLint(){ try{ var l=await edaEsbuildExportName.lintJSON(); var tot=0; for(var z in (l.counts||{})) tot+=l.counts[z]; return {total:tot, counts:l.counts, findings:(l.findings||[]).slice(0,20).map(function(f){return f.rule+'|'+String(f.message||'').slice(0,90);})}; }catch(e){ return {err:String(e&&e.message||e).slice(0,120)}; } }
async function readDrc(){ try{ var d=(await eda.sch_Drc.check(true,false,true))||[]; var rules={}; for(var i=0;i<d.length;i++){ var r=String(d[i].rule||''); rules[r]=(rules[r]||0)+1; } return {total:d.length, rules:rules, detail:d.slice(0,15).map(function(x){return String(x.rule||'')+':'+(x.primitives||[]).map(function(q){return String(q.designator||q.name||'')}).join('|').slice(0,60);})}; }catch(e){ return {err:String(e&&e.message||e).slice(0,120)}; } }
''')


def stage_open(plan):
    return prelude(plan) + r'''
await openPage(); await sleep(800);
var st = await readParts(); var ws = await readWires(); var labels = await readLabels();
return {at: new Date().toISOString(), parts: st.parts, flags: st.flags, wires: ws, labels: labels};
'''


def stage_clear_batch(plan, max_w=8, max_p=4):
    return prelude(plan) + '\nvar MAXW=' + str(max_w) + ', MAXP=' + str(max_p) + ';\n' + r"""
await openPage(); await sleep(400);
var ws = (await eda.sch_PrimitiveWire.getAll()) || [];
var delW=0;
for(var i=0;i<ws.length && i<MAXW;i++){ try{ await eda.sch_PrimitiveWire.delete(ws[i].primitiveId); delW++; }catch(e){} await sleep(40); }
var cs = (await eda.sch_PrimitiveComponent.getAll()) || [];
var ps = cs.filter(function(c){ var t=String(c.componentType||''); return t==='part'||t==='netflag'; });
var delP=0;
for(var k=0;k<ps.length && k<MAXP;k++){ try{ await eda.sch_PrimitiveComponent.delete(ps[k].primitiveId); delP++; }catch(e){} await sleep(80); }
await sleep(400);
var ws2 = (await eda.sch_PrimitiveWire.getAll()) || [];
var cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var ps2 = cs2.filter(function(c){ var t=String(c.componentType||''); return t==='part'||t==='netflag'; });
return {at:new Date().toISOString(), delW:delW, delP:delP, wiresLeft:ws2.length, partsLeft:ps2.length};
"""


def stage_clear_finalize(plan):
    return prelude(plan) + r'''
await openPage(); await sleep(500);
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.dmt_EditorControl.closeDocument(PAGEID); }catch(e){}
await sleep(1200);
await openPage(); await sleep(2500); try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){} await sleep(600);
var st = await readParts(); var ws2 = await readWires();
return {at:new Date().toISOString(), cleared: (st.parts.length===0 && st.flags.length===0 && ws2.length===0), parts:st.parts.length, flags:st.flags.length, wires:ws2.length};
'''


def stage_place(plan, batch):
    parts = [p for p in plan['parts'] if p['ref'] in batch['refs']]
    exp_pins = {p['ref']: plan['pins'][p['ref']] for p in parts}
    return prelude(plan) + '\nvar BATCH=' + J(parts) + ';\nvar EXPINS=' + J(exp_pins) + ';\nvar PLANPARTS=' + J(plan['parts']) + ';\n' + r'''
await openPage(); await sleep(600);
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
    try{ var rr=await eda.sch_SourcePrimitiveComponent.add({projectId:PID, schematicName:SCH, pageName:PAGE, libraryUuid:dev.libraryUuid, name:dev.name, x:p.x, y:p.y, designator:p.ref, rotation:p.rot}); if(rr&&rr.ok) ok=true; }catch(e){ await sleep(400); }
  }
  if(ok) added.push(p.ref); else fails.push(p.ref+':add');
  await sleep(70);
}
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.dmt_EditorControl.closeDocument(PAGEID); }catch(e){}
await sleep(1100);
await openPage(); await sleep(3000); try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){} await sleep(700);
var st = await readParts();
var byRef = {}; st.parts.forEach(function(q){ byRef[q.ref]=q; });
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
return {at:new Date().toISOString(), added:added, skipped:skipped, fails:fails, partsNow:Object.keys(byRef).length, pinMismatch:pinMismatch, coordMismatch:coordMismatch, png:png};
'''


def stage_route(plan, batch):
    W = [plan['wires'][i] for i in batch['wires']]
    F = [plan['flags'][i] for i in batch['flags']]
    L = [plan['labels'][i] for i in batch['labels']]
    # pins at wire endpoints for netcheck (all pins, to find touched)
    pins = plan['pins']
    return prelude(plan) + '\nvar W=' + J(W) + ';\nvar F=' + J(F) + ';\nvar L=' + J(L) + ';\nvar PINS=' + J(pins) + ';\nvar ROT=' + J(plan.get('pinRot', {})) + ';\nvar TARGET=' + J(plan['targetNetlist']) + ';\n' + r'''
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
        var t0=(lo-a[1])/(b[1]-a[1]), t1=(hi-a[1])/(b[1]-a[1]); if(t0>t1){var tt=t0;t0=t1;t1=tt;}
        t0=Math.max(0,t0); t1=Math.min(1,t1); if(t1>t0) iv.push([t0,t1]);
      } else {
        if(Math.abs(c[1]-a[1])>0.05 || Math.abs(d[1]-a[1])>0.05) continue;
        var lo2=Math.min(c[0],d[0]), hi2=Math.max(c[0],d[0]);
        var u0=(lo2-a[0])/(b[0]-a[0]), u1=(hi2-a[0])/(b[0]-a[0]); if(u0>u1){var tt2=u0;u0=u1;u1=tt2;}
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
await openPage(); await sleep(500);
var curWires = await readWires();
var cur = flatten(curWires);
var created=[], skipped=[], fails=[];
for(var w=0; w<W.length; w++){
  var ww=W[w];
  if(coveredBy(ww.pts, cur)){ skipped.push(w); continue; }
  var ok=false, le='';
  for(var at=0; at<4 && !ok; at++){
    try{ var wr = ww.net ? await eda.sch_PrimitiveWire.create(ww.pts, ww.net) : await eda.sch_PrimitiveWire.create(ww.pts); ok=true; }catch(e){ le=String(e&&e.message||e).slice(0,60); await sleep(600); }
  }
  if(ok){ created.push(w); var ss=segsOf(ww.pts); for(var q=0;q<ss.length;q++) cur.push(ss[q]); }
  else fails.push({i:w, net:ww.net, why:ww.why, err:le});
  await sleep(220);
}
// flags
var st = await readParts();
var fl = st.flags.map(function(f){ return [f.x, f.y]; });
var fAdded=[], fSkip=[], fFail=[];
for(var i=0;i<F.length;i++){
  var fx=F[i].x, fy=F[i].y, hit=false;
  for(var j=0;j<fl.length;j++){ if(Math.abs(fl[j][0]-fx)<0.51 && Math.abs(fl[j][1]-fy)<0.51){ hit=true; break; } }
  if(hit){ fSkip.push(i); continue; }
  var okF=false;
  for(var at2=0; at2<3 && !okF; at2++){
    try{ var rf=await eda.sch_SourcePrimitiveComponent.addNetFlag({projectId:PID, schematicName:SCH, pageName:PAGE, type:'Ground', net:'GND', x:fx, y:fy, rotation:180}); if(rf&&rf.ok) okF=true; }catch(e){ await sleep(400); }
  }
  if(okF){ fAdded.push(i); fl.push([fx,fy]); } else fFail.push(i);
  await sleep(160);
}
// labels
var labs = await readLabels();
var lAdded=[], lSkip=[], lFail=[];
for(var i3=0;i3<L.length;i3++){
  var lb=L[i3]; var xy=PINS[lb.ref][lb.pin]; var hit2=false;
  // addNetLabel at a pin puts the label anchor at pin + 30 * pin-outward direction (not at the pin itself)
  var rot=ROT[lb.ref+'.'+lb.pin]||0; var dir={0:[1,0],90:[0,1],180:[-1,0],270:[0,-1]}[rot]||[1,0];
  var ex=xy[0]+30*dir[0], ey=xy[1]+30*dir[1];
  for(var j2=0;j2<labs.length;j2++){ if(labs[j2].net===lb.net && Math.abs(labs[j2].x-ex)<0.8 && Math.abs(labs[j2].y-ey)<0.8){ hit2=true; break; } }
  if(hit2){ lSkip.push(i3); continue; }
  var okL=false;
  for(var at3=0; at3<3 && !okL; at3++){
    try{ var lr=await eda.sch_SourcePrimitiveAttribute.addNetLabel({projectId:PID, schematicName:SCH, pageName:PAGE, net:lb.net, x:xy[0], y:xy[1], rotation:0}); if(lr&&lr.ok) okL=true; }catch(e){ await sleep(400); }
  }
  if(okL) lAdded.push(i3); else lFail.push(i3);
  await sleep(120);
}
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.dmt_EditorControl.closeDocument(PAGEID); }catch(e){}
await sleep(1100);
await openPage(); await sleep(3000); try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){} await sleep(700);
var st2 = await readParts(); var ws2 = await readWires(); var labs2 = await readLabels();
var drc = await readDrc(); var lint = await readLint(); var nl = await readNetlist();
// touched pins of this batch
var touched = {};
function addPinAt(x,y){ for(var r in PINS){ for(var pn in PINS[r]){ var p=PINS[r][pn]; if(Math.abs(p[0]-x)<0.6 && Math.abs(p[1]-y)<0.6) touched[r+'.'+pn]=1; } } }
for(var a=0;a<W.length;a++){ var pts=W[a].pts; addPinAt(pts[0],pts[1]); addPinAt(pts[pts.length-2],pts[pts.length-1]); }
for(var b2=0;b2<L.length;b2++) touched[L[b2].ref+'.'+L[b2].pin]=1;
for(var c2=0;c2<F.length;c2++) addPinAt(F[c2].x, F[c2].y);
var mismatch=[]; var checked=0;
for(var k in touched){ checked++; var parts=k.split('.'); var ref=parts[0], pn=parts.slice(1).join('.'); var act=''; try{ act=(nl[ref]||{})[pn]||''; }catch(e){} if(String(act)!==String(TARGET[k]||'')) mismatch.push(k+' target='+(TARGET[k]||'')+' actual='+act); }
var png = await shot();
var segs=0; for(var i4=0;i4<ws2.length;i4++) segs += Math.floor((ws2[i4].line||[]).length/4);
return {at:new Date().toISOString(), created:created, skipped:skipped, fails:fails, flagAdded:fAdded, flagSkipped:fSkip, flagFails:fFail, labelAdded:lAdded, labelSkipped:lSkip, labelFails:lFail, wiresTotal:ws2.length, segs:segs, flagsTotal:st2.flags.length, labelsTotal:labs2.length, drc:drc, lint:lint, netcheck:{checked:checked, mismatch:mismatch}, png:png};
'''


def stage_nc_attrs(plan):
    return prelude(plan) + '\nvar TARGET=' + J(plan['targetNetlist']) + ';\nvar NC=' + J(plan['nc']) + ';\n' + r'''
await openPage(); await sleep(500);
var st = await readParts();
var byRef = {}; st.parts.forEach(function(q){ byRef[q.ref]=q; });
var ncSet = {}; NC.forEach(function(k){ ncSet[k]=1; });
var ncRefs = {}; NC.forEach(function(k){ ncRefs[k.split('.')[0]]=1; });
var ncDone=0, ncSkip=0, ncFail=[];
for(var r in ncRefs){
  var c = byRef[r]; if(!c){ ncFail.push(r+':missing'); continue; }
  var ps = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.id)) || [];
  for(var i=0;i<ps.length;i++){
    var pn=String(ps[i].pinNumber); if(!ncSet[r+'.'+pn]) continue;
    if(ps[i].noConnected){ ncSkip++; continue; }
    var ok=false;
    for(var at=0; at<3 && !ok; at++){ try{ var rn=await eda.sch_SourcePin.setNoConnect({projectId:PID, schematicName:SCH, pageName:PAGE, primitiveId:c.id, pinId:ps[i].primitiveId, noConnect:true}); if(rn&&rn.ok) ok=true; }catch(e){} }
    if(ok) ncDone++; else ncFail.push(r+'.'+pn);
    await sleep(10);
  }
}
// attributes: Name=Value hidden, Value visible
var cs2 = (await eda.sch_PrimitiveComponent.getAll()) || [];
var attrChanged=0, attrSkip=0, attrMiss=[], noValue=[];
for(var p=0;p<cs2.length;p++){
  var cc=cs2[p]; if(String(cc.componentType)!=='part') continue;
  var at6=(await eda.sch_PrimitiveAttribute.getAll(cc.primitiveId))||[];
  var nameA=null, valA=null;
  for(var a=0;a<at6.length;a++){ var kk=String(at6[a].key); if(kk==='Name') nameA=at6[a]; if(kk==='Value') valA=at6[a]; }
  if(!nameA){ attrMiss.push(String(cc.designator)+':noName'); continue; }
  if(!valA){ noValue.push(String(cc.designator)); var needH=(nameA.valueVisible!==false || nameA.keyVisible!==false); if(needH){ try{ await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId,{valueVisible:false,keyVisible:false}); attrChanged++; }catch(e){} } else attrSkip++; await sleep(12); continue; }
  var needName = (String(nameA.value)!==String(valA.value)) || nameA.valueVisible===true || nameA.keyVisible===true;
  var needVal = valA.valueVisible!==true || valA.keyVisible===true;
  if(needName){ try{ await eda.sch_PrimitiveAttribute.modify(nameA.primitiveId, {value:String(valA.value), valueVisible:false, keyVisible:false}); attrChanged++; }catch(e){} }
  if(needVal){ try{ await eda.sch_PrimitiveAttribute.modify(valA.primitiveId, {valueVisible:true, keyVisible:false}); attrChanged++; }catch(e){} }
  if(!needName && !needVal) attrSkip++;
  await sleep(18);
}
try{ await eda.sch_Document.save(); }catch(e){}
try{ await eda.dmt_EditorControl.closeDocument(PAGEID); }catch(e){}
await sleep(1100);
await openPage(); await sleep(3000); try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){} await sleep(700);
// verify
var st2 = await readParts();
var byRef2={}; st2.parts.forEach(function(q){ byRef2[q.ref]=q; });
var attrViol=[], attrOk=0;
for(var r2 in byRef2){
  var a7=(await eda.sch_PrimitiveAttribute.getAll(byRef2[r2].id))||[];
  var nA=null, vA=null; for(var b=0;b<a7.length;b++){ if(String(a7[b].key)==='Name') nA=a7[b]; if(String(a7[b].key)==='Value') vA=a7[b]; }
  if(!nA){ attrViol.push(r2+':noName'); continue; }
  if(!vA){ if(nA.valueVisible!==false) attrViol.push(r2+':nameVisible-but-noValue'); else attrOk++; continue; }
  if(String(nA.value)!==String(vA.value) || nA.valueVisible!==false || vA.valueVisible!==true) attrViol.push(r2+':name='+nA.value+'/'+nA.valueVisible+' val='+vA.value+'/'+vA.valueVisible);
  else attrOk++;
}
var ncCnt=0, ncList=[];
for(var r3 in byRef2){ var ps3=(await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(byRef2[r3].id))||[]; for(var q3=0;q3<ps3.length;q3++){ if(ps3[q3].noConnected){ ncCnt++; ncList.push(r3+'.'+String(ps3[q3].pinNumber)); } } }
var drc=await readDrc(); var lint=await readLint(); var png=await shot();
return {at:new Date().toISOString(), ncDone:ncDone, ncSkip:ncSkip, ncFail:ncFail, attrChanged:attrChanged, attrSkip:attrSkip, attrMiss:attrMiss, noValue:noValue, attrViolations:attrViol, attrOk:attrOk, ncCount:ncCnt, ncList:ncList.sort(), drc:drc, lint:lint, png:png};
'''


def stage_final_read(plan):
    return prelude(plan) + r'''
await openPage(); await sleep(1000); try{ await eda.sch_Document.waitForAllDocsConsistent(); }catch(e){} await sleep(700);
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
// full-page export via EDA's own exporter (independent of window visibility; getCurrentRenderedAreaImage can be a blank frame on a locked desktop)
var pngExport=null;
try{ var ff=await eda.sch_ManufactureData.getPngFile('final.png',{width:2400}); if(ff){ var bb=await ff.arrayBuffer(); var bv=new Uint8Array(bb); var ssx=''; for(var zi=0; zi<bv.length; zi++) ssx+=String.fromCharCode(bv[zi]); pngExport={size:bv.length, b64:btoa(ssx), type:String(ff.type||''), name:String(ff.name||'')}; } }catch(e){ pngExport={err:String(e&&e.message||e).slice(0,160), size:0}; }
var segs=0; for(var i2=0;i2<ws.length;i2++) segs += Math.floor((ws[i2].line||[]).length/4);
return {at:new Date().toISOString(), parts:st.parts, flags:st.flags, wires:ws, labels:labels, pins:pinsAll, attrs:attrState, drc:drc, lint:lint, netlist:nl, texts:texts, segs:segs, png:png, pngExport:pngExport};
'''
