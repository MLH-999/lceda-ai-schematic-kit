#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_offline.py — no-EDA checks: plan geometry / connectivity simulation / plan consistency /
TPS calculations recompute / Design-Intent R1 pin-path regression / (optional) readback gate.

Usage:  python run_offline.py [--out out]
Exit 0 only if all offline checks pass.
"""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import offline, gate, textaudit  # noqa: E402

FAILS = []
PASSES = []


def ok(name, cond, detail=''):
    (PASSES if cond else FAILS).append({'name': name, 'ok': bool(cond), 'detail': str(detail)[:300]})
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''))


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def recompute(calcs):
    """Recompute numeric results from inputs; returns list of mismatches."""
    bad = []
    byid = {it['id']: it for it in calcs['items']}

    def chk(i, val, tol=1e-3):
        it = byid.get(i)
        if not it:
            bad.append(i + ':missing'); return
        got = it.get('result', {}).get('value')
        if got is None:
            bad.append(i + ':result null'); return
        if abs(float(got) - float(val)) > max(1e-6, abs(val) * tol):
            bad.append('%s: json=%s recomputed=%s' % (i, got, val))

    it = byid['DELTA_IL']['inputs']; v = it['Vout_V'] * (it['Vin_V'] - it['Vout_V']) / (it['Vin_V'] * it['L_H'] * it['fsw_Hz']); chk('DELTA_IL', v)
    it = byid['K_RIPPLE']['inputs']; chk('K_RIPPLE', it['deltaIL_A'] / it['Iout_A'])
    it = byid['L_PEAK_CURRENT']['inputs']; chk('L_PEAK_CURRENT', it['Iout_A'] + it['deltaIL_A'] / 2)
    it = byid['L_RMS_CURRENT']['inputs']; chk('L_RMS_CURRENT', (it['Iout_A'] ** 2 + it['deltaIL_A'] ** 2 / 12) ** 0.5)
    it = byid['L_ISAT_MARGIN']['inputs']; chk('L_ISAT_MARGIN', it['Isat_A'] / it['IHS_LIMIT_max_A'])
    it = byid['L_IRMS_MARGIN']['inputs']; chk('L_IRMS_MARGIN', it['Irms_A'] / it['IL_rms_A'])
    it = byid['L_COPPER_LOSS']['inputs']; chk('L_COPPER_LOSS', it['IL_rms_A'] ** 2 * it['DCR_ohm'])
    it = byid['DUTY_CYCLE']['inputs']; chk('DUTY_CYCLE', it['Vout_V'] / it['Vin_V'])
    it = byid['CIN_RMS_CURRENT']['inputs']; chk('CIN_RMS_CURRENT', it['Iout_A'] * (it['D'] * (1 - it['D'])) ** 0.5)
    it = byid['VOUT_FB']['inputs']; chk('VOUT_FB', it['VFB_V'] * (1 + it['Rtop_ohm'] / it['Rbot_ohm']))
    it = byid['UVLO_THRESHOLDS']['inputs']
    vs = it['VEN_RISE_V'] * (it['R1_ohm'] + it['R2_ohm']) / it['R2_ohm'] - it['R1_ohm'] * it['Ip_A']
    vp = it['VEN_FALL_V'] * (it['R1_ohm'] + it['R2_ohm']) / it['R2_ohm'] - it['R1_ohm'] * (it['Ip_A'] + it['Ih_A'])
    chk('UVLO_THRESHOLDS', vs)  # value2 (VSTOP) checked below
    r = byid['UVLO_THRESHOLDS']['result']
    if abs(r.get('value2', 0) - vp) > 0.01:
        bad.append('UVLO_THRESHOLDS.value2 json=%s recomputed=%s' % (r.get('value2'), vp))
    it = byid['UVLO_DESIGN_CALC']['inputs']
    r1 = (it['VSTART_V'] * it['VEN_FALL_V'] / it['VEN_RISE_V'] - it['VSTOP_V']) / (it['Ip_A'] * (1 - it['VEN_FALL_V'] / it['VEN_RISE_V']) + it['Ih_A'])
    r2 = r1 * it['VEN_FALL_V'] / (it['VSTOP_V'] - it['VEN_FALL_V'] + r1 * (it['Ip_A'] + it['Ih_A']))
    chk('UVLO_DESIGN_CALC', r1 / 1e3); r = byid['UVLO_DESIGN_CALC']['result']
    if abs(r.get('value2', 0) - r2 / 1e3) > 0.2:
        bad.append('UVLO_DESIGN_CALC.value2 json=%s recomputed=%s' % (r.get('value2'), r2 / 1e3))
    it = byid['UVLO_HYSTERESIS']['inputs']; chk('UVLO_HYSTERESIS', it['VSTART_V'] - it['VSTOP_V'])
    it = byid['UVLO_VEN_MAX']['inputs']; chk('UVLO_VEN_MAX', (it['R2_ohm'] * it['VIN_V'] + it['R1_ohm'] * it['R2_ohm'] * (it['Ip_A'] + it['Ih_A'])) / (it['R1_ohm'] + it['R2_ohm']))
    it = byid['VOUT_RIPPLE']['inputs']; chk('VOUT_RIPPLE', it['deltaIL_A'] / (8 * it['fsw_Hz'] * it['Cout_eff_uF_assumed'] * 1e-6) * 1000 + it['deltaIL_A'] * it['ESR_ohm_assumed'] * 1000)
    return bad


def check_docs(plan, inputs_dir):
    """Design-Intent R1 pin path must agree with target netlist; forbidden old wording must be gone."""
    bad = []
    di = load(os.path.join(inputs_dir, 'docs', 'TPS62933F-design-intent.json'))
    pp = di.get('pinPaths', {})
    for k, v in pp.items():
        if plan['targetNetlist'].get(k) != v:
            bad.append('pinPaths[%s]=%s != target %s' % (k, v, plan['targetNetlist'].get(k)))
    if pp.get('R1.1') != 'FB' or pp.get('R1.2') != 'VOUT_5V':
        bad.append('pinPaths R1: %s / %s' % (pp.get('R1.1'), pp.get('R1.2')))
    md = open(os.path.join(inputs_dir, 'docs', 'TPS62933F-DesignIntent.md'), encoding='utf-8').read()
    if 'R1.2 接 VOUT_5V' not in md or 'R1.1 接 FB' not in md:
        bad.append('DesignIntent.md missing explicit "R1.2 接 VOUT_5V" / "R1.1 接 FB"')
    forb = re.compile(r'R1\.1\s*(?:接|→|->|=>)\s*VOUT')
    scan = [os.path.join(inputs_dir, 'docs', f) for f in os.listdir(os.path.join(inputs_dir, 'docs'))]
    scan += [os.path.join(inputs_dir, 'TPS62933F-calculations.json')]
    for f in scan:
        if not os.path.isfile(f):
            continue
        try:
            txt = open(f, encoding='utf-8').read()
        except Exception:
            continue
        if forb.search(txt):
            bad.append('forbidden old R1 wording in ' + os.path.basename(f))
    # route-plan why strings
    rp = load(os.path.join(HERE, 'plans', 'tps.json'))
    for w in rp['wires']:
        if w.get('net') in ('VOUT_5V', 'FB') or 'R1' in (w.get('why') or ''):
            if re.search(r'R1\.1\s*->\s*VOUT', w.get('why') or ''):
                bad.append('route-plan why wrong: ' + w['why'])

    # ---- UVLO wording consistency: single source = calculations.derivedFacts.UVLO (VSTART/VSTOP) ----
    c = load(os.path.join(inputs_dir, 'TPS62933F-calculations.json'))
    uv = (c.get('derivedFacts') or {}).get('UVLO') or {}
    vs, vp = uv.get('VSTART_TEXT'), uv.get('VSTOP_TEXT')
    if not vs or not vp:
        bad.append('calculations.derivedFacts.UVLO missing')
    else:
        uv_item = next((it for it in c.get('items', []) if it.get('id') == 'UVLO_THRESHOLDS'), None)
        if not uv_item or ('%.2f' % float(uv_item['result']['value'])) != vs or ('%.2f' % float(uv_item['result'].get('value2', 0))) != vp:
            bad.append('derivedFacts.UVLO != UVLO_THRESHOLDS result')
        stale = re.compile(r'8\s*V\s*[起停]|7\s*V\s*[起停]|约\s*8\s*V|≈\s*8\s*V|8\s*V\s*/\s*7\s*V|起停阈值|阈值差\s*<')
        for f in scan:
            if not os.path.isfile(f) or not f.endswith(('.md', '.json')):
                continue
            txt = open(f, encoding='utf-8').read()
            if stale.search(txt):
                bad.append('stale UVLO wording in ' + os.path.basename(f) + ': ' + stale.search(txt).group(0))
        need_docs = ['TPS62933F-DesignIntent.md', 'TPS62933F-分区BOM.md', 'TPS62933F-资料与选型核实.md']
        for fn in need_docs:
            fp = os.path.join(inputs_dir, 'docs', fn)
            txt = open(fp, encoding='utf-8').read() if os.path.isfile(fp) else ''
            if vs not in txt or vp not in txt:
                bad.append('UVLO numbers %s/%s missing in %s' % (vs, vp, fn))
        for b in plan.get('blocks', []):
            if b.get('id') == 'UVLO_EN':
                if vs not in (b.get('purpose') or '') or vp not in (b.get('purpose') or ''):
                    bad.append('plans/tps.json UVLO_EN purpose lacks %s/%s' % (vs, vp))
    return bad


def plan_mode(plan_path, outroot):
    """Generic entry: validate ANY plan JSON (schema/consistency/geometry/connectivity/hash/atomic coverage)."""
    from lib import plancheck, atomic
    plan = load(plan_path)
    issues, stats = plancheck.validate_plan(plan)
    print('plan: %s' % plan_path)
    print('stats: %s' % json.dumps(stats, ensure_ascii=False))
    has = lambda *pfx: any(it['code'].startswith(pfx) for it in issues)
    ok('plan schema & field structure', not has('SCHEMA', 'BLOCK_', 'PART_', 'PINS_', 'BODY_', 'PINROT_', 'TARGET_', 'NC_', 'BATCH_', 'WIRE_', 'LABEL_', 'FLAG_', 'PLACE_', 'META_', 'BLOCKED_'))
    ok('plan geometry problems == 0', not has('GEOMETRY'))
    ok('connectivity simulation diff == 0', not has('CONNECTIVITY_SIM'))
    ok('planHash == recomputed (meta.planHash)', not has('PLAN_HASH_MISMATCH'))
    # atomic coverage: every route item in exactly one atom (union == block items), no dup inside an atom
    cov_ok = True
    cov_detail = []
    try:
        for rb in plan.get('batches', {}).get('route', []):
            ats = atomic.build_block_atoms(plan, rb)
            cw, cf, cl = set(), set(), set()
            for a in ats:
                seen = set()
                for s in a['sides']:
                    for it in s['items']:
                        k = (it['t'], it['i'])
                        if k in seen:
                            cov_ok = False
                        seen.add(k)
                for t, i in seen:
                    {'w': cw, 'f': cf, 'l': cl}[t].add(i)
            if cw != set(rb.get('wires', [])) or cf != set(rb.get('flags', [])) or cl != set(rb.get('labels', [])):
                cov_ok = False
            cov_detail.append('%s:%d atoms' % (rb['name'], len(ats)))
    except Exception as e:
        cov_ok = False
        cov_detail.append('error:%s' % str(e)[:80])
    ok('atomic coverage (every wire/flag/label in exactly one device-connection task)', cov_ok, ' '.join(cov_detail[:12]))
    blocked = plan.get('blocked') or []
    print('INFO blocked (%d): %s' % (len(blocked), ', '.join((b.get('id') if isinstance(b, dict) else str(b)) for b in blocked) or '-'))
    for it in issues:
        print('ISSUE %-30s %-30s %s' % (it['code'], it['path'], it['message']))
        if it.get('fix'):
            print('      fix: %s' % it['fix'])
    print('\n==== run_offline --plan: %d PASS, %d FAIL ====' % (len(PASSES), len(FAILS)))
    os.makedirs(outroot, exist_ok=True)
    json.dump({'mode': 'plan', 'plan': os.path.abspath(plan_path), 'planHash': plancheck.plan_hash(plan),
               'passes': PASSES, 'fails': FAILS, 'issues': issues, 'ok': not FAILS},
              open(os.path.join(outroot, 'offline_result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('offline_result ->', os.path.join(outroot, 'offline_result.json'))
    return 0 if not FAILS else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=None)
    ap.add_argument('--plan', default=None, help='ANY plan JSON path (generic entry); omitted = legacy f407/tps sample checks')
    args = ap.parse_args()
    outroot = args.out or os.path.join(HERE, 'out')
    if args.plan:
        os.makedirs(outroot, exist_ok=True)
        sys.exit(plan_mode(args.plan, outroot))
    os.makedirs(outroot, exist_ok=True)          # --out 目录自动创建
    inputs = os.path.join(HERE, 'inputs')
    plans = {}
    for b in ('f407', 'tps'):
        p = load(os.path.join(HERE, 'plans', b + '.json'))
        h = hashlib.sha256(json.dumps({k: v for k, v in p.items() if k != 'meta'}, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
        ok('plan %s meta.planHash == recomputed' % b, h == p['meta']['planHash'], h[:16])
        sha_file = open(os.path.join(HERE, 'plans', b + '.sha256')).read().strip()
        ok('plan %s sha256 file == planHash' % b, sha_file == h)
        plans[b] = p

    for b, p in plans.items():
        probs = offline.geometry_problems(p)
        ok('%s geometry problems == 0' % b, not probs, '; '.join(probs[:5]))
        got, diffs, conflicts = offline.simulate(p)
        ok('%s connectivity simulation diff == 0' % b, not diffs, 'diffs=%d %s' % (len(diffs), str(diffs[:6])))
        ok('%s connectivity simulation name-conflicts == 0' % b, not conflicts, str(conflicts[:5]))
        cons = offline.plan_consistency(p)
        ok('%s plan consistency' % b, not cons, '; '.join(cons[:6]))
        ok('%s parts/flags/labels/nc counts' % b, True, 'parts=%d wires=%d flags=%d labels=%d nc=%d' % (len(p['parts']), len(p['wires']), len(p['flags']), len(p['labels']), len(p['nc'])))

    # TPS calculations
    calcs = load(os.path.join(inputs, 'TPS62933F-calculations.json'))
    bad = recompute(calcs)
    ok('TPS calculations recompute (numeric items)', not bad, '; '.join(bad[:8]))
    blocked = [it['id'] for it in calcs['items'] if it['status'] == 'BLOCKED']
    ok('TPS selection verdict is BLOCKED (not "all PASS")', calcs['selectionVerdict']['overall'] == 'BLOCKED' and len(blocked) > 0, 'blocked=%s' % blocked)
    ok('TPS blocked ids == items with BLOCKED', sorted(blocked) == sorted(calcs['selectionVerdict']['blockedIds']))
    # required item ids present
    need = ['DELTA_IL', 'K_RIPPLE', 'L_PEAK_CURRENT', 'L_RMS_CURRENT', 'L_ISAT_MARGIN', 'L_IRMS_MARGIN', 'L_DCR', 'L_COPPER_LOSS',
            'COUT_EFFECTIVE', 'COUT_REQUIRED', 'VOUT_RIPPLE', 'CIN_RMS_CURRENT', 'CIN_EFFECTIVE', 'CIN_VOLTAGE_RATING',
            'VOUT_FB', 'UVLO_THRESHOLDS', 'UVLO_DESIGN_CALC', 'SS_TIME', 'BST_CAP', 'CFF', 'VIN_RANGE']
    have = {it['id'] for it in calcs['items']}
    ok('TPS calculation items cover required ids', all(n in have for n in need), str([n for n in need if n not in have]))
    for it in calcs['items']:
        for k in ('id', 'category', 'formula', 'inputs', 'result', 'requirement', 'status', 'assumptions', 'source'):
            if k not in it:
                ok('calc item %s has %s' % (it.get('id'), k), False)
    ok('TPS calculations all have source/assumptions fields', all(all(k in it for k in ('source', 'assumptions')) for it in calcs['items']))

    # docs / R1
    badd = check_docs(plans['tps'], inputs)
    ok('TPS docs consistency: R1 pin path (R1.1 FB / R1.2 VOUT_5V) + UVLO wording from calculations (8.52/7.51 V)', not badd, '; '.join(badd[:8]))

    # optional readback gate (if run_eda has produced results)
    for b in ('f407', 'tps'):
        rb = os.path.join(outroot, b, 'final_readback.json')
        if os.path.isfile(rb):
            r = load(rb)
            shots = []
            ck = os.path.join(outroot, b, 'checkpoint.json')
            if os.path.isfile(ck):
                c = load(ck)
                shots = [v.get('shot') for v in c.get('stages', {}).values() if v.get('shot')]
            # final page image = EDA getPngFile export (2400px) when present (getCurrentRenderedAreaImage can be blank on a locked desktop)
            exp = os.path.join(outroot, b, 'shots', '05_final_export.png')
            finalp = exp if os.path.exists(exp) else r.get('_shot')
            nonblank = False
            try:
                from PIL import Image, ImageStat
                nonblank = ImageStat.Stat(Image.open(finalp).convert('L')).stddev[0] > 3.0
            except Exception:
                nonblank = bool(finalp and os.path.exists(finalp) and os.path.getsize(finalp) > 60000)
            g = gate.evaluate(plans[b], r, True, {'final': finalp, 'final_size': os.path.getsize(finalp) if finalp and os.path.exists(finalp) else 0, 'final_nonblank': nonblank, 'all': shots}, calcs if b == 'tps' else None)
            ok('%s readback gate (%s)' % (b, g['status']), g['drawing_gate_pass'], '; '.join(c['name'] for c in g['checks'] if not c['ok']))
        else:
            print('INFO no readback yet for %s (%s)' % (b, rb))

    print('\n==== run_offline: %d PASS, %d FAIL ====' % (len(PASSES), len(FAILS)))
    json.dump({'passes': PASSES, 'fails': FAILS, 'ok': not FAILS}, open(os.path.join(outroot, 'offline_result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('offline_result ->', os.path.join(outroot, 'offline_result.json'))
    sys.exit(0 if not FAILS else 1)


if __name__ == '__main__':
    main()
