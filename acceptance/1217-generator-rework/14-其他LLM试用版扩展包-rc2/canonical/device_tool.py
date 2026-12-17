#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""device_tool.py — device geometry entry for v3.1.0-rc2 (inspect / prepare).

  python device_tool.py inspect --ref R1 --lcsc C25804 [--x 240 --y 210 --rot 0] [--out geom.json]
  python device_tool.py inspect --parts parts.json --out geom.json
        parts.json = [{"ref":"R1","lcsc":"C25804","x":240,"y":210,"rot":0}, ...]
        [--session <id>] [--cli <lceda-pro.exe>] [--method auto|lib|scratch]
        [--allow-scratch --scratch-page <blank page uuid>]

  python device_tool.py prepare --plan plan.json --geometry geom.json [--out plan.json]

inspect returns, for every device: existence, name, libraryUuid, footprint, symbol, and the
rotation-0 LOCAL geometry (pin offsets, body bounds, pin direction) + the plan-coordinate geometry
for the given x/y/rot.  Geometry comes ONLY from
  (A) the read-only library API  eda.lib_Device.getByLcscIds + eda.lib_Symbol.getGeometry   [preferred]
  (B) a scratch BLANK page the user explicitly authorised: temporary place -> readback -> delete ->
      verify empty  (--allow-scratch + --scratch-page; the formal page is never touched)   [fallback]

Never guesses: LCSC missing / LCSC not found / device not unique / pins-body-pinRot incomplete
=> status BLOCKED (exit 1), with {ref, lcsc, code, reason}.  `prepare` refuses to merge a BLOCKED
geometry, writes the geometry into the plan (pins/bodies/pinRot, auto place/route batches) and
recomputes meta.planHash.
"""
import argparse
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import devicegeom, deviceprobe, plancheck   # noqa: E402

VERSION = '3.1.0-rc2'


# --------------------------------------------------------------------------- helpers
def _load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def _save(p, obj):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write('\n')


def _blocked(ref, lcsc, code, reason, **extra):
    d = {'ref': ref, 'lcsc': lcsc, 'code': code, 'reason': str(reason)[:400]}
    d.update(extra)
    return d


def _invoke(eda, code, label, timeout=120):
    """Call the EDA (or FakeEda) invoke surface; returns the value dict."""
    v, dt = eda.invoke(code, timeout=timeout, label=label)
    return v


# --------------------------------------------------------------------------- inspect
def _local_from_lib(probe):
    """Build rot-0 local geometry from a library probe result; returns (local, problems)."""
    problems = []
    raw = probe.get('rawPins') or []
    body = probe.get('bodyBBox')
    pins = {}
    pinrot = {}
    pinname = {}
    for p in raw:
        pn = str(p.get('pinNumber') or '').strip()
        if not pn:
            problems.append({'code': 'GEOMETRY_INCOMPLETE', 'path': 'pins', 'message': 'pin without pinNumber'})
            continue
        x, y = p.get('x'), p.get('y')
        if not (isinstance(x, (int, float)) and isinstance(y, (int, float))):
            problems.append({'code': 'PIN_COORD_INVALID', 'path': 'pins.%s' % pn, 'message': 'pin %s has no numeric x/y' % pn})
            continue
        if pn in pins:
            problems.append({'code': 'PIN_DUPLICATE', 'path': 'pins.%s' % pn, 'message': 'duplicate pin number %s' % pn})
            continue
        pins[pn] = [x, y]
        pinname[pn] = str(p.get('pinName') or '')
        d, src = devicegeom.normalize_pin_rotation(p.get('rotation'), side=p.get('side'), pin_xy=[x, y], body=body if body else None)
        if d is None:
            problems.append({'code': 'PIN_DIRECTION_MISSING', 'path': 'pinRot.%s' % pn,
                             'message': 'pin %s: library gave neither side nor a usable rotation; direction unknown' % pn})
        else:
            pinrot[pn] = d
    if not pins and not problems:
        problems.append({'code': 'GEOMETRY_INCOMPLETE', 'path': 'pins', 'message': 'symbol geometry has no pins'})
    local = {'pins': pins, 'body': body, 'pinRot': pinrot}
    if pinname:
        local['pinName'] = pinname
    probs = devicegeom.geometry_problems(local)
    # de-dup problems by (code, path)
    seen = set()
    out = []
    for p in problems + probs:
        k = (p.get('code'), p.get('path'))
        if k in seen:
            continue
        seen.add(k)
        out.append(p)
    return local, out


def _try_scratch(eda, ref, lcsc, allow_scratch, scratch_page, timeout=120):
    """Scratch-page fallback: open authorised blank page -> place -> read -> delete -> verify empty.
    Returns (local, problems, meta) where meta = {'method':'scratch','scratch':{...}}."""
    problems = []
    meta = {'method': 'scratch', 'scratch': {}}
    if not allow_scratch or not scratch_page:
        return None, [{'code': 'SCRATCH_NOT_AUTHORISED', 'path': 'scratch',
                       'message': 'library API gave no usable geometry; the scratch fallback needs BOTH --allow-scratch and --scratch-page <blank page uuid> (user-authorised blank page). Nothing was touched.'}], meta
    try:
        op = _invoke(eda, deviceprobe.js_scratch_open(scratch_page), 'scratch_open', timeout)
    except Exception as e:  # noqa: BLE001
        return None, [{'code': 'SCRATCH_OPEN_FAILED', 'path': 'scratch', 'message': str(e)[:200]}], meta
    meta['scratch']['open'] = {k: op.get(k) for k in ('ok', 'pageUuid', 'pageName', 'parts', 'partRefs')}
    if not op.get('ok') or str(op.get('pageUuid')) != str(scratch_page):
        return None, [{'code': 'SCRATCH_PAGE_MISMATCH', 'path': 'scratch',
                       'message': 'scratch page did not open as the authorised page (open=%r, expected=%r); refusing to place' % (op.get('pageUuid'), scratch_page)}], meta
    if int(op.get('parts', 0)) != 0:
        return None, [{'code': 'SCRATCH_PAGE_NOT_BLANK', 'path': 'scratch',
                       'message': 'authorised scratch page is not blank (%s parts: %s); refusing to place' % (op.get('parts'), op.get('partRefs'))}], meta
    # place at rot 0
    try:
        pl = _invoke(eda, deviceprobe.js_scratch_place(lcsc), 'scratch_place:' + lcsc, timeout)
    except Exception as e:  # noqa: BLE001
        return None, [{'code': 'SCRATCH_PLACE_FAILED', 'path': 'scratch', 'message': str(e)[:200]}], meta
    meta['scratch']['place'] = {k: pl.get(k) for k in ('ok', 'id', 'x', 'y', 'rot', 'reason')}
    if not pl.get('ok'):
        return None, [{'code': 'SCRATCH_PLACE_FAILED', 'path': 'scratch', 'message': str(pl.get('reason') or pl.get('errs'))[:200]}], meta
    ox, oy = pl.get('x'), pl.get('y')
    # read geometry
    try:
        rd = _invoke(eda, deviceprobe.js_scratch_read(), 'scratch_read', timeout)
    except Exception as e:  # noqa: BLE001
        rd = {'ok': False, 'errs': [str(e)[:200]]}
    meta['scratch']['read'] = {'ok': rd.get('ok'), 'pins': len(rd.get('pins') or []), 'bbox': rd.get('bbox')}
    # cleanup + verify (always, even if read failed)
    cl = None
    try:
        cl = _invoke(eda, deviceprobe.js_scratch_cleanup(), 'scratch_cleanup', timeout)
    except Exception as e:  # noqa: BLE001
        cl = {'ok': False, 'remaining': -1, 'errs': [str(e)[:200]]}
    vf = None
    try:
        vf = _invoke(eda, deviceprobe.js_scratch_verify(scratch_page), 'scratch_verify', timeout)
    except Exception as e:  # noqa: BLE001
        vf = {'ok': False, 'empty': False, 'parts': -1, 'errs': [str(e)[:200]]}
    meta['scratch']['cleanup'] = {k: cl.get(k) for k in ('ok', 'deleted', 'remaining')}
    meta['scratch']['verify'] = {k: vf.get(k) for k in ('ok', 'empty', 'parts', 'pageUuid')}
    if not cl.get('ok') or int(cl.get('remaining', 1)) != 0 or not vf.get('ok') or not vf.get('empty'):
        problems.append({'code': 'SCRATCH_CLEANUP_FAILED', 'path': 'scratch',
                         'message': 'scratch cleanup/residue check failed: cleanup=%s verify=%s' % (json.dumps(meta['scratch']['cleanup']), json.dumps(meta['scratch']['verify']))})
        return None, problems, meta
    if not rd.get('ok'):
        return None, problems + [{'code': 'SCRATCH_READ_FAILED', 'path': 'scratch', 'message': 'scratch readback failed: %s' % str(rd.get('errs'))[:160]}], meta
    pins_abs = {}
    for p in rd.get('pins') or []:
        pn = str(p.get('pinNumber') or '').strip()
        if pn and isinstance(p.get('x'), (int, float)) and isinstance(p.get('y'), (int, float)):
            pins_abs[pn] = [p['x'], p['y']]
    bbox = rd.get('bbox')
    if not pins_abs or not (isinstance(bbox, list) and len(bbox) == 4):
        return None, problems + [{'code': 'GEOMETRY_INCOMPLETE', 'path': 'scratch',
                                  'message': 'scratch readback incomplete: pins=%d bbox=%r' % (len(pins_abs), bbox)}], meta
    local = devicegeom.local_from_scratch(ox, oy, pins_abs, bbox)
    probs = devicegeom.geometry_problems(local)
    if probs:
        return None, problems + probs, meta
    return local, [], meta


def inspect_device(eda, ref, lcsc, x=0, y=0, rot=0, allow_scratch=False, scratch_page=None, method='auto'):
    """Inspect ONE device.  Returns a device result dict (ok True with geometry, or blocked)."""
    lcsc = (lcsc or '').strip()
    base = {'ref': ref, 'lcsc': lcsc, 'x': x, 'y': y, 'rot': rot, 'ok': False, 'method': None}
    if not lcsc:
        base.update({'blocked': _blocked(ref, lcsc, 'LCSC_MISSING', 'LCSC part number is missing: cannot inspect a device without LCSC (do not guess)')})
        return base
    if rot not in devicegeom.ROTS:
        base.update({'blocked': _blocked(ref, lcsc, 'ROT_INVALID', 'rot must be one of 0/90/180/270, got %r' % (rot,))})
        return base

    lib_reason = None
    lib_problems = []
    if method in ('auto', 'lib'):
        try:
            probe = _invoke(eda, deviceprobe.js_probe_device(lcsc), 'device_probe:' + lcsc)
        except Exception as e:  # noqa: BLE001
            probe = {'ok': False, 'reason': 'LIB_API_ERROR', 'errs': [str(e)[:160]]}
        if probe.get('ok'):
            local, probs = _local_from_lib(probe)
            if not probs:
                return _finish_device(base, probe, local, method_used='lib')
            lib_problems = probs
            lib_reason = 'GEOMETRY_INCOMPLETE'
        else:
            lib_reason = probe.get('reason') or 'LIB_API_ERROR'
            if lib_reason in ('LCSC_NOT_FOUND', 'DEVICE_NOT_UNIQUE', 'LCSC_MISSING'):
                code = lib_reason
                reason = {
                    'LCSC_NOT_FOUND': 'LCSC %s not found in the device library (getByLcscIds returned nothing)' % lcsc,
                    'DEVICE_NOT_UNIQUE': 'LCSC %s matches %s devices (%s); refusing to pick one' % (lcsc, probe.get('count'), probe.get('candidates')),
                    'LCSC_MISSING': 'LCSC part number is missing',
                }[code]
                base.update({'blocked': _blocked(ref, lcsc, code, reason, candidates=probe.get('candidates'))})
                return base
            if lib_reason == 'LIB_API_ERROR':
                lib_problems = [{'code': 'LIB_API_ERROR', 'path': 'lib', 'message': str(probe.get('errs'))[:200]}]
            elif lib_reason == 'SYMBOL_MISSING':
                lib_problems = [{'code': 'SYMBOL_MISSING', 'path': 'lib', 'message': 'device has no symbol association (association.symbol uuid/libraryUuid missing)'}]
            else:
                lib_problems = [{'code': 'LIB_GEOMETRY_UNAVAILABLE', 'path': 'lib',
                                 'message': 'read-only library geometry unavailable (%s): %s' % (lib_reason, str(probe.get('errs'))[:160])}]
    # ---- library API insufficient -> scratch fallback (only with explicit authorisation)
    if method == 'scratch' or (method == 'auto' and lib_reason is not None):
        local, probs, meta = _try_scratch(eda, ref, lcsc, allow_scratch, scratch_page)
        if local is not None and not probs:
            return _finish_device(base, {'name': '', 'libraryUuid': '', 'footprint': '', 'symbol': {}}, local, method_used='scratch', scratch_meta=meta.get('scratch'))
        # combine blocked info: prefer the specific scratch code if present
        code = None
        for p in probs:
            code = p.get('code')
            break
        if code is None:
            code = lib_problems[0]['code'] if lib_problems else 'GEOMETRY_INCOMPLETE'
        # if the only reason is "scratch not authorised", report the LIBRARY problem code (root cause)
        if lib_problems and code == 'SCRATCH_NOT_AUTHORISED':
            code = lib_problems[0]['code']
        msg = '; '.join('%s: %s' % (p.get('code'), p.get('message')) for p in probs)[:360]
        if lib_problems and method == 'auto':
            msg = 'lib API: ' + '; '.join('%s: %s' % (p.get('code'), p.get('message')) for p in lib_problems)[:180] + ' | scratch: ' + msg
        base.update({'blocked': _blocked(ref, lcsc, code, msg), 'libProblems': lib_problems, 'scratch': meta.get('scratch') if 'meta' in dir() else None})
        return base
    # method == 'lib' only
    code = lib_problems[0]['code'] if lib_problems else 'GEOMETRY_INCOMPLETE'
    base.update({'blocked': _blocked(ref, lcsc, code, '; '.join('%s: %s' % (p.get('code'), p.get('message')) for p in lib_problems)[:360]), 'libProblems': lib_problems})
    return base


def _finish_device(base, probe, local, method_used, scratch_meta=None):
    x, y, rot = base['x'], base['y'], base['rot']
    plan_geo = devicegeom.to_plan(local, x, y, rot)
    out = dict(base)
    out.update({
        'ok': True, 'method': method_used,
        'name': probe.get('name') or '',
        'libraryUuid': probe.get('libraryUuid') or '',
        'footprint': probe.get('footprint') or '',
        'symbol': probe.get('symbol') or {},
        'local': {'pins': local.get('pins'), 'body': local.get('body'), 'pinRot': local.get('pinRot')},
        'plan': {'x': x, 'y': y, 'rot': rot, 'pins': plan_geo['pins'], 'bodies': plan_geo['bodies'], 'pinRot': plan_geo['pinRot']},
    })
    if local.get('pinName'):
        out['local']['pinName'] = local['pinName']
    if scratch_meta:
        out['scratch'] = scratch_meta
    return out


def inspect_devices(eda, requests, allow_scratch=False, scratch_page=None, method='auto'):
    """requests: list of {ref, lcsc, x?, y?, rot?}.  Returns the geometry document."""
    devices = {}
    blocked = []
    for r in requests:
        ref = r.get('ref')
        res = inspect_device(eda, ref, r.get('lcsc'), r.get('x', 0), r.get('y', 0), r.get('rot', 0),
                             allow_scratch=allow_scratch, scratch_page=scratch_page, method=method)
        devices[ref] = res
        if not res.get('ok'):
            b = dict(res.get('blocked') or {})
            b.setdefault('ref', ref)
            b.setdefault('lcsc', (r.get('lcsc') or '').strip())
            blocked.append(b)
    methods = sorted(set(d['method'] for d in devices.values() if d.get('ok') and d.get('method')))
    return {'version': VERSION, 'tool': 'device_tool inspect', 'status': 'OK' if not blocked else 'BLOCKED',
            'method': methods[0] if len(methods) == 1 else ('mixed' if methods else None),
            'devices': devices, 'blocked': blocked}


# --------------------------------------------------------------------------- prepare (merge geometry -> plan)
def prepare_plan(plan, geom, geom_path=None):
    """Merge geometry document into a plan copy; recompute planHash; auto place/route batches.

    Returns (new_plan or None, report).  If any device is BLOCKED / missing / lcsc mismatch the
    geometry is NOT merged (fail-closed; no guessed values) and new_plan is None.
    """
    newp = copy.deepcopy(plan)
    report = {'version': VERSION, 'tool': 'device_tool prepare', 'ok': False, 'merged': [], 'blocked': [],
              'planHashBefore': (plan.get('meta') or {}).get('planHash'), 'planHashAfter': None,
              'validation': {'issueCount': None, 'issues': []}, 'note': ''}
    gdev = (geom or {}).get('devices') or {}
    parts = newp.get('parts') or []
    pins = dict(newp.get('pins') or {})
    bodies = dict(newp.get('bodies') or {})
    pinrot = dict(newp.get('pinRot') or {})
    for p in parts:
        ref = p.get('ref'); lcsc = (p.get('lcsc') or '').strip()
        g = gdev.get(ref)
        if not g:
            report['blocked'].append(_blocked(ref, lcsc, 'GEOMETRY_MISSING_FOR_REF', 'geometry document has no entry for %r' % ref))
            continue
        if not g.get('ok'):
            b = dict(g.get('blocked') or {})
            b.setdefault('ref', ref)
            b.setdefault('lcsc', lcsc)
            report['blocked'].append(b)
            continue
        if (g.get('lcsc') or '').strip() != lcsc:
            report['blocked'].append(_blocked(ref, lcsc, 'LCSC_MISMATCH',
                                               'geometry was inspected for lcsc %r but plan part %s says %r' % (g.get('lcsc'), ref, lcsc)))
            continue
        loc = g.get('local') or {}
        probs = devicegeom.geometry_problems(loc)
        if probs:
            report['blocked'].append(_blocked(ref, lcsc, probs[0]['code'], 'geometry incomplete: ' + '; '.join(p2['message'] for p2 in probs)[:300]))
            continue
        try:
            pg = devicegeom.to_plan(loc, p.get('x', 0), p.get('y', 0), p.get('rot', 0))
        except Exception as e:  # noqa: BLE001
            report['blocked'].append(_blocked(ref, lcsc, 'ROT_INVALID', str(e)[:160]))
            continue
        pins[ref] = pg['pins']
        if pg.get('bodies'):
            bodies[ref] = pg['bodies']
        for pn, d in (pg.get('pinRot') or {}).items():
            pinrot['%s.%s' % (ref, pn)] = d
        report['merged'].append(ref)
    if report['blocked']:
        report['note'] = 'BLOCKED: geometry not merged (no guessed values); fix the blocked entries and re-inspect.'
        return None, report
    # only keep pinRot entries for existing pins
    pinrot = {k: v for k, v in pinrot.items() if k.split('.', 1)[1] in (pins.get(k.split('.', 1)[0]) or {})}
    newp['pins'] = pins
    newp['bodies'] = bodies
    newp['pinRot'] = pinrot
    # ---- auto batches: place (by block) / route (by item `batch` field or 'ALL')
    batches = newp.get('batches') if isinstance(newp.get('batches'), dict) else {}
    if not batches.get('place'):
        order = []
        byblock = {}
        for p in parts:
            b = p.get('block') or 'ALL'
            if b not in byblock:
                byblock[b] = []
                order.append(b)
            byblock[b].append(p.get('ref'))
        batches['place'] = [{'name': b, 'refs': byblock[b]} for b in order]
        report['autoPlaceBatches'] = len(batches['place'])
    if not batches.get('route') and (newp.get('wires') or newp.get('flags') or newp.get('labels')):
        names = []
        rb = {}
        for kind in ('wires', 'flags', 'labels'):
            for i, it in enumerate(newp.get(kind) or []):
                nm = (it.get('batch') if isinstance(it, dict) else None) or 'ALL'
                if nm not in rb:
                    rb[nm] = {'name': nm, 'wires': [], 'flags': [], 'labels': []}
                    names.append(nm)
                rb[nm][kind].append(i)
        batches['route'] = [rb[n] for n in names]
        report['autoRouteBatches'] = len(batches['route'])
    newp['batches'] = batches
    # ---- meta / hash
    meta = newp.get('meta') if isinstance(newp.get('meta'), dict) else {}
    meta['schema'] = 'schematic-plan/1'
    meta['board'] = newp.get('board') or meta.get('board') or 'plan'
    meta['planHash'] = plancheck.plan_hash(newp)
    newp['meta'] = meta
    report['planHashAfter'] = meta['planHash']
    issues, _stats = plancheck.validate_plan(newp)
    report['validation'] = {'issueCount': len(issues), 'issues': issues[:30]}
    report['ok'] = True
    report['note'] = ('geometry merged (%d devices), planHash recomputed' % len(report['merged'])) + \
                     ('; %d validation issue(s) remain — fix them before run_eda' % len(issues) if issues else '; plan validates clean')
    return newp, report


# --------------------------------------------------------------------------- CLI
def _requests_from_args(a):
    if a.parts:
        data = _load(a.parts)
        if isinstance(data, dict) and 'parts' in data:
            data = data['parts']
        return [{'ref': str(p.get('ref')), 'lcsc': str(p.get('lcsc') or ''), 'x': p.get('x', 0), 'y': p.get('y', 0), 'rot': p.get('rot', 0)} for p in data]
    return [{'ref': a.ref, 'lcsc': a.lcsc or '', 'x': a.x, 'y': a.y, 'rot': a.rot}]


def _make_eda(a):
    from lib.eda import Eda, EdaError
    cfg = _load(os.path.join(HERE, 'config.json'))
    cli = a.cli or os.environ.get('LCEDA_CLI') or cfg.get('cli') or ''
    sess = a.session or os.environ.get('LCEDA_SESSION') or cfg.get('sessionId') or None
    if not cli:
        print(json.dumps({'ok': False, 'error': {'code': 'EDA_CLI_MISSING', 'message': 'pass --cli <lceda-pro.exe> or set LCEDA_CLI'}}, ensure_ascii=False))
        sys.exit(2)
    try:
        e = Eda(cli, sess, 180)
        e.resolve_session()
        return e
    except EdaError as ex:
        print(json.dumps({'ok': False, 'error': {'code': 'EDA_UNAVAILABLE', 'message': str(ex)[:300]}}, ensure_ascii=False))
        sys.exit(2)


def cmd_inspect(a):
    reqs = _requests_from_args(a)
    if not reqs or any(not r.get('ref') for r in reqs):
        print(json.dumps({'ok': False, 'error': {'code': 'CLI_USAGE', 'message': 'inspect needs --ref <R1> --lcsc <Cxxxx> (or --parts parts.json)'}}, ensure_ascii=False))
        return 2
    if all(not (r.get('lcsc') or '').strip() for r in reqs):
        # BLOCKED without needing an EDA session: missing LCSC can never be inspected (do not guess)
        res = {'version': VERSION, 'tool': 'device_tool inspect', 'status': 'BLOCKED', 'method': None, 'devices': {},
               'blocked': [_blocked(r['ref'], '', 'LCSC_MISSING', 'LCSC part number is missing: cannot inspect a device without LCSC (do not guess)') for r in reqs]}
        if a.out:
            _save(a.out, res)
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 1
    eda = _make_eda(a)
    res = inspect_devices(eda, reqs, allow_scratch=a.allow_scratch, scratch_page=a.scratch_page, method=a.method)
    if a.out:
        _save(a.out, res)
        print('geometry -> %s' % a.out)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res['blocked']:
        print('\nBLOCKED (%d): %s' % (len(res['blocked']), '; '.join('%s %s: %s' % (b.get('ref'), b.get('code'), b.get('reason')) for b in res['blocked']))[:600])
        return 1
    return 0


def cmd_prepare(a):
    plan = _load(a.plan)
    geom = _load(a.geometry)
    newp, rep = prepare_plan(plan, geom)
    out = a.out or a.plan
    if newp is None:
        if a.report:
            _save(a.report, rep)
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        print('\nBLOCKED: geometry not merged; plan not written. %s' % '; '.join('%s %s' % (b.get('ref'), b.get('code')) for b in rep['blocked'])[:300])
        return 1
    _save(out, newp)
    if a.report:
        _save(a.report, rep)
    print(json.dumps({k: rep[k] for k in ('ok', 'merged', 'planHashBefore', 'planHashAfter', 'validation', 'note')}, ensure_ascii=False, indent=1)[:3000])
    print('plan -> %s' % out)
    if rep['validation']['issueCount']:
        print('\n%d validation issue(s) remain — run: python plan_tool.py validate --plan %s' % (rep['validation']['issueCount'], out))
    return 0


# --------------------------------------------------------------------------- LCSC pre-check (真实料号预检)
import re as _re

LCSC_RE = _re.compile(r'^C\d+$')


def _lcsc_reason(r):
    c = r.get('code')
    if c == 'LCSC_MISSING':
        return 'LCSC part number is missing'
    if c == 'LCSC_FORMAT_INVALID':
        return 'LCSC number %r does not look like C<digits> (e.g. C25804)' % (r.get('lcsc'),)
    if c == 'LCSC_NOT_FOUND':
        return 'LCSC %s not found in the device library (getByLcscIds returned nothing)' % (r.get('lcsc'),)
    if c == 'DEVICE_NOT_UNIQUE':
        return 'LCSC %s matches %s devices (%s); refusing to pick one' % (r.get('lcsc'), r.get('count'), r.get('candidates'))
    if c == 'LIB_API_ERROR':
        return 'device library API error while checking %s: %s' % (r.get('lcsc'), r.get('err'))
    return 'LCSC check failed: %s' % (c,)


def check_lcscs(eda, lcscs, timeout=90):
    """Read-only pre-check of real LCSC part numbers (no page touched).

    Returns {'version','tool':'device_tool check-lcsc','status':'OK'|'BLOCKED','results':{lcsc:{...}},'blocked':[...]}.
    LCSC format = C<digits>.  LCSC_MISSING / LCSC_FORMAT_INVALID are decided without EDA.
    """
    results = {}
    blocked = []
    seen = []
    for lcsc in lcscs:
        lcsc = (lcsc or '').strip()
        if lcsc in seen:
            continue
        seen.append(lcsc)
        if not lcsc:
            r = {'lcsc': '', 'exists': False, 'unique': False, 'count': 0, 'code': 'LCSC_MISSING'}
        elif not LCSC_RE.match(lcsc):
            r = {'lcsc': lcsc, 'exists': False, 'unique': False, 'count': 0, 'code': 'LCSC_FORMAT_INVALID'}
        else:
            try:
                v = _invoke(eda, deviceprobe.js_check_lcsc(lcsc), 'lcsc_check:' + lcsc, timeout)
                r = dict(v)
            except Exception as e:  # noqa: BLE001
                r = {'lcsc': lcsc, 'exists': False, 'unique': False, 'count': 0, 'code': 'LIB_API_ERROR', 'err': str(e)[:160]}
            r.setdefault('lcsc', lcsc)
            r['exists'] = bool(r.get('exists'))
            r['unique'] = bool(r.get('unique'))
            r['count'] = int(r.get('count') or 0)
        results[lcsc] = r
        if r.get('code') != 'OK':
            blocked.append({'lcsc': lcsc, 'code': r.get('code'), 'reason': _lcsc_reason(r)})
    return {'version': VERSION, 'tool': 'device_tool check-lcsc', 'status': 'OK' if not blocked else 'BLOCKED',
            'results': results, 'blocked': blocked}


# --------------------------------------------------------------------------- device spec (核心器件说明书)
SPEC_SCHEMA = 'device-spec/1'
SPEC_REQUIRED = ['ref', 'lcsc', 'name', 'manufacturer', 'datasheetUrl', 'role', 'keyParams', 'pinFunctions',
                 'selectionRationale', 'verified']
SPEC_TODO = [
    'Fill for every part: name, manufacturer, datasheetUrl (real URL you actually read), role, keyParams (name/value/unit/source), pinFunctions (every pin -> function), selectionRationale.',
    'keyParams: each {name, value, unit?, source} — source must say where the number came from (datasheet section/page).',
    'If you could NOT verify something: set verified=false AND add blocked:[{id, reason}] — never guess.',
    'Run: python device_tool.py spec-check --spec <file> --plan <plan.json>   (then copy spec.blocked ids into plan.blocked so the gate reports PASS_WITH_BLOCKED)',
]


def spec_init(plan):
    """Template device-spec for a plan (to be filled by the LLM from datasheets)."""
    devs = []
    for p in plan.get('parts') or []:
        ref = p.get('ref')
        pins = (plan.get('pins') or {}).get(ref) or {}
        devs.append({'ref': ref, 'lcsc': (p.get('lcsc') or '').strip(), 'name': '', 'manufacturer': '',
                     'datasheetUrl': '', 'role': '', 'keyParams': [],
                     'pinFunctions': {str(pn): '' for pn in pins},
                     'selectionRationale': '', 'verified': False, 'blocked': []})
    return {'schema': SPEC_SCHEMA, 'board': plan.get('board') or '', 'generatedAt': '', 'devices': devs, '_todo': SPEC_TODO}


def _blocked_ids(items):
    out = []
    for b in items or []:
        if isinstance(b, dict):
            if b.get('id'):
                out.append(str(b['id']))
        elif b:
            out.append(str(b))
    return out


def spec_check(spec, plan=None):
    """Validate a device-spec document (schema + completeness + optional cross-check with the plan).
    Returns (report, issues).  report['status'] = 'OK' | 'BLOCKED' | 'INVALID'.
    BLOCKED = spec is valid but has declared blocked entries (or verified=false with blocked) — not an error.
    """
    issues = []

    def add(code, path, msg, fix=''):
        issues.append({'code': code, 'path': path, 'message': str(msg)[:300], 'fix': str(fix)[:240]})

    blocked = []
    if not isinstance(spec, dict):
        add('SPEC_ROOT_TYPE', '$', 'device spec must be a JSON object')
        return {'version': VERSION, 'tool': 'device_tool spec-check', 'status': 'INVALID', 'issueCount': 1, 'issues': issues, 'blocked': []}, issues
    if spec.get('schema') != SPEC_SCHEMA:
        add('SPEC_SCHEMA', 'schema', 'schema must be %r, got %r' % (SPEC_SCHEMA, spec.get('schema')), 'Set "schema": "device-spec/1"')
    if not isinstance(spec.get('board'), str) or not spec.get('board'):
        add('SPEC_BOARD', 'board', 'board must be a non-empty string')
    devs = spec.get('devices')
    if not isinstance(devs, list) or not devs:
        add('SPEC_DEVICES', 'devices', 'devices must be a non-empty list')
        devs = []
    seen = {}
    for i, d in enumerate(devs):
        p = 'devices[%d]' % i
        if not isinstance(d, dict):
            add('SPEC_DEVICE_TYPE', p, 'device entry must be an object')
            continue
        for k in SPEC_REQUIRED:
            if k not in d:
                add('SPEC_MISSING_FIELD', p + '.' + k, 'missing required field %r' % k, 'Add "%s" (see device_spec.schema.json)' % k)
        ref = d.get('ref')
        if not isinstance(ref, str) or not ref:
            add('SPEC_REF', p + '.ref', 'ref must be a non-empty string')
        elif ref in seen:
            add('SPEC_REF_DUPLICATE', p + '.ref', 'duplicate ref %r (already devices[%d])' % (ref, seen[ref]))
        else:
            seen[ref] = i
        lcsc = d.get('lcsc')
        if not isinstance(lcsc, str) or not LCSC_RE.match(lcsc or ''):
            add('SPEC_LCSC_FORMAT', p + '.lcsc', 'lcsc must look like C<digits>, got %r' % (lcsc,), 'Use the real LCSC part number')
        for k in ('name', 'manufacturer', 'role', 'selectionRationale'):
            if not isinstance(d.get(k), str) or not (d.get(k) or '').strip():
                add('SPEC_FIELD_EMPTY', p + '.' + k, '%s must be a non-empty string' % k, 'Fill from the datasheet / selection notes')
        url = d.get('datasheetUrl')
        if not isinstance(url, str) or not _re.match(r'^https?://', url or ''):
            add('SPEC_DATASHEET_URL', p + '.datasheetUrl', 'datasheetUrl must be an http(s) URL you actually read, got %r' % (url,), 'Put the real datasheet URL')
        kp = d.get('keyParams')
        if not isinstance(kp, list) or not kp:
            add('SPEC_KEYPARAMS', p + '.keyParams', 'keyParams must be a non-empty list of {name,value,source}', 'At least one key parameter with its source')
        else:
            for j, q in enumerate(kp):
                qp = '%s.keyParams[%d]' % (p, j)
                if not isinstance(q, dict):
                    add('SPEC_KEYPARAM_TYPE', qp, 'keyParam must be an object {name,value,unit?,source}')
                    continue
                if not q.get('name'):
                    add('SPEC_KEYPARAM_NAME', qp + '.name', 'keyParam.name missing')
                if q.get('value') in (None, ''):
                    add('SPEC_KEYPARAM_VALUE', qp + '.value', 'keyParam.value missing for %r' % (q.get('name'),))
                if not q.get('source'):
                    add('SPEC_KEYPARAM_SOURCE', qp + '.source', 'keyParam.source missing for %r (where did this number come from?)' % (q.get('name'),), 'Cite datasheet section/page')
        pf = d.get('pinFunctions')
        if not isinstance(pf, dict) or not pf:
            add('SPEC_PINFUNCTIONS', p + '.pinFunctions', 'pinFunctions must map every pin -> function')
        elif plan is not None and ref in (plan.get('pins') or {}):
            planpins = plan['pins'][ref]
            for pn in planpins:
                if pn not in pf or not str(pf.get(pn) or '').strip():
                    add('SPEC_PIN_FUNCTION_MISSING', '%s.pinFunctions.%s' % (p, pn), 'pin %s.%s has no function in the spec' % (ref, pn), 'Add pinFunctions["%s"]' % pn)
            for pn in pf:
                if pn not in planpins:
                    add('SPEC_PIN_UNKNOWN', '%s.pinFunctions.%s' % (p, pn), 'pinFunctions names %r which is not a pin of %s in the plan' % (pn, ref))
        ver = d.get('verified')
        if ver is not True:
            if not _blocked_ids(d.get('blocked')):
                add('SPEC_UNVERIFIED_NO_BLOCKED', p + '.verified', 'verified is not true but no blocked[] entry explains what is unverified', 'Set verified=true, or add blocked:[{id,reason}]')
            for b in d.get('blocked') or []:
                if isinstance(b, dict):
                    if not b.get('id') or not b.get('reason'):
                        add('SPEC_BLOCKED_FIELD', p + '.blocked', 'blocked entry needs id and reason')
                    blocked.append({'id': str(b.get('id')), 'reason': str(b.get('reason')), 'ref': ref, 'lcsc': lcsc})
                else:
                    blocked.append({'id': str(b), 'reason': '', 'ref': ref, 'lcsc': lcsc})
        for b in d.get('blocked') or []:
            if isinstance(b, dict) and b.get('id') and b.get('reason') is None:
                pass
    for b in spec.get('blocked') or []:
        if isinstance(b, dict):
            if not b.get('id') or not b.get('reason'):
                add('SPEC_BLOCKED_FIELD', 'blocked', 'blocked entry needs id and reason')
            blocked.append({'id': str(b.get('id')), 'reason': str(b.get('reason'))})
        else:
            blocked.append({'id': str(b), 'reason': ''})
    # cross-check with the plan
    if plan is not None:
        parts = plan.get('parts') or []
        pref = {p.get('ref'): (p.get('lcsc') or '').strip() for p in parts}
        for ref, i in seen.items():
            if ref not in pref:
                add('SPEC_REF_UNKNOWN', 'devices[%d].ref' % i, 'spec device ref %r is not a part in the plan' % ref)
            elif pref[ref] != (devs[i].get('lcsc') or '').strip():
                add('SPEC_LCSC_MISMATCH', 'devices[%d].lcsc' % i, 'spec lcsc %r != plan part %s lcsc %r' % (devs[i].get('lcsc'), ref, pref[ref]))
        for ref in pref:
            if ref not in seen:
                add('SPEC_MISSING_REF', 'devices', 'plan part %r has no device-spec entry' % ref, 'Add a device entry for %s' % ref)
        plan_blocked = set(_blocked_ids(plan.get('blocked') or []))
        for b in blocked:
            if b['id'] not in plan_blocked:
                add('SPEC_BLOCKED_NOT_IN_PLAN', 'blocked', 'spec blocked id %r is not in plan.blocked' % b['id'], 'Add {"id":"%s","reason":"..."} to plan.blocked so the gate reports PASS_WITH_BLOCKED' % b['id'])
    _seen_b = {}
    for b in blocked:
        _seen_b.setdefault(b['id'], b)
    blocked = list(_seen_b.values())
    status = 'INVALID' if issues else ('BLOCKED' if blocked else 'OK')
    rep = {'version': VERSION, 'tool': 'device_tool spec-check', 'status': status, 'issueCount': len(issues),
           'issues': issues, 'blocked': blocked, 'covered': sorted(seen), 'deviceCount': len(devs)}
    return rep, issues


# --------------------------------------------------------------------------- CLI: check-lcsc / spec-check / spec-init
def cmd_check_lcsc(a):
    lcscs = list(a.lcsc or [])
    if a.parts:
        data = _load(a.parts)
        if isinstance(data, dict) and 'parts' in data:
            data = data['parts']
        lcscs += [str(p.get('lcsc') or '') for p in data]
    if not lcscs:
        print(json.dumps({'ok': False, 'error': {'code': 'CLI_USAGE', 'message': 'check-lcsc needs --lcsc Cxxxx (repeatable) or --parts parts.json'}}, ensure_ascii=False))
        return 2
    eda = None
    if any(LCSC_RE.match((x or '').strip()) for x in lcscs):
        eda = _make_eda(a)
    res = check_lcscs(eda, lcscs)
    if a.out:
        _save(a.out, res)
        print('report -> %s' % a.out)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res['blocked']:
        print('\nBLOCKED (%d): %s' % (len(res['blocked']), '; '.join('%s %s' % (b.get('lcsc'), b.get('code')) for b in res['blocked']))[:500])
        return 1
    return 0


def cmd_spec_init(a):
    plan = _load(a.plan)
    spec = spec_init(plan)
    out = a.out
    _save(out, spec)
    print('device-spec template -> %s' % out)
    print('Next: fill it from datasheets (see _todo), then: python device_tool.py spec-check --spec "%s" --plan "%s"' % (out, a.plan))
    return 0


def cmd_spec_check(a):
    spec = _load(a.spec)
    plan = _load(a.plan) if a.plan else None
    rep, issues = spec_check(spec, plan)
    if a.out:
        _save(a.out, rep)
        print('report -> %s' % a.out)
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:4000])
    if issues:
        print('\nINVALID (%d issue(s)):' % len(issues))
        for it in issues[:20]:
            print('  %-28s %-30s %s' % (it['code'], it['path'], it['message'][:120]))
        return 1
    print('\nspec-check: %s  (devices=%d, blocked=%d)' % (rep['status'], rep['deviceCount'], len(rep['blocked'])))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='device_tool v%s — check-lcsc / inspect / prepare / spec-init / spec-check' % VERSION)
    sub = ap.add_subparsers(dest='cmd', required=True)
    pi = sub.add_parser('inspect', help='inspect device(s): existence/name/libraryUuid/footprint + rot-0 pins/body/pinRot')
    pi.add_argument('--ref', default=None); pi.add_argument('--lcsc', default=None)
    pi.add_argument('--x', type=float, default=0); pi.add_argument('--y', type=float, default=0); pi.add_argument('--rot', type=int, default=0)
    pi.add_argument('--parts', default=None, help='JSON list [{ref,lcsc,x,y,rot}] (inspect several)')
    pi.add_argument('--out', default=None, help='write geometry JSON here (for prepare)')
    pi.add_argument('--method', choices=['auto', 'lib', 'scratch'], default='auto')
    pi.add_argument('--allow-scratch', action='store_true', help='allow the scratch-page fallback (needs --scratch-page)')
    pi.add_argument('--scratch-page', default=None, help='UUID of a user-authorised BLANK scratch page')
    pi.add_argument('--session', default=None); pi.add_argument('--cli', default=None)
    pi.set_defaults(fn=cmd_inspect)
    pp = sub.add_parser('prepare', help='merge inspected geometry into a plan (pins/bodies/pinRot), auto batches, recompute hash')
    pp.add_argument('--plan', required=True); pp.add_argument('--geometry', required=True)
    pp.add_argument('--out', default=None, help='output plan path (default: write back to --plan)')
    pp.add_argument('--report', default=None, help='write the prepare report JSON here')
    pp.set_defaults(fn=cmd_prepare)
    pc = sub.add_parser('check-lcsc', help='read-only pre-check of real LCSC part numbers (exists? unique? name/libraryUuid/footprint)')
    pc.add_argument('--lcsc', action='append', default=None); pc.add_argument('--parts', default=None)
    pc.add_argument('--out', default=None); pc.add_argument('--session', default=None); pc.add_argument('--cli', default=None)
    pc.set_defaults(fn=cmd_check_lcsc)
    ps = sub.add_parser('spec-init', help='device-spec template from a plan (fill from datasheets)')
    ps.add_argument('--plan', required=True); ps.add_argument('--out', required=True); ps.set_defaults(fn=cmd_spec_init)
    ps = sub.add_parser('spec-check', help='validate a device-spec (schema + completeness + optional plan cross-check)')
    ps.add_argument('--spec', required=True); ps.add_argument('--plan', default=None); ps.add_argument('--out', default=None)
    ps.set_defaults(fn=cmd_spec_check)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == '__main__':
    sys.exit(main())
