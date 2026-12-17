# -*- coding: utf-8 -*-
import json, os, math
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = json.load(open(os.path.join(ROOT, '_gen', 'layout_f407.json'), encoding='utf-8'))
B = json.load(open(os.path.join(ROOT, '_gen', 'out', 'p0_baseline.json'), encoding='utf-8'))['value']
rot = {}
for p in B['parts']:
    for q in p['pins']:
        rot[(p['d'], str(q['n']))] = q.get('rotation', 0)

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

segs = []
for wi, w in enumerate(L['wires']):
    p = w['pts']
    for i in range(0, len(p)-3, 2): segs.append((w['net'], (p[i], p[i+1]), (p[i+2], p[i+3]), 'wire%d' % wi))
for li, lab in enumerate(L['labels']):
    ref, pn = lab['ref'], lab['pin']
    x, y = L['pins'][ref][pn]; r = rot[(ref, pn)]
    dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[r]
    e = (x + 30*dx, y + 30*dy)
    lab['_end'] = e
    segs.append((lab['net'], (x, y), e, 'label%d:%s.%s' % (li, ref, pn)))

probs = []
for net, a, b, tag in segs:
    for ref, r in L['bodies'].items():
        o = seg_rect(a, b, r)
        if o > 0.01: probs.append('seg-body %s %s-%s x %s o=%s' % (tag, a, b, ref, round(o, 1)))
    for fi, (fx, fy) in enumerate(L['flags']):
        fr = flagr(fx, fy)
        o = seg_rect(a, b, fr)
        if o > 0.01:
            near = math.hypot(a[0]-fx, a[1]-fy) < 0.6 or math.hypot(b[0]-fx, b[1]-fy) < 0.6
            if not near: probs.append('seg-flag %s %s-%s x flag%s o=%s' % (tag, a, b, (fx, fy), round(o, 1)))
    # pins: if segment passes through a pin (any part) -> note (endpoint coincidence for own pins is expected)
    for ref, pm in L['pins'].items():
        for pn, xy in pm.items():
            if abs(a[0]-b[0]) < 1e-9:
                hit = abs(xy[0]-a[0]) < 0.01 and min(a[1], b[1]) - 0.01 <= xy[1] <= max(a[1], b[1]) + 0.01
            else:
                hit = abs(xy[1]-a[1]) < 0.01 and min(a[0], b[0]) - 0.01 <= xy[0] <= max(a[0], b[0]) + 0.01
            if hit:
                at_end = math.hypot(xy[0]-a[0], xy[1]-a[1]) < 0.6 or math.hypot(xy[0]-b[0], xy[1]-b[1]) < 0.6
                if not at_end: probs.append('seg-pin-interior %s %s-%s passes %s.%s %s' % (tag, a, b, ref, pn, xy))
# segment vs segment
for i in range(len(segs)):
    ni, a, b, ti = segs[i]
    for j in range(i+1, len(segs)):
        nj, c, d, tj = segs[j]
        # collinear overlap
        if abs(a[0]-b[0]) < 1e-9 and abs(c[0]-d[0]) < 1e-9 and abs(a[0]-c[0]) < 1e-9:
            lo = max(min(a[1], b[1]), min(c[1], d[1])); hi = min(max(a[1], b[1]), max(c[1], d[1]))
            if hi - lo > 0.01:
                if ni != nj: probs.append('OVERLAP diff net %s %s vs %s %s' % (ti, ni, tj, nj))
                continue
        if abs(a[1]-b[1]) < 1e-9 and abs(c[1]-d[1]) < 1e-9 and abs(a[1]-c[1]) < 1e-9:
            lo = max(min(a[0], b[0]), min(c[0], d[0])); hi = min(max(a[0], b[0]), max(c[0], d[0]))
            if hi - lo > 0.01:
                if ni != nj: probs.append('OVERLAP diff net %s %s vs %s %s' % (ti, ni, tj, nj))
                continue
        def on(pt, s, e):
            if abs(s[0]-e[0]) < 1e-9:
                return abs(pt[0]-s[0]) < 0.01 and min(s[1], e[1]) - 0.01 <= pt[1] <= max(s[1], e[1]) + 0.01
            return abs(pt[1]-s[1]) < 0.01 and min(s[0], e[0]) - 0.01 <= pt[0] <= max(s[0], e[0]) + 0.01
        hit = on(a, c, d) or on(b, c, d) or on(c, a, b) or on(d, a, b)
        if hit and ni != nj and not (ni is None or nj is None):
            probs.append('TOUCH diff net %s %s vs %s %s' % (ti, ni, tj, nj))
        if hit and (ni is None or nj is None):
            pass  # intended branch follow
print('PROBS', len(probs))
for p in probs: print(' ', p)
json.dump(L, open(os.path.join(ROOT, '_gen', 'layout_f407.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
