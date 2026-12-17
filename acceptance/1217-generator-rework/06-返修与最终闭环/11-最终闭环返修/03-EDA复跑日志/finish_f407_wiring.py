# -*- coding: utf-8 -*-
"""Complete the remaining F407 route work (DECOUPLING tail + SWD/PWR_IN/MCU_VSS batches) with small direct invokes,
because the canonical stage_route call hung twice in this session. Uses the canonical plan data + helpers."""
import sys, json, os, time
NEW = r'C:\Users\Administrator\Documents\deepseek-harness\default-workspace\1217_final_clean_repro'
sys.path.insert(0, NEW)
os.chdir(NEW)
from lib.eda import Eda
from lib import jsgen

plan = json.load(open('plans/f407.json', encoding='utf-8'))
e = Eda(json.load(open('config.json', encoding='utf-8'))['cli'],
        json.load(open('config.json', encoding='utf-8'))['sessionId'], 180)

# --- read state
code = jsgen.prelude(plan) + r'''await openPage(); await sleep(400); var ws=await readWires(); var st=await readParts(); var l=await readLabels(); return {ws:ws, flags:st.flags, labels:l};'''
v, dt = e.invoke(code, timeout=120, label='read_before_complete')
ws, flags, labels = v['ws'], v['flags'], v['labels']
print('state: wires', len(ws), 'flags', len(flags), 'labels', len(labels))

def segs_of(pts):
    return [((pts[i], pts[i + 1]), (pts[i + 2], pts[i + 3])) for i in range(0, len(pts) - 3, 2)]

cur = []
for w in ws:
    ln = w['line'] or []
    for k in range(0, len(ln) - 3, 4):
        cur.append(((ln[k], ln[k + 1]), (ln[k + 2], ln[k + 3])))

def covered(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    if abs(dx) + abs(dy) < 1e-9:
        return True
    iv = []
    for c, d in cur:
        if abs(dx) < 1e-9:
            if abs(c[0] - a[0]) > 0.05 or abs(d[0] - a[0]) > 0.05:
                continue
            lo, hi = min(c[1], d[1]), max(c[1], d[1]); t0 = (lo - a[1]) / dy; t1 = (hi - a[1]) / dy
        else:
            if abs(c[1] - a[1]) > 0.05 or abs(d[1] - a[1]) > 0.05:
                continue
            lo, hi = min(c[0], d[0]), max(c[0], d[0]); t0 = (lo - a[0]) / dx; t1 = (hi - a[0]) / dx
        if t0 > t1:
            t0, t1 = t1, t0
        t0 = max(0.0, t0); t1 = min(1.0, t1)
        if t1 > t0:
            iv.append((t0, t1))
    if not iv:
        return False
    iv.sort(); cov = 0.0
    for x, y in iv:
        if x <= cov + 0.02:
            cov = max(cov, y)
    return cov >= 0.98

missing_w = [i for i, w in enumerate(plan['wires']) if any(not covered(a, b) for a, b in segs_of(w['pts']))]
have_flag = {(round(f['x'], 1), round(f['y'], 1)) for f in flags}
missing_f = [i for i, f in enumerate(plan['flags']) if (round(f['x'], 1), round(f['y'], 1)) not in have_flag]
have_lab = {(l['net'], round(l['x'], 1), round(l['y'], 1)) for l in labels}
missing_l = []
for i, lb in enumerate(plan['labels']):
    xy = plan['pins'][lb['ref']][lb['pin']]
    rot = plan.get('pinRot', {}).get(lb['ref'] + '.' + lb['pin'], 0)
    dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}.get(rot, (1, 0))
    ex, ey = xy[0] + 30 * dx, xy[1] + 30 * dy
    if (lb['net'], round(ex, 1), round(ey, 1)) not in have_lab:
        missing_l.append(i)
print('missing wires:', missing_w)
print('missing flags:', missing_f)
print('missing labels:', missing_l)

# --- create missing (small batches: wires 4 at a time)
todo = {'wires': [dict(i=i, pts=plan['wires'][i]['pts'], net=plan['wires'][i]['net']) for i in missing_w],
        'flags': [dict(x=plan['flags'][i]['x'], y=plan['flags'][i]['y']) for i in missing_f],
        'labels': [dict(net=plan['labels'][i]['net'], x=plan['pins'][plan['labels'][i]['ref']][plan['labels'][i]['pin']][0],
                        y=plan['pins'][plan['labels'][i]['ref']][plan['labels'][i]['pin']][1]) for i in missing_l]}
open(r'C:\Users\Administrator\Documents\deepseek-harness\default-workspace\_gen\out\_f407_todo.json', 'w', encoding='utf-8').write(json.dumps(todo))

code = jsgen.prelude(plan) + '\nvar TODO=' + json.dumps(todo) + ';\n' + r'''
await openPage(); await sleep(300); var log=[]; var t0=Date.now();
for(var i=0;i<TODO.wires.length;i++){ var w=TODO.wires[i]; var ok=false,err=''; try{ var r=w.net? await eda.sch_PrimitiveWire.create(w.pts,w.net) : await eda.sch_PrimitiveWire.create(w.pts); ok=true; }catch(e){ err=String(e&&e.message||e).slice(0,80); } log.push('w'+w.i+':'+(ok?'ok':err)+':'+(Date.now()-t0)); await sleep(150); }
for(var j=0;j<TODO.flags.length;j++){ var f=TODO.flags[j]; var okf=false; try{ var rf=await eda.sch_SourcePrimitiveComponent.addNetFlag({projectId:PID, schematicName:SCH, pageName:PAGE, type:'Ground', net:'GND', x:f.x, y:f.y, rotation:180}); okf=!!(rf&&rf.ok); }catch(e){} log.push('f'+j+':'+okf); await sleep(150); }
for(var k=0;k<TODO.labels.length;k++){ var lb=TODO.labels[k]; var okl=false; try{ var lr=await eda.sch_SourcePrimitiveAttribute.addNetLabel({projectId:PID, schematicName:SCH, pageName:PAGE, net:lb.net, x:lb.x, y:lb.y, rotation:0}); okl=!!(lr&&lr.ok); }catch(e){} log.push('l'+k+':'+okl); await sleep(120); }
try{ await eda.sch_Document.save(); }catch(e){}
return {log:log, ms:Date.now()-t0};'''
v, dt = e.invoke(code, timeout=180, label='complete_f407_wiring')
print('create result:', json.dumps(v, ensure_ascii=False)[:500], 'elapsed', round(dt, 1))
