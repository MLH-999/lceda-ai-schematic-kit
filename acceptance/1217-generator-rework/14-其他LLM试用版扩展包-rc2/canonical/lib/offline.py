# -*- coding: utf-8 -*-
"""Offline checks for a schematic plan: geometry, connectivity simulation, plan consistency."""
import math


def _segs_of(pts):
    return [((pts[i], pts[i + 1]), (pts[i + 2], pts[i + 3])) for i in range(0, len(pts) - 3, 2)]


def _seg_rect_len(a, b, r):
    x0, y0, x1, y1 = r
    if abs(a[0] - b[0]) < 1e-9:
        if a[0] < x0 or a[0] > x1:
            return 0.0
        lo, hi = sorted([a[1], b[1]])
        return max(0.0, min(hi, y1) - max(lo, y0))
    if a[1] < y0 or a[1] > y1:
        return 0.0
    lo, hi = sorted([a[0], b[0]])
    return max(0.0, min(hi, x1) - max(lo, x0))


def _ov(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    return (x1 - x0) * (y1 - y0) if x1 > x0 and y1 > y0 else 0.0


def _flag_rect(fx, fy):
    # rot180 GND flag: stub + bars extend toward +y from the anchor
    return [fx - 10, fy, fx + 10, fy + 19]


def _on_seg(pt, a, b, tol=0.01):
    if abs(a[0] - b[0]) < 1e-9:
        return abs(pt[0] - a[0]) < tol and min(a[1], b[1]) - tol <= pt[1] <= max(a[1], b[1]) + tol
    return abs(pt[1] - a[1]) < tol and min(a[0], b[0]) - tol <= pt[0] <= max(a[0], b[0]) + tol


def label_anchor(plan, label):
    xy = plan['pins'][label['ref']][label['pin']]
    return xy


def label_auto_wire(plan, label):
    """addNetLabel at a pin creates a 30-long wire outward along the pin direction (from baseline pin rotation table)."""
    # direction table is derived from the frozen baseline geometry (pin rotation field), shipped in plan['pinRot']
    r = plan.get('pinRot', {}).get(label['ref'] + '.' + label['pin'], 0)
    x, y = plan['pins'][label['ref']][label['pin']]
    dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}.get(r, (1, 0))
    return (x, y), (x + 30 * dx, y + 30 * dy)


def geometry_problems(plan):
    """Returns list of problem strings; empty = OK."""
    probs = []
    refs = [p['ref'] for p in plan['parts']]
    bodies = plan['bodies']
    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            if _ov(bodies[refs[i]], bodies[refs[j]]) > 0:
                probs.append('BODY-BODY %s %s' % (refs[i], refs[j]))
    segs = []   # (net, a, b, tag)
    for wi, w in enumerate(plan['wires']):
        for a, b in _segs_of(w['pts']):
            segs.append((w['net'], a, b, 'wire%d' % wi))
    for li, lab in enumerate(plan['labels']):
        a, b = label_auto_wire(plan, lab)
        segs.append((lab['net'], a, b, 'label%d:%s.%s' % (li, lab['ref'], lab['pin'])))
    for net, a, b, tag in segs:
        for r in refs:
            o = _seg_rect_len(a, b, bodies[r])
            if o > 0.01:
                probs.append('SEG-BODY %s %s-%s x %s len=%.1f' % (tag, a, b, r, o))
        for fi, f in enumerate(plan['flags']):
            fr = _flag_rect(f['x'], f['y'])
            o = _seg_rect_len(a, b, fr)
            if o > 0.01:
                near = math.hypot(a[0] - f['x'], a[1] - f['y']) < 0.6 or math.hypot(b[0] - f['x'], b[1] - f['y']) < 0.6
                if not near:
                    probs.append('SEG-FLAG %s %s-%s x flag(%s,%s) len=%.1f' % (tag, a, b, f['x'], f['y'], o))
        # wire passing through a pin interior (not at an endpoint)
        for ref, pm in plan['pins'].items():
            for pn, xy in pm.items():
                if _on_seg(xy, a, b):
                    at_end = math.hypot(xy[0] - a[0], xy[1] - a[1]) < 0.6 or math.hypot(xy[0] - b[0], xy[1] - b[1]) < 0.6
                    if not at_end:
                        probs.append('SEG-THROUGH-PIN %s %s-%s passes %s.%s' % (tag, a, b, ref, pn))
    for i, f in enumerate(plan['flags']):
        fr = _flag_rect(f['x'], f['y'])
        for r in refs:
            if _ov(fr, bodies[r]) > 0:
                probs.append('FLAG-BODY (%s,%s) x %s' % (f['x'], f['y'], r))
        for j in range(i + 1, len(plan['flags'])):
            if _ov(fr, _flag_rect(plan['flags'][j]['x'], plan['flags'][j]['y'])) > 0:
                probs.append('FLAG-FLAG %s %s' % ((f['x'], f['y']), (plan['flags'][j]['x'], plan['flags'][j]['y'])))
    # wire vs wire: collinear overlap (different net) / endpoint-on-other-net (unexpected) 
    for i in range(len(segs)):
        ni, a, b, ti = segs[i]
        for j in range(i + 1, len(segs)):
            nj, c, d, tj = segs[j]
            if abs(a[0] - b[0]) < 1e-9 and abs(c[0] - d[0]) < 1e-9 and abs(a[0] - c[0]) < 1e-9:
                lo = max(min(a[1], b[1]), min(c[1], d[1])); hi = min(max(a[1], b[1]), max(c[1], d[1]))
                if hi - lo > 0.01 and ni != nj:
                    probs.append('WIRE-OVERLAP %s/%s %s-%s vs %s-%s' % (ni, nj, a, b, c, d))
                continue
            if abs(a[1] - b[1]) < 1e-9 and abs(c[1] - d[1]) < 1e-9 and abs(a[1] - c[1]) < 1e-9:
                lo = max(min(a[0], b[0]), min(c[0], d[0])); hi = min(max(a[0], b[0]), max(c[0], d[0]))
                if hi - lo > 0.01 and ni != nj:
                    probs.append('WIRE-OVERLAP %s/%s %s-%s vs %s-%s' % (ni, nj, a, b, c, d))
                continue
            touch = _on_seg(a, c, d) or _on_seg(b, c, d) or _on_seg(c, a, b) or _on_seg(d, a, b)
            if touch and ni is not None and nj is not None and ni != nj:
                probs.append('WIRE-TOUCH-DIFF-NET %s/%s %s-%s vs %s-%s' % (ni, nj, a, b, c, d))
    return probs


def simulate(plan):
    """Connectivity simulation -> (got_net_by_pin, diffs, conflicts)."""
    pins = plan['pins']
    target = plan['targetNetlist']
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    segs = []   # (wg, net, a, b)
    for wi, w in enumerate(plan['wires']):
        for a, b in _segs_of(w['pts']):
            segs.append((wi, w['net'], a, b))
    for wi in range(len(plan['wires'])):
        find(('wg', wi))
    for i in range(len(plan['flags'])):
        find(('flag', i))
    for i in range(len(plan['labels'])):
        find(('label', i))
    pin_xy = {}
    for ref, pm in pins.items():
        for pn, xy in pm.items():
            pin_xy.setdefault((round(xy[0], 2), round(xy[1], 2)), []).append(('pin', ref, pn))

    def key(pt):
        return (round(pt[0], 2), round(pt[1], 2))

    for (wi, net, a, b) in segs:
        for e in (a, b):
            for node in pin_xy.get(key(e), []):
                union(node, ('wg', wi))
    for i, (wi, net, a, b) in enumerate(segs):
        for e in (a, b):
            for j, (wj, net2, c, d) in enumerate(segs):
                if i == j:
                    continue
                if _on_seg(e, c, d):
                    union(('wg', wi), ('wg', wj))
    for fi, f in enumerate(plan['flags']):
        for (wi, net, a, b) in segs:
            if _on_seg((f['x'], f['y']), a, b):
                union(('flag', fi), ('wg', wi))
        for node in pin_xy.get(key((f['x'], f['y'])), []):
            union(('flag', fi), node)
    for li, lab in enumerate(plan['labels']):
        union(('label', li), ('pin', lab['ref'], lab['pin']))
        e = label_auto_wire(plan, lab)[1]
        for (wi, net, a, b) in segs:
            if _on_seg(e, a, b):
                union(('label', li), ('wg', wi))
        for node in pin_xy.get(key(e), []):
            union(('label', li), node)

    names = {}

    def add(node, name):
        names.setdefault(find(node), set()).add(name)

    for wi, w in enumerate(plan['wires']):
        if w['net']:
            add(('wg', wi), w['net'])
    for i, lab in enumerate(plan['labels']):
        add(('label', i), lab['net'])
    for i in range(len(plan['flags'])):
        add(('flag', i), 'GND')
    got = {}
    conflicts = []
    for ref, pm in pins.items():
        for pn in pm:
            ns = names.get(find(('pin', ref, pn)), set())
            if len(ns) > 1:
                conflicts.append((ref + '.' + pn, sorted(ns)))
            got[ref + '.' + pn] = list(ns)[0] if ns else ''
    diffs = [(k, target.get(k, ''), got.get(k, '')) for k in sorted(set(target) | set(got)) if target.get(k, '') != got.get(k, '')]
    return got, diffs, conflicts


def plan_consistency(plan):
    """Internal consistency: blocks/parts/target/nc/labels/batches."""
    probs = []
    refs = [p['ref'] for p in plan['parts']]
    if len(refs) != len(set(refs)):
        probs.append('duplicate part refs')
    brefs = sorted(r for b in plan['blocks'] for r in b['refs'])
    if sorted(refs) != brefs:
        probs.append('blocks refs != parts refs')
    if set(plan['targetNetlist']) != set('%s.%s' % (r, p) for r in refs for p in plan['pins'][r]):
        probs.append('targetNetlist keys != all pins')
    want_nc = sorted(k for k, v in plan['targetNetlist'].items() if not v)
    if sorted(plan['nc']) != want_nc:
        probs.append('nc list != empty-net pins')
    for lab in plan['labels']:
        k = lab['ref'] + '.' + lab['pin']
        if plan['targetNetlist'].get(k) != lab['net']:
            probs.append('label %s net %s != target %s' % (k, lab['net'], plan['targetNetlist'].get(k)))
    # batch coverage
    covered_w, covered_f, covered_l = set(), set(), set()
    for b in plan['batches']['route']:
        for i in b['wires']:
            if i in covered_w:
                probs.append('wire %d in two batches' % i)
            covered_w.add(i)
        for i in b['flags']:
            if i in covered_f:
                probs.append('flag %d in two batches' % i)
            covered_f.add(i)
        for i in b['labels']:
            if i in covered_l:
                probs.append('label %d in two batches' % i)
            covered_l.add(i)
    if covered_w != set(range(len(plan['wires']))):
        probs.append('route batches do not cover all wires')
    if covered_f != set(range(len(plan['flags']))):
        probs.append('route batches do not cover all flags')
    if covered_l != set(range(len(plan['labels']))):
        probs.append('route batches do not cover all labels')
    pref = set()
    for b in plan['batches']['place']:
        pref.update(b['refs'])
    if pref != set(refs):
        probs.append('place batches do not cover all parts')
    # dependency: a netless wire's endpoint landing on a named wire must be created in same-or-later batch
    order = {}
    for bi, b in enumerate(plan['batches']['route']):
        for i in b['wires']:
            order[i] = bi
    for wi, w in enumerate(plan['wires']):
        if w['net'] is None:
            for e in _segs_of(w['pts']):
                pass
            pts = w['pts']
            for k in range(0, len(pts), 2):
                pt = (pts[k], pts[k + 1])
                for wj, w2 in enumerate(plan['wires']):
                    if wj == wi or w2['net'] is None:
                        continue
                    if any(_on_seg(pt, a, b) for a, b in _segs_of(w2['pts'])):
                        if order[wj] > order[wi]:
                            probs.append('batch order: wire %d (%s) depends on wire %d in later batch %s' % (wi, w['why'], wj, w2['net']))
    return probs
