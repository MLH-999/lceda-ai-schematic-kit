#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_executor.py — v3.1.0-rc2 offline + mock regression suite (NO real EDA, NO network, NO LLM).

Run from the package root or anywhere:
    python tests/test_executor.py            # full suite
    python tests/test_executor.py --quick    # skip the out-of-package (zip extract) test

The suite uses `tests/fake_eda.py::FakeEda` (in-process fake of the lceda-pro invoke surface) for
all control-flow tests: stage order, invocation counts, checkpointing, page safety, DRC layering,
atomic tasks, failure stops.  It also runs `run_offline.py` and `plan_tool.py` as subprocesses.
"""
import argparse
import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
import zipfile

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS)
CANON = os.path.join(ROOT, 'canonical')
FIX = os.path.join(TESTS, 'fixtures')
RELEASE_ZIP = os.path.join(ROOT, 'release', 'lceda-ai-schematic-kit-v3.1.0-rc2.zip')
if CANON not in sys.path:
    sys.path.insert(0, CANON)
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)

import run_eda                      # noqa: E402
from fake_eda import FakeEda        # noqa: E402
from lib import atomic, localcheck, plancheck, gate, llmguard  # noqa: E402

PY = sys.executable
RESULTS = []
CFG = json.load(open(os.path.join(CANON, 'config.json'), encoding='utf-8'))
EXAMPLE = json.load(open(os.path.join(CANON, 'plan.example.json'), encoding='utf-8'))


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:220] if detail else ''), flush=True)
    return bool(cond)


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def save(p, obj):
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def run_mock(plan, board, outroot, fresh=True, allow_clear=True, fake=None, **kw):
    fake = fake or FakeEda(plan, **kw)
    br = run_eda.BoardRun(fake, board, CFG, outroot, plan=plan, fresh=fresh, allow_clear=allow_clear)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        g = br.run()
    return br, g, fake, buf.getvalue()


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def sub(args, cwd=None, timeout=240):
    r = subprocess.run([PY, '-X', 'utf8'] + args, cwd=cwd or ROOT, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


# ============================================================================ 1. compile
def test_compile():
    import compileall
    ok = compileall.compile_dir(CANON, quiet=1, force=True)
    check('1. Python compile check (canonical *.py)', bool(ok))
    for dp, dns, _ in os.walk(CANON):
        for d in list(dns):
            if d == '__pycache__':
                shutil.rmtree(os.path.join(dp, d), ignore_errors=True)


# ============================================================================ 2. offline modes
def test_offline_modes():
    tmp = tempfile.mkdtemp(prefix='rc1_offline_')
    try:
        pkg = os.path.join(tmp, 'repro')
        shutil.copytree(CANON, pkg, ignore=shutil.ignore_patterns('out', '__pycache__'))
        rc, out = sub(['run_offline.py'], cwd=pkg)
        check('2. clean copy run_offline.py -> 20 PASS / 0 FAIL', rc == 0 and 'run_offline: 20 PASS, 0 FAIL' in out, out.strip().splitlines()[-1] if out.strip() else '')
        check('2b. clean copy writes out/offline_result.json', os.path.isfile(os.path.join(pkg, 'out', 'offline_result.json')))
        d = load(os.path.join(pkg, 'out', 'offline_result.json'))
        check('2c. clean copy offline_result: 20 passes / 0 fails', len(d.get('passes', [])) == 20 and not d.get('fails') and d.get('ok'))
        for b in ('f407', 'tps'):
            shutil.copytree(os.path.join(FIX, 'readback', b), os.path.join(pkg, 'out', b))
        rc2, out2 = sub(['run_offline.py'], cwd=pkg)
        check('3. with delivered readbacks run_offline.py -> 22 PASS / 0 FAIL', rc2 == 0 and 'run_offline: 22 PASS, 0 FAIL' in out2, out2.strip().splitlines()[-1] if out2.strip() else '')
        # --- 3b (fixed: no `or True`): --out <new dir> writes the NEW dir and leaves the old out untouched
        old_result = os.path.join(pkg, 'out', 'offline_result.json')
        before = sha(old_result)
        nout = os.path.join(tmp, 'freshout', 'nested')
        rc3, out3 = sub(['run_offline.py', '--out', nout], cwd=pkg)
        new_result = os.path.join(nout, 'offline_result.json')
        check('3b. run_offline.py --out <new dir> auto-creates it and writes the result THERE',
              rc3 == 0 and os.path.isfile(new_result) and load(new_result).get('ok') is True and 'offline_result -> ' + new_result in out3, out3.strip().splitlines()[-1] if out3.strip() else '')
        check('3c. --out <new dir> leaves the package out/offline_result.json untouched',
              os.path.isfile(old_result) and sha(old_result) == before and os.path.abspath(nout) != os.path.abspath(os.path.join(pkg, 'out')))
        # --- generic --plan entry
        rc4, out4 = sub(['run_offline.py', '--plan', os.path.join(pkg, 'plan.example.json'), '--out', os.path.join(tmp, 'planout')], cwd=pkg)
        check('4. run_offline.py --plan plan.example.json -> 5 PASS / 0 FAIL', rc4 == 0 and 'run_offline --plan: 5 PASS, 0 FAIL' in out4, out4.strip().splitlines()[-1] if out4.strip() else '')
        pr = load(os.path.join(tmp, 'planout', 'offline_result.json'))
        check('4b. --plan offline_result has mode=plan, 5 passes, blocked declared', pr.get('mode') == 'plan' and len(pr.get('passes', [])) == 5 and not pr.get('fails'))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 3. screenshot gate
def test_screenshot_gate():
    tmp = tempfile.mkdtemp(prefix='rc1_shot_')
    try:
        from PIL import Image
        blank = os.path.join(tmp, 'blank.png'); Image.new('RGB', (2400, 1711), (255, 255, 255)).save(blank)
        missing = os.path.join(tmp, 'missing.png')
        garbage = os.path.join(tmp, 'garbage.png'); open(garbage, 'wb').write(b'not a png at all')
        im = Image.new('L', (1200, 800), 255); px = im.load()
        for y in range(0, 800, 7):
            for x in range(0, 1200, 5):
                px[x, y] = 0
        noise = os.path.join(tmp, 'noise.png'); im.convert('RGB').save(noise)
        real = os.path.join(FIX, 'readback', 'f407', 'shots', '05_final_export.png')
        check('5a. png_nonblank(blank)=False', run_eda.png_nonblank(blank) is False)
        check('5b. png_nonblank(missing)=False', run_eda.png_nonblank(missing) is False)
        check('5c. png_nonblank(garbage)=False', run_eda.png_nonblank(garbage) is False)
        check('5d. png_nonblank(noise)=True', run_eda.png_nonblank(noise) is True)
        check('5e. png_nonblank(delivered export)=True', run_eda.png_nonblank(real) is True)
        plan = load(os.path.join(CANON, 'plans', 'f407.json'))
        rb = load(os.path.join(FIX, 'readback', 'f407', 'final_readback.json'))
        shots = [real] * 3
        g_ok = gate.evaluate(plan, rb, True, {'final': real, 'final_size': os.path.getsize(real), 'final_nonblank': True, 'all': shots}, None)
        g_bad = gate.evaluate(plan, rb, True, {'final': blank, 'final_size': os.path.getsize(blank), 'final_nonblank': run_eda.png_nonblank(blank), 'all': shots}, None)
        g_missing = gate.evaluate(plan, rb, True, {'final': missing, 'final_size': 0, 'final_nonblank': run_eda.png_nonblank(missing), 'all': shots}, None)
        check('5f. gate: real export -> drawing_gate_pass=True', g_ok['drawing_gate_pass'] is True and g_ok['status'] == 'PASS', g_ok.get('status'))
        check('5g. gate: blank frame -> final_screenshot_nonblank FAIL -> drawing_gate_pass=False', g_bad['drawing_gate_pass'] is False and any(c['name'] == 'final_screenshot_nonblank' and not c['ok'] for c in g_bad['checks']))
        check('5h. gate: missing image -> final_screenshot_exists FAIL -> drawing_gate_pass=False', g_missing['drawing_gate_pass'] is False and any(c['name'] == 'final_screenshot_exists' and not c['ok'] for c in g_missing['checks']))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 4. checkpoint / resume (F407)
def test_checkpoint_and_resume():
    plan = load(os.path.join(CANON, 'plans', 'f407.json'))
    tmp = tempfile.mkdtemp(prefix='rc1_ckpt_')
    try:
        stages = run_eda.build_stages(plan, CFG.get('batchLimits'))
        n_stages = len(stages)
        fake = FakeEda(plan)
        br1, g1, fake, log1 = run_mock(plan, 'f407', tmp, fake=fake)
        ck = load(os.path.join(tmp, 'f407', 'checkpoint.json'))
        check('6a. first fresh mock run: all stages done, gate PASS', g1.get('status') == 'PASS' and len(ck['order']) == n_stages + 2 and br1.counters['skippedStages'] == 0,
              'stages=%d order=%d' % (n_stages, len(ck['order'])))
        # --- 5b (fixed: real assertions, no `if False else True`)
        stage_keys = [k for k in ck['order'] if not k.startswith('01_clear')]
        ok_ck = (ck.get('planHash') == br1.planhash and ck.get('executorVersion') == run_eda.EXECUTOR_VERSION
                 and len(stage_keys) == n_stages
                 and all(ck['stages'][k].get('fp') for k in stage_keys)
                 and all('elapsed' in ck['stages'][k] for k in stage_keys)
                 and all(ck['stages'][k].get('shot') for k in stage_keys if k.startswith(('02_place_', '03_atom_')))
                 and all(ck['stages'][k].get('status') == 'done' for k in stage_keys))
        check('6b. checkpoint records planHash/executorVersion/stage/fp/elapsed/shot for every stage', ok_ck,
              'planHash=%s exec=%s' % (str(ck.get('planHash'))[:12], ck.get('executorVersion')))
        # --- second run, same plan & state: only 00_open
        fake2 = FakeEda(plan)
        fake2.restore(fake.snapshot())
        br2, g2, fake2, log2 = run_mock(plan, 'f407', tmp, fresh=False, allow_clear=False, fake=fake2)
        check('6c. 2nd run (same plan/state, no --fresh): only 00_open is invoked', fake2.calls == ['00_open'], str(fake2.calls[:5]))
        check('6d. 2nd run: skippedStages == all stages (0 EDA invoke per done stage)', br2.counters['skippedStages'] == n_stages, '%d/%d' % (br2.counters['skippedStages'], n_stages))
        check('6e. 2nd run log has SKIP lines and no atom-write/place lines', log2.count('SKIP  ') == n_stages and 'atom-write' not in log2 and 'place ' not in log2, 'SKIP lines=%d' % log2.count('SKIP  '))
        check('6f. 2nd run gate still PASS', g2.get('status') == 'PASS')
        # --- tamper checkpoint planHash on a NON-fresh run -> STATE_CONFLICT (no auto clear)
        ck2 = load(os.path.join(tmp, 'f407', 'checkpoint.json'))
        ck2['planHash'] = 'deadbeef' * 8
        save(os.path.join(tmp, 'f407', 'checkpoint.json'), ck2)
        fake3 = FakeEda(plan); fake3.restore(fake.snapshot())
        br3, g3, fake3, _ = run_mock(plan, 'f407', tmp, fresh=False, allow_clear=False, fake=fake3)
        check('6g. checkpoint planHash mismatch on resume -> STATE_CONFLICT, 0 invokes, no clear', g3.get('errorCode') == 'STATE_CONFLICT' and fake3.calls == [], str(g3.get('errorCode')))
        # --- fresh (with allow_clear) after the tampered epoch: full run again, must not skip
        fake4 = FakeEda(plan); fake4.restore(fake.snapshot())
        br4, g4, fake4, log4 = run_mock(plan, 'f407', tmp, fresh=True, allow_clear=True, fake=fake4)
        n_atom_calls = sum(1 for c in fake4.calls if c.startswith('03_atom_'))
        check('6h. --fresh after epoch change: full run (clear + all atoms), nothing skipped',
              '01_clear_finalize' in fake4.calls and n_atom_calls > 0 and br4.counters['skippedStages'] == 0 and g4.get('status') == 'PASS', 'atom calls=%d' % n_atom_calls)
        # --- state behind checkpoint: restore a snapshot taken right after a place stage -> truncate & continue
        snap = None
        for lab, st in fake.history:
            if lab == '02_place_HSE':
                snap = st; break
        if snap is None:
            snap = fake.history[min(5, len(fake.history) - 1)][1]
        fake5 = FakeEda(plan); fake5.restore(snap)
        br5, g5, fake5, log5 = run_mock(plan, 'f407', tmp, fresh=False, allow_clear=False, fake=fake5)
        check('6i. state behind checkpoint -> reconcile truncates later stages and re-runs from matching prefix',
              ('reconcile' in log5 and 'truncating' in log5 and g5.get('status') == 'PASS' and br5.counters['skippedStages'] > 0 and br5.counters['skippedStages'] < n_stages),
              'skipped=%d' % br5.counters['skippedStages'])
        # --- state conflict: tampered state (move a part) -> STATE_CONFLICT, only 00_open, no clear
        fake6 = FakeEda(plan); fake6.restore(fake.snapshot())
        k0 = next(iter(fake6.parts)); fake6.parts[k0]['x'] = fake6.parts[k0]['x'] + 7
        br6, g6, fake6, log6 = run_mock(plan, 'f407', tmp, fresh=False, allow_clear=False, fake=fake6)
        check('6j. unexpected state -> STATE_CONFLICT; only 00_open invoked; no clear/write', g6.get('errorCode') == 'STATE_CONFLICT' and fake6.calls == ['00_open'], str(fake6.calls[:4]))
        err = load(os.path.join(tmp, 'f407', 'error.json'))
        check('6k. error.json has code/at/message', err.get('code') == 'STATE_CONFLICT' and 'at' in err and 'message' in err)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 5. timeout protocol
def test_timeout_recovery():
    plan = load(os.path.join(CANON, 'plans', 'f407.json'))
    tmp = tempfile.mkdtemp(prefix='rc1_tmo_')
    try:
        fake = FakeEda(plan, timeout_labels={'03_atom_HSE_00/s0': 1})
        br, g, fake, log = run_mock(plan, 'f407', tmp, fake=fake)
        check('7a. one REQUEST_TIMEOUT -> probe -> idempotent re-invoke -> run completes', br.counters['timeouts'] == 1 and br.counters['recoveries'] == 1 and g.get('status') == 'PASS', 'timeouts=%s' % br.counters['timeouts'])
        check('7b. timeout is not recorded as success (stage only done after successful re-invoke)', load(os.path.join(tmp, 'f407', 'checkpoint.json'))['stages']['03_atom_HSE_00']['status'] == 'done' and 'TIMEOUT on 03_atom_HSE_00/s0' in log)
        tmp2 = tempfile.mkdtemp(prefix='rc1_tmo2_')
        try:
            fake2 = FakeEda(plan, timeout_labels={'03_atom_HSE_00/s0': 99})
            br2, g2, fake2, log2 = run_mock(plan, 'f407', tmp2, fake=fake2)
            check('7c. 2 consecutive no-progress probes -> EDA_TIMEOUT_NO_PROGRESS', g2.get('errorCode') == 'EDA_TIMEOUT_NO_PROGRESS', str(g2.get('errorCode')))
            ck = load(os.path.join(tmp2, 'f407', 'checkpoint.json'))
            check('7d. timed-out stage is NOT marked done', ck['stages'].get('03_atom_HSE_00', {}).get('status') != 'done')
            check('7e. bounded: at most 4 read-only probes for one stuck sub-step', fake2.calls.count('00_open') <= 4, 'probes=%d' % fake2.calls.count('00_open'))
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 6. atomic tasks (example plan)
def test_atomic_two_pin():
    tmp = tempfile.mkdtemp(prefix='rc1_atom_')
    try:
        fake = FakeEda(EXAMPLE)
        br, g, fake, log = run_mock(EXAMPLE, EXAMPLE['board'], tmp, fake=fake)
        check('8a. example plan: gate PASS_WITH_BLOCKED (declared BLOCKED kept)', g.get('status') == 'PASS_WITH_BLOCKED' and g.get('selection_blocked') == ['EXAMPLE_LCSC_UNVERIFIED'], str(g.get('status')))
        c1 = [c for c in fake.calls if c.startswith('03_atom_POWER_01')]
        check('8b. 2-pin atom C1: side1 write -> side2 write -> ONE local check (order)', c1 == ['03_atom_POWER_01/s0', '03_atom_POWER_01/s1', '03_atom_POWER_01/chk'], str(c1))
        ck = load(os.path.join(tmp, EXAMPLE['board'], 'checkpoint.json'))
        atom_stage_keys = [k for k in ck['order'] if k.startswith('03_atom_')]
        check('8c. exactly ONE checkpoint record per atomic task (no /s0 /s1 /chk records)',
              len(atom_stage_keys) == len(set(atom_stage_keys)) == 3 and not any('/' in k for k in ck['order']))
        rec = ck['stages']['03_atom_POWER_01']
        check('8d. atom checkpoint records both sides (writes=2, sides=2, local checks ok)',
              rec.get('sides') == 2 and len(rec.get('writes', [])) == 2 and rec.get('checks') == {'netlist': 'ok', 'connectivity': 'ok', 'geometry': 'ok'}, json.dumps(rec.get('writes'))[:120])
        check('8e. atom C1 side1 wrote the label, side2 wrote wire+flag (both sides of C1 before the check)',
              rec['writes'][0]['created'] == ['l1'] and rec['writes'][1]['created'] == ['w1', 'f1'], json.dumps([w['created'] for w in rec['writes']]))
        # --- first-side write failure -> second side NOT written
        tmp2 = tempfile.mkdtemp(prefix='rc1_atom_fail_')
        try:
            fake2 = FakeEda(EXAMPLE, fail_labels={'03_atom_POWER_01/s0': 1})
            br2, g2, fake2, log2 = run_mock(EXAMPLE, EXAMPLE['board'], tmp2, fake=fake2)
            check('8f. side1 write failure -> ATOM_SIDE_FAILED (stage failed, gate FAIL)', g2.get('errorCode') == 'ATOM_SIDE_FAILED' and g2.get('drawing_gate_pass') is False, str(g2.get('errorCode')))
            check('8g. side1 failure: side2 was NOT attempted', not any(c == '03_atom_POWER_01/s1' for c in fake2.calls) and not any(c.endswith('/chk') and c.startswith('03_atom_POWER_01') for c in fake2.calls), str([c for c in fake2.calls if c.startswith('03_atom_POWER_01')]))
            labels_after = [l['net'] + '@' + str(l['x']) + ',' + str(l['y']) for l in fake2.labels]
            c1_wire_written = any(w['line'][:4] == [210, 120, 190, 120] for w in fake2.wires)
            check('8h. side1 failure: no side2 primitives written (no C1.2 wire/flag, C1 label absent)', (not c1_wire_written) and len(fake2.flags) == 1 and len(fake2.labels) == 1, 'wires=%d flags=%d labels=%d' % (len(fake2.wires), len(fake2.flags), len(fake2.labels)))
            ck2 = load(os.path.join(tmp2, EXAMPLE['board'], 'checkpoint.json'))
            check('8i. failed atom is not recorded done', ck2['stages'].get('03_atom_POWER_01', {}).get('status') != 'done')
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)
        perf = load(os.path.join(tmp, EXAMPLE['board'], 'perf.json'))
        check('8j. normal replay: llmCallsDuringReplay == 0 (perf) and LlmGuard.calls == 0', perf['counters']['llmCallsDuringReplay'] == 0 and llmguard.LlmGuard.count() == 0)
        check('8k. perf evidence is mock/fake-eda (not real EDA seconds)', perf.get('evidence') == 'mock/fake-eda')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 7. layered DRC
def test_layered_drc():
    tmp = tempfile.mkdtemp(prefix='rc1_drc_')
    try:
        for b, exp_drc in (('f407', 12), ('tps', 8)):
            plan = load(os.path.join(CANON, 'plans', b + '.json'))
            fake = FakeEda(plan)
            br, g, fake, log = run_mock(plan, b, tmp, fake=fake)
            perf = load(os.path.join(tmp, b, 'perf.json'))
            c = perf['counters']
            trig = c['fullDrcTriggerStages']
            check('9a[%s]. fullDrcCalls == %d (blocks + final), NOT per atom' % (b, exp_drc), c['fullDrcCalls'] == exp_drc and len(trig) == exp_drc, 'calls=%s triggers=%d' % (c['fullDrcCalls'], len(trig)))
            check('9b[%s]. full DRC only at block completion + final' % b,
                  all(t.startswith('03_blockdrc_') or t == '05_final_read' for t in trig) and sum(1 for t in trig if t.startswith('03_blockdrc_')) == (11 if b == 'f407' else 7))
            check('9c[%s]. place / atom stages never trigger a full DRC' % b,
                  not any(t.startswith(('02_place', '03_atom')) for t in trig) and all('no DRC' in l for l in log.splitlines() if '  atom ' in l or '  place ' in l))
            check('9d[%s]. atomicTaskCount matches build_stages' % b, c['atomicTaskCount'] == sum(1 for s in run_eda.build_stages(plan, CFG['batchLimits']) if s['kind'] == 'atom'), str(c['atomicTaskCount']))
            check('9e[%s]. gate PASS (%s) and final DRC zero' % (b, g.get('status')), g.get('drawing_gate_pass') is True and g.get('status') == ('PASS' if b == 'f407' else 'PASS_WITH_BLOCKED'))
        # ---- classify_intermediate unit tests (precise intermediate expectation)
        plan = load(os.path.join(CANON, 'plans', 'f407.json'))
        ok_drc = {'total': 1, 'items': [{'rule': 'CHECKFLOATPIN', 'prims': ['C4']}]}   # C4 -> DECOUPLING (not done)
        bad_drc = {'total': 1, 'items': [{'rule': 'CHECKFLOATPIN', 'prims': ['C13']}]}  # C13 -> HSE (done)
        unk_drc = {'total': 1, 'items': [{'rule': 'WHATEVER', 'prims': ['C4']}]}
        p1, a1 = localcheck.classify_intermediate(plan, ok_drc, {'total': 0, 'findings': []}, {'HSE'}, False)
        p2, _ = localcheck.classify_intermediate(plan, bad_drc, {'total': 0, 'findings': []}, {'HSE'}, False)
        p3, _ = localcheck.classify_intermediate(plan, unk_drc, {'total': 0, 'findings': []}, {'HSE'}, False)
        p4, a4 = localcheck.classify_intermediate(plan, {'total': 0, 'items': []}, {'total': 1, 'findings': [{'rule': 'TXT-SYM', 'message': 'x'}]}, {'HSE'}, False)
        p5, _ = localcheck.classify_intermediate(plan, {'total': 0, 'items': []}, {'total': 1, 'findings': [{'rule': 'TXT-SYM', 'message': 'x'}]}, {'HSE'}, True)
        p6, _ = localcheck.classify_intermediate(plan, {'total': 2, 'items': [{'rule': 'CHECKFLOATPIN', 'prims': ['C4']}]}, {'total': 0, 'findings': []}, {'HSE'}, False)
        check('10a. intermediate DRC: CHECKFLOATPIN on an incomplete block is allowed', not p1 and a1['drc'].get('CHECKFLOATPIN') == 1)
        check('10b. intermediate DRC: CHECKFLOATPIN on a COMPLETED block is a problem', bool(p2) and any('completed-block' in x['message'] for x in p2))
        check('10c. intermediate DRC: unknown rule is a problem', bool(p3))
        check('10d. intermediate lint: TXT-SYM allowed only while attributes are pending', not p4 and a4['lint'].get('TXT-SYM') == 1 and bool(p5))
        check('10e. intermediate DRC: count mismatch is a problem', bool(p6))
        # ---- abnormal: local check fails -> ONE diagnostic full DRC, recorded with trigger reason
        tmp2 = tempfile.mkdtemp(prefix='rc1_diag_')
        try:
            fake = FakeEda(EXAMPLE, bad_atom_check='03_atom_POWER_01')
            br, g, fake, log = run_mock(EXAMPLE, EXAMPLE['board'], tmp2, fake=fake)
            perf = load(os.path.join(tmp2, EXAMPLE['board'], 'perf.json'))
            trig = perf['counters']['fullDrcTriggerStages']
            check('10f. local-check failure -> ATOM_CHECK_FAILED + ONE diagnostic full DRC recorded',
                  g.get('errorCode') == 'ATOM_CHECK_FAILED' and perf['counters']['fullDrcCalls'] == 1 and trig == ['diag:03_atom_POWER_01'], str(trig))
            diag = load(os.path.join(tmp2, EXAMPLE['board'], 'diagnostic_03_atom_POWER_01.json'))
            check('10g. diagnostic record contains trigger reason + DRC result', 'local-check failed' in diag['diagnostic']['trigger'] and 'drc' in diag['diagnostic'] and diag['problems'])
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 8. coverage conservation
def test_atomic_coverage():
    fx = load(os.path.join(FIX, 'plans_v3_hashes.json'))
    for b in ('f407', 'tps'):
        p = os.path.join(CANON, 'plans', b + '.json')
        check('11a[%s]. plan electrical content identical to v3.0.0 (planHash unchanged; only meta.source neutralised)' % b, sha(p) == fx[b]['rc1_sha256'] and plancheck.plan_hash(load(p)) == fx[b]['planhash'], sha(p)[:16])
        plan = load(p)
        ok = True; tot = {'w': 0, 'f': 0, 'l': 0}; n_atoms = 0
        for rb in plan['batches']['route']:
            ats = atomic.build_block_atoms(plan, rb)
            n_atoms += len(ats)
            cw, cf, cl = set(), set(), set()
            for a in ats:
                seen = set()
                for s in a['sides']:
                    for it in s['items']:
                        k = (it['t'], it['i'])
                        if k in seen:
                            ok = False   # duplicate inside one atom
                        seen.add(k)
                for t, i in seen:
                    {'w': cw, 'f': cf, 'l': cl}[t].add(i)
            if cw != set(rb['wires']) or cf != set(rb['flags']) or cl != set(rb['labels']):
                ok = False
            tot['w'] += len(cw); tot['f'] += len(cf); tot['l'] += len(cl)
        check('11b[%s]. atoms cover every wire/flag/label exactly (union == plan, no dup inside an atom)' % b, ok,
              'atoms=%d wires=%d flags=%d labels=%d' % (n_atoms, tot['w'], tot['f'], tot['l']))
        check('11c[%s]. atomicTaskCount == number of atoms (%d)' % (b, n_atoms), n_atoms == len(atomic.build_atomic_tasks(plan)))
        check('11d[%s]. planHash recomputes & equals meta.planHash' % b, plancheck.plan_hash(plan) == plan['meta']['planHash'])
    # bridge wire is shared by both 2-pin device atoms (R3.2->D1.1 = w17 in LED)
    plan = load(os.path.join(CANON, 'plans', 'f407.json'))
    led = [rb for rb in plan['batches']['route'] if rb['name'] == 'LED'][0]
    ats = atomic.build_block_atoms(plan, led)
    shared = {}
    for a in ats:
        for s in a['sides']:
            for it in s['items']:
                shared.setdefault((it['t'], it['i']), []).append(a['label'])
    w17 = shared.get(('w', 17), [])
    check('11e. bridge wire w17 (R3.2->D1.1) belongs to BOTH device atoms R3 and D1', len(w17) == 2 and set(w17) == {'R3', 'D1'}, str(w17))
    check('11f. F407 atoms: 40; TPS atoms: 22', len(atomic.build_atomic_tasks(plan)) == 40 and len(atomic.build_atomic_tasks(load(os.path.join(CANON, 'plans', 'tps.json')))) == 22)


# ============================================================================ 9. generic plan entry + plan_tool
def test_generic_plan_entry():
    tmp = tempfile.mkdtemp(prefix='rc1_generic_')
    try:
        cfg_before = sha(os.path.join(CANON, 'config.json'))
        fake = FakeEda(EXAMPLE)
        br, g, fake, log = run_mock(EXAMPLE, EXAMPLE['board'], tmp, fake=fake)
        bdir = os.path.join(tmp, EXAMPLE['board'])
        check('12a. generic --plan-style run (no config.boards entry) completes: gate PASS_WITH_BLOCKED', g.get('status') == 'PASS_WITH_BLOCKED' and g.get('drawing_gate_pass') is True, str(g.get('status')))
        check('12b. generic run writes its own checkpoint/log/error-free gate/perf/readback in <out>/<board>/',
              all(os.path.isfile(os.path.join(bdir, f)) for f in ('checkpoint.json', 'run.log', 'gate.json', 'perf.json', 'final_readback.json')) and os.path.isfile(os.path.join(bdir, 'shots', '05_final_export.png')))
        check('12c. config.json is unchanged by a generic run (no board hardcoding needed)', sha(os.path.join(CANON, 'config.json')) == cfg_before)
        ck = load(os.path.join(bdir, 'checkpoint.json'))
        check('12d. generic checkpoint: board=minimal-atomic, planHash = example hash', ck['board'] == 'minimal-atomic' and ck['planHash'] == EXAMPLE['meta']['planHash'])
        # plan_tool validate / init / hash
        rc, out = sub(['plan_tool.py', 'validate', '--plan', os.path.join(CANON, 'plan.example.json')], cwd=CANON)
        check('12e. plan_tool validate --plan plan.example.json -> exit 0 / VALID', rc == 0 and 'VALID: 0 issues' in out, out.strip().splitlines()[-1] if out.strip() else '')
        tpl = os.path.join(tmp, 'newplan.json')
        rc, out = sub(['plan_tool.py', 'init', '--board', 'demo', '--out', tpl], cwd=CANON)
        check('12f. plan_tool init --board demo --out <file> creates a template', rc == 0 and os.path.isfile(tpl) and load(tpl).get('board') == 'demo')
        rc, out = sub(['plan_tool.py', 'validate', '--plan', tpl, '--json'], cwd=CANON)
        j = json.loads(out[out.index('{'):]) if '{' in out else {}
        check('12g. template validates as INVALID with field paths (projectUuid, parts, ...)', rc == 1 and j.get('ok') is False and any(i['path'] == 'projectUuid' for i in j.get('issues', [])))
        rc, out = sub(['plan_tool.py', 'init', '--board', 'demo2', '--out', os.path.join(tmp, 'ex.json'), '--example'], cwd=CANON)
        ex = load(os.path.join(tmp, 'ex.json'))
        check('12h. plan_tool init --example produces a valid example plan', rc == 0 and plancheck.validate_plan(ex)[0] == [] and ex['board'] == 'demo2')
        # hash --write roundtrip
        p2 = os.path.join(tmp, 'hashplan.json')
        shutil.copy2(os.path.join(CANON, 'plan.example.json'), p2)
        d = load(p2); d['meta']['planHash'] = '0' * 64; save(p2, d)
        rc, out = sub(['plan_tool.py', 'validate', '--plan', p2], cwd=CANON)
        check('12i. wrong meta.planHash -> PLAN_HASH_MISMATCH with path meta.planHash', rc == 1 and 'PLAN_HASH_MISMATCH' in out and 'meta.planHash' in out)
        rc, out = sub(['plan_tool.py', 'hash', '--plan', p2, '--write'], cwd=CANON)
        rc2, out2 = sub(['plan_tool.py', 'validate', '--plan', p2], cwd=CANON)
        check('12j. plan_tool hash --write fixes the hash; validate then passes', rc == 0 and rc2 == 0 and 'VALID: 0 issues' in out2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 10. page safety
def test_page_safety():
    tmp = tempfile.mkdtemp(prefix='rc1_safety_')
    try:
        # 1) project UUID mismatch
        bad_id = dict(EXAMPLE); bad_id['projectUuid'] = 'ffffffff-ffff-ffff-ffff-ffffffffffff'
        bad_id['meta'] = dict(EXAMPLE['meta']); bad_id['meta']['planHash'] = plancheck.plan_hash(bad_id)
        orig_id = {'projectUuid': EXAMPLE['projectUuid'], 'pageUuid': EXAMPLE['pageUuid'], 'pageName': EXAMPLE['pageName'], 'schematicName': EXAMPLE['schematicName']}
        fake = FakeEda(bad_id, identity=orig_id)
        br, g, fake, log = run_mock(bad_id, 'safety1', os.path.join(tmp, 'a'), fake=fake)
        check('13a. project UUID mismatch -> STATE_CONFLICT, only 00_open invoked, nothing cleared', g.get('errorCode') == 'STATE_CONFLICT' and fake.calls == ['00_open'], str(fake.calls[:3]))
        # 2) page UUID mismatch
        bad_page = dict(EXAMPLE); bad_page['pageUuid'] = '00000000-0000-0000-0000-0000000000ff'
        bad_page['meta'] = dict(EXAMPLE['meta']); bad_page['meta']['planHash'] = plancheck.plan_hash(bad_page)
        fake = FakeEda(bad_page, identity=orig_id)
        br, g, fake, log = run_mock(bad_page, 'safety2', os.path.join(tmp, 'b'), fake=fake)
        check('13b. page UUID mismatch -> STATE_CONFLICT, no write/clear', g.get('errorCode') == 'STATE_CONFLICT' and fake.calls == ['00_open'], str(fake.calls[:3]))
        # 3) identity unreadable
        fake = FakeEda(EXAMPLE, identity={})
        br, g, fake, log = run_mock(EXAMPLE, 'safety3', os.path.join(tmp, 'c'), fake=fake)
        check('13c. unreadable page identity -> STATE_CONFLICT (fail-closed), no write', g.get('errorCode') == 'STATE_CONFLICT' and fake.calls == ['00_open'] and 'identity unreadable' in g.get('failedMessage', ''))
        # 4) --fresh without --allow-clear (BoardRun level) -> CLEAR_NOT_ALLOWED, zero invokes
        fake = FakeEda(EXAMPLE)
        br, g, fake, log = run_mock(EXAMPLE, 'safety4', os.path.join(tmp, 'd'), fresh=True, allow_clear=False, fake=fake)
        check('13d. --fresh without --allow-clear -> CLEAR_NOT_ALLOWED, zero EDA invokes', g.get('errorCode') == 'CLEAR_NOT_ALLOWED' and fake.calls == [], str(fake.calls[:3]))
        # 5) resume without checkpoint -> STATE_CONFLICT, zero invokes, no auto clear
        fake = FakeEda(EXAMPLE)
        br, g, fake, log = run_mock(EXAMPLE, 'safety5', os.path.join(tmp, 'e'), fresh=False, allow_clear=False, fake=fake)
        check('13e. resume with no checkpoint -> STATE_CONFLICT, zero invokes (no auto clear)', g.get('errorCode') == 'STATE_CONFLICT' and fake.calls == [], str(fake.calls[:3]))
        # 6) CLI: --fresh alone -> exit 1 CLEAR_NOT_ALLOWED before touching EDA / creating out
        outdir = os.path.join(tmp, 'cli_out')
        rc, out = sub(['run_eda.py', '--plan', os.path.join(CANON, 'plan.example.json'), '--out', outdir, '--fresh'], cwd=CANON)
        check('13f. CLI --plan --fresh (no --allow-clear) -> exit 1 CLEAR_NOT_ALLOWED, out dir not created',
              rc == 1 and 'CLEAR_NOT_ALLOWED' in out and not os.path.isdir(outdir), out.strip().splitlines()[-1] if out.strip() else '')
        # 7) CLI: --allow-clear without --fresh -> CLI_USAGE
        rc, out = sub(['run_eda.py', '--plan', os.path.join(CANON, 'plan.example.json'), '--out', outdir, '--allow-clear'], cwd=CANON)
        check('13g. CLI --allow-clear without --fresh -> exit 2 CLI_USAGE', rc == 2 and 'CLI_USAGE' in out, out.strip().splitlines()[-1] if out.strip() else '')
        # 8) CLI: no --plan/--board -> CLI_USAGE; --plan bad path -> PLAN_INVALID
        rc, out = sub(['run_eda.py', '--out', outdir], cwd=CANON)
        check('13h. CLI without --plan/--board -> exit 2 CLI_USAGE', rc == 2 and 'CLI_USAGE' in out)
        rc, out = sub(['run_eda.py', '--plan', os.path.join(tmp, 'nope.json'), '--out', outdir], cwd=CANON)
        check('13i. CLI --plan missing file -> exit 1 PLAN_INVALID', rc == 1 and 'PLAN_INVALID' in out)
        # 9) --fresh with allow_clear is the ONLY way to clear: successful fresh run calls clear
        fake = FakeEda(EXAMPLE)
        br, g, fake, log = run_mock(EXAMPLE, 'safety9', os.path.join(tmp, 'f'), fresh=True, allow_clear=True, fake=fake)
        check('13j. --fresh + --allow-clear is the only path that clears (clear calls present, gate ok)',
              any(c.startswith('01_clear_') for c in fake.calls) and '01_clear_finalize' in fake.calls and g.get('drawing_gate_pass') is True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 11. validation negatives
def test_validation_negatives():
    tmp = tempfile.mkdtemp(prefix='rc1_neg_')
    try:
        base = copy.deepcopy(EXAMPLE)

        def mutated(fn):
            p = copy.deepcopy(base)
            fn(p)
            p['meta']['planHash'] = plancheck.plan_hash(p)   # keep the hash valid so the targeted issue surfaces
            return p

        cases = []
        p = copy.deepcopy(base); del p['pins']['C1']['1']; p['meta']['planHash'] = plancheck.plan_hash(p)
        cases.append(('missing pin', p, 'TARGET_NETLIST_PIN_UNKNOWN', 'targetNetlist.C1.1'))
        p = copy.deepcopy(base); p['parts'][1]['ref'] = 'J1'; p['meta']['planHash'] = plancheck.plan_hash(p)
        cases.append(('duplicate ref', p, 'PART_REF_DUPLICATE', 'parts[1].ref'))
        p = copy.deepcopy(base); p['batches']['route'][0]['wires'][0] = 99; p['meta']['planHash'] = plancheck.plan_hash(p)
        cases.append(('illegal batch index', p, 'BATCH_INDEX_OUT_OF_RANGE', 'batches.route[0].wires[0]'))
        p = copy.deepcopy(base); p['targetNetlist']['R1.2'] = ''; p['nc'] = []; p['meta']['planHash'] = plancheck.plan_hash(p)
        cases.append(('NC mismatch', p, 'NC_MISMATCH', 'nc'))
        p = copy.deepcopy(base); p['meta']['planHash'] = '0' * 64
        cases.append(('hash error', p, 'PLAN_HASH_MISMATCH', 'meta.planHash'))
        for name, pl, code, path in cases:
            issues, _ = plancheck.validate_plan(pl)
            hit = [i for i in issues if i['code'] == code]
            check('14a. validation negative [%s] -> %s @ %s' % (name, code, path), bool(hit) and any(i['path'] == path for i in hit),
                  str([(i['code'], i['path']) for i in issues[:4]]))
            check('14b. validation negative [%s]: issue has message+fix' % name, bool(hit) and hit[0].get('message') and hit[0].get('fix'))
        # CLI: validate a bad plan -> exit 1, JSON with code/path
        p = copy.deepcopy(base); p['parts'][1]['ref'] = 'J1'; p['meta']['planHash'] = plancheck.plan_hash(p)
        bad = os.path.join(tmp, 'bad.json'); save(bad, p)
        rc, out = sub(['plan_tool.py', 'validate', '--plan', bad, '--json'], cwd=CANON)
        j = json.loads(out[out.index('{'):])
        check('14c. plan_tool validate bad plan -> exit 1 + JSON issues (code, path, message, fix)',
              rc == 1 and j['ok'] is False and any(i['code'] == 'PART_REF_DUPLICATE' and i['path'] == 'parts[1].ref' and i.get('fix') for i in j['issues']))
        # valid example -> 0 issues
        issues, stats = plancheck.validate_plan(EXAMPLE)
        check('14d. example plan validates clean (0 issues)', issues == [] and stats.get('parts') == 3)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 12. out-of-package replay
_P_WS = '1217' + '生成器改造验收'
_P_USER = 'Admin' + 'istrator'
_P_ABS = 'C:' + '\\\\Users'
_P_GEN = '_' + 'gen/'


def test_out_of_package():
    if not os.path.isfile(RELEASE_ZIP):
        check('15. out-of-package replay (zip extract) skipped: release zip not present in this copy', True, RELEASE_ZIP)
        return
    tmp = tempfile.mkdtemp(prefix='rc1_extract_')
    try:
        with zipfile.ZipFile(RELEASE_ZIP) as z:
            names = z.namelist()
            z.extractall(tmp)
        roots = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
        pkg = os.path.join(tmp, roots[0])
        check('15a. release zip extracts to a single top-level folder', len(roots) == 1, roots[:2])
        # no audit-machine / workspace paths inside the extracted package
        bad = []
        for dp, dns, fns in os.walk(pkg):
            dns[:] = [d for d in dns if d not in ('__pycache__', 'out')]
            for fn in fns:
                if not fn.endswith(('.py', '.json', '.md', '.txt', '.sha256')):
                    continue
                txt = open(os.path.join(dp, fn), encoding='utf-8', errors='ignore').read()
                for pat in (_P_WS, _P_USER, _P_ABS, _P_GEN):
                    if pat in txt:
                        bad.append(os.path.relpath(os.path.join(dp, fn), pkg) + ':' + pat)
        check('15b. extracted package has no audit-machine / workspace paths', not bad, str(bad[:6]))
        cwd2 = os.path.join(pkg, 'canonical')
        ex_plan = os.path.join(pkg, 'examples', 'minimal-atomic', 'plan.json')
        rc, out = sub(['run_offline.py', '--plan', ex_plan, '--out', os.path.join(pkg, 'out_ext', 'offline')], cwd=cwd2)
        check('15c. extracted package: run_offline.py --plan examples/minimal-atomic/plan.json -> 5 PASS', rc == 0 and 'run_offline --plan: 5 PASS, 0 FAIL' in out, out.strip().splitlines()[-1] if out.strip() else '')
        rc, out = sub(['plan_tool.py', 'validate', '--plan', ex_plan], cwd=cwd2)
        check('15d. extracted package: plan_tool.py validate example -> VALID', rc == 0 and 'VALID: 0 issues' in out)
        rc, out = sub(['tests/test_executor.py', '--quick'], cwd=pkg, timeout=420)
        check('15e. extracted package: tests/test_executor.py --quick passes', rc == 0 and '0 FAIL' in out and not any(l.startswith('FAIL ') for l in out.splitlines()), out.strip().splitlines()[-1] if out.strip() else '')
        rc, out = sub(['tests/test_device_tool.py'], cwd=pkg, timeout=420)
        check('15g. extracted package: tests/test_device_tool.py (rc2 device geometry) passes', rc == 0 and '0 FAIL' in out and not any(l.startswith('FAIL ') for l in out.splitlines()), out.strip().splitlines()[-1] if out.strip() else '')
        rc, out = sub(['tests/test_rc2_flow.py'], cwd=pkg, timeout=420)
        check('15h. extracted package: tests/test_rc2_flow.py (LCSC pre-check + device spec + pcb-intent) passes', rc == 0 and '0 FAIL' in out and not any(l.startswith('FAIL ') for l in out.splitlines()), out.strip().splitlines()[-1] if out.strip() else '')
        # legacy offline (f407/tps) also works from the extracted package
        rc, out = sub(['run_offline.py', '--out', os.path.join(pkg, 'out_ext', 'legacy')], cwd=cwd2)
        check('15f. extracted package: legacy run_offline.py -> 20 PASS / 0 FAIL', rc == 0 and 'run_offline: 20 PASS, 0 FAIL' in out, out.strip().splitlines()[-1] if out.strip() else '')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ============================================================================ 13. no LLM dependency
def test_no_llm_runtime_dependency():
    banned = ['import requests', 'urllib.request', 'http.client', 'import socket', 'import openai', 'import anthropic',
              'from openai', 'from anthropic', 'api_key', 'API_KEY', 'deepseek', 'kimi', 'dashscope', 'zhipu']
    hits = []
    files = [os.path.join(CANON, f) for f in os.listdir(CANON) if f.endswith('.py')]
    files += [os.path.join(CANON, 'lib', f) for f in os.listdir(os.path.join(CANON, 'lib')) if f.endswith('.py')]
    for fp in files:
        txt = open(fp, encoding='utf-8').read()
        low = txt.lower()
        for w in banned:
            if w.lower() in low:
                hits.append(os.path.relpath(fp, CANON) + ':' + w)
    check('16a. static scan: canonical core has no LLM SDK / network / API-key dependency', not hits, str(hits[:8]))
    check('16b. LlmGuard.calls == 0 after all mock replays (architecture guard never invoked)', llmguard.LlmGuard.count() == 0, str(llmguard.LlmGuard.count()))
    check('16c. llmCallsDuringReplay is read from the guard (not a hand-filled constant)', 'llmguard.LlmGuard.count()' in open(os.path.join(CANON, 'run_eda.py'), encoding='utf-8').read())


# ============================================================================ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--quick', action='store_true', help='skip the out-of-package (zip extract) test')
    a = ap.parse_args()
    tests = [test_compile, test_offline_modes, test_screenshot_gate, test_checkpoint_and_resume, test_timeout_recovery,
             test_atomic_two_pin, test_layered_drc, test_atomic_coverage, test_generic_plan_entry, test_page_safety,
             test_validation_negatives, test_no_llm_runtime_dependency]
    if not a.quick:
        tests.append(test_out_of_package)
    for t in tests:
        print('\n=== %s ===' % t.__name__, flush=True)
        try:
            t()
        except Exception:
            traceback.print_exc()
            check(t.__name__ + ' (exception)', False, traceback.format_exc().splitlines()[-1][:200])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_executor (v3.1.0-rc2): %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    out = os.path.join(ROOT, '02-离线与mock日志')
    try:
        os.makedirs(out, exist_ok=True)
        json.dump({'suite': 'test_executor.py', 'version': 'v3.1.0-rc2', 'quick': a.quick, 'pass': len(RESULTS) - len(fails), 'fail': len(fails),
                   'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]},
                  open(os.path.join(out, 'test_executor-result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    except Exception:
        pass
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
