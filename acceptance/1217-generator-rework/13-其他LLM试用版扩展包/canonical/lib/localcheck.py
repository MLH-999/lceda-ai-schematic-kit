# -*- coding: utf-8 -*-
"""localcheck.py — Python-side local checks for v3.1 atomic tasks (NO full EDA DRC).

Used after each atomic task (after all its sides were written):
  * affected netlist: EDA netlist for the atom's pins == plan.targetNetlist
  * local connectivity + accidental short: geometric union-find simulation over the readback
    (wires / flags / labels) -> simulated net of each atom pin == target
  * geometry lint: zero-length / duplicate segments / collinear overlap of different nets /
    wire passing through a pin interior / dangling wire endpoint

Also `classify_intermediate()` — the *precise* intermediate-state expectation for the ONE full
DRC/lint per block completion: rule whitelist + primitives must belong to incomplete blocks +
ATTRMATCHCODE / TXT-SYM only while the attribute phase is still pending.  Anything else fails.
"""
import math

TOL = 0.6
PIN_TOL = 0.6
INTERMEDIATE_DRC_RULES = ('CHECKFLOATPIN', 'SHOWDANDLING', 'SHOWFLOATING', 'ATTRMATCHCODE')
INTERMEDIATE_LINT_RULES = ('TXT-SYM',)


def _segs_of(pts):
    return [((pts[i], pts[i + 1]), (pts[i + 2], pts[i + 3])) for i in range(0, len(pts) - 3, 2)]


def _on_seg(pt, a, b, tol=0.05):
    if abs(a[0] - b[0]) < 1e-9:
        return abs(pt[0] - a[0]) < tol and min(a[1], b[1]) - tol <= pt[1] <= max(a[1], b[1]) + tol
    if abs(a[1] - b[1]) < 1e-9:
        return abs(pt[1] - a[1]) < tol and min(a[0], b[0]) - tol <= pt[0] <= max(a[0], b[0]) + tol
    return False


def _pin_xy_map(plan):
    m = {}
    for ref, pm in plan['pins'].items():
        for pn, xy in pm.items():
            m.setdefault((round(xy[0], 1), round(xy[1], 1)), []).append(ref + '.' + pn)
    return m


def simulate_readback(plan, rb):
    """Geometric connectivity simulation over the READBACK (wires/flags/labels) -> {pin: net}."""
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb2 = find(a), find(b)
        if ra != rb2:
            parent[ra] = rb2

    wires = rb.get('wires') or []
    segs = []
    for wi, w in enumerate(wires):
        ln = w.get('line') or []
        for k in range(0, len(ln) - 3, 4):
            segs.append((wi, (ln[k], ln[k + 1]), (ln[k + 2], ln[k + 3])))
        find(('w', wi))
    flags = rb.get('flags') or []
    labels = rb.get('labels') or []
    for fi in range(len(flags)):
        find(('f', fi))
    for li in range(len(labels)):
        find(('l', li))
    pinmap = _pin_xy_map(plan)
    for ref, pm in plan['pins'].items():
        for pn in pm:
            find(('p', ref, pn))

    def pins_at(pt):
        return pinmap.get((round(pt[0], 1), round(pt[1], 1)), [])

    for (wi, a, b) in segs:
        for e in (a, b):
            for k in pins_at(e):
                union(('w', wi), ('p',) + tuple(k.split('.', 1)))
            for (wj, c, d) in segs:
                if wj == wi:
                    continue
                if _on_seg(e, c, d):
                    union(('w', wi), ('w', wj))
    for fi, f in enumerate(flags):
        pt = (f['x'], f['y'])
        for (wi, a, b) in segs:
            if _on_seg(pt, a, b):
                union(('f', fi), ('w', wi))
        for k in pins_at(pt):
            union(('f', fi), ('p',) + tuple(k.split('.', 1)))
    for li, lab in enumerate(labels):
        pt = (lab.get('x'), lab.get('y'))
        for (wi, a, b) in segs:
            if _on_seg(pt, a, b):
                union(('l', li), ('w', wi))
        for k in pins_at(pt):
            union(('l', li), ('p',) + tuple(k.split('.', 1)))

    names = {}

    def add(node, name):
        names.setdefault(find(node), set()).add(name)

    for wi, w in enumerate(wires):
        if w.get('net'):
            add(('w', wi), w['net'])
    for li, lab in enumerate(labels):
        if lab.get('net'):
            add(('l', li), lab['net'])
    for fi in range(len(flags)):
        add(('f', fi), 'GND')
    got = {}
    conflicts = []
    for ref, pm in plan['pins'].items():
        for pn in pm:
            ns = names.get(find(('p', ref, pn)), set())
            if len(ns) > 1:
                conflicts.append(ref + '.' + pn + ':' + ','.join(sorted(ns)))
            got[ref + '.' + pn] = sorted(ns)[0] if ns else ''
    return got, conflicts


def atom_pins(plan, atom):
    """Pins this atomic task actually connects: pins of sides that have items in this block.
    A 2-pin device side that is wired in a LATER block (e.g. TPS R1.1 -> FB is in FEEDBACK while
    R1.2 -> VOUT rail is in SW_VOUT) has no items here, so its pin is not checked by this atom."""
    out = []
    for s in atom.get('sides', []):
        if not s.get('items'):
            continue
        for p in s.get('pins', []):
            if p not in out:
                out.append(p)
    return out


def local_check(plan, atom, rb):
    """Return list of problem dicts for one atomic task (after all sides written)."""
    probs = []

    def add(code, path, msg):
        probs.append({'code': code, 'path': path, 'message': str(msg)[:240]})

    pins = atom_pins(plan, atom)
    nl = rb.get('netlist') or {}
    target = plan['targetNetlist']
    # 1) affected netlist from EDA
    for k in pins:
        ref, pn = k.split('.', 1)
        act = str((nl.get(ref) or {}).get(pn, ''))
        if act != str(target.get(k, '')):
            add('NETLIST_MISMATCH', 'targetNetlist.%s' % k, 'EDA netlist says %s=%r, target %r' % (k, act, target.get(k, '')))
    # 2) local connectivity / accidental short from the readback geometry
    try:
        got, conflicts = simulate_readback(plan, rb)
    except Exception as e:  # pragma: no cover
        got, conflicts = {}, ['sim-error:' + str(e)[:80]]
    for k in pins:
        if str(got.get(k, '')) != str(target.get(k, '')):
            add('CONNECTIVITY_SIM_MISMATCH', 'targetNetlist.%s' % k,
                'readback geometry simulates %s=%r, target %r (local connectivity / accidental short)' % (k, got.get(k, ''), target.get(k, '')))
    for c in conflicts:
        add('SHORT_CONFLICT', 'wires', 'pin %s is tied to several named nets: %s' % c.split(':')[0], )

    # 3) geometry lint on the atom's own wires
    wids = []
    for s in atom.get('sides', []):
        for it in s['items']:
            if it['t'] == 'w' and it['i'] not in wids:
                wids.append(it['i'])
    cur = []
    for wi in wids:
        cur.append((wi, plan['wires'][wi]['pts'], plan['wires'][wi].get('net')))
    pinmap = _pin_xy_map(plan)
    for wi, pts, net in cur:
        for a, b in _segs_of(pts):
            if abs(a[0] - b[0]) + abs(a[1] - b[1]) < 1e-9:
                add('WIRE_ZERO_LENGTH', 'wires[%d].pts' % wi, 'zero-length segment at %s' % (a,))
            for pt, names in pinmap.items():
                if _on_seg(pt, a, b) and not (math.hypot(pt[0] - a[0], pt[1] - a[1]) < PIN_TOL or math.hypot(pt[0] - b[0], pt[1] - b[1]) < PIN_TOL):
                    add('SEG_THROUGH_PIN', 'wires[%d].pts' % wi, 'wire %d passes through pin %s (short risk)' % (wi, ','.join(names)))
    # duplicate segments / collinear overlap with different names
    seglist = []
    for wi, pts, net in cur:
        for a, b in _segs_of(pts):
            seglist.append((wi, net, a, b))
    for i in range(len(seglist)):
        for j in range(i + 1, len(seglist)):
            wi, ni, a, b = seglist[i]
            wj, nj, c, d = seglist[j]
            if (abs(a[0] - c[0]) < 0.05 and abs(a[1] - c[1]) < 0.05 and abs(b[0] - d[0]) < 0.05 and abs(b[1] - d[1]) < 0.05) or \
               (abs(a[0] - d[0]) < 0.05 and abs(a[1] - d[1]) < 0.05 and abs(b[0] - c[0]) < 0.05 and abs(b[1] - c[1]) < 0.05):
                add('WIRE_DUPLICATE', 'wires[%d]' % wj, 'wire %d duplicates wire %d' % (wj, wi))
            elif ni is not None and nj is not None and ni != nj:
                if abs(a[0] - b[0]) < 1e-9 and abs(c[0] - d[0]) < 1e-9 and abs(a[0] - c[0]) < 1e-9:
                    lo = max(min(a[1], b[1]), min(c[1], d[1])); hi = min(max(a[1], b[1]), max(c[1], d[1]))
                    if hi - lo > 0.01:
                        add('WIRE_OVERLAP_DIFF_NET', 'wires[%d]' % wj, 'wire %d (%s) overlaps wire %d (%s)' % (wj, nj, wi, ni))
                if abs(a[1] - b[1]) < 1e-9 and abs(c[1] - d[1]) < 1e-9 and abs(a[1] - c[1]) < 1e-9:
                    lo = max(min(a[0], b[0]), min(c[0], d[0])); hi = min(max(a[0], b[0]), max(c[0], d[0]))
                    if hi - lo > 0.01:
                        add('WIRE_OVERLAP_DIFF_NET', 'wires[%d]' % wj, 'wire %d (%s) overlaps wire %d (%s)' % (wj, nj, wi, ni))
    # 4) dangling endpoints: each plan-wire endpoint of the atom must land on a pin / flag anchor /
    #    label anchor / another readback wire (endpoint or interior)
    allsegs = []
    for w in (rb.get('wires') or []):
        ln = w.get('line') or []
        for k in range(0, len(ln) - 3, 4):
            allsegs.append(((ln[k], ln[k + 1]), (ln[k + 2], ln[k + 3])))
    anchors = [(f['x'], f['y']) for f in (rb.get('flags') or [])] + [(l['x'], l['y']) for l in (rb.get('labels') or [])]
    for wi, pts, net in cur:
        for e in (pts[0:2], pts[-2:]):
            ok = any(abs(e[0] - px) < PIN_TOL and abs(e[1] - py) < PIN_TOL for px, py in pinmap)
            if not ok:
                ok = any(abs(e[0] - ax) < 0.8 and abs(e[1] - ay) < 0.8 for ax, ay in anchors)
            if not ok:
                ok = any(_on_seg(e, a, b) for a, b in allsegs)
            if not ok:
                add('DANGLING_ENDPOINT', 'wires[%d].pts' % wi, 'wire %d endpoint (%s,%s) is not attached to a pin/flag/label/other wire' % (wi, e[0], e[1]))
    return probs


def classify_intermediate(plan, drc, lint, done_blocks, attrs_done):
    """Precise intermediate-state expectation at a block-completion full DRC/lint.

    Returns (problems, allowed) where allowed = {'drc': {rule: n}, 'lint': {rule: n}}.
    Allowed only:
      * ATTRMATCHCODE / TXT-SYM while the attribute phase is still pending (attrs_done=False);
      * CHECKFLOATPIN / SHOWDANDLING / SHOWFLOATING whose primitives are designators of parts in
        blocks that are NOT yet complete (done_blocks).
    Anything else (unknown rule, a primitive in a completed block, a count mismatch) is a problem.
    """
    probs = []
    allowed = {'drc': {}, 'lint': {}}
    part_block = {p['ref']: p.get('block') for p in plan['parts']}

    def add(code, msg):
        probs.append({'code': code, 'message': str(msg)[:260]})

    drc = drc or {}
    lint = lint or {}
    if drc.get('err'):
        add('DRC_ERROR', 'DRC call failed: %s' % drc.get('err'))
        return probs, allowed
    if lint.get('err'):
        add('LINT_ERROR', 'lint call failed: %s' % lint.get('err'))
        return probs, allowed
    items = drc.get('items') or []
    n_ok = 0
    for it in items:
        rule = it.get('rule', '')
        prims = it.get('prims') or []
        if rule == 'ATTRMATCHCODE':
            if attrs_done:
                add('DRC_ATTRMATCHCODE_AFTER_ATTR', 'ATTRMATCHCODE after attributes were normalised: %s' % prims[:3])
            else:
                allowed['drc'][rule] = allowed['drc'].get(rule, 0) + 1
                n_ok += 1
        elif rule in ('CHECKFLOATPIN', 'SHOWDANDLING', 'SHOWFLOATING'):
            bad = []
            for pr in prims:
                for tok in str(pr).split(','):
                    tok = tok.strip()
                    if tok in part_block and part_block[tok] in done_blocks:
                        bad.append(tok)
            if bad:
                add('DRC_IN_COMPLETED_BLOCK', '%s references completed-block part(s) %s' % (rule, sorted(set(bad))[:6]))
            else:
                allowed['drc'][rule] = allowed['drc'].get(rule, 0) + 1
                n_ok += 1
        else:
            add('DRC_UNEXPECTED_RULE', 'rule %s is not an allowed intermediate rule: %s' % (rule, str(prims)[:80]))
    if n_ok != int(drc.get('total', 0)):
        add('DRC_COUNT_MISMATCH', 'DRC total=%s but only %d findings were classifiable (items=%d)' % (drc.get('total'), n_ok, len(items)))

    findings = lint.get('findings') or []
    n_l = 0
    for f in findings:
        rule = f.get('rule', '')
        if rule in INTERMEDIATE_LINT_RULES and not attrs_done:
            allowed['lint'][rule] = allowed['lint'].get(rule, 0) + 1
            n_l += 1
        else:
            add('LINT_UNEXPECTED', 'lint %s not allowed at this point: %s' % (rule, str(f.get('message', ''))[:100]))
    if n_l != int(lint.get('total', 0)):
        add('LINT_COUNT_MISMATCH', 'lint total=%s but only %d findings were classifiable' % (lint.get('total'), n_l))
    return probs, allowed
