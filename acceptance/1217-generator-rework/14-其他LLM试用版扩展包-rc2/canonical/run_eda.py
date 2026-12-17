#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_eda.py — executor v3.1.0-rc2: generic --plan entry, atomic device-connection tasks,
layered DRC/lint, page safety, checkpoint skip, timeout protocol, unified final gate.

Two entry styles:
  python run_eda.py --plan <path/to/plan.json> --session <id> --out <out> [--fresh --allow-clear]
  python run_eda.py --board {f407,tps,both} [--fresh --allow-clear]        (legacy sample entry)

v3.1 changes vs v3.0.0 (see README.md / 01-本轮修改与审核问题关闭表.md):
  * `--plan` accepts ANY plan JSON path (board/project/schematic/page ids come from the plan);
  * `--fresh` alone no longer clears: clearing requires `--allow-clear` AND the actually-open
    project/page UUIDs must equal the plan's (checked via pageIdentity() before any write);
  * atomic tasks: each 2-pin device is one stage whose sides are written consecutively
    (side1 -> side2 -> one local readback/check -> ONE checkpoint); no "all wires, all flags,
    all labels" sweep; IC pins grouped by target net; label nets grouped; rails grouped;
  * layered DRC: place -> NO DRC; atomic task -> local checks only (netlist + geometry sim +
    geometry lint, NO full DRC); block completion -> ONE full DRC+lint with precise intermediate
    expectation; final -> full DRC+lint with NO whitelist;
  * perf.json: edaWriteInvokes/edaReadInvokes/totalInvokes, fullDrcCalls/fullDrcTriggerStages,
    atomicTaskCount/checkpointCount, closeOpenCount/timeoutCount/recoveryCount,
    placeWall/routeWall/blockCheckWall/ncAttrWall/finalWall/totalWall, llmCallsDuringReplay.
"""
import argparse
import base64
import datetime
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib.eda import Eda, EdaError          # noqa: E402
from lib import jsgen, gate, atomic, localcheck, plancheck, llmguard   # noqa: E402

EXECUTOR_VERSION = "3.1.0-rc2"
DEFAULT_LIMITS = {
    'clearWires': 64, 'clearParts': 64,
    'routeWires': 4, 'routeFlags': 2, 'routeLabels': 2,   # kept for legacy docs / plan sanity
    'ncPins': 16, 'attrParts': 8,
    'atomItems': 8,        # max primitives per atomic-substep invoke (a side of an atom)
}


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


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
        self.message = str(message)[:900]
        self.stage = stage


# ----------------------------------------------------------------------------- stage list
def build_stages(plan, limits=None):
    """Deterministic stage list: place batches -> [atomic tasks + ONE block DRC] per route block
    -> NC chunks -> attr chunks -> final read/gate."""
    lim = dict(DEFAULT_LIMITS)
    lim.update(limits or {})
    limNC = max(1, int(lim.get('ncPins', 16)))
    limAT = max(1, int(lim.get('attrParts', 8)))
    stages = []
    for b in plan['batches']['place']:
        stages.append({'id': '02_place_' + b['name'], 'kind': 'place', 'payload': b})
    for rb in plan['batches']['route']:
        for a in atomic.build_block_atoms(plan, rb):
            stages.append({'id': a['stageId'], 'kind': 'atom', 'payload': a})
        stages.append({'id': '03_blockdrc_' + rb['name'], 'kind': 'block_drc',
                       'payload': {'block': rb['name'], 'keys': atomic.block_pins(plan, rb)}})
    nc = plan.get('nc', [])
    for c in range(0, len(nc), limNC):
        stages.append({'id': '04_nc_%02d' % (c // limNC), 'kind': 'nc', 'payload': nc[c:c + limNC]})
    refs = [p['ref'] for p in plan['parts']]
    for c in range(0, len(refs), limAT):
        stages.append({'id': '04_attr_%02d' % (c // limAT), 'kind': 'attr', 'payload': refs[c:c + limAT]})
    stages.append({'id': '05_final_read', 'kind': 'final', 'payload': None})
    return stages


def place_geometry_problems(plan, parts_rb):
    """Overlap / out-of-bounds / duplicate checks on the readback parts (place batches: no DRC)."""
    probs = []
    seen = {}
    for p in parts_rb or []:
        ref = p.get('ref')
        if ref in seen:
            probs.append({'code': 'PART_DUPLICATE', 'message': 'part %s appears twice in readback' % ref})
        seen[ref] = p
    refs = list(seen)
    bodies = plan.get('bodies', {})

    def rect(r):
        b = bodies.get(r)
        if not b:
            return None
        p = seen.get(r)
        # bodies are in absolute coords; if the readback position differs from plan we already fail coordMismatch
        return b

    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            a = rect(refs[i]); b = rect(refs[j])
            if not a or not b:
                continue
            x0 = max(a[0], b[0]); y0 = max(a[1], b[1]); x1 = min(a[2], b[2]); y1 = min(a[3], b[3])
            if x1 - x0 > 0.5 and y1 - y0 > 0.5:
                probs.append({'code': 'BODY_OVERLAP', 'message': '%s and %s bodies overlap (%.1f x %.1f)' % (refs[i], refs[j], x1 - x0, y1 - y0)})
    pb = plan.get('pageBounds')
    if isinstance(pb, list) and len(pb) == 4:
        for r in refs:
            b = rect(r)
            if b and (b[0] < pb[0] or b[1] < pb[1] or b[2] > pb[2] or b[3] > pb[3]):
                probs.append({'code': 'OUT_OF_BOUNDS', 'message': '%s body %s outside pageBounds %s' % (r, b, pb)})
    return probs


class BoardRun:
    def __init__(self, eda, board, cfg, outroot, plan=None, plan_path=None, fresh=False,
                 allow_clear=False, timeout_override=None, only_final=False):
        self.eda = eda
        self.board = board
        self.cfg = cfg
        self.outroot = outroot
        self.fresh = fresh
        self.allow_clear = allow_clear
        self.only_final = only_final
        self.plan_path = plan_path
        self.bdir = os.path.join(outroot, board)
        self.shots = os.path.join(self.bdir, 'shots')
        self.stages_dir = os.path.join(self.bdir, 'stages')
        for d in (self.bdir, self.shots, self.stages_dir):
            os.makedirs(d, exist_ok=True)
        if plan is None:
            plan = load_json(os.path.join(HERE, cfg['boards'][board]['plan']))
        self.plan = plan
        self.planhash = plancheck.plan_hash(self.plan)
        self.hash_ok = (self.planhash == self.plan.get('meta', {}).get('planHash'))
        self.limits = dict(DEFAULT_LIMITS)
        self.limits.update(cfg.get('batchLimits') or {})
        self.timeout = timeout_override or cfg.get('timeoutSec', 180)
        self.ckpath = os.path.join(self.bdir, 'checkpoint.json')
        self.logpath = os.path.join(self.bdir, 'run.log')
        self.ck = None
        self.last_export = None
        self.last_fp = None
        self.t_start = None
        self.is_mock = bool(getattr(eda, 'is_fake', False))
        self.counters = {
            'invokes': 0, 'writeInvokes': 0, 'readInvokes': 0,
            'fullDrcCalls': 0, 'fullDrcTriggerStages': [],
            'timeouts': 0, 'recoveries': 0, 'skippedStages': 0,
            'closeOpenCount': 0, 'stageDurations': {}, 'stageKind': {},
        }
        self.stage_ids = []

    # ------------------------------------------------------------------ logging
    def log(self, msg):
        line = '[%s] %s' % (now(), msg)
        print(line, flush=True)
        with open(self.logpath, 'a', encoding='utf-8') as f:
            f.write(line + '\n')

    # ------------------------------------------------------------------ checkpoint
    def _new_ck(self):
        return {'runId': 'R' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'), 'board': self.board,
                'planHash': self.planhash, 'executorVersion': EXECUTOR_VERSION, 'createdAt': now(),
                'updatedAt': now(), 'status': 'running', 'cleared': False, 'clearedFp': None,
                'order': [], 'stages': {}, 'attempts': 0}

    def _save_ck(self):
        self.ck['updatedAt'] = now()
        save_json(self.ckpath, self.ck)

    def _record_stage(self, sid, v, dt, shotpath=None, exppath=None, extra=None, fp=None):
        rec = {'status': 'done', 'at': now(), 'elapsed': round(dt, 1), 'fp': fp if fp is not None else v.get('fp'),
               'shot': shotpath, 'export': exppath}
        if extra:
            rec.update(extra)
        self.ck['stages'][sid] = rec
        if sid not in self.ck['order']:
            self.ck['order'].append(sid)
        self._save_ck()

    # ------------------------------------------------------------------ invoke helpers
    def _invoke(self, sid, js, timeout=None, kind='read'):
        self.counters['invokes'] += 1
        if kind == 'write':
            self.counters['writeInvokes'] += 1
        else:
            self.counters['readInvokes'] += 1
        return self.eda.invoke(js, timeout=timeout or self.timeout, label=sid)

    def _read_state_only(self):
        v, dt = self._invoke('00_open', jsgen.stage_open(self.plan), timeout=min(self.timeout, 120), kind='read')
        return v

    def _execute_with_recovery(self, sid, js, timeout=None, kind='write'):
        """Run one sub-step with the bounded timeout protocol.  Returns (v, dt, timeouts).
        On REQUEST_TIMEOUT: wait -> read-only state probe -> if fp changed: re-invoke the SAME
        idempotent sub-step (already-written items are skipped); if fp unchanged twice in a row:
        EDA_TIMEOUT_NO_PROGRESS (the sub-step is never recorded as done)."""
        no_progress = 0
        attempts = 0
        timeouts = 0
        while True:
            try:
                v, dt = self._invoke(sid, js, timeout=timeout, kind=kind)
                return v, dt, timeouts
            except EdaError as e:
                if e.code != 'REQUEST_TIMEOUT' and 'timed out' not in str(e):
                    raise StageFailure('EDA_UNAVAILABLE', str(e)[:400], sid)
                timeouts += 1
                self.counters['timeouts'] += 1
                self.counters['recoveries'] += 1
                self.log('  TIMEOUT on %s (#%d) -> wait + read-only state probe' % (sid, timeouts))
                time.sleep(4 + 4 * no_progress)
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
                    self.log('  recovery probe: state changed (fp=%s) -> re-invoke idempotent sub-step' % fp_now)
                    self.last_fp = fp_now
                if no_progress >= 2:
                    raise StageFailure('EDA_TIMEOUT_NO_PROGRESS', 'sub-step %s: timeout, 2 consecutive probes show no progress' % sid, sid)
                attempts += 1
                if attempts > 8:
                    raise StageFailure('EDA_TIMEOUT_NO_PROGRESS', 'sub-step %s: too many timeout attempts (%d)' % (sid, attempts), sid)

    # ------------------------------------------------------------------ run
    def run(self):
        self.t_start = time.time()
        if not self.hash_ok:
            return self._fail('PLAN_INVALID', 'plan meta.planHash != recomputed hash')
        if self.fresh and not self.allow_clear:
            return self._fail('CLEAR_NOT_ALLOWED', '--fresh requires --allow-clear (explicit permission to clear the page); nothing was written')
        stages = build_stages(self.plan, self.limits) if not self.only_final else []
        self.stage_ids = [s['id'] for s in stages]
        ck_new = False
        ck_loaded = None if self.fresh else load_json(self.ckpath, None)
        if self.fresh or ck_loaded is None or ck_loaded.get('planHash') != self.planhash or ck_loaded.get('executorVersion') != EXECUTOR_VERSION:
            ck_new = True
            if not self.fresh and ck_loaded is None:
                return self._fail('STATE_CONFLICT', 'no checkpoint for this plan in this out dir; run with --fresh --allow-clear to start a new run (no auto clear)')
            if not self.fresh and ck_loaded is not None:
                # epoch mismatch on a non-fresh resume = unknown state -> never auto-clear; require --fresh --allow-clear
                return self._fail('STATE_CONFLICT', 'checkpoint epoch mismatch (checkpoint planHash=%s executorVersion=%s vs plan %s / %s); refusing to clear without --fresh --allow-clear' % (
                    str(ck_loaded.get('planHash'))[:16], ck_loaded.get('executorVersion'), self.planhash[:16], EXECUTOR_VERSION))
            self.ck = self._new_ck()
        else:
            self.ck = ck_loaded
            self.ck['attempts'] = int(self.ck.get('attempts', 0)) + 1
        self.ck['executorVersion'] = EXECUTOR_VERSION
        self.ck['planHash'] = self.planhash
        self.ck['status'] = 'running'
        if self.fresh:
            import shutil
            for d in (self.shots, self.stages_dir):
                if os.path.isdir(d):
                    shutil.rmtree(d)
                os.makedirs(d, exist_ok=True)
            for f in ('final_readback.json', 'gate.json', 'perf.json', 'error.json'):
                try:
                    os.remove(os.path.join(self.bdir, f))
                except OSError:
                    pass
        self._save_ck()
        self.log('=== board %s  planHash=%s  executor=%s  attempt=%d  fresh=%s  allowClear=%s  evidence=%s ===' % (
            self.board, self.planhash[:16], EXECUTOR_VERSION, self.ck['attempts'], self.fresh, self.allow_clear,
            'mock/fake-eda' if self.is_mock else 'real-eda'))

        # ---- 00_open (read-only) + page safety
        try:
            v0, dt0 = self._invoke('00_open', jsgen.stage_open(self.plan), timeout=min(self.timeout, 120), kind='read')
        except EdaError as e:
            return self._fail('EDA_UNAVAILABLE', '00_open failed: %s' % str(e)[:300])
        fp0 = v0.get('fp')
        idn = v0.get('identity') or {}
        self.log('  00_open: fp=%s counts=%s identity=%s' % (fp0, v0.get('counts'), json.dumps(idn, ensure_ascii=False)[:200]))
        self.ck['open'] = {'at': now(), 'fp': fp0, 'counts': v0.get('counts'), 'identity': idn}
        # page safety: the actually-open project/page must be exactly the plan's (before ANY write)
        exp_proj = str(self.plan.get('projectUuid', ''))
        exp_page = str(self.plan.get('pageUuid', ''))
        got_proj = str(idn.get('projectUuid') or '')
        got_page = str(idn.get('pageUuid') or '')
        if not got_proj or not got_page:
            self._save_ck()
            return self._fail('STATE_CONFLICT', 'page identity unreadable (project=%r page=%r); refusing to write/clear. err=%s' % (got_proj, got_page, str(idn.get('err'))[:200]))
        if got_proj != exp_proj or got_page != exp_page:
            self._save_ck()
            return self._fail('STATE_CONFLICT', 'page identity mismatch: open project/page=%s/%s but plan says %s/%s; refusing to write/clear' % (got_proj[:12], got_page[:12], exp_proj[:12], exp_page[:12]))

        if not self.fresh and not ck_new:
            if not self.ck.get('cleared'):
                self.log('  reconcile: clear phase in progress (cleared=false); actual fp=%s -> continue clear from current state' % fp0)
            else:
                order = self.ck.get('order', [])
                stages_ck = self.ck.get('stages', {})
                k = -1
                for i in range(len(order) - 1, -1, -1):
                    if stages_ck.get(order[i], {}).get('fp') == fp0:
                        k = i
                        break
                if k < 0 and (self.ck.get('partial') or {}).get('fp') == fp0 and (self.ck.get('partial') or {}).get('stage') in self.stage_ids:
                    psid = self.ck['partial']['stage']
                    pos = self.stage_ids.index(psid)
                    keep = [x for x in order if (x not in self.stage_ids) or (self.stage_ids.index(x) < pos)]
                    for sid2 in list(stages_ck):
                        if sid2 in self.stage_ids and self.stage_ids.index(sid2) >= pos:
                            stages_ck.pop(sid2, None)
                    self.ck['order'] = keep
                    self.ck['cleared'] = '01_clear_finalize' in keep
                    self.ck['assumedDone'] = sorted(set(self.ck.get('assumedDone', [])) | set(self.stage_ids[:pos]))
                    self.ck.pop('partial', None)
                    self.log('  reconcile: actual state (fp=%s) equals the partial result of failed stage %s -> resume from that stage' % (fp0, psid))
                    self._save_ck()
                    k = len(keep) - 1
                elif k < 0 and (self.ck.get('inFlight') or {}).get('stage') in self.stage_ids:
                    isid = self.ck['inFlight']['stage']
                    pos2 = self.stage_ids.index(isid)
                    keep2 = [x for x in order if (x not in self.stage_ids) or (self.stage_ids.index(x) < pos2)]
                    for sid3 in list(stages_ck):
                        if sid3 in self.stage_ids and self.stage_ids.index(sid3) >= pos2:
                            stages_ck.pop(sid3, None)
                    self.ck['order'] = keep2
                    self.ck['cleared'] = '01_clear_finalize' in keep2
                    self.ck['assumedDone'] = sorted(set(self.ck.get('assumedDone', [])) | set(self.stage_ids[:pos2]))
                    self.ck.pop('inFlight', None)
                    self.log('  reconcile: checkpoint says stage %s was in flight when interrupted; actual fp=%s -> re-run that idempotent stage' % (isid, fp0))
                    self._save_ck()
                    k = len(keep2) - 1
                if k < 0:
                    self._save_ck()
                    exp = stages_ck.get(order[-1], {}).get('fp') if order else None
                    return self._fail('STATE_CONFLICT', 'actual state fp=%s matches no checkpoint stage (last recorded fp=%s); stopping without writing' % (fp0, exp))
                if k + 1 < len(order):
                    self.log('  reconcile: actual state matches stage #%d (%s); truncating %d later checkpoint stages (will re-run): %s' % (
                        k, order[k], len(order) - k - 1, ','.join(order[k + 1:][:8])))
                    for sid in order[k + 1:]:
                        stages_ck.pop(sid, None)
                    self.ck['order'] = order[:k + 1]
                    self.ck['cleared'] = '01_clear_finalize' in self.ck['order']
                    self._save_ck()
                else:
                    self.log('  reconcile: actual state matches the last completed stage (%s) -> resume from first unfinished stage' % order[k])
        self.last_fp = fp0
        self.ck['lastFp'] = fp0
        self._save_ck()

        if self.only_final:
            try:
                return self._final_read_and_gate()
            except StageFailure as e:
                return self._fail(e.code, e.message, e.stage)

        # ---- clear phase (only when checkpoint says not cleared; only reachable with --fresh --allow-clear or resumed cleared=false)
        try:
            if not self.ck.get('cleared'):
                empty = False
                for rnd in range(80):
                    sid = '01_clear_%02d' % rnd
                    v, dt, tmo = self._execute_with_recovery(sid, jsgen.stage_clear_batch(self.plan, self.limits.get('clearWires', 64), self.limits.get('clearParts', 64)), timeout=self.timeout, kind='write')
                    self.counters['stageDurations'][sid] = round(dt, 1)
                    self.counters['stageKind'][sid] = 'clear'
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
                v, dt, tmo = self._execute_with_recovery('01_clear_finalize', jsgen.stage_clear_finalize(self.plan), timeout=self.timeout, kind='write')
                self.counters['closeOpenCount'] += 1
                self.counters['stageDurations']['01_clear_finalize'] = round(dt, 1)
                self.counters['stageKind']['01_clear_finalize'] = 'clear'
                if not v.get('cleared'):
                    return self._fail('STATE_CONFLICT', 'page not empty after clear: %s' % json.dumps({k: v.get(k) for k in ('parts', 'flags', 'wires')}))
                self.ck['cleared'] = True
                self.ck['clearedFp'] = v.get('fp')
                self._record_stage('01_clear_finalize', v, dt)
                self.last_fp = v.get('fp')
                self.log('  cleared: %s' % json.dumps({k: v.get(k) for k in ('parts', 'flags', 'wires', 'fp')}))
            else:
                self.log('  clear skipped (checkpoint: already cleared for this plan/executor epoch)')
        except StageFailure as e:
            return self._fail(e.code, e.message, e.stage)

        # ---- stage loop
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
                t0 = time.time()
                v, dt = self._execute_stage(st)
                self.counters['stageDurations'][sid] = round(dt, 1)
                self.counters['stageKind'][sid] = st['kind']
                self.ck.pop('inFlight', None)
                self.last_fp = v.get('fp', self.last_fp)
        except StageFailure as e:
            return self._fail(e.code, e.message, e.stage)

        return self._final_gate()

    # ------------------------------------------------------------------ stage dispatch
    def _execute_stage(self, st):
        sid, kind, payload = st['id'], st['kind'], st['payload']
        if kind == 'place':
            js = jsgen.stage_place(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js, kind='write')
            bad = v.get('fails') or v.get('pinMismatch') or v.get('coordMismatch')
            if bad:
                raise StageFailure('PLAN_INVALID', json.dumps({k: v.get(k) for k in ('fails', 'pinMismatch', 'coordMismatch')}, ensure_ascii=False)[:500], sid)
            gp = place_geometry_problems(self.plan, v.get('parts'))
            if gp:
                raise StageFailure('PLACE_GEOMETRY_FAIL', json.dumps(gp, ensure_ascii=False)[:500], sid)
            shotpath, exppath = self._save_png(sid, v)
            self._record_stage(sid, v, dt, shotpath, exppath, extra={'kind': 'place', 'added': v.get('added'), 'skipped': v.get('skipped'), 'counts': v.get('counts')})
            self.log('  place %-14s added=%d skipped=%d partsNow=%d geom=ok (no DRC) fp=%s (%.1fs)' % (
                payload['name'], len(v.get('added', [])), len(v.get('skipped', [])), v.get('partsNow', 0), v.get('fp'), dt))
            return v, dt
        if kind == 'atom':
            return self._execute_atom(sid, payload)
        if kind == 'block_drc':
            return self._execute_block_drc(sid, payload)
        if kind == 'nc':
            js = jsgen.stage_nc(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js, kind='write')
            if v.get('fails') or v.get('bad'):
                raise StageFailure('EXECUTION_FAIL', 'nc %s fails=%s bad=%s' % (sid, str(v.get('fails'))[:200], str(v.get('bad'))[:200]), sid)
            self._record_stage(sid, v, dt, extra={'kind': 'nc', 'done': v.get('done'), 'skipped': v.get('skipped'), 'ncCount': v.get('ncCount')})
            self.log('  nc  %-24s done=%d skipped=%d ncOk=%d fp=%s (%.1fs)' % (sid, v.get('done', 0), v.get('skipped', 0), v.get('ncCount', 0), v.get('fp'), dt))
            return v, dt
        if kind == 'attr':
            js = jsgen.stage_attr(self.plan, payload)
            v, dt, tmo = self._execute_with_recovery(sid, js, kind='write')
            if v.get('problems') or v.get('violations'):
                raise StageFailure('EXECUTION_FAIL', 'attr %s problems=%s violations=%s' % (sid, str(v.get('problems'))[:200], str(v.get('violations'))[:200]), sid)
            self._record_stage(sid, v, dt, extra={'kind': 'attr', 'changed': v.get('changed'), 'skipped': v.get('skipped'), 'noValue': v.get('noValue')})
            self.log('  attr %-23s changed=%d skipped=%d noValue=%s fp=%s (%.1fs)' % (sid, v.get('changed', 0), v.get('skipped', 0), v.get('noValue'), v.get('fp'), dt))
            return v, dt
        if kind == 'final':
            v, dt, tmo = self._execute_with_recovery(sid, jsgen.stage_final_read(self.plan), timeout=max(self.timeout, 120), kind='read')
            self.counters['fullDrcCalls'] += 1
            self.counters['fullDrcTriggerStages'].append(sid)
            self.counters['closeOpenCount'] += 1
            shotpath, exppath = self._save_png(sid, v)
            if exppath:
                self.last_export = exppath
            self._record_stage(sid, v, dt, shotpath, exppath, extra={'kind': 'final'})
            save_json(os.path.join(self.bdir, 'final_readback.json'), v)
            self.ck['finalExport'] = exppath
            self._save_ck()
            self.log('  final: parts=%d flags=%d wires=%d segs=%d labels=%d DRC=%s lint=%s texts=%s fp=%s (%.1fs)' % (
                len(v.get('parts', [])), len(v.get('flags', [])), len(v.get('wires', [])), v.get('segs', 0), len(v.get('labels', [])),
                (v.get('drc') or {}).get('total'), (v.get('lint') or {}).get('total'), len(v.get('texts') or []), v.get('fp'), dt))
            return v, dt
        raise StageFailure('EXECUTION_FAIL', 'unknown stage kind %s' % kind, sid)

    # ------------------------------------------------------------------ atomic task
    def _execute_atom(self, sid, atom):
        """Execute one atomic task: for each side (2-pin device: side1 -> side2) write its items in
        <=atomItems chunks; after ALL sides: ONE local readback/check -> ONE checkpoint.
        If side 1 fails to write, side 2 is NOT attempted."""
        block = atom['block']
        lim = max(1, int(self.limits.get('atomItems', 8)))
        sides = atom.get('sides', [])
        total_dt = 0.0
        side_log = []
        for si, side in enumerate(sides):
            items = side['items']
            chunks = [items[c:c + lim] for c in range(0, len(items), lim)] or [[]]
            for ci, chunk in enumerate(chunks):
                if not chunk:
                    continue
                sub = '%s/s%d' % (sid, si)
                js = jsgen.stage_atom_write(self.plan, block, chunk)
                v, dt, tmo = self._execute_with_recovery(sub, js, kind='write')
                total_dt += dt
                if v.get('fails'):
                    # side write failed -> do NOT continue to the next side
                    self.ck['partial'] = {'stage': sid, 'fp': v.get('fp'), 'at': now()}
                    self._save_ck()
                    raise StageFailure('ATOM_SIDE_FAILED', 'atomic task %s side %d write failed: %s' % (sid, si, json.dumps(v.get('fails'), ensure_ascii=False)[:300]), sid)
                side_log.append({'side': si, 'chunk': ci, 'created': v.get('created', []), 'skipped': v.get('skipped', []), 'elapsed': round(dt, 1), 'fp': v.get('fp')})
                self.last_fp = v.get('fp', self.last_fp)
                self.log('    atom-write %-34s side%d chunk%d created=%s skipped=%s fp=%s (%.1fs)' % (
                    sid, si, ci, ','.join(v.get('created', [])) or '-', ','.join(v.get('skipped', [])) or '-', v.get('fp'), dt))
        # ---- local readback + checks (NO full DRC)
        pins = localcheck.atom_pins(self.plan, atom)
        js = jsgen.stage_atom_check(self.plan, pins, block, {'key': atom['key'], 'label': atom['label'], 'kind': atom['kind']})
        v, dt, tmo = self._execute_with_recovery(sid + '/chk', js, timeout=max(self.timeout, 120), kind='read')
        total_dt += dt
        problems = localcheck.local_check(self.plan, atom, v)
        if problems:
            # abnormal: append ONE diagnostic full DRC and record the trigger reason
            diag = None
            try:
                dj = jsgen.stage_block_drc(self.plan, block, pins)
                dv, ddt, _ = self._execute_with_recovery(sid + '/diag', dj, timeout=max(self.timeout, 120), kind='read')
                self.counters['fullDrcCalls'] += 1
                self.counters['fullDrcTriggerStages'].append('diag:' + sid)
                diag = {'trigger': 'local-check failed: ' + ','.join(sorted(set(p['code'] for p in problems))), 'drc': dv.get('drc'), 'lint': dv.get('lint')}
            except StageFailure as e:
                diag = {'trigger': 'local-check failed; diagnostic DRC also failed: ' + str(e.message)[:120]}
            self.ck['partial'] = {'stage': sid, 'fp': v.get('fp'), 'at': now()}
            self._save_ck()
            save_json(os.path.join(self.bdir, 'diagnostic_%s.json' % sid), {'atom': atom, 'problems': problems, 'diagnostic': diag})
            raise StageFailure('ATOM_CHECK_FAILED', 'atomic task %s local check failed: %s' % (sid, json.dumps(problems, ensure_ascii=False)[:500]), sid)
        shotpath, _ = self._save_png(sid, v)
        rec_extra = {'kind': 'atom', 'atomKey': atom['key'], 'atomLabel': atom['label'], 'atomKind': atom['kind'],
                     'sides': len(sides), 'writes': side_log, 'checks': {'netlist': 'ok', 'connectivity': 'ok', 'geometry': 'ok'}}
        self._record_stage(sid, v, total_dt, shotpath, None, extra=rec_extra)
        self.log('  atom %-26s [%s] sides=%d -> local checks ok (netlist/sim/geom; no DRC) fp=%s (%.1fs)' % (
            atom['label'], atom['kind'], len(sides), v.get('fp'), total_dt))
        return v, total_dt

    # ------------------------------------------------------------------ block completion DRC
    def _execute_block_drc(self, sid, payload):
        block = payload['block']
        keys = payload['keys']
        js = jsgen.stage_block_drc(self.plan, block, keys)
        v, dt, tmo = self._execute_with_recovery(sid, js, timeout=max(self.timeout, 120), kind='read')
        self.counters['fullDrcCalls'] += 1
        self.counters['fullDrcTriggerStages'].append(sid)
        nc = v.get('netcheck') or {}
        if nc.get('mismatch'):
            raise StageFailure('NETLIST_DIFF', 'block %s netlist mismatch: %s' % (block, str(nc.get('mismatch'))[:300]), sid)
        done_blocks = set()
        for k2, rec in self.ck.get('stages', {}).items():
            if k2.startswith('03_blockdrc_') and rec.get('status') == 'done':
                done_blocks.add(k2[len('03_blockdrc_'):])
        done_blocks.add(block)
        problems, allowed = localcheck.classify_intermediate(self.plan, v.get('drc'), v.get('lint'), done_blocks, attrs_done=False)
        if problems:
            raise StageFailure('DRC_LINT_FAIL', 'block %s: %s' % (block, json.dumps(problems, ensure_ascii=False)[:600]), sid)
        self._record_stage(sid, v, dt, None, None, extra={'kind': 'block_drc', 'block': block, 'checked': nc.get('checked'),
                                                           'drcTotal': (v.get('drc') or {}).get('total'), 'lintTotal': (v.get('lint') or {}).get('total'),
                                                           'allowedIntermediate': allowed})
        self.log('  block-drc %-14s pins=%s mismatch=0 DRC=%s lint=%s allowedIntermediate=%s fp=%s (%.1fs)' % (
            block, nc.get('checked'), (v.get('drc') or {}).get('total'), (v.get('lint') or {}).get('total'), json.dumps(allowed, ensure_ascii=False), v.get('fp'), dt))
        return v, dt

    # ------------------------------------------------------------------ png / gate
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

    def _final_read_and_gate(self):
        v, dt, tmo = self._execute_with_recovery('05_final_read', jsgen.stage_final_read(self.plan), timeout=max(self.timeout, 120), kind='read')
        self.counters['fullDrcCalls'] += 1
        self.counters['fullDrcTriggerStages'].append('05_final_read')
        self.counters['closeOpenCount'] += 1
        self.counters['stageDurations']['05_final_read'] = round(dt, 1)
        self.counters['stageKind']['05_final_read'] = 'final'
        shotpath, exppath = self._save_png('05_final_read', v)
        if exppath:
            self.last_export = exppath
        save_json(os.path.join(self.bdir, 'final_readback.json'), v)
        self.ck.setdefault('stages', {})['05_final_read'] = {'status': 'done', 'at': now(), 'elapsed': round(dt, 1), 'fp': v.get('fp'), 'shot': shotpath, 'export': exppath}
        if '05_final_read' not in self.ck.get('order', []):
            self.ck.setdefault('order', []).append('05_final_read')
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
        self._write_perf()
        return g

    def _write_perf(self):
        c = self.counters
        kinds = c['stageKind']
        dur = c['stageDurations']

        def wall(*ks):
            return round(sum(dur.get(k, 0) for k, v in kinds.items() if v in ks), 1)

        atom_ids = [s for s in self.stage_ids if s.startswith('03_atom_')]
        atom_done = [s for s in atom_ids if self.ck.get('stages', {}).get(s, {}).get('status') == 'done']
        perf = {
            'board': self.board, 'executorVersion': EXECUTOR_VERSION, 'planHash': self.planhash,
            'fresh': self.fresh, 'onlyFinal': self.only_final, 'at': now(),
            'evidence': 'mock/fake-eda' if self.is_mock else 'real-eda',
            'wallSec': round(time.time() - self.t_start, 1),
            'totalWall': round(time.time() - self.t_start, 1),
            'placeWall': wall('place'),
            'routeWall': wall('atom'),
            'blockCheckWall': wall('block_drc'),
            'ncAttrWall': wall('nc', 'attr'),
            'finalWall': wall('final'),
            'clearWall': wall('clear'),
            'counters': {
                'edaWriteInvokes': c['writeInvokes'], 'edaReadInvokes': c['readInvokes'], 'totalInvokes': c['invokes'],
                'invokes': c['invokes'],
                'fullDrcCalls': c['fullDrcCalls'], 'fullDrcTriggerStages': c['fullDrcTriggerStages'],
                'atomicTaskCount': len(atom_ids), 'atomicTaskDone': len(atom_done),
                'checkpointCount': len(self.ck.get('order', [])),
                'closeOpenCount': c['closeOpenCount'],
                'timeoutCount': c['timeouts'], 'recoveryCount': c['recoveries'],
                'skippedStages': c['skippedStages'],
                'llmCallsDuringReplay': llmguard.LlmGuard.count(),
            },
            'timings': {k: round(v, 1) for k, v in dur.items()},
        }
        save_json(os.path.join(self.bdir, 'perf.json'), perf)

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
        try:
            self._write_perf()
        except Exception:
            pass
        self.log('FAILED %s at %s: %s' % (code, stage, str(message)[:400]))
        return {'board': self.board, 'status': 'FAIL', 'drawing_gate_pass': False, 'errorCode': code,
                'failedStage': stage, 'failedMessage': str(message)[:800], 'checks': []}


# ----------------------------------------------------------------------------- CLI
def _parse_args(argv=None):
    ap = argparse.ArgumentParser(description='executor v3.1.0-rc2 — generic plan entry + legacy board entry')
    ap.add_argument('--plan', default=None, help='path to ANY plan JSON (generic entry; board/project/page ids come from the plan)')
    ap.add_argument('--board', choices=['f407', 'tps', 'both'], default=None, help='legacy sample entry (uses canonical plans/)')
    ap.add_argument('--session', default=None, help='lceda-pro session id (else LCEDA_SESSION / config.json.sessionId)')
    ap.add_argument('--cli', default=None, help='lceda-pro executable path (else LCEDA_CLI / config.json.cli)')
    ap.add_argument('--out', default=None, help='output directory (one per run; never overwrites plan/canonical)')
    ap.add_argument('--fresh', action='store_true', help='start a new run; requires --allow-clear to actually clear the page')
    ap.add_argument('--allow-clear', action='store_true', help='explicit permission to clear the target page (only with --fresh)')
    ap.add_argument('--timeout', type=int, default=None, help='per-invoke timeout seconds (default config.timeoutSec)')
    ap.add_argument('--only-final', action='store_true', help='only run the final readback + gate')
    return ap.parse_args(argv)


def _load_specs(args, cfg):
    """Return (specs, outroot).  spec = {'board','plan','plan_path'}."""
    if args.plan:
        p = os.path.abspath(args.plan)
        plan = load_json(p, None)
        if plan is None:
            print(json.dumps({'ok': False, 'error': {'code': 'PLAN_INVALID', 'message': 'cannot read plan: %s' % p}}, ensure_ascii=False))
            sys.exit(1)
        issues, stats = plancheck.validate_plan(plan)
        if issues:
            print(json.dumps({'ok': False, 'error': {'code': 'PLAN_INVALID', 'message': 'plan validation failed (%d issues)' % len(issues), 'issues': issues[:50]}}, ensure_ascii=False, indent=1))
            sys.exit(1)
        board = str(plan.get('board') or 'plan')
        outroot = os.path.abspath(args.out) if args.out else os.path.join(os.getcwd(), 'out-' + board)
        return [{'board': board, 'plan': plan, 'plan_path': p}], outroot
    if args.board:
        boards = ['f407', 'tps'] if args.board == 'both' else [args.board]
        outroot = os.path.abspath(args.out) if args.out else os.path.join(HERE, cfg.get('outDir', 'out'))
        specs = []
        for b in boards:
            pp = os.path.join(HERE, cfg['boards'][b]['plan'])
            specs.append({'board': b, 'plan': load_json(pp), 'plan_path': pp})
        return specs, outroot
    print(json.dumps({'ok': False, 'error': {'code': 'CLI_USAGE', 'message': 'use --plan <plan.json> (generic) or --board f407|tps|both (legacy sample)'}}, ensure_ascii=False))
    sys.exit(2)


def main(argv=None):
    args = _parse_args(argv)
    cfg = load_json(os.path.join(HERE, 'config.json'))
    cli = args.cli or os.environ.get('LCEDA_CLI') or cfg['cli']
    # ---- fail-closed argument checks BEFORE touching EDA
    if args.fresh and not args.allow_clear:
        print(json.dumps({'ok': False, 'error': {'code': 'CLEAR_NOT_ALLOWED', 'message': '--fresh requires --allow-clear (explicit permission to clear the target page). Nothing was written.'}}, ensure_ascii=False))
        sys.exit(1)
    if args.allow_clear and not args.fresh:
        print(json.dumps({'ok': False, 'error': {'code': 'CLI_USAGE', 'message': '--allow-clear is only meaningful together with --fresh'}}, ensure_ascii=False))
        sys.exit(2)
    specs, outroot = _load_specs(args, cfg)
    os.makedirs(outroot, exist_ok=True)
    if not cli:
        print(json.dumps({'ok': False, 'error': {'code': 'EDA_CLI_MISSING', 'message': 'no lceda-pro executable configured: pass --cli <path> or set LCEDA_CLI (config.json.cli is empty in the release package)'}}, ensure_ascii=False))
        sys.exit(2)
    sess = args.session or os.environ.get('LCEDA_SESSION') or cfg.get('sessionId')
    try:
        eda = Eda(cli, sess, cfg.get('timeoutSec', 180))
        eda.resolve_session()
    except EdaError as e:
        print(json.dumps({'ok': False, 'error': {'code': 'EDA_UNAVAILABLE', 'message': str(e)[:400]}}, ensure_ascii=False))
        sys.exit(2)
    gates = {}
    for sp in specs:
        br = BoardRun(eda, sp['board'], cfg, outroot, plan=sp['plan'], plan_path=sp['plan_path'],
                      fresh=args.fresh, allow_clear=args.allow_clear, timeout_override=args.timeout, only_final=args.only_final)
        try:
            gates[sp['board']] = br.run()
        except Exception as e:  # never crash without machine-readable info
            gates[sp['board']] = {'board': sp['board'], 'status': 'FAIL', 'drawing_gate_pass': False, 'errorCode': 'EXECUTION_FAIL', 'failedStage': '', 'failedMessage': str(e)[:600], 'checks': []}
    boards = [sp['board'] for sp in specs]
    overall = {
        'at': now(), 'executorVersion': EXECUTOR_VERSION, 'session': eda.session, 'boards': boards,
        'evidence': 'mock/fake-eda' if getattr(eda, 'is_fake', False) else 'real-eda',
        'gates': {b: {k: gates[b].get(k) for k in ('status', 'drawing_gate_pass', 'selection_status', 'selection_blocked', 'planHash', 'errorCode', 'failedStage', 'failedMessage')} for b in boards},
        'drawing_pass': all(g.get('drawing_gate_pass') for g in gates.values()),
    }
    overall['status'] = ('PASS_WITH_BLOCKED' if any(g.get('status') == 'PASS_WITH_BLOCKED' for g in gates.values()) else ('PASS' if overall['drawing_pass'] else 'FAIL'))
    if not overall['drawing_pass']:
        overall['errorCodes'] = [g.get('errorCode') for g in gates.values() if g.get('errorCode')]
    save_json(os.path.join(outroot, 'gate_summary.json'), overall)
    print('\n===== SUMMARY =====')
    print(json.dumps(overall, ensure_ascii=False, indent=1))
    sys.exit(0 if overall['drawing_pass'] else 1)


if __name__ == '__main__':
    main()
