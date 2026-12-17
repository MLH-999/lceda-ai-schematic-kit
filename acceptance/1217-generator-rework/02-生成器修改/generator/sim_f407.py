# -*- coding: utf-8 -*-
"""Offline connectivity simulation for the F407 v2 layout: does it reproduce the frozen target netlist?"""
import json, os, math
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = json.load(open(os.path.join(ROOT, '_gen', 'out', 'p0_baseline.json'), encoding='utf-8'))['value']
LAY = json.load(open(os.path.join(ROOT, '_gen', 'layout_f407.json'), encoding='utf-8'))

# ---- target netlist from frozen baseline
nl = json.loads(BASE['netlistJ'])
target = {}
for k, c in nl['components'].items():
    d = c['props']['Designator']
    for pn, info in c['pinInfoMap'].items():
        target[(d, str(info['number']))] = str(info.get('net') or '')
print('target pins', len(target), 'named', sum(1 for v in target.values() if v))

# ---- pin positions + outward direction (rotation)
pins = {}   # (ref, pin) -> (x,y,rot)
for ref, pm in LAY['pins'].items():
    for n, xy in pm.items():
        pins[(ref, n)] = (xy[0], xy[1])
# rotation from baseline part pins (rotation field)
base_rot = {}
for p in BASE['parts']:
    for q in p['pins']:
        base_rot[(p['d'], str(q['n']))] = q.get('rotation', 0)

# ---- geometry: wire segments, labels' auto-wires, flags
segs = []   # dict(a,b, wg=int, net=name|None)
for wi, w in enumerate(LAY['wires']):
    p = w['pts']
    for i in range(0, len(p) - 3, 2):
        segs.append(dict(a=(p[i], p[i+1]), b=(p[i+2], p[i+3]), wg=wi, net=w['net']))

# labels: auto wire 30 outward from pin
label_segs = []
for L in LAY['labels']:
    ref, pn, net = L['ref'], L['pin'], L['net']
    x, y = pins[(ref, pn)]
    r = base_rot[(ref, pn)]
    dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[r]
    ex, ey = x + 30 * dx, y + 30 * dy
    label_segs.append(dict(a=(x, y), b=(ex, ey), net=net, label=True))
    L['_end'] = (ex, ey)

# ---- union find over nodes: pins, wire groups, flags, labels
parent = {}
def find(x):
    parent.setdefault(x, x)
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[ra] = rb

# nodes: ('pin',ref,num), ('wg',i), ('flag',i), ('label',i)
pin_xy = {}
for (ref, n), xy in pins.items():
    pin_xy.setdefault((round(xy[0], 2), round(xy[1], 2)), []).append(('pin', ref, n))
for wi, w in enumerate(LAY['wires']):
    find(('wg', wi))
for i in range(len(LAY['flags'])):
    find(('flag', i))
for i in range(len(LAY['labels'])):
    find(('label', i))

def key(pt): return (round(pt[0], 2), round(pt[1], 2))

# pin <-> wire segment endpoints
for si, s in enumerate(segs):
    for e in (s['a'], s['b']):
        for pnode in pin_xy.get(key(e), []):
            union(pnode, ('wg', s['wg']))
# wire segment endpoints touching other segments (shared endpoint or endpoint on interior)
def on_seg(pt, s, tol=0.01):
    a, b = s['a'], s['b']
    if abs(a[0] - b[0]) < 1e-9:
        return abs(pt[0] - a[0]) < tol and min(a[1], b[1]) - tol <= pt[1] <= max(a[1], b[1]) + tol
    return abs(pt[1] - a[1]) < tol and min(a[0], b[0]) - tol <= pt[0] <= max(a[0], b[0]) + tol
for i, s in enumerate(segs):
    for e in (s['a'], s['b']):
        for j, t in enumerate(segs):
            if i == j: continue
            if on_seg(e, t): union(('wg', s['wg']), ('wg', t['wg']))
# wire endpoints touching a pin that is not at endpoint? (endpoint on pin = same as pin_xy hit)
# flag pin anchor <-> wire endpoints / pins
for fi, (fx, fy) in enumerate(LAY['flags']):
    for s in segs:
        if on_seg((fx, fy), s): union(('flag', fi), ('wg', s['wg']))
    for pnode in pin_xy.get(key((fx, fy)), []):
        union(('flag', fi), pnode)
# label auto-wire: from pin outward; its start is the pin; end connects to whatever is there
for li, L in enumerate(LAY['labels']):
    ref, pn = L['ref'], L['pin']
    union(('label', li), ('pin', ref, pn))
    e = L['_end']
    for s in segs:
        if on_seg(e, s): union(('label', li), ('wg', s['wg']))
    for pnode in pin_xy.get(key(e), []):
        union(('label', li), pnode)

# ---- assign net names per component
comp_names = {}
def addname(node, name):
    r = find(node)
    comp_names.setdefault(r, set()).add(name)
for wi, w in enumerate(LAY['wires']):
    if w['net']: addname(('wg', wi), w['net'])
for i, L in enumerate(LAY['labels']): addname(('label', i), L['net'])
for i in range(len(LAY['flags'])): addname(('flag', i), 'GND')

# ---- resulting net for each pin
got = {}
conflicts = []
for (ref, n) in pins:
    r = find(('pin', ref, n))
    names = comp_names.get(r, set())
    if len(names) > 1: conflicts.append((ref, n, sorted(names)))
    got[(ref, n)] = (list(names)[0] if names else '')

diffs = []
for k in sorted(target):
    if got.get(k, '') != target[k]: diffs.append((k, target[k], got.get(k, '')))
print('pin count', len(got), 'target', len(target))
print('name conflicts', len(conflicts), conflicts[:10])
print('DIFFS', len(diffs))
for d in diffs[:80]: print('  ', d)
# also pins present in got but not target
extra = [k for k in got if k not in target]
print('extra', extra[:10])
# multi-name / unnamed wire groups report
for wi, w in enumerate(LAY['wires']):
    r = find(('wg', wi)); names = comp_names.get(r, set())
    if len(names) > 1: print('group conflict wg', wi, names)
json.dump({f'{a}.{b}': v for (a, b), v in got.items()}, open(os.path.join(ROOT, '_gen', 'sim_f407_nets.json'), 'w', encoding='utf-8'), ensure_ascii=False)
