#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_device_tool.py — v3.1.0-rc2 device-geometry-entry tests (offline + FakeEda mock only).

Covers: rotation transforms 0/90/180/270; inspect via read-only library API; missing LCSC / LCSC
not found / device not unique; geometry / pin-direction / body-bounds missing -> BLOCKED; scratch
page fallback (temp place -> read -> delete -> verify empty; formal page untouched); prepare
(merge geometry + auto batches + recompute hash); blocked prepare refuses to write; hash
consistency.
"""
import contextlib
import copy
import io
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

import device_tool                     # noqa: E402
from fake_eda import FakeEda           # noqa: E402
from lib import devicegeom, plancheck  # noqa: E402

PY = sys.executable
RESULTS = []
SCRATCH_PAGE = 'scratch-page-uuid-0001'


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


# ------------------------------------------------------------------ device library fixture (mock)
LIB = {
    'C25804': {'name': 'RES 10k 0603', 'libraryUuid': 'lib-basic', 'footprint': 'R0603',
               'pins': {'1': [-10, 0], '2': [10, 0]}, 'pinRot': {'1': 180, '2': 0},
               'sides': {'1': 'LEFT', '2': 'RIGHT'}, 'body': [-5, -8, 5, 8]},
    'C14663': {'name': 'CAP 100nF 0603', 'libraryUuid': 'lib-basic', 'footprint': 'C0603',
               'pins': {'1': [-8, 0], '2': [8, 0]}, 'pinRot': {'1': 180, '2': 0},
               'sides': {'1': 'LEFT', '2': 'RIGHT'}, 'body': [-4, -6, 4, 6]},
    'C777777': {'ambiguous': ['SAME1', 'SAME2', 'SAME3']},
    'C100001': {'name': 'NO PINS', 'libraryUuid': 'lib-basic', 'footprint': 'X', 'pins': {}, 'body': [-5, -5, 5, 5]},
    'C100002': {'name': 'NO PIN DIRECTION', 'libraryUuid': 'lib-basic', 'footprint': 'X',
                'pins': {'1': [-10, 0], '2': [10, 0]}, 'body': [-5, -8, 5, 8]},
    'C100003': {'name': 'NO BODY', 'libraryUuid': 'lib-basic', 'footprint': 'X',
                'pins': {'1': [-10, 0], '2': [10, 0]}, 'pinRot': {'1': 180, '2': 0}, 'sides': {'1': 'LEFT', '2': 'RIGHT'},
                'omit_body': True},
    'C200001': {'name': 'SCRATCH-ONLY RES', 'libraryUuid': 'lib-basic', 'footprint': 'R0603',
                'pins': {'1': [-6, 0], '2': [6, 0]}, 'body': [-3, -5, 3, 5], 'lib_unavailable': True},
    'C200002': {'name': 'SCRATCH CLEANUP FAIL', 'libraryUuid': 'lib-basic', 'footprint': 'R0603',
                'pins': {'1': [-6, 0], '2': [6, 0]}, 'body': [-3, -5, 3, 5], 'lib_unavailable': True, 'cleanup_fail': True},
}


def inspect(reqs, **kw):
    fake = FakeEda({'projectUuid': 'p', 'pageUuid': 'g'}, device_library=LIB,
                   scratch_page_uuid=kw.get('scratch_page_uuid', SCRATCH_PAGE),
                   scratch_actual_page=kw.get('scratch_actual_page'))
    return fake, device_tool.inspect_devices(fake, reqs, allow_scratch=kw.get('allow_scratch', False),
                                             scratch_page=kw.get('scratch_page'), method=kw.get('method', 'auto'))


# ============================================================================ 1. rotation math
def test_rotation_math():
    local = {'pins': {'1': [-10, 0], '2': [10, 0]}, 'body': [-5, -8, 5, 8], 'pinRot': {'1': 180, '2': 0}}
    x, y = 100, 200
    exp = {
        0: {'p1': [90, 200], 'p2': [110, 200], 'body': [95, 192, 105, 208], 'r1': 180, 'r2': 0},
        90: {'p1': [100, 190], 'p2': [100, 210], 'body': [92, 195, 108, 205], 'r1': 270, 'r2': 90},
        180: {'p1': [110, 200], 'p2': [90, 200], 'body': [95, 192, 105, 208], 'r1': 0, 'r2': 180},
        270: {'p1': [100, 210], 'p2': [100, 190], 'body': [92, 195, 108, 205], 'r1': 90, 'r2': 270},
    }
    ok = True
    for rot, e in exp.items():
        g = devicegeom.to_plan(local, x, y, rot)
        good = (g['pins']['1'] == e['p1'] and g['pins']['2'] == e['p2'] and g['bodies'] == e['body']
                and g['pinRot']['1'] == e['r1'] and g['pinRot']['2'] == e['r2'])
        check('17a. rotation=%d: pins/body/pinRot transform' % rot, good,
              'pins=%s body=%s pinRot=%s' % (g['pins'], g['bodies'], g['pinRot']))
        ok = ok and good
    check('17b. rot_pt identity: 0/90/180/270 = (dx,dy)/(-dy,dx)/(-dx,-dy)/(dy,-dx)',
          devicegeom.rot_pt(3, 4, 0) == (3, 4) and devicegeom.rot_pt(3, 4, 90) == (-4, 3)
          and devicegeom.rot_pt(3, 4, 180) == (-3, -4) and devicegeom.rot_pt(3, 4, 270) == (4, -3))
    check('17c. rot_rect is the min/max of the 4 rotated corners (body stays axis-aligned)',
          devicegeom.rot_rect([-5, -8, 5, 8], 90) == [-8, -5, 8, 5] and devicegeom.rot_rect([-5, -8, 5, 8], 270) == [-8, -5, 8, 5])


# ============================================================================ 2. inspect via library API
def test_inspect_lib():
    fake, res = inspect([{'ref': 'R1', 'lcsc': 'C25804', 'x': 100, 'y': 200, 'rot': 0},
                         {'ref': 'R2', 'lcsc': 'C14663', 'x': 300, 'y': 100, 'rot': 90}])
    check('18a. inspect (library API): status OK, method=lib, 2 devices', res['status'] == 'OK' and res['method'] == 'lib' and len(res['devices']) == 2, res['status'])
    r1 = res['devices']['R1']
    check('18b. inspect returns existence/name/libraryUuid/footprint', r1['ok'] and r1['name'] == 'RES 10k 0603' and r1['libraryUuid'] == 'lib-basic' and r1['footprint'] == 'R0603')
    check('18c. inspect returns rot-0 local pins/body/pinRot', r1['local']['pins'] == {'1': [-10, 0], '2': [10, 0]} and r1['local']['body'] == [-5, -8, 5, 8] and r1['local']['pinRot'] == {'1': 180, '2': 0})
    check('18d. inspect returns plan-coordinate geometry for x/y/rot', r1['plan']['pins'] == {'1': [90, 200], '2': [110, 200]} and r1['plan']['bodies'] == [95, 192, 105, 208])
    r2 = res['devices']['R2']
    check('18e. rot=90 device: plan pins converted by the program', r2['plan']['pins'] == {'1': [300, 92], '2': [300, 108]} and r2['plan']['bodies'] == [294, 96, 306, 104], str(r2['plan']))
    check('18f. library path is read-only: only device_probe invokes, no scratch/page calls', all(c.startswith('device_probe:') for c in fake.calls), str(fake.calls))
    check('18g. pinRot from library `side` (LEFT=180, RIGHT=0) + rot', r2['plan']['pinRot'] == {'1': 270, '2': 90}, str(r2['plan']['pinRot']))


# ============================================================================ 3. BLOCKED cases
def test_blocked_cases():
    fake, res = inspect([{'ref': 'X1', 'lcsc': '', 'x': 0, 'y': 0, 'rot': 0}])
    b = res['blocked'][0] if res['blocked'] else {}
    check('19a. missing LCSC -> BLOCKED LCSC_MISSING, no EDA invoke', res['status'] == 'BLOCKED' and b.get('code') == 'LCSC_MISSING' and fake.calls == [], str(b))
    fake, res = inspect([{'ref': 'X2', 'lcsc': 'C999999', 'x': 0, 'y': 0, 'rot': 0}])
    b = res['blocked'][0] if res['blocked'] else {}
    check('19b. LCSC not found -> BLOCKED LCSC_NOT_FOUND', res['status'] == 'BLOCKED' and b.get('code') == 'LCSC_NOT_FOUND' and fake.calls == ['device_probe:C999999'], str(b.get('code')))
    fake, res = inspect([{'ref': 'X3', 'lcsc': 'C777777', 'x': 0, 'y': 0, 'rot': 0}])
    b = res['blocked'][0] if res['blocked'] else {}
    check('19c. LCSC matches multiple devices -> BLOCKED DEVICE_NOT_UNIQUE (never pick one)',
          res['status'] == 'BLOCKED' and b.get('code') == 'DEVICE_NOT_UNIQUE' and b.get('candidates') == ['SAME1', 'SAME2', 'SAME3'], str(b))
    # geometry missing
    fake, res = inspect([{'ref': 'X4', 'lcsc': 'C100001', 'x': 0, 'y': 0, 'rot': 0}])
    b = res['blocked'][0] if res['blocked'] else {}
    check('19d. no pins -> BLOCKED GEOMETRY_INCOMPLETE', res['status'] == 'BLOCKED' and b.get('code') in ('GEOMETRY_INCOMPLETE', 'PIN_DIRECTION_MISSING'), str(b.get('code')))
    fake, res = inspect([{'ref': 'X5', 'lcsc': 'C100002', 'x': 0, 'y': 0, 'rot': 0}])
    b = res['blocked'][0] if res['blocked'] else {}
    check('19e. pin direction missing -> BLOCKED PIN_DIRECTION_MISSING', res['status'] == 'BLOCKED' and b.get('code') == 'PIN_DIRECTION_MISSING', str(b.get('code')))
    fake, res = inspect([{'ref': 'X6', 'lcsc': 'C100003', 'x': 0, 'y': 0, 'rot': 0}])
    b = res['blocked'][0] if res['blocked'] else {}
    check('19f. body bounds missing -> BLOCKED BODY_MISSING', res['status'] == 'BLOCKED' and b.get('code') == 'BODY_MISSING', str(b.get('code')))
    check('19g. blocked entries carry ref/lcsc/code/reason', all(k in b for k in ('ref', 'lcsc', 'code', 'reason')) and bool(b.get('reason')))
    # a blocked geometry never gets plan coordinates (no guessed values)
    check('19h. blocked device has no plan geometry (ok=False, no plan key)', not res['devices']['X6'].get('ok') and 'plan' not in res['devices']['X6'])


# ============================================================================ 4. scratch fallback
def test_scratch_fallback():
    # library API unavailable -> without authorisation: BLOCKED, nothing touched
    fake, res = inspect([{'ref': 'S1', 'lcsc': 'C200001', 'x': 0, 'y': 0, 'rot': 0}])
    b = res['blocked'][0] if res['blocked'] else {}
    check('20a. library geometry unavailable & no scratch authorisation -> BLOCKED SCRATCH_NOT_AUTHORISED, no scratch call',
          res['status'] == 'BLOCKED' and b.get('code') in ('LIB_GEOMETRY_UNAVAILABLE', 'SCRATCH_NOT_AUTHORISED') and 'SCRATCH_NOT_AUTHORISED' in (b.get('reason') or '') and not any(c.startswith('scratch') for c in fake.calls), str(b.get('code')))
    # with authorisation -> scratch flow
    fake, res = inspect([{'ref': 'S1', 'lcsc': 'C200001', 'x': 500, 'y': 300, 'rot': 90}],
                        allow_scratch=True, scratch_page=SCRATCH_PAGE)
    d = res['devices']['S1']
    check('20b. scratch fallback succeeds (method=scratch)', res['status'] == 'OK' and d.get('ok') and d.get('method') == 'scratch', str(res['status']))
    seq = [c for c in fake.calls if c.startswith('scratch')]
    check('20c. scratch sequence: open -> place -> read -> cleanup -> verify',
          seq == ['scratch_open', 'scratch_place:C200001', 'scratch_read', 'scratch_cleanup', 'scratch_verify'], str(seq))
    sc = d.get('scratch') or {}
    check('20d. scratch cleanup: deleted=1, remaining=0; verify: empty=True parts=0',
          sc.get('cleanup', {}).get('remaining') == 0 and sc.get('verify', {}).get('empty') is True and sc.get('verify', {}).get('parts') == 0, json.dumps(sc)[:200])
    check('20e. no residue: scratch page empty after cleanup (FakeEda scratch.parts == {})', fake.scratch.get('parts') == {}, str(fake.scratch.get('parts')))
    check('20f. formal page untouched: no formal parts/wires/flags/labels/nc written', fake.parts == {} and fake.wires == [] and fake.flags == [] and fake.labels == [] and fake.nc == set())
    check('20g. scratch geometry: local pins are offsets from the placement origin (1000,1000)',
          d['local']['pins'] == {'1': [-6, 0], '2': [6, 0]} and d['local']['body'] == [-3, -5, 3, 5], str(d['local']))
    check('20h. scratch geometry pinRot derived from body-centre direction (1 -> 180, 2 -> 0)',
          d['local']['pinRot'] == {'1': 180, '2': 0}, str(d['local']['pinRot']))
    check('20i. scratch local -> plan at (500,300) rot 90', d['plan']['pins'] == {'1': [500, 294], '2': [500, 306]} and d['plan']['bodies'] == [495, 297, 505, 303] and d['plan']['pinRot'] == {'1': 270, '2': 90}, str(d['plan']))
    # cleanup failure -> BLOCKED (residue) and no geometry returned
    fake, res = inspect([{'ref': 'S2', 'lcsc': 'C200002', 'x': 0, 'y': 0, 'rot': 0}], allow_scratch=True, scratch_page=SCRATCH_PAGE)
    b = res['blocked'][0] if res['blocked'] else {}
    check('20j. scratch cleanup failure -> BLOCKED SCRATCH_CLEANUP_FAILED (residue detected)', res['status'] == 'BLOCKED' and b.get('code') == 'SCRATCH_CLEANUP_FAILED', str(b.get('code')))
    check('20k. cleanup-failed device has no geometry (ok=False)', not res['devices']['S2'].get('ok') and 'plan' not in res['devices']['S2'])
    # wrong scratch page -> refuse to place
    fake, res = inspect([{'ref': 'S3', 'lcsc': 'C200001', 'x': 0, 'y': 0, 'rot': 0}], allow_scratch=True, scratch_page=SCRATCH_PAGE, scratch_actual_page='other-page-uuid')
    b = res['blocked'][0] if res['blocked'] else {}
    check('20l. scratch page opened is not the authorised one -> BLOCKED SCRATCH_PAGE_MISMATCH, no place', res['status'] == 'BLOCKED' and b.get('code') == 'SCRATCH_PAGE_MISMATCH' and not any(c.startswith('scratch_place') for c in fake.calls), str(b.get('code')))


# ============================================================================ 5. prepare (merge geometry -> plan, hash)
def test_prepare():
    ex = load(os.path.join(CANON, 'plan.example.json'))
    # --- build an "electrical intent" plan: parts+blocks+targetNetlist+nc+wires/labels/flags, but NO geometry, NO batches
    intent = copy.deepcopy(ex)
    for k in ('pins', 'bodies', 'pinRot'):
        intent.pop(k, None)
    intent['batches'] = {'place': [], 'route': []}
    intent['meta']['planHash'] = plancheck.plan_hash(intent)
    # inspect the 3 example parts through the library API (mock)
    reqs = [{'ref': p['ref'], 'lcsc': p['lcsc'], 'x': p['x'], 'y': p['y'], 'rot': p['rot']} for p in intent['parts']]
    fake = FakeEda(intent, device_library={
        'C280940': {'name': 'HDR 2P', 'libraryUuid': 'lib-basic', 'footprint': 'HDR2', 'pins': {'1': [-30, -10], '2': [-30, 10]}, 'pinRot': {'1': 180, '2': 180}, 'sides': {'1': 'LEFT', '2': 'LEFT'}, 'body': [-20, -20, 20, 20]},
        'C14663': LIB['C14663'], 'C25804': LIB['C25804']})
    geom = device_tool.inspect_devices(fake, reqs)
    check('21a. inspect all example parts via library API', geom['status'] == 'OK' and geom['method'] == 'lib', geom['status'])
    newp, rep = device_tool.prepare_plan(intent, geom)
    check('21b. prepare ok: geometry merged for all 3 refs', newp is not None and rep['ok'] and sorted(rep['merged']) == ['C1', 'J1', 'R1'], str(rep.get('blocked')))
    check('21c. prepare writes pins/bodies/pinRot into the plan (program-converted)',
          set(newp['pins']) == {'J1', 'C1', 'R1'} and set(newp['bodies']) == {'J1', 'C1', 'R1'} and len(newp['pinRot']) == 6)
    # the library fixture geometry differs from the example's hand-written geometry -> compare against to_plan(local)
    loc = geom['devices']['C1']['local']
    pg = devicegeom.to_plan(loc, 240, 110, 0)
    check('21d. merged geometry equals to_plan(local, x, y, rot)', newp['pins']['C1'] == pg['pins'] and newp['bodies']['C1'] == pg['bodies'])
    check('21e. prepare recomputes meta.planHash == plancheck.plan_hash(new plan)', newp['meta']['planHash'] == plancheck.plan_hash(newp) and newp['meta']['planHash'] != intent['meta']['planHash'], newp['meta']['planHash'][:16])
    check('21f. prepare auto-generates batches.place by block (2 blocks: POWER, SIG)', rep.get('autoPlaceBatches') == 2 and [b['name'] for b in newp['batches']['place']] == ['POWER', 'SIG'], str(newp['batches']['place']))
    check('21g. prepare auto-generates batches.route by item batch field', rep.get('autoRouteBatches') == 2 and set(newp['batches']['route'][0]) == {'name', 'wires', 'flags', 'labels'}, str([b['name'] for b in newp['batches']['route']]))
    # --- prepare is hash-consistent: a plan prepared from its own (matching) geometry keeps the same hash
    ex2 = copy.deepcopy(ex)
    fake2 = FakeEda(ex2, device_library={
        'C280940': {'name': 'HDR 2P', 'libraryUuid': 'lib-basic', 'footprint': 'HDR2', 'pins': {'1': [-30, -10], '2': [-30, 10]}, 'pinRot': {'1': 180, '2': 180}, 'sides': {'1': 'LEFT', '2': 'LEFT'}, 'body': [-20, -20, 20, 20]},
        'C14663': LIB['C14663'], 'C25804': LIB['C25804']})
    geom2 = device_tool.inspect_devices(fake2, reqs)
    newp2, rep2 = device_tool.prepare_plan(ex2, geom2)
    # the example's own pins were hand-written with pinRot etc.; we only assert hash consistency + idempotence
    check('21h. prepare idempotent: prepare(prepared plan, same geometry) -> same hash', device_tool.prepare_plan(newp2, geom2)[0]['meta']['planHash'] == newp2['meta']['planHash'])
    # --- blocked geometry -> refuse to merge (no guessed values)
    bad_geom = copy.deepcopy(geom)
    bad_geom['devices']['C1'] = {'ref': 'C1', 'lcsc': 'C14663', 'ok': False, 'blocked': {'ref': 'C1', 'lcsc': 'C14663', 'code': 'PIN_DIRECTION_MISSING', 'reason': 'pin direction missing'}}
    bad_geom['blocked'] = [bad_geom['devices']['C1']['blocked']]
    newp3, rep3 = device_tool.prepare_plan(intent, bad_geom)
    check('21i. prepare with a BLOCKED device -> ok=False, new plan None, blocked listed', newp3 is None and rep3['ok'] is False and any(b.get('code') == 'PIN_DIRECTION_MISSING' for b in rep3['blocked']))
    check('21j. blocked prepare did not write any geometry into the plan', newp3 is None)
    # --- lcsc mismatch
    mis = copy.deepcopy(geom)
    mis['devices']['C1']['lcsc'] = 'C999999'
    newp4, rep4 = device_tool.prepare_plan(intent, mis)
    check('21k. geometry lcsc != plan part lcsc -> BLOCKED LCSC_MISMATCH, no merge', newp4 is None and any(b.get('code') == 'LCSC_MISMATCH' for b in rep4['blocked']))
    # --- missing geometry entry
    miss = copy.deepcopy(geom); del miss['devices']['R1']
    newp5, rep5 = device_tool.prepare_plan(intent, miss)
    check('21l. geometry entry missing for a plan part -> BLOCKED GEOMETRY_MISSING_FOR_REF', newp5 is None and any(b.get('code') == 'GEOMETRY_MISSING_FOR_REF' for b in rep5['blocked']))

    # --- CLI: plan_tool prepare --plan --geometry --out  (no EDA needed)
    tmp = tempfile.mkdtemp(prefix='rc2_prep_')
    try:
        pp = os.path.join(tmp, 'plan.json'); gp = os.path.join(tmp, 'geom.json'); op = os.path.join(tmp, 'plan.out.json')
        save(pp, intent); save(gp, geom)
        r = subprocess.run([PY, '-X', 'utf8', 'plan_tool.py', 'prepare', '--plan', pp, '--geometry', gp, '--out', op], cwd=CANON, capture_output=True, text=True)
        check('21m. CLI plan_tool prepare -> exit 0, writes plan with recomputed hash', r.returncode == 0 and os.path.isfile(op) and load(op)['meta']['planHash'] == plancheck.plan_hash(load(op)), (r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr).strip() else '')
        r2 = subprocess.run([PY, '-X', 'utf8', 'plan_tool.py', 'validate', '--plan', op], cwd=CANON, capture_output=True, text=True)
        # the example's targetNetlist/wires were authored for the example's own pin coordinates; after merging the
        # (different) fixture geometry the wires no longer match -> validation reports issues (expected, not a crash)
        check('21n. CLI prepare output is re-validated (plan_tool validate runs; issues are reported with paths)', r2.returncode in (0, 1) and ('VALID' in r2.stdout or 'issue' in r2.stdout), (r2.stdout or '').strip().splitlines()[-1][:120] if r2.stdout else '')
        # blocked CLI: exit 1, plan untouched
        bg = os.path.join(tmp, 'badgeom.json'); save(bg, bad_geom)
        before = open(pp, 'rb').read()
        r3 = subprocess.run([PY, '-X', 'utf8', 'plan_tool.py', 'prepare', '--plan', pp, '--geometry', bg, '--out', op], cwd=CANON, capture_output=True, text=True)
        check('21o. CLI prepare with BLOCKED geometry -> exit 1, plan not written', r3.returncode == 1 and open(pp, 'rb').read() == before and 'BLOCKED' in r3.stdout, (r3.stdout or '').strip().splitlines()[-1][:120] if r3.stdout else '')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 6. CLI guards
def test_cli_guards():
    tmp = tempfile.mkdtemp(prefix='rc2_cli_')
    try:
        # missing LCSC -> BLOCKED without needing an EDA session
        r = subprocess.run([PY, '-X', 'utf8', 'device_tool.py', 'inspect', '--ref', 'X1', '--lcsc', ''], cwd=CANON, capture_output=True, text=True)
        check('22a. CLI inspect with empty --lcsc -> exit 1 BLOCKED LCSC_MISSING (no EDA needed)', r.returncode == 1 and 'LCSC_MISSING' in r.stdout, (r.stdout or '').strip().splitlines()[-1][:140] if r.stdout else '')
        r = subprocess.run([PY, '-X', 'utf8', 'device_tool.py', 'inspect'], cwd=CANON, capture_output=True, text=True)
        check('22b. CLI inspect without --ref/--parts -> exit 2 CLI_USAGE', r.returncode == 2 and 'CLI_USAGE' in r.stdout, (r.stdout or '').strip()[:120])
        r = subprocess.run([PY, '-X', 'utf8', 'plan_tool.py', 'inspect-devices', '--plan', os.path.join(CANON, 'plan.example.json')], cwd=CANON, capture_output=True, text=True, env=dict(os.environ, LCEDA_CLI=''))
        check('22c. CLI inspect-devices without --cli/LCEDA_CLI -> exit 2 EDA_CLI_MISSING', r.returncode == 2 and 'EDA_CLI_MISSING' in r.stdout, (r.stdout or '').strip()[:140])
        r = subprocess.run([PY, '-X', 'utf8', 'plan_tool.py', '--help'], cwd=CANON, capture_output=True, text=True)
        check('22d. plan_tool help lists inspect-devices + prepare', 'inspect-devices' in r.stdout and 'prepare' in r.stdout)
        r = subprocess.run([PY, '-X', 'utf8', 'device_tool.py', '--help'], cwd=CANON, capture_output=True, text=True)
        check('22e. device_tool help lists inspect + prepare', 'inspect' in r.stdout and 'prepare' in r.stdout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    tests = [test_rotation_math, test_inspect_lib, test_blocked_cases, test_scratch_fallback, test_prepare, test_cli_guards]
    for t in tests:
        print('\n=== %s ===' % t.__name__, flush=True)
        try:
            t()
        except Exception:
            traceback.print_exc()
            check(t.__name__ + ' (exception)', False, traceback.format_exc().splitlines()[-1][:200])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_device_tool (v3.1.0-rc2): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    out = os.path.join(ROOT, '02-离线与mock日志')
    try:
        os.makedirs(out, exist_ok=True)
        json.dump({'suite': 'test_device_tool.py', 'version': 'v3.1.0-rc2', 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(out, 'test_device_tool-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
