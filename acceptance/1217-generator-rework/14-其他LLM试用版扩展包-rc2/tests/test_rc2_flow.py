#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_rc2_flow.py — v3.1.0-rc2: real LCSC pre-check + core device spec + PCB-sandbox intent (offline/mock).

23: LCSC pre-check (OK / not found / ambiguous / malformed / missing; no page touched)
24: device-spec check (valid example, field negatives, plan cross-checks, spec-init template, CLI)
25: pcb-intent export (attribution + layout intent; plain plan without layoutIntent; layoutIntent validation)
26: end-to-end rc2 flow mock: intent -> spec-check -> check-lcsc -> inspect -> prepare -> validate -> pcb-intent
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
if CANON not in sys.path:
    sys.path.insert(0, CANON)
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)

import device_tool                       # noqa: E402
import plan_tool                         # noqa: E402
from fake_eda import FakeEda             # noqa: E402
from lib import plancheck                # noqa: E402
from test_device_tool import LIB as DEV_LIB  # noqa: E402

PY = sys.executable
RESULTS = []


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:220] if detail else ''), flush=True)
    return bool(cond)


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def save(p, o):
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


EX = load(os.path.join(CANON, 'plan.example.json'))
SPEC = load(os.path.join(CANON, 'device_spec.example.json'))
PWL = load(os.path.join(ROOT, 'examples', 'pcb-intent', 'plan-with-layout.json'))


# ============================================================================ 23 LCSC pre-check
def test_lcsc_check():
    fake = FakeEda(EX, device_library=DEV_LIB)
    res = device_tool.check_lcscs(fake, ['C25804', 'C14663', 'C25804'])
    ok = res['results']['C25804']
    check('23a. LCSC pre-check OK: exists/unique/name/libraryUuid/footprint', res['status'] == 'OK' and ok['code'] == 'OK' and ok['exists'] and ok['unique']
          and ok['name'] == 'RES 10k 0603' and ok['libraryUuid'] == 'lib-basic' and ok['footprint'] == 'R0603', str(ok)[:160])
    check('23b. LCSC pre-check dedupes repeated input and calls the library once per LCSC', fake.calls == ['lcsc_check:C25804', 'lcsc_check:C14663'], str(fake.calls))
    fake = FakeEda(EX, device_library=DEV_LIB)
    res = device_tool.check_lcscs(fake, ['C999999'])
    b = res['blocked'][0] if res['blocked'] else {}
    check('23c. LCSC not found -> BLOCKED LCSC_NOT_FOUND', res['status'] == 'BLOCKED' and b.get('code') == 'LCSC_NOT_FOUND' and not res['results']['C999999']['exists'], str(b))
    fake = FakeEda(EX, device_library=DEV_LIB)
    res = device_tool.check_lcscs(fake, ['C777777'])
    r = res['results']['C777777']; b = res['blocked'][0] if res['blocked'] else {}
    check('23d. LCSC exists but matches multiple devices -> BLOCKED DEVICE_NOT_UNIQUE (exists=True, unique=False, candidates)',
          res['status'] == 'BLOCKED' and b.get('code') == 'DEVICE_NOT_UNIQUE' and r['exists'] is True and r['unique'] is False and r.get('candidates') == ['SAME1', 'SAME2', 'SAME3'], str(r)[:160])
    fake = FakeEda(EX, device_library=DEV_LIB)
    res = device_tool.check_lcscs(fake, ['X123', '25804'])
    codes = [b['code'] for b in res['blocked']]
    check('23e. malformed LCSC -> LCSC_FORMAT_INVALID without EDA call', res['status'] == 'BLOCKED' and codes == ['LCSC_FORMAT_INVALID', 'LCSC_FORMAT_INVALID'] and fake.calls == [], str(codes))
    fake = FakeEda(EX, device_library=DEV_LIB)
    res = device_tool.check_lcscs(fake, [''])
    check('23f. empty LCSC -> LCSC_MISSING without EDA call', res['status'] == 'BLOCKED' and res['blocked'][0]['code'] == 'LCSC_MISSING' and fake.calls == [])
    # CLI: check-parts without a CLI path -> exit 2 EDA_CLI_MISSING (needs EDA for valid-format LCSC)
    r = subprocess.run([PY, '-X', 'utf8', 'plan_tool.py', 'check-parts', '--plan', os.path.join(CANON, 'plan.example.json')], cwd=CANON, capture_output=True, text=True, env=dict(os.environ, LCEDA_CLI=''))
    check('23g. CLI plan_tool check-parts without --cli/LCEDA_CLI -> exit 2 EDA_CLI_MISSING', r.returncode == 2 and 'EDA_CLI_MISSING' in r.stdout, (r.stdout or '').strip()[:120])
    r = subprocess.run([PY, '-X', 'utf8', 'device_tool.py', 'check-lcsc', '--lcsc', 'X123'], cwd=CANON, capture_output=True, text=True, env=dict(os.environ, LCEDA_CLI=''))
    check('23h. CLI device_tool check-lcsc with malformed LCSC -> exit 1 BLOCKED without EDA', r.returncode == 1 and 'LCSC_FORMAT_INVALID' in r.stdout, (r.stdout or '').strip().splitlines()[-1][:120] if r.stdout else '')


# ============================================================================ 24 device-spec
def test_spec_check():
    rep, issues = device_tool.spec_check(SPEC, EX)
    check('24a. example device-spec + plan -> status BLOCKED, 0 issues, blocked EXAMPLE_LCSC_UNVERIFIED',
          rep['status'] == 'BLOCKED' and rep['issueCount'] == 0 and [b['id'] for b in rep['blocked']] == ['EXAMPLE_LCSC_UNVERIFIED'], str(rep['status']))
    rep2, issues2 = device_tool.spec_check(SPEC)
    check('24b. spec-check without plan -> BLOCKED, 0 issues (no plan cross-check)', rep2['status'] == 'BLOCKED' and rep2['issueCount'] == 0)

    def mut(fn):
        s = copy.deepcopy(SPEC); fn(s); return s
    s = mut(lambda s: s['devices'][0].__setitem__('datasheetUrl', ''))
    rep, iss = device_tool.spec_check(s, EX)
    check('24c. missing datasheetUrl -> SPEC_DATASHEET_URL @ devices[0].datasheetUrl', any(i['code'] == 'SPEC_DATASHEET_URL' and i['path'] == 'devices[0].datasheetUrl' for i in iss), str([(i['code'], i['path']) for i in iss[:3]]))
    s = mut(lambda s: s['devices'][0].__setitem__('keyParams', []))
    rep, iss = device_tool.spec_check(s, EX)
    check('24d. empty keyParams -> SPEC_KEYPARAMS @ devices[0].keyParams', any(i['code'] == 'SPEC_KEYPARAMS' and i['path'] == 'devices[0].keyParams' for i in iss))
    s = mut(lambda s: s['devices'][0]['pinFunctions'].pop('2'))
    rep, iss = device_tool.spec_check(s, EX)
    check('24e. pinFunctions missing a plan pin -> SPEC_PIN_FUNCTION_MISSING @ devices[0].pinFunctions.2', any(i['code'] == 'SPEC_PIN_FUNCTION_MISSING' and i['path'] == 'devices[0].pinFunctions.2' for i in iss), str([(i['code'], i['path']) for i in iss[:3]]))
    s = mut(lambda s: s['devices'][0].__setitem__('lcsc', 'C999999'))
    rep, iss = device_tool.spec_check(s, EX)
    check('24f. spec lcsc != plan lcsc -> SPEC_LCSC_MISMATCH @ devices[0].lcsc', any(i['code'] == 'SPEC_LCSC_MISMATCH' and i['path'] == 'devices[0].lcsc' for i in iss))
    s = copy.deepcopy(SPEC); s['devices'] = s['devices'][:2]
    rep, iss = device_tool.spec_check(s, EX)
    check('24g. a plan part has no spec entry -> SPEC_MISSING_REF', any(i['code'] == 'SPEC_MISSING_REF' for i in iss))
    s = mut(lambda s: (s['devices'][0].__setitem__('verified', False), s['devices'][0].__setitem__('blocked', [])))
    rep, iss = device_tool.spec_check(s, EX)
    check('24h. verified=false without blocked[] -> SPEC_UNVERIFIED_NO_BLOCKED @ devices[0].verified', any(i['code'] == 'SPEC_UNVERIFIED_NO_BLOCKED' and i['path'] == 'devices[0].verified' for i in iss))
    s = mut(lambda s: s['devices'][0].__setitem__('blocked', [{'id': 'SOME_UNKNOWN_ID', 'reason': 'x'}]))
    rep, iss = device_tool.spec_check(s, EX)
    check('24i. spec blocked id not declared in plan.blocked -> SPEC_BLOCKED_NOT_IN_PLAN', any(i['code'] == 'SPEC_BLOCKED_NOT_IN_PLAN' for i in iss), str([(i['code'], i['path']) for i in iss[:3]]))
    tpl = device_tool.spec_init(EX)
    rep, iss = device_tool.spec_check(tpl, EX)
    check('24j. spec-init template is INVALID with field paths (needs filling)', rep['status'] == 'INVALID' and rep['issueCount'] > 5 and any(i['path'].endswith('.datasheetUrl') for i in iss), 'issues=%d' % rep['issueCount'])
    check('24k. spec-init template covers every plan part and pin', [d['ref'] for d in tpl['devices']] == ['J1', 'C1', 'R1'] and all(set(d['pinFunctions']) == set(EX['pins'][d['ref']]) for d in tpl['devices']))
    # CLI
    tmp = tempfile.mkdtemp(prefix='rc2_spec_')
    try:
        sp = os.path.join(tmp, 'spec.json'); save(sp, SPEC)
        r = subprocess.run([PY, '-X', 'utf8', 'device_tool.py', 'spec-check', '--spec', sp, '--plan', os.path.join(CANON, 'plan.example.json')], cwd=CANON, capture_output=True, text=True)
        check('24l. CLI spec-check example -> exit 0, status BLOCKED (valid, declared)', r.returncode == 0 and '"status": "BLOCKED"' in r.stdout and 'issueCount": 0' in r.stdout, (r.stdout or '').strip().splitlines()[-1][:120] if r.stdout else '')
        bad = copy.deepcopy(SPEC); bad['devices'][0]['name'] = ''
        bp = os.path.join(tmp, 'bad.json'); save(bp, bad)
        r = subprocess.run([PY, '-X', 'utf8', 'device_tool.py', 'spec-check', '--spec', bp, '--plan', os.path.join(CANON, 'plan.example.json')], cwd=CANON, capture_output=True, text=True)
        check('24m. CLI spec-check invalid spec -> exit 1, issues printed with paths', r.returncode == 1 and 'SPEC_FIELD_EMPTY' in r.stdout and 'devices[0].name' in r.stdout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 25 pcb-intent
def test_pcb_intent():
    doc = plan_tool.build_pcb_intent(PWL)
    check('25a. pcb-intent: schema/board/sourcePlanHash', doc['schema'] == 'pcb-intent/1' and doc['board'] == 'minimal-atomic' and doc['sourcePlanHash'] == PWL['meta']['planHash'])
    g = {x['block']: x for x in doc['groups']}
    check('25b. groups = peripheral attribution from blocks (POWER=[J1,C1], SIG=[R1]) with role/placement/priority',
          g['POWER']['refs'] == ['J1', 'C1'] and g['SIG']['refs'] == ['R1'] and g['POWER']['role'] == '电源输入与输入去耦' and g['POWER']['priority'] == 'high' and '板边' in g['POWER']['placement'], str(g.get('POWER'))[:160])
    parts = {x['ref']: x for x in doc['parts']}
    check('25c. parts: block attribution + per-pin nets + layout intent', parts['C1']['block'] == 'POWER' and parts['C1']['nets'] == {'1': 'VIN', '2': 'GND'} and parts['C1']['layout']['near'] == ['J1.1', 'J1.2'] and parts['C1']['layout']['priority'] == 'high', str(parts['C1'])[:160])
    check('25d. constraints exported', doc['constraints'] and 'VIN 输入回路面积尽量小' in doc['constraints'])
    plain = plan_tool.build_pcb_intent(EX)
    pg = {x['block']: x for x in plain['groups']}
    pp = {x['ref']: x for x in plain['parts']}
    check('25e. plain plan without layoutIntent still exports attribution (role=purpose, placement="", priority=medium, near=[])',
          pg['POWER']['placement'] == '' and pg['POWER']['priority'] == 'medium' and pg['POWER']['role'] == pg['POWER']['purpose'] and pp['C1']['layout'] == {'near': [], 'priority': 'medium', 'notes': ''} and plain['constraints'] == [])
    # layoutIntent validation
    bad = copy.deepcopy(EX); bad['layoutIntent'] = {'groups': {'NOPE': {'priority': 'high'}}}; bad['meta']['planHash'] = plancheck.plan_hash(bad)
    iss, _ = plancheck.validate_plan(bad)
    check('25f. layoutIntent: unknown group -> LAYOUT_INTENT_GROUP_UNKNOWN @ layoutIntent.groups.NOPE', any(i['code'] == 'LAYOUT_INTENT_GROUP_UNKNOWN' and i['path'] == 'layoutIntent.groups.NOPE' for i in iss), str([(i['code'], i['path']) for i in iss[:4]]))
    bad = copy.deepcopy(EX); bad['layoutIntent'] = {'groups': {'POWER': {'priority': 'urgent'}}}; bad['meta']['planHash'] = plancheck.plan_hash(bad)
    iss, _ = plancheck.validate_plan(bad)
    check('25g. layoutIntent: bad priority -> LAYOUT_INTENT_PRIORITY @ layoutIntent.groups.POWER.priority', any(i['code'] == 'LAYOUT_INTENT_PRIORITY' and i['path'] == 'layoutIntent.groups.POWER.priority' for i in iss))
    bad = copy.deepcopy(EX); bad['layoutIntent'] = {'parts': {'C1': {'near': ['NOPE.1']}}}; bad['meta']['planHash'] = plancheck.plan_hash(bad)
    iss, _ = plancheck.validate_plan(bad)
    check('25h. layoutIntent: unknown near target -> LAYOUT_INTENT_NEAR_UNKNOWN', any(i['code'] == 'LAYOUT_INTENT_NEAR_UNKNOWN' and i['path'] == 'layoutIntent.parts.C1.near[0]' for i in iss))
    bad = copy.deepcopy(EX); bad['layoutIntent'] = {'parts': {'ZZ9': {'priority': 'high'}}}; bad['meta']['planHash'] = plancheck.plan_hash(bad)
    iss, _ = plancheck.validate_plan(bad)
    check('25i. layoutIntent: unknown part ref -> LAYOUT_INTENT_PART_UNKNOWN @ layoutIntent.parts.ZZ9', any(i['code'] == 'LAYOUT_INTENT_PART_UNKNOWN' and i['path'] == 'layoutIntent.parts.ZZ9' for i in iss))
    iss, _ = plancheck.validate_plan(PWL)
    check('25j. plan-with-layout validates clean (0 issues) and its hash is consistent', iss == [] and PWL['meta']['planHash'] == plancheck.plan_hash(PWL))
    tmp = tempfile.mkdtemp(prefix='rc2_intent_')
    try:
        op = os.path.join(tmp, 'intent.json')
        r = subprocess.run([PY, '-X', 'utf8', 'plan_tool.py', 'pcb-intent', '--plan', os.path.join(ROOT, 'examples', 'pcb-intent', 'plan-with-layout.json'), '--out', op], cwd=CANON, capture_output=True, text=True)
        d2 = load(op) if os.path.isfile(op) else {}
        check('25k. CLI plan_tool pcb-intent -> exit 0, writes pcb-intent/1 with same content', r.returncode == 0 and d2.get('schema') == 'pcb-intent/1' and d2 == doc, (r.stdout or '').strip()[:120])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 26 end-to-end rc2 flow (mock)
def test_end_to_end_flow():
    intent = copy.deepcopy(EX)
    for k in ('pins', 'bodies', 'pinRot'):
        intent.pop(k, None)
    intent['batches'] = {'place': [], 'route': []}
    intent['meta']['planHash'] = plancheck.plan_hash(intent)
    # 1) device spec (LLM wrote it) validated against the electrical-intent plan
    rep, iss = device_tool.spec_check(SPEC, intent)
    check('26a. [flow] spec-check on electrical-intent plan -> BLOCKED, 0 issues', rep['status'] == 'BLOCKED' and rep['issueCount'] == 0, str(rep['status']))
    # 2) real LCSC pre-check
    fake = FakeEda(intent, device_library={
        'C280940': {'name': 'HDR 2P 2.54mm', 'libraryUuid': 'lib-basic', 'footprint': 'HDR2', 'pins': {'1': [-30, -10], '2': [-30, 10]}, 'pinRot': {'1': 180, '2': 180}, 'sides': {'1': 'LEFT', '2': 'LEFT'}, 'body': [-20, -20, 20, 20]},
        'C14663': {'name': 'CAP 100nF 0603', 'libraryUuid': 'lib-basic', 'footprint': 'C0603', 'pins': {'1': [-30, -10], '2': [-30, 10]}, 'pinRot': {'1': 180, '2': 180}, 'sides': {'1': 'LEFT', '2': 'LEFT'}, 'body': [-20, -20, 20, 20]},
        'C25804': {'name': 'RES 10k 0603', 'libraryUuid': 'lib-basic', 'footprint': 'R0603', 'pins': {'1': [-30, -10], '2': [-30, 10]}, 'pinRot': {'1': 180, '2': 180}, 'sides': {'1': 'LEFT', '2': 'LEFT'}, 'body': [-20, -20, 20, 20]}})
    lc = device_tool.check_lcscs(fake, [p['lcsc'] for p in intent['parts']])
    check('26b. [flow] real LCSC pre-check -> OK for all 3 parts', lc['status'] == 'OK' and all(lc['results'][p['lcsc']]['code'] == 'OK' for p in intent['parts']), str(lc['status']))
    # 3) symbol geometry
    reqs = [{'ref': p['ref'], 'lcsc': p['lcsc'], 'x': p['x'], 'y': p['y'], 'rot': p['rot']} for p in intent['parts']]
    geom = device_tool.inspect_devices(fake, reqs)
    check('26c. [flow] inspect -> geometry OK (lib API) for all 3 parts', geom['status'] == 'OK' and all(geom['devices'][r]['ok'] for r in ('J1', 'C1', 'R1')))
    # 4) prepare -> geometry into plan + hash
    newp, prep = device_tool.prepare_plan(intent, geom)
    check('26d. [flow] prepare merges geometry and recomputes hash', newp is not None and prep['ok'] and newp['meta']['planHash'] == plancheck.plan_hash(newp))
    # 5) validate
    iss, _ = plancheck.validate_plan(newp)
    check('26e. [flow] validate -> 0 issues (pins/bodies/pinRot/wires/labels/flags/targetNetlist all consistent)', iss == [], str([(i['code'], i['path']) for i in iss[:4]]))
    check('26f. [flow] prepared plan hash equals the minimal-atomic example hash (geometry round-trip)', newp['meta']['planHash'] == EX['meta']['planHash'], newp['meta']['planHash'][:16])
    # 6) pcb-intent for the PCB sandbox
    intent_doc = plan_tool.build_pcb_intent(newp)
    check('26g. [flow] pcb-intent export: groups/parts/nets present for the PCB sandbox', len(intent_doc['groups']) == 2 and len(intent_doc['parts']) == 3 and intent_doc['parts'][1]['nets'] == {'1': 'VIN', '2': 'GND'})
    # 7) blocked declared consistently (gate would be PASS_WITH_BLOCKED, not PASS)
    check('26h. [flow] plan.blocked + spec.blocked both declare EXAMPLE_LCSC_UNVERIFIED (gate -> PASS_WITH_BLOCKED)',
          plancheck.validate_plan(newp)[0] == [] and [b.get('id') if isinstance(b, dict) else b for b in newp.get('blocked', [])] == ['EXAMPLE_LCSC_UNVERIFIED'] and [b['id'] for b in rep['blocked']] == ['EXAMPLE_LCSC_UNVERIFIED'])
    # no page was touched by check-lcsc / inspect (only read-only labels)
    check('26i. [flow] pre-check + inspect are read-only: only lcsc_check:/device_probe: labels, no scratch/clear/place labels',
          all(c.startswith(('lcsc_check:', 'device_probe:')) for c in fake.calls), str(fake.calls[:6]))


def main():
    tests = [test_lcsc_check, test_spec_check, test_pcb_intent, test_end_to_end_flow]
    for t in tests:
        print('\n=== %s ===' % t.__name__, flush=True)
        try:
            t()
        except Exception:
            traceback.print_exc()
            check(t.__name__ + ' (exception)', False, traceback.format_exc().splitlines()[-1][:200])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_rc2_flow (v3.1.0-rc2): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    out = os.path.join(ROOT, '02-离线与mock日志')
    try:
        os.makedirs(out, exist_ok=True)
        json.dump({'suite': 'test_rc2_flow.py', 'version': 'v3.1.0-rc2', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(out, 'test_rc2_flow-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
