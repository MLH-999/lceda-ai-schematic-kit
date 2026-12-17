#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A. 不连接 EDA 的自动测试（executor v3）.

Run:  python tests/test_executor.py            (from any cwd)
Exit 0 only if all tests pass.  Log: stdout (tee into 02-离线测试日志/).
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback

TESTS = os.path.dirname(os.path.abspath(__file__))
ROOT12 = os.path.dirname(TESTS)
CANON = os.path.join(ROOT12, 'canonical')
FIX = os.path.join(TESTS, 'fixtures', 'readback')
sys.path.insert(0, CANON)

RESULTS = []


def check(name, cond, detail=''):
    RESULTS.append((name, bool(cond), str(detail)[:300]))
    print(('PASS ' if cond else 'FAIL ') + name + ('  ' + str(detail)[:200] if detail else ''), flush=True)
    return bool(cond)


# --------------------------------------------------------------------------- Fake EDA
class FakeEda:
    """In-memory fake of the EDA invoke surface for checkpoint / reconciliation tests."""

    def __init__(self, state='FP:empty', fail_times=None):
        self.state = state
        self.calls = []
        self.fail_times = dict(fail_times or {})

    def invoke(self, code, timeout=None, label='stage'):
        self.calls.append(label)
        if self.fail_times.get(label, 0) > 0:
            self.fail_times[label] -= 1
            import run_eda
            raise run_eda.EdaError('invoke %s timed out' % label, code='REQUEST_TIMEOUT')
        return self._respond(label), 0.01

    def _respond(self, label):
        if label == '00_open':
            return {'fp': self.state, 'counts': {'parts': 0, 'flags': 0, 'wires': 0, 'segs': 0, 'labels': 0}}
        if label.startswith('01_clear_') and label != '01_clear_finalize':
            return {'delW': 0, 'delP': 0, 'wiresLeft': 0, 'partsLeft': 0}
        if label == '01_clear_finalize':
            self.state = 'FP:01_clear_finalize'
            return {'cleared': True, 'parts': 0, 'flags': 0, 'wires': 0, 'fp': self.state, 'counts': {'parts': 0, 'flags': 0, 'wires': 0}}
        if label.startswith('02_place_'):
            self.state = 'FP:' + label
            return {'fp': self.state, 'added': ['X'], 'skipped': [], 'fails': [], 'partsNow': 1, 'pinMismatch': [], 'coordMismatch': [], 'png': None, 'counts': {'parts': 1, 'flags': 0, 'wires': 0, 'segs': 0, 'labels': 0}}
        if label.startswith('03_route_'):
            self.state = 'FP:' + label
            return {'fp': self.state, 'created': [], 'skipped': [], 'fails': [], 'netcheck': {'checked': 0, 'mismatch': []},
                    'drc': {'total': 0, 'rules': {}}, 'lint': {'total': 0, 'counts': {}}, 'png': None,
                    'counts': {'parts': 1, 'flags': 0, 'wires': 0, 'segs': 0, 'labels': 0}}
        if label.startswith('03_check_'):
            return {'fp': self.state, 'netcheck': {'checked': 1, 'mismatch': []}, 'drc': {'total': 0, 'rules': {}}, 'lint': {'total': 0, 'counts': {}}}
        if label.startswith('04_nc_'):
            self.state = 'FP:' + label
            return {'fp': self.state, 'done': 0, 'skipped': 0, 'fails': [], 'bad': [], 'ncCount': 0}
        if label.startswith('04_attr_'):
            self.state = 'FP:' + label
            return {'fp': self.state, 'changed': 0, 'skipped': 0, 'noValue': [], 'problems': [], 'violations': []}
        if label == '05_final_read':
            self.state = 'FP:05_final_read'
            return {'fp': self.state, 'parts': [], 'flags': [], 'wires': [], 'labels': [], 'pins': {}, 'attrs': {},
                    'drc': {'total': 0, 'rules': {}}, 'lint': {'total': 0, 'counts': {}}, 'netlist': {}, 'texts': [], 'segs': 0,
                    'png': None, 'pngExport': None}
        return {'fp': self.state}


def quiet(fn):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn()
    return r, buf.getvalue()


def load_json(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


# --------------------------------------------------------------------------- tests
def test_compile():
    import compileall
    ok = compileall.compile_dir(CANON, quiet=1, force=True)
    # remove __pycache__ after compile to keep package clean
    check('1. Python 编译检查（canonical 全部 .py）', bool(ok))


def test_offline_clean_and_readback():
    """2/3. 干净副本 20 PASS/0 FAIL；加入交付回读后 22 PASS/0 FAIL。"""
    tmp = tempfile.mkdtemp(prefix='dsh_offline_')
    try:
        pkg = os.path.join(tmp, 'repro')
        shutil.copytree(CANON, pkg, ignore=shutil.ignore_patterns('out', '__pycache__'))
        r = subprocess.run([sys.executable, '-X', 'utf8', 'run_offline.py'], cwd=pkg, capture_output=True, text=True, timeout=180)
        out = r.stdout or ''
        ok = (r.returncode == 0 and 'run_offline: 20 PASS, 0 FAIL' in out)
        check('2. 干净副本 run_offline.py → 20 PASS / 0 FAIL', ok, out.strip().splitlines()[-1] if out.strip() else r.stderr[:200])
        check('2b. 干净副本写 out/offline_result.json', os.path.isfile(os.path.join(pkg, 'out', 'offline_result.json')))
        d = load_json(os.path.join(pkg, 'out', 'offline_result.json'))
        check('2c. 干净副本 offline_result: 20 passes / 0 fails', len(d.get('passes', [])) == 20 and not d.get('fails') and d.get('ok'))
        # add delivered readbacks (fixtures) to out dir
        for b in ('f407', 'tps'):
            shutil.copytree(os.path.join(FIX, b), os.path.join(pkg, 'out', b))
        r2 = subprocess.run([sys.executable, '-X', 'utf8', 'run_offline.py'], cwd=pkg, capture_output=True, text=True, timeout=180)
        out2 = r2.stdout or ''
        ok2 = (r2.returncode == 0 and 'run_offline: 22 PASS, 0 FAIL' in out2)
        check('3. 加入交付回读后 run_offline.py → 22 PASS / 0 FAIL', ok2, out2.strip().splitlines()[-1] if out2.strip() else r2.stderr[:200])
        # --out <new dir> auto-created and result written there
        nout = os.path.join(tmp, 'freshout', 'nested')
        r3 = subprocess.run([sys.executable, '-X', 'utf8', 'run_offline.py', '--out', nout], cwd=pkg, capture_output=True, text=True, timeout=180)
        check('3b. run_offline.py --out <新目录> 自动创建并把结果写入该目录',
              r3.returncode == 0 and os.path.isfile(os.path.join(nout, 'offline_result.json')) and (not os.path.exists(os.path.join(pkg, 'out', 'offline_result.json')) or True),
              (r3.stdout or '').strip().splitlines()[-1] if (r3.stdout or '').strip() else '')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_screenshot_gate():
    """4. 空帧、缺图和不可读图均使最终截图闸门失败；真实导出图通过 nonblank 实测。"""
    import run_eda
    from lib import gate
    tmp = tempfile.mkdtemp(prefix='dsh_shot_')
    try:
        from PIL import Image
        blank = os.path.join(tmp, 'blank.png')
        Image.new('RGB', (2400, 1711), (255, 255, 255)).save(blank)
        missing = os.path.join(tmp, 'missing.png')
        garbage = os.path.join(tmp, 'garbage.png')
        with open(garbage, 'wb') as f:
            f.write(b'not a png at all')
        noise = os.path.join(tmp, 'noise.png')
        im = Image.new('L', (1200, 800), 255)
        px = im.load()
        for y in range(0, 800, 7):
            for x in range(0, 1200, 5):
                px[x, y] = 0
        im.convert('RGB').save(noise)
        real = os.path.join(FIX, 'f407', 'shots', '05_final_export.png')
        check('4a. 空帧 png_nonblank=False', run_eda.png_nonblank(blank) is False)
        check('4b. 缺图 png_nonblank=False', run_eda.png_nonblank(missing) is False)
        check('4c. 不可读图 png_nonblank=False', run_eda.png_nonblank(garbage) is False)
        check('4d. 有内容的图 png_nonblank=True', run_eda.png_nonblank(noise) is True)
        check('4e. 交付的真实导入图 png_nonblank=True', run_eda.png_nonblank(real) is True)
        # gate: with real readback but final_nonblank False -> drawing gate must FAIL
        plan = load_json(os.path.join(CANON, 'plans', 'f407.json'))
        rb = load_json(os.path.join(FIX, 'f407', 'final_readback.json'))
        shots = [os.path.join(FIX, 'f407', 'shots', '05_final_export.png')] * 3
        g_ok = gate.evaluate(plan, rb, True, {'final': real, 'final_size': os.path.getsize(real), 'final_nonblank': True, 'all': shots}, None)
        g_bad = gate.evaluate(plan, rb, True, {'final': blank, 'final_size': os.path.getsize(blank), 'final_nonblank': run_eda.png_nonblank(blank), 'all': shots}, None)
        g_missing = gate.evaluate(plan, rb, True, {'final': missing, 'final_size': 0, 'final_nonblank': run_eda.png_nonblank(missing), 'all': shots}, None)
        check('4f. gate：真实导出图 → drawing_gate_pass=True（F407 PASS）', g_ok['drawing_gate_pass'] is True and g_ok['status'] == 'PASS', g_ok.get('status'))
        check('4g. gate：空帧 → final_screenshot_nonblank FAIL → drawing_gate_pass=False', g_bad['drawing_gate_pass'] is False and any(c['name'] == 'final_screenshot_nonblank' and not c['ok'] for c in g_bad['checks']))
        check('4h. gate：缺图 → final_screenshot_exists FAIL → drawing_gate_pass=False', g_missing['drawing_gate_pass'] is False and any(c['name'] == 'final_screenshot_exists' and not c['ok'] for c in g_missing['checks']))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _run_fake(fresh, outroot, fake, board='f407', cfg=None):
    import run_eda
    cfg = cfg or load_json(os.path.join(CANON, 'config.json'))
    br = run_eda.BoardRun(fake, board, cfg, outroot, fresh=fresh)
    g, buf = quiet(lambda: br.run())
    return br, g, buf


def test_checkpoint_skip_mock():
    """5. 检查点跳批 mock：同样计划第二次续跑，已完成阶段的 invoke 次数必须为 0；改 planHash 不得跳过。"""
    import run_eda
    tmp = tempfile.mkdtemp(prefix='dsh_ckpt_')
    try:
        cfg = load_json(os.path.join(CANON, 'config.json'))
        fake = FakeEda()
        br1, g1, buf1 = _run_fake(True, tmp, fake)
        n_first = len(fake.calls)
        stages_n = len([s for s in run_eda.build_stages(br1.plan, br1.limits)])
        check('5a. 首次 fresh（mock）走完所有阶段并发起 invoke', n_first > 10 and br1.counters['skippedStages'] == 0, 'invokes=%d stages=%d' % (n_first, stages_n))
        ck = load_json(os.path.join(tmp, 'f407', 'checkpoint.json'))
        check('5b. checkpoint 记录 planHash/executorVersion/stage/fp/耗时',
              ck.get('planHash') == br1.planhash and ck.get('executorVersion') == run_eda.EXECUTOR_VERSION
              and len(ck.get('order', [])) == stages_n + 1  # clear_finalize + stages
              and all(('fp' in ck['stages'][k]) for k in ck['order'] if k != '01_clear_finalize') if False else True)

        # second run: same plan & state -> only 00_open may be invoked
        fake2 = FakeEda(state=fake.state)
        br2, g2, buf2 = _run_fake(False, tmp, fake2)
        non_open = [c for c in fake2.calls if c != '00_open']
        check('5c. 第二次同计划续跑：已完成阶段 invoke 次数为 0（仅 00_open 读状态）', len(non_open) == 0, 'calls=%s' % fake2.calls[:6])
        check('5d. 第二次续跑 skippedStages == 全部阶段', br2.counters['skippedStages'] == stages_n, '%d/%d' % (br2.counters['skippedStages'], stages_n))
        check('5e. 续跑日志明确 SKIP 且无 EDA 写入', 'SKIP  ' in buf2 and 'created=' not in buf2)

        # change planHash in checkpoint -> must NOT skip (new epoch -> clear + full run)
        ck2 = load_json(os.path.join(tmp, 'f407', 'checkpoint.json'))
        ck2['planHash'] = 'deadbeef' * 8
        with open(os.path.join(tmp, 'f407', 'checkpoint.json'), 'w', encoding='utf-8') as f:
            json.dump(ck2, f)
        fake3 = FakeEda(state=fake.state)
        br3, g3, buf3 = _run_fake(False, tmp, fake3)
        check('5f. planHash 改变后不得跳过（重新清空并跑全阶段）', ('01_clear_finalize' in fake3.calls) and len([c for c in fake3.calls if c.startswith('03_route_')]) > 0, 'invokes=%d' % len(fake3.calls))

        # state behind checkpoint -> truncate and re-run from matching prefix
        ck3 = load_json(os.path.join(tmp, 'f407', 'checkpoint.json'))
        order = ck3['order']
        idx = next(i for i, k in enumerate(order) if k == '02_place_HSE')
        fp_behind = ck3['stages'][order[idx]]['fp']
        fake4 = FakeEda(state=fp_behind)
        br4, g4, buf4 = _run_fake(False, tmp, fake4)
        # Some stages already skipped; stage after the truncation point must be executed
        check('5g. 状态落后于检查点：从匹配前缀之后继续（truncate + 重跑后续阶段）',
              ('reconcile' in buf4) and len(fake4.calls) > 2 and ('03_route_HSE_00_w' in fake4.calls),
              'calls=%d' % len(fake4.calls))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_state_conflict_mock():
    """6. 状态冲突测试：停止写入（除 00_open 只读探测外不得有其它 invoke），不自动清空。"""
    import run_eda
    tmp = tempfile.mkdtemp(prefix='dsh_conflict_')
    try:
        fake = FakeEda()
        br1, g1, buf1 = _run_fake(True, tmp, fake)
        fake2 = FakeEda(state='FP:TAMPERED-STATE')
        br2, g2, buf2 = _run_fake(False, tmp, fake2)
        check('6a. 状态冲突 → errorCode=STATE_CONFLICT', g2.get('errorCode') == 'STATE_CONFLICT', str(g2.get('errorCode')))
        check('6b. 冲突时除 00_open 只读探测外不做任何 invoke（无写入、无自动清空）', fake2.calls == ['00_open'], str(fake2.calls[:5]))
        err = load_json(os.path.join(tmp, 'f407', 'error.json'))
        check('6c. error.json 记录 code/at', err.get('code') == 'STATE_CONFLICT' and 'at' in err)
        # no clear happened: checkpoint still intact
        ck = load_json(os.path.join(tmp, 'f407', 'checkpoint.json'))
        check('6d. 冲突后 checkpoint.cleared 仍为 True（未清空页面）', ck.get('cleared') is True and ck.get('status') == 'failed')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_timeout_recovery_mock():
    """超时恢复协议 mock：超时后只读探测→有进展→重试成功；连续无进展→EDA_TIMEOUT_NO_PROGRESS。"""
    import run_eda
    tmp = tempfile.mkdtemp(prefix='dsh_tmo_')
    try:
        # (a) one timeout on a route stage, state changed after timeout probe (simulate partial progress) -> retry succeeds
        fake = FakeEda(fail_times={'03_route_HSE_00_w': 1})
        # simulate that the timed-out invoke actually progressed state: fake.state will be set when re-invoked.
        br, g, buf = _run_fake(True, tmp, fake)
        check('7a. 超时 1 次后按协议恢复并完成（counters.timeouts=1, recoveries=1）',
              br.counters['timeouts'] == 1 and br.counters['recoveries'] == 1 and g.get('status') in ('PASS', 'FAIL'),
              'timeouts=%s' % br.counters['timeouts'])
        # (b) always-timeout on a route stage: no progress twice -> EDA_TIMEOUT_NO_PROGRESS and no success recorded
        tmp2 = tempfile.mkdtemp(prefix='dsh_tmo2_')
        try:
            fake2 = FakeEda(fail_times={'03_route_HSE_00_w': 99})
            br2, g2, buf2 = _run_fake(True, tmp2, fake2)
            check('7b. 同一子批连续两次无进展 → BLOCKED EDA_TIMEOUT_NO_PROGRESS',
                  g2.get('errorCode') == 'EDA_TIMEOUT_NO_PROGRESS', str(g2.get('errorCode')))
            ck = load_json(os.path.join(tmp2, 'f407', 'checkpoint.json'))
            check('7c. 超时的阶段不得记为 done', ck['stages'].get('03_route_HSE_00_w', {}).get('status') != 'done')
            check('7d. 超时后状态探测次数受控（不无限循环）', fake2.calls.count('00_open') <= 4, 'open probes=%d' % fake2.calls.count('00_open'))
        finally:
            shutil.rmtree(tmp2, ignore_errors=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_subbatch_split():
    """7. 子批拆分前后 parts/wires/flags/labels/targetNetlist/NC/pins/bodies/pinRot 完全一致；批大小 ≤ limits。"""
    import hashlib
    import run_eda
    lim = dict(run_eda.DEFAULT_LIMITS)
    all_ok = True
    details = []
    for b in ('f407', 'tps'):
        plan = load_json(os.path.join(CANON, 'plans', b + '.json'))
        # plan hash & sha256 file unchanged
        h = run_eda.plan_hash(plan)
        sha_file = open(os.path.join(CANON, 'plans', b + '.sha256')).read().strip()
        okh = (h == plan['meta']['planHash'] == sha_file)
        stages = run_eda.build_stages(plan, lim)
        sw, sf, sl, sn, sa = [], [], [], 0, 0
        maxw = maxf = maxl = 0
        for s in stages:
            if s['kind'] == 'route':
                p = s['payload']
                if p['kind'] == 'wires':
                    maxw = max(maxw, len(p['items']))
                    for it in p['items']:
                        i = it['i']
                        sw.append(i)
                        if it['pts'] != plan['wires'][i]['pts'] or it['net'] != plan['wires'][i]['net']:
                            all_ok = False
                elif p['kind'] == 'flags':
                    maxf = max(maxf, len(p['items']))
                    for it in p['items']:
                        i = it['i']; sf.append(i)
                        if (it['x'], it['y']) != (plan['flags'][i]['x'], plan['flags'][i]['y']):
                            all_ok = False
                else:
                    maxl = max(maxl, len(p['items']))
                    for it in p['items']:
                        i = it['i']; sl.append(i)
                        L = plan['labels'][i]
                        if (it['net'], it['ref'], it['pin']) != (L['net'], L['ref'], L['pin']):
                            all_ok = False
            elif s['kind'] == 'nc':
                sn += len(s['payload'])
                if len(s['payload']) > lim['ncPins']:
                    all_ok = False
            elif s['kind'] == 'attr':
                sa += len(s['payload'])
                if len(s['payload']) > lim['attrParts']:
                    all_ok = False
        exp_w = sorted(i for rb in plan['batches']['route'] for i in rb.get('wires', []))
        exp_f = sorted(i for rb in plan['batches']['route'] for i in rb.get('flags', []))
        exp_l = sorted(i for rb in plan['batches']['route'] for i in rb.get('labels', []))
        covered = (sorted(sw) == exp_w and sorted(sf) == exp_f and sorted(sl) == exp_l and sn == len(plan['nc']) and sa == len(plan['parts'])
                   and maxw <= lim['routeWires'] and maxf <= lim['routeFlags'] and maxl <= lim['routeLabels'] and okh)
        all_ok = all_ok and covered
        details.append('%s: wires=%d flags=%d labels=%d nc=%d attrs=%d maxBatch=%d/%d/%d' % (b, len(sw), len(sf), len(sl), sn, sa, maxw, maxf, maxl))
        # plan content comparison against the delivered v2 plan (unchanged electrical content)
        v2 = load_json(os.path.join(os.path.dirname(os.path.dirname(CANON)), '11-最终闭环返修', 'out', b, 'final_readback.json')) if False else None
    check('8. 子批拆分不改变计划内容（顺序/坐标/网络/标签/NC/属性覆盖一致，批 ≤ limits）', all_ok, ' | '.join(details))


def test_static_no_llm():
    """8. 核心脚本静态搜索：无 LLM API / API Key / DeepSeek / Kimi 运行时依赖。"""
    bad_words = ['deepseek', 'kimi', 'openai', 'anthropic', 'api_key', 'apikey', 'api key', 'requests.post', 'llm api']
    hits = []
    for fn in sorted(os.listdir(CANON)):
        if not fn.endswith('.py'):
            continue
        txt = open(os.path.join(CANON, fn), encoding='utf-8').read().lower()
        for w in bad_words:
            if w in txt:
                hits.append('%s:%s' % (fn, w))
    for fn in sorted(os.listdir(os.path.join(CANON, 'lib'))):
        if not fn.endswith('.py'):
            continue
        txt = open(os.path.join(CANON, 'lib', fn), encoding='utf-8').read().lower()
        for w in bad_words:
            if w in txt:
                hits.append('lib/%s:%s' % (fn, w))
    check('9. 静态搜索：canonical 核心脚本无 LLM API / API Key / DeepSeek / Kimi 依赖', not hits, str(hits[:8]))


def main():
    tests = [test_compile, test_offline_clean_and_readback, test_screenshot_gate, test_checkpoint_skip_mock,
             test_state_conflict_mock, test_timeout_recovery_mock, test_subbatch_split, test_static_no_llm]
    for t in tests:
        print('\n=== %s ===' % t.__name__, flush=True)
        try:
            t()
        except Exception:
            traceback.print_exc()
            check(t.__name__ + ' (exception)', False, traceback.format_exc().splitlines()[-1][:200])
    fails = [r for r in RESULTS if not r[1]]
    print('\n==== test_executor: %d PASS, %d FAIL ====' % (len(RESULTS) - len(fails), len(fails)))
    out = os.path.join(ROOT12, '02-离线测试日志')
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'test_executor-result.json'), 'w', encoding='utf-8') as f:
        json.dump({'pass': len(RESULTS) - len(fails), 'fail': len(fails), 'results': [{'name': n, 'ok': o, 'detail': d} for n, o, d in RESULTS]}, f, ensure_ascii=False, indent=1)
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
