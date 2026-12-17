#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plan_tool.py — create / validate / hash a schematic plan (v3.1.0-rc1).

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
        'meta': {'schema': 'schematic-plan/1', 'board': a.board, 'planHash': '', 'generatedAt': '', 'checker': 'plan_tool/3.1.0-rc1', 'source': os.path.basename(out)},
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


def main(argv=None):
    ap = argparse.ArgumentParser(description='plan_tool v3.1.0-rc1 — init / validate / hash schematic plans')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('init'); p.add_argument('--board', required=True); p.add_argument('--out', required=True)
    p.add_argument('--example', action='store_true'); p.add_argument('--force', action='store_true'); p.set_defaults(fn=cmd_init)
    p = sub.add_parser('validate'); p.add_argument('--plan', required=True); p.add_argument('--json', action='store_true'); p.set_defaults(fn=cmd_validate)
    p = sub.add_parser('hash'); p.add_argument('--plan', required=True); p.add_argument('--write', action='store_true'); p.set_defaults(fn=cmd_hash)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == '__main__':
    sys.exit(main())
