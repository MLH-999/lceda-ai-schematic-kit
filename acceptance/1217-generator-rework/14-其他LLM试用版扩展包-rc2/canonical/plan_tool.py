#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plan_tool.py — create / validate / hash a schematic plan (v3.1.0-rc2).

  python plan_tool.py init --board <name> --out <plan.json> [--example]
  python plan_tool.py validate --plan <plan.json> [--json]
  python plan_tool.py hash --plan <plan.json> [--write]

Exit codes: validate 0 = valid, 1 = issues; init/hash 0 = ok, 1 = error.
`validate` prints every issue as: CODE  field.path  message  | fix: ...
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import plancheck  # noqa: E402


def _load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def _write(p, plan):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
        f.write('\n')


def cmd_init(a):
    out = os.path.abspath(a.out)
    if os.path.exists(out) and not a.force:
        print('refusing to overwrite existing file: %s (use --force)' % out, file=sys.stderr)
        return 1
    if a.example:
        ex = _load(os.path.join(HERE, 'plan.example.json'))
        ex['board'] = a.board
        ex['boardName'] = a.board
        ex['title'] = 'minimal example for board ' + a.board
        ex['meta']['board'] = a.board
        ex['meta']['source'] = os.path.basename(out)
        ex['meta']['planHash'] = plancheck.plan_hash(ex)
        _write(out, ex)
        print('wrote example plan: %s' % out)
        print('NOTE: projectUuid/pageUuid are PLACEHOLDERS (00000000-...). Replace them with the real UUIDs of your authorised blank page and run `plan_tool.py hash --plan <file> --write`.')
        return 0
    tpl = {
        'schema': 'schematic-plan/1',
        'board': a.board,
        'title': 'TODO: short title of this circuit',
        'projectUuid': '',
        'boardName': a.board,
        'schematicName': '',
        'pageName': '',
        'pageUuid': '',
        'blocks': [],
        'parts': [],
        'wires': [],
        'flags': [],
        'labels': [],
        'targetNetlist': {},
        'nc': [],
        'pins': {},
        'bodies': {},
        'pinRot': {},
        'batches': {'place': [], 'route': []},
        'blocked': [],
        'meta': {'schema': 'schematic-plan/1', 'board': a.board, 'planHash': '', 'generatedAt': '', 'checker': 'plan_tool/3.1.0-rc2', 'source': os.path.basename(out)},
        '_todo': [
            'Fill projectUuid / schematicName / pageName / pageUuid from the authorised blank page (eda.dmt_Project.getCurrentProjectInfo(), eda.dmt_Schematic.getCurrentSchematicPageInfo()).',
            'Add parts (ref, lcsc, value, x, y, rot, block), blocks (id, refs, purpose), pins (ref -> {pin: [x,y]}), bodies (ref -> [x0,y0,x1,y1]), pinRot (REF.PIN -> 0|90|180|270).',
            'Declare targetNetlist for EVERY pin ("" = no-connect), list those pins in nc, then add wires/flags/labels and put every index into batches.route[].{wires,flags,labels}; every part into batches.place[].refs.',
            'If selection / datasheet data is missing, add {"id":"...","reason":"..."} to blocked — never guess.',
            'Run: python plan_tool.py validate --plan <file>   (fix every issue, then re-run until 0 issues)',
            'Run: python plan_tool.py hash --plan <file> --write   (or validate will tell you meta.planHash is stale)',
            'Only then ask the user to confirm the blank page + clearing permission; execute: python run_eda.py --plan <file> --session <id> --out <out> --fresh --allow-clear',
        ],
    }
    _write(out, tpl)
    print('wrote plan template: %s' % out)
    print('Next: fill it (see _todo), then: python plan_tool.py validate --plan "%s"' % out)
    return 0


def cmd_validate(a):
    try:
        plan = _load(a.plan)
    except Exception as e:
        print(json.dumps({'ok': False, 'error': {'code': 'PLAN_UNREADABLE', 'message': str(e)[:200]}}, ensure_ascii=False))
        return 1
    issues, stats = plancheck.validate_plan(plan)
    if a.json:
        print(json.dumps({'ok': not issues, 'plan': a.plan, 'planHash': plancheck.plan_hash(plan) if isinstance(plan, dict) else None,
                          'stats': stats, 'issueCount': len(issues), 'issues': issues}, ensure_ascii=False, indent=1))
    else:
        print('plan: %s' % a.plan)
        if isinstance(plan, dict):
            print('board=%r title=%r stats=%s' % (plan.get('board'), plan.get('title'), json.dumps(stats, ensure_ascii=False)))
        if not issues:
            print('VALID: 0 issues. planHash=%s' % plancheck.plan_hash(plan))
            if plan.get('blocked'):
                print('BLOCKED declared (%d): %s' % (len(plan['blocked']), ', '.join((b.get('id') if isinstance(b, dict) else str(b)) for b in plan['blocked'])))
        else:
            print('INVALID: %d issue(s):' % len(issues))
            for it in issues:
                print('%-30s %-32s %s' % (it['code'], it['path'], it['message']))
                if it.get('fix'):
                    print('%-30s %-32s fix: %s' % ('', '', it['fix']))
            print('---- %d issue(s): fix the fields above and re-run `plan_tool.py validate`' % len(issues))
    return 0 if not issues else 1


def cmd_hash(a):
    plan = _load(a.plan)
    h = plancheck.plan_hash(plan)
    meta = plan.get('meta') if isinstance(plan.get('meta'), dict) else {}
    old = meta.get('planHash')
    if a.write:
        plan.setdefault('meta', {})['planHash'] = h
        _write(a.plan, plan)
        print('planHash written: %s (was %s)' % (h, old))
    else:
        print(h)
        if old and old != h:
            print('WARNING: meta.planHash is stale (%s); run with --write' % old, file=sys.stderr)
    return 0


def cmd_inspect_devices(a):
    """plan_tool inspect-devices --plan <plan.json> --out geom.json : inspect every part's device geometry."""
    import device_tool
    plan = _load(a.plan)
    parts = plan.get('parts') or []
    if not parts:
        print(json.dumps({'ok': False, 'error': {'code': 'CLI_USAGE', 'message': 'plan has no parts to inspect'}}, ensure_ascii=False))
        return 2
    reqs = [{'ref': str(p.get('ref')), 'lcsc': str(p.get('lcsc') or ''), 'x': p.get('x', 0), 'y': p.get('y', 0), 'rot': p.get('rot', 0)} for p in parts]
    eda = device_tool._make_eda(a)
    res = device_tool.inspect_devices(eda, reqs, allow_scratch=a.allow_scratch, scratch_page=a.scratch_page, method=a.method)
    res['plan'] = os.path.abspath(a.plan)
    if a.out:
        device_tool._save(a.out, res)
        print('geometry -> %s' % a.out)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res['blocked']:
        print('\nBLOCKED (%d): %s' % (len(res['blocked']), '; '.join('%s %s: %s' % (b.get('ref'), b.get('code'), b.get('reason')) for b in res['blocked']))[:700])
        return 1
    return 0


def cmd_prepare(a):
    """plan_tool prepare --plan <plan.json> --geometry <geom.json> [--out plan.json] : merge geometry + recompute hash."""
    import device_tool
    plan = _load(a.plan)
    geom = _load(a.geometry)
    newp, rep = device_tool.prepare_plan(plan, geom)
    out = a.out or a.plan
    if newp is None:
        if a.report:
            device_tool._save(a.report, rep)
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        print('\nBLOCKED: geometry not merged; plan not written.')
        return 1
    device_tool._save(out, newp)
    if a.report:
        device_tool._save(a.report, rep)
    print(json.dumps({k: rep[k] for k in ('ok', 'merged', 'planHashBefore', 'planHashAfter', 'validation', 'note')}, ensure_ascii=False, indent=1)[:3000])
    print('plan -> %s' % out)
    return 0


def cmd_check_parts(a):
    """plan_tool check-parts --plan <plan.json> [--out report.json] : real LCSC pre-check for every part."""
    import device_tool
    plan = _load(a.plan)
    parts = plan.get('parts') or []
    lcscs = [(p.get('lcsc') or '') for p in parts]
    eda = None
    if any(device_tool.LCSC_RE.match((x or '').strip()) for x in lcscs):
        eda = device_tool._make_eda(a)
    res = device_tool.check_lcscs(eda, lcscs)
    byref = {p.get('ref'): (p.get('lcsc') or '').strip() for p in parts}
    blocked_by_ref = []
    for b in res['blocked']:
        refs = [r for r, l in byref.items() if l == b.get('lcsc')]
        for r in refs or [None]:
            e = dict(b)
            e['ref'] = r
            blocked_by_ref.append(e)
    res['byRef'] = byref
    res['blocked'] = blocked_by_ref
    res['status'] = 'OK' if not blocked_by_ref else 'BLOCKED'
    res['tool'] = 'plan_tool check-parts'
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
            f.write('\n')
        print('report -> %s' % a.out)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if blocked_by_ref:
        print('\nBLOCKED (%d): %s' % (len(blocked_by_ref), '; '.join('%s %s %s' % (b.get('ref'), b.get('lcsc'), b.get('code')) for b in blocked_by_ref))[:500])
        return 1
    return 0


def build_pcb_intent(plan):
    """Export peripheral attribution (外围归属) + layout intent (布局意图) for a PCB sandbox (pcb-intent/1)."""
    import datetime
    li = plan.get('layoutIntent') if isinstance(plan.get('layoutIntent'), dict) else {}
    lg = li.get('groups') or {}
    lp = li.get('parts') or {}
    groups = []
    for b in plan.get('blocks') or []:
        bid = b.get('id')
        g = lg.get(bid) or {}
        groups.append({'block': bid, 'refs': list(b.get('refs') or []), 'purpose': b.get('purpose', ''),
                       'role': g.get('role') or b.get('purpose', ''), 'placement': g.get('placement', ''),
                       'priority': g.get('priority', 'medium'), 'notes': g.get('notes', '')})
    parts = []
    for p in plan.get('parts') or []:
        ref = p.get('ref')
        pl = lp.get(ref) or {}
        pins = (plan.get('pins') or {}).get(ref) or {}
        nets = {str(pn): (plan.get('targetNetlist') or {}).get('%s.%s' % (ref, pn), '') for pn in pins}
        parts.append({'ref': ref, 'lcsc': p.get('lcsc'), 'value': p.get('value'), 'x': p.get('x'), 'y': p.get('y'), 'rot': p.get('rot'),
                      'block': p.get('block'), 'nets': nets,
                      'layout': {'near': list(pl.get('near') or []), 'priority': pl.get('priority', 'medium'), 'notes': pl.get('notes', '')}})
    return {'schema': 'pcb-intent/1', 'board': plan.get('board'), 'title': plan.get('title'),
            'projectUuid': plan.get('projectUuid'), 'pageUuid': plan.get('pageUuid'),
            'sourcePlanHash': (plan.get('meta') or {}).get('planHash'),
            'generatedAt': datetime.datetime.now().isoformat(timespec='seconds'),
            'groups': groups, 'parts': parts, 'constraints': list(li.get('constraints') or [])}


def cmd_pcb_intent(a):
    plan = _load(a.plan)
    doc = build_pcb_intent(plan)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.write('\n')
        print('pcb-intent -> %s  (groups=%d parts=%d)' % (a.out, len(doc['groups']), len(doc['parts'])))
    else:
        print(json.dumps(doc, ensure_ascii=False, indent=1))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='plan_tool v3.1.0-rc2 — init / validate / hash / inspect-devices / prepare / check-parts / pcb-intent')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('init'); p.add_argument('--board', required=True); p.add_argument('--out', required=True)
    p.add_argument('--example', action='store_true'); p.add_argument('--force', action='store_true'); p.set_defaults(fn=cmd_init)
    p = sub.add_parser('validate'); p.add_argument('--plan', required=True); p.add_argument('--json', action='store_true'); p.set_defaults(fn=cmd_validate)
    p = sub.add_parser('hash'); p.add_argument('--plan', required=True); p.add_argument('--write', action='store_true'); p.set_defaults(fn=cmd_hash)
    p = sub.add_parser('inspect-devices', help='inspect device geometry for every part in a plan -> geometry JSON')
    p.add_argument('--plan', required=True); p.add_argument('--out', default=None)
    p.add_argument('--method', choices=['auto', 'lib', 'scratch'], default='auto')
    p.add_argument('--allow-scratch', action='store_true'); p.add_argument('--scratch-page', default=None)
    p.add_argument('--session', default=None); p.add_argument('--cli', default=None)
    p.set_defaults(fn=cmd_inspect_devices)
    p = sub.add_parser('prepare', help='merge inspected geometry into a plan, auto batches, recompute planHash')
    p.add_argument('--plan', required=True); p.add_argument('--geometry', required=True)
    p.add_argument('--out', default=None); p.add_argument('--report', default=None)
    p.set_defaults(fn=cmd_prepare)
    p = sub.add_parser('check-parts', help='real LCSC pre-check for every part in a plan (read-only library API)')
    p.add_argument('--plan', required=True); p.add_argument('--out', default=None)
    p.add_argument('--session', default=None); p.add_argument('--cli', default=None)
    p.set_defaults(fn=cmd_check_parts)
    p = sub.add_parser('pcb-intent', help='export peripheral attribution + layout intent for a PCB sandbox (pcb-intent/1)')
    p.add_argument('--plan', required=True); p.add_argument('--out', default=None)
    p.set_defaults(fn=cmd_pcb_intent)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == '__main__':
    sys.exit(main())
