#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_eda.py — executor v3: sub-batched, checkpointed, state-reconciled EDA replay + unified gate.

Executor v3 changes vs v2:
  * checkpoint is authoritative: a stage whose (planHash, executorVersion, stageId) is recorded done and
    whose recorded state fingerprint still matches the actual state is SKIPPED WITHOUT ANY EDA INVOKE;
  * `00_open` reconciles checkpoint vs actual state (STATE_CONFLICT on unexpected drift; truncates to the
    matching prefix if state is behind; never auto-clears outside --fresh);
  * normal batches no longer close/reopen the document (write -> save -> wait consistent -> read -> netcheck
    -> DRC/lint -> screenshot -> checkpoint); full close/open only at clear-finalize, final read, and bounded
    read-failure recovery;
  * route work split into deterministic sub-batches (limits in config.json `batchLimits`);
    NC split into <=16-pin chunks; attributes split into <=8-part chunks;
  * timeout protocol: on REQUEST_TIMEOUT wait + read-only state read; no progress -> retry (bounded);
    2 consecutive no-progress -> BLOCKED EDA_TIMEOUT_NO_PROGRESS. A timeout is never recorded as success.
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

EXECUTOR_VERSION = "3.0.0"
DEFAULT_LIMITS = {
    'clearWires': 64, 'clearParts': 64,
    'routeWires': 4, 'routeFlags': 2, 'routeLabels': 2,
    'ncPins': 16, 'attrParts': 8,
}
# Intermediate-state whitelist (unfinished drawing only; final gate has NO whitelist).
INTERMEDIATE_DRC_ALLOW = {
    'CHECKFLOATPIN': 'pins not yet connected / NC not yet set',
    'SHOWDANDLING': 'net not fully wired yet (single-pin net) during incremental routing',
    'ATTRMATCHCODE': 'Name=Value attributes are normalised in the 04_attr_* sub-batches',
    'SHOWFLOATING': 'incomplete net wired in sub-batches: a wire endpoint is not yet connected to the rest of its net',
}
INTERMEDIATE_LINT_ALLOW = {
    'TXT-SYM': 'before attributes are normalised a default Name/Value text may sit on its symbol (e.g. D1 KT-0603R)',
}


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def plan_hash(plan):
    p = {k: v for k, v in plan.items() if k != 'meta'}
    s = json.dumps(p, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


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


class StageFailure(Exception):
    def __init__(self, code, message, stage=''):
        super().__init__(message)
        self.code = code
        self.message = str(message)[:800]
        self.stage = stage


def touched_pins(plan, rb):
    """ref.pin keys touched by a route batch (wire endpoints matched to plan pin coords + labels)."""
    keys = set()
    for wi in rb.get('wires', []):
        pts = plan['wires'][wi]['pts']
        eps = [(pts[0], pts[1]), (pts[-2], pts[-1])]
        for ref, pm in plan['pins'].items():
            for pn, xy in pm.items():
                if any(abs(xy[0] - x) < 0.6 and abs(xy[1] - y) < 0.6 for x, y in eps):
                    keys.add(ref + '.' + pn)
    for li in rb.get('labels', []):
        lb = plan['labels'][li]
        keys.add(lb['ref'] + '.' + lb['pin'])
    return sorted(keys)


def build_stages(plan, limits):
    """Deterministic stage list after the clear phase. Does NOT change plan content/order semantics."""
    limW = max(1, int(limits.get('routeWires', 4)))
    limF = max(1, int(limits.get('routeFlags', 2)))
    limL = max(1, int(limits.get('routeLabels', 2)))
    limNC = max(1, int(limits.get('ncPins', 16)))
    limAT = max(1, int(limits.get('attrParts', 8)))
    stages = []
    for b in plan['batches']['place']:
        stages.append({'id': '02_place_' + b['name'], 'kind': 'place', 'payload': b})
    for rb in plan['batches']['route']:
        name = rb['name']
        idx = 0
        wires = rb.get('wires', [])
        for c in range(0, len(wires), limW):
            ids = wires[c:c + limW]
            items = [{'i': i, 'pts': plan['wires'][i]['pts'], 'net': plan['wires'][i]['net'], 'why': plan['wires'][i].get('why', '')} for i in ids]
            stages.append({'id': '03_route_%s_%02d_w' % (name, idx), 'kind': 'route', 'payload': {'block': name, 'idx': idx, 'kind': 'wires', 'items': items}})
            idx += 1
        flags = rb.get('flags', [])
        for c in range(0, len(flags), limF):
            ids = flags[c:c + limF]
            items = [{'i': i, 'x': plan['flags'][i]['x'], 'y': plan['flags'][i]['y']} for i in ids]
            stages.append({'id': '03_route_%s_%02d_f' % (name, idx), 'kind': 'route', 'payload': {'block': name, 'idx': idx, 'kind': 'flags', 'items': items}})
            idx += 1
        labels = rb.get('labels', [])
        for c in range(0, len(labels), limL):
            ids = labels[c:c + limL]
            items = [{'i': i, 'net': plan['labels'][i]['net'], 'ref': plan['labels'][i]['ref'], 'pin': plan['labels'][i]['pin']} for i in ids]
            stages.append({'id': '03_route_%s_%02d_l' % (name, idx), 'kind': 'route', 'payload': {'block': name, 'idx': idx, 'kind': 'labels', 'items': items}})
            idx += 1
        keys = touched_pins(plan, rb)
        if keys:
            stages.append({'id': '03_check_' + name, 'kind': 'block_check', 'payload': {'block': name, 'keys': keys}})
    nc = plan.get('nc', [])
    for c in range(0, len(nc), limNC):
        stages.append({'id': '04_nc_%02d' % (c // limNC), 'kind': 'nc', 'payload': nc[c:c + limNC]})
    refs = [p['ref'] for p in plan['parts']]
    for c in range(0, len(refs), limAT):
        stages.append({'id': '04_attr_%02d' % (c // limAT), 'kind': 'attr', 'payload': refs[c:c + limAT]})
    stages.append({'id': '05_final_read', 'kind': 'final', 'payload': None})
    return stages


class BoardRun:
    def __init__(self, eda, board, cfg, outroot, fresh=False, timeout_override=None, only_final=False):
        self.eda = eda
        self.board = board
        self.cfg = cfg
        self.outroot = outroot
        self.fresh = fresh
        self.only_final = only_final
        self.bdir = os.path.join(outroot, board)
        self.shots = os.path.join(self.bdir, 'shots')
        self.stages_dir = os.path.join(self.bdir, 'stages')
        for d in (self.bdir, self.shots, self.stages_dir):
            os.makedirs(d, exist_ok=True)
        self.plan = load_json(os.path.join(HERE, cfg['boards'][board]['plan']))
        self.planhash = plan_hash(self.plan)
        self.hash_ok = (self.planhash == self.plan.get('meta', {}).get('planHash'))
        self.limits = dict(DEFAULT_LIMITS)
        self.limits.update(cfg.get('batchLimits') or {})
        self.timeout = timeout_override or cfg.get('timeoutSec', 180)
        self.ckpath = os.path.join(self.bdir, 'checkpoint.json')
        self.logpath = os.path.join(self.bdir, 'run.log')
        self.ck = None
        self.last_export = None
        self.last_fp = None
        self.last_shot = None
        # counters (for performance report)
        self.counters = {'invokes': 0, 'skippedStages': 0, 'timeouts': 0, 'recoveries': 0, 'closeOpen': 0, 'stageDurations': {}}
        self.t_start = None

    # ------------------------------------------------------------------ logging
    def log(self, msg):
        line = '[%s] %s' % (now(), msg)
        print(line, flush=True)
        with open(self.logpath, 'a', encoding='utf-8') as f:
            f.write(line + '\n')

    # ------------------------------------------------------------------ checkpoint
    def _new_ck(self):
        return {'runId': 'R' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'), 'board': self.board,
                'planHash': self.planhash, 'executorVersion': EXECUTOR_VERSION, 'createdAt': now(), 'updatedAt': now(),
                'status': 'running', 'cleared': False, 'clearedFp': None, 'order': [], 'stages': {}, 'attempts': 0}

    def _save_ck(self):
        self.ck['updatedAt'] = now()
        save_json(self.ckpath, self.ck)

    def _record_stage(self, sid, v, dt, shotpath, exppath, extra=None, fp=None):
        rec = {'status': 'done', 'at': now(), 'elapsed': round(dt, 1), 'fp': fp if fp is not None else v.get('fp'),
               'shot': shotpath, 'export': exppath}
        if extra:
            rec.update(extra)
        self.ck['stages'][sid] = rec
        if sid not in self.ck['order']:
            self.ck['order'].append(sid)
        self._save_ck()

    # ------------------------------------------------------------------ invoke helpers
    def _invoke(self, sid, js, timeout=None):
        self.counters['invokes'] += 1
        v, dt = self.eda.invoke(js, timeout=timeout or self.timeout, label=sid)
        return v, dt

    def _read_state_only(self):
        """read-only state probe (00_open JS); used after timeouts and for reconciliation"""
        v, dt = self._invoke('00_open', jsgen.stage_open(self.plan), timeout=min(self.timeout, 120))
        return v

    def _execute_with_recovery(self, sid, js, timeout=None):
        """Run one stage with bounded timeout recovery. Returns (v, dt, timeouts)."""
        no_progress = 0
        attempts = 0
        timeouts = 0
        while True:
            try:
                v, dt = self._invoke(sid, js, timeout=timeout)
                return v, dt, timeouts
            except EdaError as e:
                if e.code != 'REQUEST_TIMEOUT' and 'timed out' not in str(e):
                    raise StageFailure('EDA_UNAVAILABLE', str(e)[:400], sid)
                timeouts += 1
                self.counters['timeouts'] += 1
                self.counters['recoveries'] += 1
                self.log('  TIMEOUT on %s (#%d) -> wait + read-only state probe' % (sid, timeouts))
                time.sleep(6 + 6 * no_progress)
                try:
                    sv = self._read_state_only()
                except EdaError as e2:
                    raise StageFailure('EDA_UNAVAILABLE', 'state probe failed after timeout: %s' % str(e2)[:200], sid)
                fp_now = sv.get('fp')
                if fp_now == self.last_fp:
                    no_progress += 1
                    self.log('  recovery probe: fp unchanged (%s) -> no progress %d' % (fp_now, no_progress))
                else:
                    no_progress = 0
                    self.log('  recovery probe: state changed (fp=%s) -> will re-invoke idempotent stage' % fp_now)
                if no_progress >= 2:
                    raise StageFailure('EDA_TIMEOUT_NO_PROGRESS', 'stage %s: timeout, 2 consecutive probes show no progress' % sid, sid)
                attempts += 1
                # progress resets the consecutive-no-progress counter; allow a bounded number of productive timeouts
                if attempts > 8:
                    raise StageFailure('EDA_TIMEOUT_NO_PROGRESS', 'stage %s: too many timeout attempts (%d) even with progress' % (sid, attempts), sid)

    # ------------------------------------------------------------------ helpers
    def _classify_checks(self, drc, lint, stage_kind, lint_allow=None):
        """Return (hard, allowed) dicts; intermediate whitelist only applies to non-final stages.
        lint_allow: extra transient lint rules allowed for this stage kind (e.g. WIRE-DANGLE in route sub-batches
        whose flag/label sub-batch comes later in the same block)."""
        dr = (drc or {}).get('rules') or {}
        lc = (lint or {}).get('counts') or {}
        if (drc or {}).get('err') or (lint or {}).get('err'):
            return ({'__err__': 1}, {})
        allow_l = set(INTERMEDIATE_LINT_ALLOW)
        if lint_allow:
            allow_l |= set(lint_allow)
        hard_d = {k: n for k, n in dr.items() if k not in INTERMEDIATE_DRC_ALLOW}
        hard_l = {k: n for k, n in lc.items() if k not in allow_l}
        return (hard_d, hard_l)

    # ------------------------------------------------------------------ main run
    def run(self):
        self.t_start = time.time()
        if not self.hash_ok:
            return self._fail('PLAN_INVALID', 'plan meta.planHash != recomputed hash')
        stages = build_stages(self.plan, self.limits) if not self.only_final else []
        ck_new = False
        ck_loaded = None if self.fresh else load_json(self.ckpath, None)
        if self.fresh or ck_loaded is None or ck_loaded.get('planHash') != self.planhash or ck_loaded.get('executorVersion') != EXECUTOR_VERSION:
            ck_new = True
            if not self.fresh and ck_loaded is None:
                return self._fail('STATE_CONFLICT', 'no checkpoint for this plan in this out dir; run with --fresh to start a new run (no auto clear)')
            if not self.fresh and ck_loaded is not None:
                self.log('checkpoint epoch mismatch (planHash/executorVersion) -> new run (will clear)')
            self.ck = self._new_ck()
        else:
            self.ck = ck_loaded
            self.ck['attempts'] = int(self.ck.get('attempts', 0)) + 1
        self.ck['executorVersion'] = EXECUTOR_VERSION
        self.ck['planHash'] = self.planhash
        self.ck['status'] = 'running'
        if self.fresh:
            # a fresh run must not inherit screenshots / readbacks / gates / stage files from an old run
            import shutil
            for d in (self.shots, self.stages_dir):
                if os.path.isdir(d):
                    shutil.rmtree(d)
                os.makedirs(d, exist_ok=True)
            for f in ('final_readback.json', 'gate.json', 'perf.json', 'error.json'):
                try: os.remove(os.path.join(self.bdir, f))
                except OSError: pass
        self._save_ck()
        self.log('=== board %s  planHash=%s  executor=%s  attempt=%d  fresh=%s ===' % (self.board, self.planhash[:16], EXECUTOR_VERSION, self.ck['attempts'], self.fresh))

        # ---- 00_open + reconciliation
        try:
            v0, dt0 = self._invoke('00_open', jsgen.stage_open(self.plan), timeout=min(self.timeout, 120))
        except EdaError as e:
            return self._fail('EDA_UNAVAILABLE', '00_open failed: %s' % str(e)[:300])
        fp0 = v0.get('fp')
        self.log('  00_open: fp=%s counts=%s' % (fp0, v0.get('counts')))
        self.ck['open'] = {'at': now(), 'fp': fp0, 'counts': v0.get('counts')}

        if not self.fresh and not ck_new and not self.ck.get('cleared'):
            # clear phase was interrupted: cleared=false is recorded, actual page is a partially-cleared page.
            # Continuing the idempotent clear phase is the safe "behind checkpoint" path (no auto clear of a completed page).
            self.log('  reconcile: clear phase in progress (cleared=false); actual fp=%s -> continue clear from current state' % fp0)
        elif not self.fresh and not ck_new:
            order = self.ck.get('order', [])
            stages_ck = self.ck.get('stages', {})
            if not order:
                self._save_ck()
                return self._fail('STATE_CONFLICT', 'checkpoint has no completed stages but page state fp=%s; use --fresh (no auto clear)' % fp0)
            k = -1
            for i in range(len(order) - 1, -1, -1):
                if stages_ck.get(order[i], {}).get('fp') == fp0:
                    k = i
                    break
            if k < 0 and (self.ck.get('partial') or {}).get('fp') == fp0 and (self.ck.get('partial') or {}).get('stage') in [s2['id'] for s2 in stages]:
                # the previous attempt failed AFTER writing part of a stage (e.g. netlist check of a sub-batch).
                # The actual state equals that stage's returned fp -> resume FROM that stage (idempotent).
                psid = self.ck['partial']['stage']
                all_ids = [s2['id'] for s2 in stages]
                pos = all_ids.index(psid)
                keep = [x for x in order if (x not in all_ids) or (all_ids.index(x) < pos)]
                for sid2 in list(stages_ck):
                    if sid2 in all_ids and all_ids.index(sid2) >= pos:
                        stages_ck.pop(sid2, None)
                self.ck['order'] = keep
                self.ck['cleared'] = '01_clear_finalize' in keep
                self.ck['assumedDone'] = sorted(set(self.ck.get('assumedDone', [])) | set(all_ids[:pos]))
                self.ck.pop('partial', None)
                self.log('  reconcile: actual state (fp=%s) equals the partial result of failed stage %s -> resume from that stage' % (fp0, psid))
                self._save_ck()
                k = len(keep) - 1
            if k < 0 and (self.ck.get('inFlight') or {}).get('stage') in [s2['id'] for s2 in stages]:
                # previous attempt was interrupted while a stage was in flight (killed / crashed mid-invoke): the page may be
                # PARTIALLY ahead of the checkpoint. The stage is idempotent -> re-run from it (no clear, no blind skip).
                isid = self.ck['inFlight']['stage']
                all_ids2 = [s2['id'] for s2 in stages]
                pos2 = all_ids2.index(isid)
                keep2 = [x for x in order if (x not in all_ids2) or (all_ids2.index(x) < pos2)]
                for sid3 in list(stages_ck):
                    if sid3 in all_ids2 and all_ids2.index(sid3) >= pos2:
                        stages_ck.pop(sid3, None)
                self.ck['order'] = keep2
                self.ck['cleared'] = '01_clear_finalize' in keep2
                self.ck['assumedDone'] = sorted(set(self.ck.get('assumedDone', [])) | set(all_ids2[:pos2]))
                self.ck.pop('inFlight', None)
                self.log('  reconcile: checkpoint says stage %s was in flight when interrupted; actual fp=%s is ahead/partial -> re-run that idempotent stage' % (isid, fp0))
                self._save_ck()
                k = len(keep2) - 1
            if k < 0:
                self._save_ck()
                exp = stages_ck.get(order[-1], {}).get('fp')
                return self._fail('STATE_CONFLICT', 'actual state fp=%s matches no checkpoint stage (last recorded fp=%s); stopping without writing' % (fp0, exp))
            if k + 1 < len(order):
                self.log('  reconcile: actual state matches stage #%d (%s); truncating %d later checkpoint stages (will re-run): %s' % (
                    k, order[k], len(order) - k - 1, ','.join(order[k + 1:][:8])))
                for sid in order[k + 1:]:
                    stages_ck.pop(sid, None)
                self.ck['order'] = order[:k + 1]
                # cleared flag follows whether 01_clear_finalize is still in the retained prefix
                self.ck['cleared'] = '01_clear_finalize' in self.ck['order']
                self._save_ck()
            else:
                self.log('  reconcile: actual state matches the last completed stage (%s) -> resume from first unfinished stage' % order[k])
        self.last_fp = fp0
        self.ck['lastFp'] = fp0
        self._save_ck()

        # ---- only-final mode: just run 05_final_read and gate
        if self.only_final:
            try:
                return self._final_read_and_gate()
            except StageFailure as e:
                return self._fail(e.code, e.message, e.stage)

        # ---- clear phase (only when checkpoint says not cleared)
        try:
            if not self.ck.get('cleared'):
                empty = False
                for rnd in range(80):
                    sid = '01_clear_%02d' % rnd
                    v, dt, tmo = self._execute_with_recovery(sid, jsgen.stage_clear_batch(self.plan, self.limits.get('clearWires', 8), self.limits.get('clearParts', 4)), timeout=self.timeout)
                    self.counters['stageDurations'][sid] = round(dt, 1)
                    self.log('  clear batch %02d: delW=%s delP=%s left wires=%s parts=%s (%.1fs)' % (rnd, v.get('delW'), v.get('delP'), v.get('wiresLeft'), v.get('partsLeft'), dt))
                    self.ck['stages'][sid] = {'status': 'done', 'at': now(), 'elapsed': round(dt, 1), 'fp': None}
                    if sid not in self.ck['order']:
                        self.ck['order'].append(sid)
                    self._save_ck()
                    if v.get('wiresLeft', 1) == 0 and v.get('partsLeft', 1) == 0:
                        empty = True
                        break
                if not empty:
                    return self._fail('EXECUTION_FAIL', 'clear phase did not reach empty page')
                v, dt, tmo = self._execute_with_recovery('01_clear_finalize', jsgen.stage_clear_finalize(self.plan), timeout=self.timeout)
                self.counters['stageDurations']['01_clear_finalize'] = round(dt, 1)
                if not v.get('cleared'):
                    return self._fail('STATE_CONFLICT', 'page not empty after clear: %s' % json.dumps({k: v.get(k) for k in ('parts', 'flags', 'wires')}))
                self.ck['cleared'] = True
                self.ck['clearedFp'] = v.get('fp')
                self._record_stage('01_clear_finalize', v, dt, None, None)
                self.last_fp = v.get('fp')
                self.log('  cleared: %s' % json.dumps({k: v.get(k) for k in ('parts', 'flags', 'wires', 'fp')}))
            else:
                self.log('  clear skipped (checkpoint: already cleared for this plan/executor epoch)')
        except StageFailure as e:
            return self._fail(e.code, e.message, e.stage)

        # ---- stages
        try:
            for st in stages:
                sid = st['id']
                if sid in set(self.ck.get('assumedDone', [])):
                    self.counters['skippedStages'] += 1
                    self.log('SKIP  %-34s assumed done (state was ahead of checkpoint after interrupted in-flight stage)' % sid)
                    continue
                rec = self.ck['stages'].get(sid)
                if rec and rec.get('status') == 'done' and rec.get('fp') is not None:
                    self.counters['skippedStages'] += 1
                    self.log('SKIP  %-34s checkpoint hit (fp=%s) -> 0 EDA invoke' % (sid, rec.get('fp')))
                    self.last_fp = rec.get('fp')
                    continue
                self.ck['inFlight'] = {'stage': sid, 'at': now()}
                self._save_ck()
                v, dt, tmo = self._execute_stage(st)
                self.ck.pop('inFlight', None)
                self.counters['stageDurations'][sid] = round(dt, 1)
                self.last_fp = v.get('fp', self.last_fp)
                if rec and rec.get('status') == 'done':
                    pass  # rerun after truncation: just overwrite below
                rec = self.ck['stages'].get(sid, {})
        except StageFailure as e:
            return self._fail(e.code, e.message, e.stage)

        # ---- gate
        return self._final_gate()

    # ------------------------------------------------------------------ per-stage execution
    def _execute_stage(self, st):
        sid, kind, payload = st['id'], st['kind'], st['payload']
        t0 = time.time()
        if kind == 'place':
            js = jsgen.stage_place(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js)
            if v.get('fails') or v.get('pinMismatch') or v.get('coordMismatch'):
                raise StageFailure('PLAN_INVALID', json.dumps({k: v.get(k) for k in ('fails', 'pinMismatch', 'coordMismatch')}, ensure_ascii=False)[:500], sid)
            shotpath, exppath = self._save_png(sid, v)
            self._record_stage(sid, v, dt, shotpath, exppath)
            self.log('  place %-14s added=%d skipped=%d partsNow=%d fp=%s (%.1fs)' % (payload['name'], len(v.get('added', [])), len(v.get('skipped', [])), v.get('partsNow', 0), v.get('fp'), dt))
            return v, dt, tmo
        if kind == 'route':
            js = jsgen.stage_route_sub(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js)
            bad = v.get('fails') or (v.get('netcheck') or {}).get('mismatch')
            if bad:
                self.ck['partial'] = {'stage': sid, 'fp': v.get('fp'), 'at': now()}
                self._save_ck()
                raise StageFailure('NETLIST_DIFF' if (v.get('netcheck') or {}).get('mismatch') else 'EXECUTION_FAIL', json.dumps(bad, ensure_ascii=False)[:500], sid)
            hard_d, hard_l = self._classify_checks(v.get('drc'), v.get('lint'), kind, lint_allow={'WIRE-DANGLE', 'ORPHAN-WIRE'})
            if hard_d or hard_l:
                self.ck['partial'] = {'stage': sid, 'fp': v.get('fp'), 'at': now()}
                self._save_ck()
                raise StageFailure('DRC_LINT_FAIL', 'unexpected DRC=%s lint=%s after %s' % (hard_d, hard_l, sid), sid)
            shotpath, exppath = self._save_png(sid, v)
            self.ck.pop('partial', None)
            self._record_stage(sid, v, dt, shotpath, exppath, extra={'kind': payload.get('kind'), 'created': len(v.get('created', [])), 'skipped': len(v.get('skipped', [])), 'counts': v.get('counts')})
            self.log('  route %-30s kind=%-6s created=%d skipped=%d | wires=%s segs=%s flags=%s labels=%s | DRC=%s lint=%s netcheck=%s | fp=%s (%.1fs)' % (
                payload.get('block'), payload.get('kind'), len(v.get('created', [])), len(v.get('skipped', [])),
                (v.get('counts') or {}).get('wires'), (v.get('counts') or {}).get('segs'), (v.get('counts') or {}).get('flags'), (v.get('counts') or {}).get('labels'),
                (v.get('drc') or {}).get('total'), (v.get('lint') or {}).get('total'), (v.get('netcheck') or {}).get('checked'), v.get('fp'), dt))
            return v, dt, tmo
        if kind == 'block_check':
            js = jsgen.stage_block_check(self.plan, payload.get('keys', []))
            v, dt, tmo = self._execute_with_recovery(sid, js)
            nc = v.get('netcheck') or {}
            if nc.get('mismatch'):
                raise StageFailure('NETLIST_DIFF', 'block check %s mismatch: %s' % (payload.get('block'), str(nc.get('mismatch'))[:300]), sid)
            hard_d, hard_l = self._classify_checks(v.get('drc'), v.get('lint'), kind)
            if hard_d or hard_l:
                raise StageFailure('DRC_LINT_FAIL', 'unexpected DRC=%s lint=%s after block %s' % (hard_d, hard_l, payload.get('block')), sid)
            # read-only check: keep fp of previous state (v.fp should equal last_fp); record as done
            self._record_stage(sid, v, dt, None, None, extra={'block': payload.get('block'), 'checked': nc.get('checked')})
            self.log('  check %-14s pins=%s mismatch=0 DRC=%s lint=%s (%.1fs)' % (payload.get('block'), nc.get('checked'), (v.get('drc') or {}).get('total'), (v.get('lint') or {}).get('total'), dt))
            return v, dt, tmo
        if kind == 'nc':
            js = jsgen.stage_nc(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js, timeout=max(self.timeout, 120))
            if v.get('fails') or v.get('bad'):
                raise StageFailure('EXECUTION_FAIL', 'nc %s fails=%s bad=%s' % (sid, str(v.get('fails'))[:200], str(v.get('bad'))[:200]), sid)
            self._record_stage(sid, v, dt, None, None, extra={'done': v.get('done'), 'skipped': v.get('skipped'), 'ncCount': v.get('ncCount')})
            self.log('  nc  %-24s done=%d skipped=%d ncOk=%d fp=%s (%.1fs)' % (sid, v.get('done', 0), v.get('skipped', 0), v.get('ncCount', 0), v.get('fp'), dt))
            return v, dt, tmo
        if kind == 'attr':
            js = jsgen.stage_attr(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js)
            if v.get('problems') or v.get('violations'):
                raise StageFailure('EXECUTION_FAIL', 'attr %s problems=%s violations=%s' % (sid, str(v.get('problems'))[:200], str(v.get('violations'))[:200]), sid)
            self._record_stage(sid, v, dt, None, None, extra={'changed': v.get('changed'), 'skipped': v.get('skipped'), 'noValue': v.get('noValue')})
            self.log('  attr %-23s changed=%d skipped=%d noValue=%s fp=%s (%.1fs)' % (sid, v.get('changed', 0), v.get('skipped', 0), v.get('noValue'), v.get('fp'), dt))
            return v, dt, tmo
        if kind == 'final':
            v, dt, tmo = self._execute_with_recovery(sid, jsgen.stage_final_read(self.plan), timeout=max(self.timeout, 120))
            shotpath, exppath = self._save_png(sid, v)
            if exppath:
                self.last_export = exppath
            self._record_stage(sid, v, dt, shotpath, exppath)
            save_json(os.path.join(self.bdir, 'final_readback.json'), v if '_png' not in v else {k: x for k, x in v.items() if k != 'png'})
            self.ck['finalExport'] = exppath
            self._save_ck()
            self.log('  final: parts=%d flags=%d wires=%d segs=%d labels=%d DRC=%s lint=%s texts=%s fp=%s (%.1fs)' % (
                len(v.get('parts', [])), len(v.get('flags', [])), len(v.get('wires', [])), v.get('segs', 0), len(v.get('labels', [])),
                (v.get('drc') or {}).get('total'), (v.get('lint') or {}).get('total'), len(v.get('texts') or []), v.get('fp'), dt))
            return v, dt, tmo
        raise StageFailure('EXECUTION_FAIL', 'unknown stage kind %s' % kind, sid)

    def _save_png(self, sid, v):
        shotpath = None
        png = v.pop('png', None) if isinstance(v, dict) else None
        if isinstance(png, dict) and png.get('b64') and sid != '00_open':
            shotpath = os.path.join(self.shots, sid + '.png')
            with open(shotpath, 'wb') as f:
                f.write(base64.b64decode(png['b64']))
        exp = v.pop('pngExport', None) if isinstance(v, dict) else None
        exppath = None
        if isinstance(exp, dict) and exp.get('b64'):
            exppath = os.path.join(self.shots, '05_final_export.png' if sid == '05_final_read' else sid + '_export.png')
            with open(exppath, 'wb') as f:
                f.write(base64.b64decode(exp['b64']))
        if sid == '05_final_read':
            self.last_export = exppath
        return shotpath, exppath

    # ------------------------------------------------------------------ final gate
    def _final_read_and_gate(self):
        v, dt, tmo = self._execute_with_recovery('05_final_read', jsgen.stage_final_read(self.plan), timeout=max(self.timeout, 120))
        self.counters['stageDurations']['05_final_read'] = round(dt, 1)
        shotpath, exppath = self._save_png('05_final_read', v)
        if exppath:
            self.last_export = exppath
        save_json(os.path.join(self.bdir, 'final_readback.json'), v)
        self.ck.setdefault('stages', {})['05_final_read'] = {'status': 'done', 'at': now(), 'elapsed': round(dt, 1), 'fp': v.get('fp'), 'shot': shotpath, 'export': exppath}
        self.ck['finalExport'] = exppath
        self.last_fp = v.get('fp', self.last_fp)
        self._save_ck()
        return self._final_gate()

    def _final_gate(self):
        rb = load_json(os.path.join(self.bdir, 'final_readback.json'), None)
        if rb is None:
            return self._fail('SCREENSHOT_FAIL', 'final_readback.json missing; cannot evaluate gate')
        calcs = load_json(os.path.join(HERE, 'inputs', 'TPS62933F-calculations.json'), None) if self.board == 'tps' else None
        allshots = [r.get('shot') for r in self.ck.get('stages', {}).values() if r.get('shot')]
        exppath = self.ck.get('finalExport') or self.last_export
        exppath = exppath if (exppath and os.path.isfile(exppath)) else None
        nonblank = bool(exppath) and png_nonblank(exppath)
        g = gate.evaluate(self.plan, rb, self.hash_ok,
                          {'final': exppath, 'final_size': os.path.getsize(exppath) if exppath else 0,
                           'final_nonblank': nonblank, 'all': allshots}, calcs)
        g['planHash'] = self.planhash
        g['executorVersion'] = EXECUTOR_VERSION
        g['at'] = now()
        g['finalExport'] = exppath
        g['finalNonblank'] = nonblank
        save_json(os.path.join(self.bdir, 'gate.json'), g)
        self.ck['status'] = 'done' if g['drawing_gate_pass'] else 'gate_failed'
        self.ck['gateStatus'] = g['status']
        self.ck['gateAt'] = now()
        self._save_ck()
        self.log('GATE %s  drawing_pass=%s  selection=%s' % (g['status'], g['drawing_gate_pass'], g['selection_status']))
        for c in g['checks']:
            self.log('   %s %-38s %s' % ('PASS' if c['ok'] else 'FAIL', c['name'], c['detail'][:160]))
        # performance counters
        perf = {'board': self.board, 'executorVersion': EXECUTOR_VERSION, 'planHash': self.planhash, 'fresh': self.fresh,
                'onlyFinal': self.only_final, 'at': now(), 'wallSec': round(time.time() - self.t_start, 1),
                'counters': self.counters,
                'timings': {k: round(v, 1) for k, v in self.counters['stageDurations'].items()}}
        save_json(os.path.join(self.bdir, 'perf.json'), perf)
        return g

    # ------------------------------------------------------------------ failures
    def _fail(self, code, message, stage=''):
        if self.ck is None:
            self.ck = self._new_ck()
        self.ck['status'] = 'failed'
        self.ck['error'] = {'code': code, 'message': str(message)[:800], 'stage': stage, 'at': now()}
        self.ck['failedStage'] = stage
        self.ck['failedMessage'] = str(message)[:800]
        try:
            self._save_ck()
        except Exception:
            pass
        save_json(os.path.join(self.bdir, 'error.json'), self.ck['error'])
        self.log('FAILED %s at %s: %s' % (code, stage, str(message)[:400]))
        return {'board': self.board, 'status': 'FAIL', 'drawing_gate_pass': False, 'errorCode': code,
                'failedStage': stage, 'failedMessage': str(message)[:800], 'checks': []}


# ---------------------------------------------------------------------- performance comparison helpers
def summarize_perf(outroot, boards):
    out = []
    for b in boards:
        p = load_json(os.path.join(outroot, b, 'perf.json'), None)
        if p:
            out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', choices=['f407', 'tps', 'both'], default='both')
    ap.add_argument('--session', default=None)
    ap.add_argument('--cli', default=None)
    ap.add_argument('--out', default=None)
    ap.add_argument('--fresh', action='store_true')
    ap.add_argument('--timeout', type=int, default=None)
    ap.add_argument('--only-final', action='store_true')
    args = ap.parse_args()
    cfg = load_json(os.path.join(HERE, 'config.json'))
    cli = args.cli or os.environ.get('LCEDA_CLI') or cfg['cli']
    sess = args.session or os.environ.get('LCEDA_SESSION') or cfg.get('sessionId')
    outroot = args.out or os.path.join(HERE, cfg.get('outDir', 'out'))
    os.makedirs(outroot, exist_ok=True)
    boards = ['f407', 'tps'] if args.board == 'both' else [args.board]
    try:
        eda = Eda(cli, sess, cfg.get('timeoutSec', 180))
        eda.resolve_session()
    except EdaError as e:
        print(json.dumps({'ok': False, 'error': {'code': 'EDA_UNAVAILABLE', 'message': str(e)[:400]}}, ensure_ascii=False))
        sys.exit(2)
    gates = {}
    for b in boards:
        br = BoardRun(eda, b, cfg, outroot, fresh=args.fresh, timeout_override=args.timeout, only_final=args.only_final)
        try:
            gates[b] = br.run()
        except Exception as e:   # never crash without machine-readable info
            gates[b] = {'board': b, 'status': 'FAIL', 'drawing_gate_pass': False, 'errorCode': 'EXECUTION_FAIL', 'failedStage': '', 'failedMessage': str(e)[:600], 'checks': []}
    overall = {
        'at': now(), 'executorVersion': EXECUTOR_VERSION, 'session': eda.session, 'boards': boards,
        'gates': {b: {k: gates[b].get(k) for k in ('status', 'drawing_gate_pass', 'selection_status', 'selection_blocked', 'planHash', 'errorCode', 'failedStage', 'failedMessage')} for b in boards},
        'drawing_pass': all(g.get('drawing_gate_pass') for g in gates.values()),
    }
    overall['status'] = ('PASS_WITH_BLOCKED' if any(g.get('status') == 'PASS_WITH_BLOCKED' for g in gates.values()) else ('PASS' if overall['drawing_pass'] else 'FAIL'))
    if not overall['drawing_pass']:
        codes = [g.get('errorCode') for g in gates.values() if g.get('errorCode')]
        overall['errorCodes'] = codes
    save_json(os.path.join(outroot, 'gate_summary.json'), overall)
    print('\n===== SUMMARY =====')
    print(json.dumps(overall, ensure_ascii=False, indent=1))
    sys.exit(0 if overall['drawing_pass'] else 1)


if __name__ == '__main__':
    main()
