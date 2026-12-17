# -*- coding: utf-8 -*-
"""TPS62933F layout definition + offline geometry / connectivity check."""
import json, os, math
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# pin offsets (dx,dy) relative to part centre, at the rotation used below
OFF = {
 'U1': {'1': (-35, 15), '2': (-35, 5), '3': (-35, -5), '4': (-35, -15), '5': (35, -15), '6': (35, -5), '7': (35, 5), '8': (35, 15)},
 'L1': {'1': (-25, 0), '2': (25, 0)},
 'C1': {'1': (0, 20), '2': (0, -20)}, 'C2': {'1': (0, 20), '2': (0, -20)},
 'C3': {'1': (0, 20), '2': (0, -20)},
 'C4': {'1': (0, 15), '2': (0, -15)}, 'C5': {'1': (0, 15), '2': (0, -15)},
 'C6': {'1': (-20, 0), '2': (20, 0)}, 'C7': {'1': (-20, 0), '2': (20, 0)},
 'C8': {'1': (0, 20), '2': (0, -20)},
 'R1': {'1': (0, -20), '2': (0, 20)}, 'R2': {'1': (0, -20), '2': (0, 20)},
 'R3': {'1': (0, -20), '2': (0, 20)}, 'R4': {'1': (0, -20), '2': (0, 20)},
}
BB = {
 'U1': (-25, -25, 25, 25), 'L1': (-20.25, -6.5, 16.5, 0.52),
 'C1': (-8.5, -10.5, 8.5, 10.5), 'C2': (-8.5, -10.5, 8.5, 10.5),
 'C3': (-8.5, -10.5, 8.5, 10.5), 'C4': (-8.5, -5.5, 8.5, 5.5), 'C5': (-8.5, -5.5, 8.5, 5.5),
 'C6': (-10.5, -8.5, 10.5, 8.5), 'C7': (-10.5, -8.5, 10.5, 8.5),
 'C8': (-8.5, -10.5, 8.5, 10.5),
 'R1': (-4, -10, 4, 10), 'R2': (-4, -10, 4, 10), 'R3': (-4, -10, 4, 10), 'R4': (-4, -10, 4, 10),
}
PARTS = [
 ('U1', 'C5219272', 600, 450, 0), ('L1', 'C2041388', 760, 435, 0),
 ('C1', 'C2167742', 300, 455, 180), ('C2', 'C2167742', 380, 455, 180), ('C3', 'C56174830', 460, 455, 270),
 ('C4', 'C69612', 900, 500, 270), ('C5', 'C69612', 980, 500, 270),
 ('C6', 'C56174830', 700, 500, 0), ('C7', 'C185512', 700, 580, 0), ('C8', 'C123526', 800, 520, 180),
 ('R1', 'C269499', 820, 520, 90), ('R2', 'C269897', 820, 440, 90),
 ('R3', 'C227946', 450, 560, 90), ('R4', 'C325719', 450, 640, 90),
]
VALUES = {'U1': 'TPS62933FDRLR', 'L1': '6.8uH', 'C1': '10uF/50V', 'C2': '10uF/50V', 'C3': '100nF', 'C4': '22uF/35V',
          'C5': '22uF/35V', 'C6': '100nF', 'C7': '33nF', 'C8': '10pF', 'R1': '53.6k', 'R2': '10.2k', 'R3': '511k', 'R4': '80.6k'}

def pin_pos(ref):
    x, y, rot = next((p[2], p[3], p[4]) for p in PARTS if p[0] == ref)
    return {n: (x + dx, y + dy) for n, (dx, dy) in OFF[ref].items()}

def body_rect(ref):
    x, y, rot = next((p[2], p[3], p[4]) for p in PARTS if p[0] == ref)
    b = BB[ref]; return [x + b[0], y + b[1], x + b[2], y + b[3]]

WIRES = []
def W(net, pts, why=''): WIRES.append(dict(net=net, pts=list(pts), why=why))

# ---- VIN input
W('VIN_12V', [230, 500, 520, 500, 520, 445, 565, 445], 'VIN rail -> U1.3 (VIN)')
W(None, [300, 475, 300, 500], 'C1.1 -> VIN rail')
W(None, [380, 475, 380, 500], 'C2.1 -> VIN rail')
W(None, [460, 475, 460, 500], 'C3.1 -> VIN rail')
W(None, [450, 540, 450, 500], 'R3.1 -> VIN rail')
# ---- input GND rail
W(None, [270, 410, 460, 410], 'input GND rail')
W(None, [300, 435, 300, 410], 'C1.2 -> GND rail')
W(None, [380, 435, 380, 410], 'C2.2 -> GND rail')
W(None, [460, 435, 460, 410], 'C3.2 -> GND rail')
W(None, [270, 410, 270, 430], 'GND rail -> flag')
# ---- EN / UVLO
W(None, [450, 580, 450, 620], 'R3.2 - R4.1 (EN node)')
W('EN', [450, 600, 540, 600, 540, 455, 565, 455], 'EN node -> U1.2')
W(None, [450, 660, 450, 690], 'R4.2 -> GND flag')
# ---- U1 GND pin
W(None, [565, 435, 540, 435, 540, 410, 500, 410, 500, 430], 'U1.4 GND -> flag')
# ---- SW / BST
W('SW', [635, 435, 735, 435], 'U1.5 SW -> L1.1')
W('BST', [635, 445, 680, 445, 680, 500], 'U1.6 BST -> C6.1')
W(None, [720, 500, 730, 500, 730, 435], 'C6.2 -> SW wire')
# ---- SS
W('SS', [635, 455, 670, 455, 670, 580, 680, 580], 'U1.7 SS -> C7.1')
W(None, [720, 580, 720, 600], 'C7.2 -> GND flag')
# ---- VOUT
W('VOUT_5V', [785, 560, 1050, 560], 'VOUT rail')
W(None, [785, 435, 785, 560], 'L1.2 -> VOUT rail')
W(None, [900, 515, 900, 560], 'C4.1 -> VOUT rail')
W(None, [980, 515, 980, 560], 'C5.1 -> VOUT rail')
W(None, [820, 540, 820, 560], 'R1.2 -> VOUT rail')
W(None, [800, 540, 800, 560], 'C8.1 -> VOUT rail')
# ---- output GND rail
W(None, [870, 440, 1010, 440], 'output GND rail')
W(None, [900, 485, 900, 440], 'C4.2 -> GND rail')
W(None, [980, 485, 980, 440], 'C5.2 -> GND rail')
W(None, [1010, 440, 1010, 460], 'GND rail -> flag')
# ---- FB
W(None, [820, 460, 820, 500], 'R2.2 - R1.1 (FB node)')
W('FB', [635, 465, 690, 465, 690, 480, 820, 480], 'U1.8 FB -> divider node')
W(None, [800, 500, 800, 480], 'C8.2 -> FB node (T on FB branch)')
# ---- R2 GND
W(None, [820, 420, 850, 420, 850, 440], 'R2.1 -> GND flag')

FLAGS = [(270, 430), (450, 690), (500, 430), (720, 600), (1010, 460), (850, 440), (870, 440)]
LABELS = []  # no pin labels on TPS; all connections are wires, interface names are the wire nets VIN_12V / VOUT_5V

TARGET = {
 'U1.1': '', 'U1.2': 'EN', 'U1.3': 'VIN_12V', 'U1.4': 'GND', 'U1.5': 'SW', 'U1.6': 'BST', 'U1.7': 'SS', 'U1.8': 'FB',
 'L1.1': 'SW', 'L1.2': 'VOUT_5V',
 'C1.1': 'VIN_12V', 'C1.2': 'GND', 'C2.1': 'VIN_12V', 'C2.2': 'GND', 'C3.1': 'VIN_12V', 'C3.2': 'GND',
 'C4.1': 'VOUT_5V', 'C4.2': 'GND', 'C5.1': 'VOUT_5V', 'C5.2': 'GND',
 'C6.1': 'BST', 'C6.2': 'SW', 'C7.1': 'SS', 'C7.2': 'GND',
 'C8.1': 'VOUT_5V', 'C8.2': 'FB',
 'R1.1': 'FB', 'R1.2': 'VOUT_5V', 'R2.1': 'GND', 'R2.2': 'FB',
 'R3.1': 'VIN_12V', 'R3.2': 'EN', 'R4.1': 'EN', 'R4.2': 'GND',
}

# ---------------- geometry check (same helpers as F407) ----------------
def seg_rect(a, b, r):
    x0, y0, x1, y1 = r
    if abs(a[0]-b[0]) < 1e-9:
        if a[0] < x0 or a[0] > x1: return 0
        lo, hi = sorted([a[1], b[1]]); return max(0, min(hi, y1) - max(lo, y0))
    if a[1] < y0 or a[1] > y1: return 0
    lo, hi = sorted([a[0], b[0]]); return max(0, min(hi, x1) - max(lo, x0))
def ov(a, b):
    x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return (x1-x0)*(y1-y0) if x1 > x0 and y1 > y0 else 0
def flagr(fx, fy): return [fx-10, fy, fx+10, fy+19]
def wire_segs(w):
    p = w['pts']; return [((p[i], p[i+1]), (p[i+2], p[i+3])) for i in range(0, len(p)-3, 2)]

refs = [p[0] for p in PARTS]
bodies = {r: body_rect(r) for r in refs}
probs = []
for i in range(len(refs)):
    for j in range(i+1, len(refs)):
        if ov(bodies[refs[i]], bodies[refs[j]]) > 0: probs.append('BODY-BODY %s %s' % (refs[i], refs[j]))
segs = []
for wi, w in enumerate(WIRES):
    for a, b in wire_segs(w): segs.append((wi, w['net'], a, b, w['why']))
for wi, net, a, b, why in segs:
    for r in refs:
        o = seg_rect(a, b, bodies[r])
        if o > 0.01: probs.append('WIRE-BODY %s %s-%s x %s o=%s (%s)' % (net, a, b, r, round(o, 1), why))
for i, (fx, fy) in enumerate(FLAGS):
    fr = flagr(fx, fy)
    for r in refs:
        if ov(fr, bodies[r]) > 0: probs.append('FLAG-BODY %s x %s' % ((fx, fy), r))
    for wi, net, a, b, why in segs:
        o = seg_rect(a, b, fr)
        if o > 0.01:
            near = math.hypot(a[0]-fx, a[1]-fy) < 0.6 or math.hypot(b[0]-fx, b[1]-fy) < 0.6
            if not near: probs.append('FLAG-WIRE %s x %s-%s o=%s' % ((fx, fy), a, b, round(o, 1)))
for i in range(len(FLAGS)):
    for j in range(i+1, len(FLAGS)):
        if ov(flagr(*FLAGS[i]), flagr(*FLAGS[j])) > 0: probs.append('FLAG-FLAG %s %s' % (FLAGS[i], FLAGS[j]))
for i in range(len(segs)):
    wi, ni, a, b, _ = segs[i]
    for j in range(i+1, len(segs)):
        wj, nj, c, d, _ = segs[j]
        if wi == wj: continue
        if abs(a[0]-b[0]) < 1e-9 and abs(c[0]-d[0]) < 1e-9 and abs(a[0]-c[0]) < 1e-9:
            lo = max(min(a[1], b[1]), min(c[1], d[1])); hi = min(max(a[1], b[1]), max(c[1], d[1]))
            if hi - lo > 0.01:
                if ni != nj: probs.append('OVERLAP diff net %s/%s %s-%s' % (ni, nj, a, b))
                continue
        if abs(a[1]-b[1]) < 1e-9 and abs(c[1]-d[1]) < 1e-9 and abs(a[1]-c[1]) < 1e-9:
            lo = max(min(a[0], b[0]), min(c[0], d[0])); hi = min(max(a[0], b[0]), max(c[0], d[0]))
            if hi - lo > 0.01:
                if ni != nj: probs.append('OVERLAP diff net %s/%s %s-%s' % (ni, nj, a, b))
                continue
        def on(pt, s, e):
            if abs(s[0]-e[0]) < 1e-9:
                return abs(pt[0]-s[0]) < 0.01 and min(s[1], e[1]) - 0.01 <= pt[1] <= max(s[1], e[1]) + 0.01
            return abs(pt[1]-s[1]) < 0.01 and min(s[0], e[0]) - 0.01 <= pt[0] <= max(s[0], e[0]) + 0.01
        hit = on(a, c, d) or on(b, c, d) or on(c, a, b) or on(d, a, b)
        if hit and ni != nj and not (ni is None or nj is None):
            probs.append('TOUCH diff net %s/%s %s-%s vs %s-%s' % (ni, nj, a, b, c, d))
print('parts', len(PARTS), 'wires', len(WIRES), 'flags', len(FLAGS))
print('PROBLEMS', len(probs))
for p in probs: print('  ', p)

# ---------------- connectivity simulation ----------------
parent = {}
def find(x):
    parent.setdefault(x, x)
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[ra] = rb

pin_xy = {}
for r in refs:
    for n, xy in pin_pos(r).items(): pin_xy.setdefault((round(xy[0], 2), round(xy[1], 2)), []).append((r, n))
for wi in range(len(WIRES)): find(('wg', wi))
for i in range(len(FLAGS)): find(('flag', i))
def key(pt): return (round(pt[0], 2), round(pt[1], 2))
for si, (wi, net, a, b, why) in enumerate(segs):
    for e in (a, b):
        for (r, n) in pin_xy.get(key(e), []): union(('pin', r, n), ('wg', wi))
def on_seg(pt, s, e, tol=0.01):
    if abs(s[0]-e[0]) < 1e-9:
        return abs(pt[0]-s[0]) < tol and min(s[1], e[1]) - tol <= pt[1] <= max(s[1], e[1]) + tol
    return abs(pt[1]-s[1]) < tol and min(s[0], e[0]) - tol <= pt[0] <= max(s[0], e[0]) + tol
for si, (wi, net, a, b, why) in enumerate(segs):
    for e in (a, b):
        for sj, (wj, net2, c, d, _) in enumerate(segs):
            if si == sj: continue
            if on_seg(e, c, d): union(('wg', wi), ('wg', wj))
for fi, (fx, fy) in enumerate(FLAGS):
    for si, (wi, net, a, b, why) in enumerate(segs):
        if on_seg((fx, fy), a, b): union(('flag', fi), ('wg', wi))
    for (r, n) in pin_xy.get(key((fx, fy)), []): union(('flag', fi), ('pin', r, n))
comp_names = {}
for wi, w in enumerate(WIRES):
    if w['net']: comp_names.setdefault(find(('wg', wi)), set()).add(w['net'])
for i in range(len(FLAGS)): comp_names.setdefault(find(('flag', i)), set()).add('GND')
got = {}
conf = []
for r in refs:
    for n in OFF[r]:
        names = comp_names.get(find(('pin', r, n)), set())
        if len(names) > 1: conf.append((r, n, sorted(names)))
        got[r + '.' + n] = list(names)[0] if names else ''
diffs = [(k, TARGET[k], got.get(k, '')) for k in sorted(set(TARGET) | set(got)) if TARGET.get(k, '') != got.get(k, '')]
print('sim pins', len(got), 'target', len(TARGET), 'DIFFS', len(diffs), 'name conflicts', len(conf))
for d in diffs: print('  ', d)
for c in conf[:10]: print('  CONFLICT', c)

json.dump({'parts': [dict(ref=p[0], lcsc=p[1], x=p[2], y=p[3], rot=p[4], value=VALUES[p[0]]) for p in PARTS],
           'wires': WIRES, 'flags': FLAGS, 'labels': LABELS,
           'pins': {r: pin_pos(r) for r in refs}, 'bodies': bodies, 'target': TARGET},
          open(os.path.join(ROOT, '_gen', 'layout_tps.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote layout_tps.json')
