#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_eda.py — batch / resumable EDA replay of the canonical plans + unified gate.

Usage:
  python run_eda.py --board both [--session <lceda-pro sessionId>] [--out out] [--fresh]

Stages (per board, each a small invoke; idempotent on re-run):
  00_open -> 01_clear (only until cleared) -> 02_place_<block>... -> 03_route_<block>...
  -> 04_nc_attrs -> 05_final_read -> gate

Checkpoint: <out>/<board>/checkpoint.json ; logs: <out>/<board>/run.log ; shots: <out>/<board>/shots/
Exit code: 0 only if the drawing gate passes for every requested board.
"""
import argparse
import base64
import datetime
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib.eda import Eda, EdaError   # noqa: E402
from lib import jsgen, gate         # noqa: E402

# ---------------------------------------------------------------------------
# 中间阶段（未完成的图）允许的瞬态 DRC/lint —— 每一条都写明原因；不在表内的一律
# 当硬错误处理并停止后续写入。**最终闸门不受此表影响（终态必须 DRC 0 / lint 0）。**
# ---------------------------------------------------------------------------
INTERMEDIATE_DRC_ALLOW = {
    'CHECKFLOATPIN': '引脚尚未全部连接或未打 NC：NC 在 04_nc_attrs 阶段统一写',
    'SHOWDANDLING': '递增布线过程中网络尚未接完（单脚网络），最终网络接满后消失',
    'ATTRMATCHCODE': 'Name=Value 属性在 04_nc_attrs 阶段统一修正',
}
INTERMEDIATE_LINT_ALLOW = {
    'TXT-SYM': '属性未应用前（04_nc_attrs 之前）默认显示的 Name/Value 文字仍压在符号上（如 D1 的 KT-0603R）/ 文字互压；04 改属性后消失',
}


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def plan_hash(plan):
    p = {k: v for k, v in plan.items() if k != 'meta'}
    s = json.dumps(p, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def png_nonblank(path):
    """True only if the image loads and is not a blank frame (grey stddev > 3 and width >= 1200).
    Fail-closed: missing/unreadable image or missing Pillow -> False (gate FAIL / exit != 0)."""
    try:
        from PIL import Image, ImageStat
        im = Image.open(path).convert('L')
        st = ImageStat.Stat(im)
        return float(st.stddev[0]) > 3.0 and im.size[0] >= 1200
    except Exception:
        return False


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


class BoardRun:
    def __init__(self, eda, board, cfg, outroot, fresh=False, timeout_override=None):
        self.eda = eda
        self.board = board
        self.cfg = cfg
        self.outroot = outroot
        self.bdir = os.path.join(outroot, board)
        self.shots = os.path.join(self.bdir, 'shots')
        self.stages_dir = os.path.join(self.bdir, 'stages')
        for d in (self.bdir, self.shots, self.stages_dir):
            os.makedirs(d, exist_ok=True)
        self.plan = load_json(os.path.join(HERE, cfg['boards'][board]['plan']))
        self.planhash = plan_hash(self.plan)
        self.hash_ok = (self.planhash == self.plan.get('meta', {}).get('planHash'))
        self.timeout = timeout_override or cfg.get('timeoutSec', 300)
        self.ckpath = os.path.join(self.bdir, 'checkpoint.json')
        self.logpath = os.path.join(self.bdir, 'run.log')
        self.last_export = None
        self.ck = load_json(self.ckpath, None) or {}
        if fresh or self.ck.get('planHash') != self.planhash:
            self.ck = {'board': board, 'planHash': self.planhash, 'startedAt': now(), 'stages': {}, 'cleared': False, 'attempts': 0}
        self.ck['attempts'] = int(self.ck.get('attempts', 0)) + 1
        self.ck['lastRunAt'] = now()
        self.ck['status'] = 'running'
        save_json(self.ckpath, self.ck)

    def log(self, msg):
        line = '[%s] %s' % (now(), msg)
        print(line, flush=True)
        with open(self.logpath, 'a', encoding='utf-8') as f:
            f.write(line + '\n')

    def stage(self, name, js, timeout=None):
        t0 = time.time()
        val, dt = self.eda.invoke(js, timeout=timeout or self.timeout, label=name)
        png = None
        if isinstance(val, dict) and isinstance(val.get('png'), dict):
            png = val.pop('png')
        shotpath = None
        if png and png.get('b64'):
            shotpath = os.path.join(self.shots, name + '.png')
            with open(shotpath, 'wb') as f:
                f.write(base64.b64decode(png['b64']))
            png = {'size': png.get('size'), 'path': shotpath}
        # full-page export from EDA getPngFile (final read stage): saved as shots/05_final_export.png
        exp = None
        if isinstance(val, dict) and isinstance(val.get('pngExport'), dict):
            exp = val.pop('pngExport')
        exppath = None
        if exp and exp.get('b64'):
            exppath = os.path.join(self.shots, '05_final_export.png' if name == '05_final_read' else name + '_export.png')
            with open(exppath, 'wb') as f:
                f.write(base64.b64decode(exp['b64']))
            exp = {'size': exp.get('size'), 'path': exppath, 'type': exp.get('type'), 'name': exp.get('name')}
        elif exp is not None:
            exp = {'size': 0, 'path': None, 'err': exp.get('err') if isinstance(exp, dict) else str(exp)}
        if isinstance(val, dict):
            val['_png'] = png
            val['_export'] = exp
        if name == '05_final_read':
            self.last_export = exppath
        save_json(os.path.join(self.stages_dir, name + '.json'), {'stage': name, 'at': now(), 'elapsed': round(dt, 1), 'value': val})
        self.ck['stages'][name] = {'status': 'done', 'at': now(), 'elapsed': round(dt, 1), 'shot': shotpath, 'export': exppath}
        if name == '05_final_read':
            self.ck['finalExport'] = exppath
        save_json(self.ckpath, self.ck)
        self.log('stage %-28s done  %.1fs  shot=%s' % (name, dt, os.path.basename(shotpath) if shotpath else '-'))
        return val, shotpath

    def fail(self, stage, msg):
        self.ck['status'] = 'failed'
        self.ck['failedAt'] = now()
        self.ck['failedStage'] = stage
        self.ck['failedMessage'] = str(msg)[:800]
        save_json(self.ckpath, self.ck)
        self.log('FAILED at %s: %s' % (stage, str(msg)[:300]))
        return {'board': self.board, 'status': 'FAIL', 'drawing_gate_pass': False, 'failedStage': stage, 'failedMessage': str(msg)[:800], 'checks': []}

    def run(self):
        self.log('=== board %s  planHash=%s  hashOk=%s  attempt=%d ===' % (self.board, self.planhash[:16], self.hash_ok, self.ck['attempts']))
        if not self.hash_ok:
            return self.fail('hash', 'plan meta.planHash != recomputed hash')
        try:
            # 00 open / read state
            v, _ = self.stage('00_open', jsgen.stage_open(self.plan))
            self.log('  open: parts=%d flags=%d wires=%d labels=%d' % (len(v.get('parts', [])), len(v.get('flags', [])), len(v.get('wires', [])), len(v.get('labels', []))))
            # 01 clear — batched (each invoke deletes at most 8 wires + 4 parts/flags), resumable
            if not self.ck.get('cleared'):
                empty = False
                for rnd in range(80):
                    v, _ = self.stage('01_clear_%02d' % rnd, jsgen.stage_clear_batch(self.plan, 8, 4), timeout=240)
                    self.log('  clear batch %02d: delW=%s delP=%s left wires=%s parts=%s' % (rnd, v.get('delW'), v.get('delP'), v.get('wiresLeft'), v.get('partsLeft')))
                    if v.get('wiresLeft', 1) == 0 and v.get('partsLeft', 1) == 0:
                        empty = True
                        break
                v, _ = self.stage('01_clear_finalize', jsgen.stage_clear_finalize(self.plan), timeout=240)
                if not v.get('cleared'):
                    return self.fail('01_clear_finalize', 'page not empty after clear: %s' % json.dumps({k: v.get(k) for k in ('parts', 'flags', 'wires')}))
                self.ck['cleared'] = True
                save_json(self.ckpath, self.ck)
                self.log('  cleared: %s' % json.dumps(v))
            else:
                self.log('  clear skipped (checkpoint: already cleared for this planHash)')
            # 02 place batches
            for b in self.plan['batches']['place']:
                v, _ = self.stage('02_place_' + b['name'], jsgen.stage_place(self.plan, b))
                if v.get('fails') or v.get('pinMismatch') or v.get('coordMismatch'):
                    return self.fail('02_place_' + b['name'], json.dumps({k: v.get(k) for k in ('fails', 'pinMismatch', 'coordMismatch')}, ensure_ascii=False)[:600])
                self.log('  place %-12s added=%d skipped=%d partsNow=%d' % (b['name'], len(v.get('added', [])), len(v.get('skipped', [])), v.get('partsNow', 0)))
            # 03 route batches
            for b in self.plan['batches']['route']:
                v, _ = self.stage('03_route_' + b['name'], jsgen.stage_route(self.plan, b))
                bad = v.get('fails') or v.get('flagFails') or v.get('labelFails') or (v.get('netcheck') or {}).get('mismatch')
                if bad:
                    return self.fail('03_route_' + b['name'], json.dumps(bad, ensure_ascii=False)[:600])
                # 本批的 DRC/lint：只允许白名单里的“未完成态”瞬态项；其余（ONENETNAME、OVERLAPPING、
                # wire/label/flag 相关 lint 错误等）立即停手——先修本批，不继续写后续批次。
                drc_rules = (v.get('drc') or {}).get('rules') or {}
                lint_counts = (v.get('lint') or {}).get('counts') or {}
                if (v.get('drc') or {}).get('err') or (v.get('lint') or {}).get('err'):
                    return self.fail('03_route_' + b['name'] + '_check', 'DRC/lint unavailable: %s' % json.dumps({'drc': (v.get('drc') or {}).get('err'), 'lint': (v.get('lint') or {}).get('err')}, ensure_ascii=False))
                unexpected_drc = sorted(r for r in drc_rules if r not in INTERMEDIATE_DRC_ALLOW)
                unexpected_lint = sorted(r for r in lint_counts if r not in INTERMEDIATE_LINT_ALLOW)
                if unexpected_drc or unexpected_lint:
                    return self.fail('03_route_' + b['name'] + '_check', 'unexpected DRC/lint in batch: drc=%s lint=%s' % (unexpected_drc, {k: lint_counts[k] for k in unexpected_lint}))
                self.ck.setdefault('stageWarnings', {})['03_route_' + b['name']] = {'drc': drc_rules, 'lint': lint_counts}
                self.log('  route %-12s created=%d skipped=%d flags+%d labels+%d | wires=%d segs=%d | DRC=%s %s | lint=%s %s | netcheck %s' % (
                    b['name'], len(v.get('created', [])), len(v.get('skipped', [])), len(v.get('flagAdded', [])), len(v.get('labelAdded', [])),
                    v.get('wiresTotal', 0), v.get('segs', 0), (v.get('drc') or {}).get('total'), (v.get('drc') or {}).get('rules'), (v.get('lint') or {}).get('total'), (v.get('lint') or {}).get('counts'), (v.get('netcheck') or {}).get('checked')))
            # 04 nc + attrs
            v, _ = self.stage('04_nc_attrs', jsgen.stage_nc_attrs(self.plan))
            if v.get('ncFail') or v.get('attrViolations') or v.get('attrMiss'):
                return self.fail('04_nc_attrs', json.dumps({k: v.get(k) for k in ('ncFail', 'attrViolations', 'attrMiss')}, ensure_ascii=False)[:600])
            d4 = (v.get('drc') or {}).get('rules') or {}
            l4 = (v.get('lint') or {}).get('counts') or {}
            hard_d4 = {k: n for k, n in d4.items() if k not in ('SHOWDANDLING',)}
            if hard_d4 or l4:
                return self.fail('04_nc_attrs_check', 'after NC/attrs still DRC=%s lint=%s' % (hard_d4, l4))
            self.log('  nc: done=%d skip=%d fail=%s | attrs: changed=%d skip=%d ok=%d | NC total=%d | DRC=%s | lint=%s' % (
                v.get('ncDone', 0), v.get('ncSkip', 0), v.get('ncFail'), v.get('attrChanged', 0), v.get('attrSkip', 0), v.get('attrOk', 0),
                v.get('ncCount', 0), (v.get('drc') or {}).get('total'), (v.get('lint') or {}).get('total')))
            # 05 final read
            rb, shotpath = self.stage('05_final_read', jsgen.stage_final_read(self.plan))
            rb['_shot'] = shotpath
            save_json(os.path.join(self.bdir, 'final_readback.json'), rb)
            self.log('  final: parts=%d flags=%d wires=%d segs=%d labels=%d DRC=%s lint=%s texts=%s' % (
                len(rb.get('parts', [])), len(rb.get('flags', [])), len(rb.get('wires', [])), rb.get('segs', 0), len(rb.get('labels', [])),
                (rb.get('drc') or {}).get('total'), (rb.get('lint') or {}).get('total'), len(rb.get('texts') or [])))
        except EdaError as e:
            return self.fail('eda', str(e))
        return self._gate(rb, shotpath)

    def _gate(self, rb, shotpath):
        calcs = None
        if self.board == 'tps':
            calcs = load_json(os.path.join(HERE, 'inputs', 'TPS62933F-calculations.json'), None)
        allshots = [self.ck['stages'][k].get('shot') for k in sorted(self.ck['stages']) if self.ck['stages'][k].get('shot')]
        # final page image = THIS run's getPngFile export (not the possibly-blank getCurrentRenderedAreaImage frame)
        exppath = getattr(self, 'last_export', None)
        if not (exppath and os.path.isfile(exppath)):
            exppath = None
        nonblank = bool(exppath) and png_nonblank(exppath)
        g = gate.evaluate(self.plan, rb, self.hash_ok,
                          {'final': exppath, 'final_size': os.path.getsize(exppath) if exppath else 0,
                           'final_nonblank': nonblank, 'all': allshots},
                          calcs)
        g['finalExport'] = exppath
        g['finalNonblank'] = nonblank
        g['planHash'] = self.planhash
        g['at'] = now()
        save_json(os.path.join(self.bdir, 'gate.json'), g)
        self.ck['status'] = 'done' if g['drawing_gate_pass'] else 'gate_failed'
        self.ck['gateStatus'] = g['status']
        save_json(self.ckpath, self.ck)
        self.log('GATE %s  drawing_pass=%s  selection=%s' % (g['status'], g['drawing_gate_pass'], g['selection_status']))
        for c in g['checks']:
            self.log('   %s %-38s %s' % ('PASS' if c['ok'] else 'FAIL', c['name'], c['detail'][:160]))
        return g

    def run_nc_final(self):
        """Resume mode: run the idempotent NC+attrs stage (if not yet done) then final readback + gate."""
        self.log('=== %s nc+final  planHash=%s ===' % (self.board, self.planhash[:16]))
        if not self.hash_ok:
            return self.fail('hash', 'plan meta.planHash != recomputed hash')
        try:
            v, _ = self.stage('04_nc_attrs', jsgen.stage_nc_attrs(self.plan), timeout=max(self.timeout, 600))
            if v.get('ncFail') or v.get('attrViolations') or v.get('attrMiss'):
                return self.fail('04_nc_attrs', json.dumps({k: v.get(k) for k in ('ncFail', 'attrViolations', 'attrMiss')}, ensure_ascii=False)[:600])
            d4 = (v.get('drc') or {}).get('rules') or {}
            l4 = (v.get('lint') or {}).get('counts') or {}
            hard_d4 = {k: n for k, n in d4.items() if k not in ('SHOWDANDLING',)}
            self.log('  nc: done=%d skip=%d | attrs: changed=%d skip=%d ok=%d noValue=%s | NC=%d | DRC=%s | lint=%s' % (
                v.get('ncDone', 0), v.get('ncSkip', 0), v.get('attrChanged', 0), v.get('attrSkip', 0), v.get('attrOk', 0), v.get('noValue'),
                v.get('ncCount', 0), d4, l4))
            if hard_d4 or l4:
                return self.fail('04_nc_attrs_check', 'after NC/attrs still DRC=%s lint=%s' % (hard_d4, l4))
            rb, shotpath = self.stage('05_final_read', jsgen.stage_final_read(self.plan))
            rb['_shot'] = shotpath
            save_json(os.path.join(self.bdir, 'final_readback.json'), rb)
            self.log('  final: parts=%d flags=%d wires=%d segs=%d labels=%d DRC=%s lint=%s texts=%s' % (
                len(rb.get('parts', [])), len(rb.get('flags', [])), len(rb.get('wires', [])), rb.get('segs', 0), len(rb.get('labels', [])),
                (rb.get('drc') or {}).get('total'), (rb.get('lint') or {}).get('total'), len(rb.get('texts') or [])))
        except EdaError as e:
            return self.fail('eda', str(e))
        return self._gate(rb, shotpath)

    def run_final_only(self):
        """Resume mode: only re-run the final readback (with the readonly checker loaded) and the gate."""
        self.log('=== %s only-final  planHash=%s ===' % (self.board, self.planhash[:16]))
        if not self.hash_ok:
            return self.fail('hash', 'plan meta.planHash != recomputed hash')
        try:
            rb, shotpath = self.stage('05_final_read', jsgen.stage_final_read(self.plan))
            rb['_shot'] = shotpath
            save_json(os.path.join(self.bdir, 'final_readback.json'), rb)
            self.log('  final: parts=%d flags=%d wires=%d segs=%d labels=%d DRC=%s lint=%s texts=%s' % (
                len(rb.get('parts', [])), len(rb.get('flags', [])), len(rb.get('wires', [])), rb.get('segs', 0), len(rb.get('labels', [])),
                (rb.get('drc') or {}).get('total'), (rb.get('lint') or {}).get('total'), len(rb.get('texts') or [])))
        except EdaError as e:
            return self.fail('eda', str(e))
        return self._gate(rb, shotpath)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', choices=['f407', 'tps', 'both'], default='both')
    ap.add_argument('--session', default=None)
    ap.add_argument('--out', default=None)
    ap.add_argument('--fresh', action='store_true')
    ap.add_argument('--timeout', type=int, default=None)
    ap.add_argument('--only-final', action='store_true')
    ap.add_argument('--only-nc-final', action='store_true')
    args = ap.parse_args()
    cfg = load_json(os.path.join(HERE, 'config.json'))
    cli = cfg['cli']
    sess = args.session or os.environ.get('LCEDA_SESSION') or cfg.get('sessionId')
    outroot = args.out or os.path.join(HERE, cfg.get('outDir', 'out'))
    os.makedirs(outroot, exist_ok=True)
    eda = Eda(cli, sess, cfg.get('timeoutSec', 300))
    eda.resolve_session()
    boards = ['f407', 'tps'] if args.board == 'both' else [args.board]
    gates = {}
    for b in boards:
        br = BoardRun(eda, b, cfg, outroot, fresh=args.fresh, timeout_override=args.timeout)
        gates[b] = br.run_nc_final() if args.only_nc_final else (br.run_final_only() if args.only_final else br.run())
    overall = {
        'at': now(), 'session': eda.session, 'boards': boards,
        'gates': {b: {k: gates[b].get(k) for k in ('status', 'drawing_gate_pass', 'selection_status', 'selection_blocked', 'planHash', 'failedStage', 'failedMessage')} for b in boards},
        'drawing_pass': all(g.get('drawing_gate_pass') for g in gates.values()),
    }
    overall['status'] = ('PASS_WITH_BLOCKED' if any(g.get('status') == 'PASS_WITH_BLOCKED' for g in gates.values()) else ('PASS' if overall['drawing_pass'] else 'FAIL'))
    save_json(os.path.join(outroot, 'gate_summary.json'), overall)
    print('\n===== SUMMARY =====')
    print(json.dumps(overall, ensure_ascii=False, indent=1))
    sys.exit(0 if overall['drawing_pass'] else 1)


if __name__ == '__main__':
    main()
