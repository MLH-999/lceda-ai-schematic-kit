# -*- coding: utf-8 -*-
"""Unified final gate: programmatic PASS/FAIL for one board."""
import math
from . import textaudit


def _segs_of(pts):
    return [((pts[i], pts[i + 1]), (pts[i + 2], pts[i + 3])) for i in range(0, len(pts) - 3, 2)]


def _seg_covered(a, b, cur):
    """is planned segment a-b fully covered by readback segments cur (list of ((x,y),(x,y)))?"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    if abs(dx) + abs(dy) < 1e-9:
        return True
    iv = []
    for c, d in cur:
        if abs(dx) < 1e-9:
            if abs(c[0] - a[0]) > 0.05 or abs(d[0] - a[0]) > 0.05:
                continue
            lo, hi = min(c[1], d[1]), max(c[1], d[1])
            t0 = (lo - a[1]) / dy; t1 = (hi - a[1]) / dy
        else:
            if abs(c[1] - a[1]) > 0.05 or abs(d[1] - a[1]) > 0.05:
                continue
            lo, hi = min(c[0], d[0]), max(c[0], d[0])
            t0 = (lo - a[0]) / dx; t1 = (hi - a[0]) / dx
        if t0 > t1:
            t0, t1 = t1, t0
        t0 = max(0.0, t0); t1 = min(1.0, t1)
        if t1 > t0:
            iv.append((t0, t1))
    if not iv:
        return False
    iv.sort()
    cover = 0.0
    for t0, t1 in iv:
        if t0 <= cover + 0.02:
            cover = max(cover, t1)
    return cover >= 0.98


def evaluate(plan, rb, plan_hash_ok, shots, calcs=None):
    """rb = final readback dict. shots = {'final': path, 'all': [paths]}. calcs = parsed calculations json or None."""
    checks = []

    def add(name, ok, detail=''):
        checks.append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:400]})

    add('plan_hash_matches_build_input', plan_hash_ok, 'planHash=' + str(plan.get('meta', {}).get('planHash', ''))[:16])

    refs = [p['ref'] for p in plan['parts']]
    rp = {p['ref']: p for p in rb.get('parts', [])}
    add('parts_count', len(rp) == len(refs), '%d/%d' % (len(rp), len(refs)))
    bad = []
    for p in plan['parts']:
        q = rp.get(p['ref'])
        if not q:
            bad.append(p['ref'] + ':missing'); continue
        if abs(q['x'] - p['x']) > 0.51 or abs(q['y'] - p['y']) > 0.51 or int(round(float(q['rot']))) != int(p['rot']):
            bad.append('%s@%s,%s,%s' % (p['ref'], q['x'], q['y'], q['rot']))
    add('parts_coords_rot_match_plan', not bad, '; '.join(bad[:8]))

    pf = sorted((round(f['x'], 1), round(f['y'], 1)) for f in plan['flags'])
    rf = sorted((round(f['x'], 1), round(f['y'], 1)) for f in rb.get('flags', []))
    add('flags_count', len(rf) == len(pf), '%d/%d' % (len(rf), len(pf)))
    add('flags_anchors_match_plan', pf == rf, 'plan=%s rb=%s' % (str(pf)[:120], str(rf)[:120]) if pf != rf else '')

    rl = rb.get('labels', [])
    lbad = []
    for lab in plan['labels']:
        xy = plan['pins'][lab['ref']][lab['pin']]
        rot = plan.get('pinRot', {}).get(lab['ref'] + '.' + lab['pin'], 0)
        dx, dy = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}.get(rot, (1, 0))
        ex, ey = xy[0] + 30 * dx, xy[1] + 30 * dy
        hit = any(l['net'] == lab['net'] and abs(l['x'] - ex) < 0.8 and abs(l['y'] - ey) < 0.8 for l in rl)
        if not hit:
            lbad.append('%s@%s.%s (expect anchor %s,%s)' % (lab['net'], lab['ref'], lab['pin'], ex, ey))
    # readback `labels` = all "Name" attributes sitting on wires: addNetLabel labels AND wire net-name texts.
    add('labels_match_plan', not lbad, 'plan_labels=%d rb_name_on_wire=%d bad=%s' % (len(plan['labels']), len(rl), lbad[:6]))

    cur = []
    for w in rb.get('wires', []):
        ln = w.get('line') or []
        for k in range(0, len(ln) - 3, 4):
            cur.append(((ln[k], ln[k + 1]), (ln[k + 2], ln[k + 3])))
    miss = []
    plan_len = 0.0
    for i, w in enumerate(plan['wires']):
        for a, b in _segs_of(w['pts']):
            plan_len += abs(b[0] - a[0]) + abs(b[1] - a[1])
            if not _seg_covered(a, b, cur):
                miss.append('w%d:%s-%s' % (i, a, b))
    # readback 的导线含 addNetLabel 自动生成的 30 长引线（每个 label 一条）→ 计划总长要加上 30 x labels
    plan_len += 30.0 * len(plan.get('labels', []))
    rb_len = sum(abs(d[0] - c[0]) + abs(d[1] - c[1]) for c, d in cur)
    add('wires_cover_plan', not miss, 'missing=%s' % str(miss[:5]) if miss else '')
    add('wire_total_length_match', abs(rb_len - plan_len) <= 1.0, 'plan=%.0f rb=%.0f' % (plan_len, rb_len))

    nc_plan = sorted(plan['nc'])
    nc_rb = sorted('%s.%s' % (r, pn) for r, pm in rb.get('pins', {}).items() for pn, q in pm.items() if q.get('nc'))
    add('nc_list_matches_plan', nc_plan == nc_rb, 'plan=%d rb=%d diff=%s' % (len(nc_plan), len(nc_rb), str([x for x in nc_plan if x not in set(nc_rb)] + [x for x in nc_rb if x not in set(nc_plan)])[:80]))

    av = []
    no_value = []
    for r, a in (rb.get('attrs') or {}).items():
        if a.get('value') is None:
            # symbol has no "Value" attribute at all (IC / connector / diode symbols in this library) -> only Name must be hidden
            no_value.append(r)
            if not a.get('name') or a.get('nameVisible') is not False:
                av.append('%s(noValue):name=%s/%s' % (r, a.get('name'), a.get('nameVisible')))
            continue
        if a.get('name') != a.get('value') or a.get('nameVisible') is not False or a.get('valueVisible') is not True:
            av.append('%s:%s/%s' % (r, a.get('name'), a.get('value')))
    add('attrs_name_eq_value_hidden_value_shown', not av, '; '.join(av[:6]) + (' | no-Value-attr parts (Name hidden only): %s' % ','.join(sorted(no_value)) if no_value else ''))

    # netlist diff
    nl = rb.get('netlist') or {}
    diffs = []
    for k, tv in plan['targetNetlist'].items():
        ref, pn = k.split('.', 1)
        act = (nl.get(ref) or {}).get(pn, '')
        if str(act) != str(tv):
            diffs.append('%s:%s->%s' % (k, tv, act))
    add('netlist_diff_zero', not diffs, 'diffs=%d %s' % (len(diffs), str(diffs[:8])))

    drc = rb.get('drc') or {}
    add('drc_zero', drc.get('total') == 0, str(drc.get('rules'))[:200])
    lint = rb.get('lint') or {}
    add('lint_zero', lint.get('total') == 0, str(lint.get('counts'))[:200])

    ov = textaudit.text_overlaps(rb.get('texts'))
    add('text_bbox_overlap_zero', len(ov) == 0, str(ov[:6])[:300])

    add('final_screenshot_exists', bool(shots.get('final')) and shots.get('final_size', 0) > 5000,
        '%s (%s bytes)' % (shots.get('final'), shots.get('final_size')))
    nb = shots.get('final_nonblank')
    add('final_screenshot_nonblank', bool(nb), 'final screenshot variance/pixels non-blank: %s' % str(nb))
    add('batch_screenshots_exist', len(shots.get('all') or []) >= 3, 'n=%d' % len(shots.get('all') or []))

    blocked = []
    if calcs:
        for it in calcs.get('items', []):
            if str(it.get('status', '')).upper() == 'BLOCKED':
                blocked.append(it.get('id'))
    for b in (plan.get('blocked') or []):
        bid = b.get('id') if isinstance(b, dict) else str(b)
        if bid and bid not in blocked:
            blocked.append(bid)
    overall_pass = all(c['ok'] for c in checks)
    if overall_pass and blocked:
        status = 'PASS_WITH_BLOCKED'
    elif overall_pass:
        status = 'PASS'
    else:
        status = 'FAIL'
    return {'board': plan.get('board'), 'status': status, 'drawing_gate_pass': overall_pass,
            'selection_blocked': blocked, 'selection_status': 'BLOCKED' if blocked else ('PASS' if (calcs or plan.get('blocked') is not None) else 'NOT_CHECKED'),
            'checks': checks}
