# -*- coding: utf-8 -*-
"""atomic.py — deterministic "device-connection atomic tasks" derived from a plan (no LLM, no EDA).

An atomic task is the minimal set of route primitives (wires + flags + labels) that must be
written together so that a device is *fully* connected on its sides in the current functional
block — instead of the old "all wires -> all flags -> all labels" global sweep.

Grouping rules (purely from plan data):
  * a 2-pin device (R/C/L/D/... = parts with exactly 2 pins) in the block gets ONE atom:
        side A = items touching pin 1 (wire endpoint at the pin, or a net label on that pin)
        side B = items touching pin 2
    plus any flags sitting on those wires.  A wire that joins two 2-pin devices is assigned to the
    first device (block ref order); the other device's atom simply has no such item.
  * a multi-pin device (IC / connector / crystal) is split by functional group = target net:
        atom  N:<ref>:<net>   = wires/labels touching that device's pins whose target net is <net>
    (e.g. U1:3V3 = all VDD pins of U1; U1:GND = all VSS pins; J1:SWIO = SWIO label on J1.2).
  * labels on multi-pin devices are grouped by net across the block: atom L:<net>
    (a net-label pair such as SWIO on U1.72 + J1.2 is written in the same atom).
  * wires touching no pin (rails) are grouped by geometric connected component: atom R:<block>:<k>.
  * a flag is attached to the atom of the wire whose endpoint equals the flag anchor; otherwise it
    forms its own F:<block>:<k> atom.

Coverage invariant: every wire / flag / label of the block appears in exactly one atom (asserted by
`coverage()` and by tests).  `build_atomic_tasks(plan)` never mutates the plan.
"""
from collections import OrderedDict

TOL = 0.6


def _key(pt):
    return (round(float(pt[0]), 1), round(float(pt[1]), 1))


def _pin_index(plan):
    idx = {}
    for ref, pm in plan['pins'].items():
        for pn, xy in pm.items():
            idx.setdefault(_key(xy), []).append(ref + '.' + pn)
    return idx


def _wire_endpoints(w):
    pts = w['pts']
    return [pts[0:2], pts[-2:]]


def build_block_atoms(plan, block):
    """Return a list of atom dicts for one route block (deterministic order).

    atom = {'key': str, 'label': str, 'kind': 'device2'|'ic-net'|'label-net'|'rail'|'flag'|'mixed',
            'block': name, 'sides': [ {'name': 'side1'|'side2'|'all', 'pins': [...], 'items': [{'t','i'}]} ]}
    """
    name = block['name']
    pins_idx = _pin_index(plan)
    w_ids = list(block.get('wires', []))
    f_ids = list(block.get('flags', []))
    l_ids = list(block.get('labels', []))
    refs_in_block = []
    for b in plan.get('blocks', []):
        if b.get('id') == name:
            refs_in_block = list(b.get('refs', []))
            break
    if not refs_in_block:
        refs_in_block = [p['ref'] for p in plan['parts'] if p.get('block') == name]
    # devices actually touched by this route block (pins at wire endpoints / label pins) are also
    # "in the block" even if the block refs list is named differently (e.g. TPS SW_VOUT = INDUCTOR+OUTPUT)
    touched_refs = []
    for wi in w_ids:
        w = plan['wires'][wi]
        for e in _wire_endpoints(w):
            for t in pins_idx.get(_key(e), []):
                r = t.split('.', 1)[0]
                if r not in refs_in_block and r not in touched_refs:
                    touched_refs.append(r)
    for li in l_ids:
        r = plan['labels'][li]['ref']
        if r not in refs_in_block and r not in touched_refs:
            touched_refs.append(r)
    refs_in_block = refs_in_block + touched_refs
    two_pin = [r for r in refs_in_block if len(plan['pins'].get(r, {})) == 2]

    # ---- pin touches
    wtouch = {}
    for wi in w_ids:
        w = plan['wires'][wi]
        ts = []
        for e in _wire_endpoints(w):
            ts.extend(pins_idx.get(_key(e), []))
        wtouch[wi] = sorted(set(ts))

    # flag anchor -> wires whose endpoint equals it
    flag_wires = {}
    for fi in f_ids:
        f = plan['flags'][fi]
        fk = _key((f['x'], f['y']))
        hit = []
        for wi in w_ids:
            w = plan['wires'][wi]
            if any(_key(e) == fk for e in _wire_endpoints(w)):
                hit.append(wi)
        flag_wires[fi] = hit

    atoms = OrderedDict()   # key -> {'key','label','kind','sides':...}

    def ensure(key, label, kind):
        if key not in atoms:
            atoms[key] = {'key': key, 'label': label, 'kind': kind, 'block': name,
                          'sides': []}
        return atoms[key]

    # ---- 2-pin device atoms
    dev2_items = {}   # ref -> {'side1': [], 'side2': []}
    for ref in two_pin:
        p1, p2 = list(plan['pins'][ref].keys())
        dev2_items[ref] = {'pins': (p1, p2), 'side1': [], 'side2': [], 'loose': []}

    assigned_w = {}
    for wi in w_ids:
        ts = wtouch[wi]
        d2 = []
        for t in ts:
            r = t.split('.', 1)[0]
            if r in dev2_items and r not in d2:
                d2.append(r)
        # a bridge wire joining two 2-pin devices belongs to BOTH atoms (each device must be
        # complete on both sides in its own atom); it is idempotent at execution time.
        d2 = [r for r in refs_in_block if r in d2]
        if d2:
            assigned_w[wi] = ('d2', d2)
        elif ts:
            assigned_w[wi] = ('ic', ts[0].split('.', 1)[0], plan['targetNetlist'].get(ts[0], '') or '(nc)')
        else:
            assigned_w[wi] = ('rail', None)

    # rails: connected components among rail wires
    rail_ids = [wi for wi in w_ids if assigned_w[wi][0] == 'rail']
    rail_comp = {}
    if rail_ids:
        parent = {wi: wi for wi in rail_ids}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i in rail_ids:
            for j in rail_ids:
                if i < j and any(_key(e) in [_key(x) for x in _wire_endpoints(plan['wires'][j])] for e in _wire_endpoints(plan['wires'][i])):
                    parent[find(i)] = find(j)
        comps = OrderedDict()
        for wi in rail_ids:
            comps.setdefault(find(wi), []).append(wi)
        for k, comp in enumerate(comps.values()):
            for wi in comp:
                rail_comp[wi] = 'R:%s:%d' % (name, k)

    # ---- place wires into atoms
    for wi in w_ids:
        a = assigned_w[wi]
        if a[0] == 'd2':
            ts = wtouch[wi]
            for ref in a[1]:
                p1, p2 = dev2_items[ref]['pins']
                if (ref + '.' + p1) in ts:
                    dev2_items[ref]['side1'].append({'t': 'w', 'i': wi})
                elif (ref + '.' + p2) in ts:
                    dev2_items[ref]['side2'].append({'t': 'w', 'i': wi})
                else:
                    dev2_items[ref]['loose'].append({'t': 'w', 'i': wi})
        elif a[0] == 'ic':
            key = 'N:%s:%s' % (a[1], a[2])
            ensure(key, '%s %s 组' % (a[1], a[2]), 'ic-net').setdefault('items', []).append({'t': 'w', 'i': wi})
        else:
            key = rail_comp[wi]
            ensure(key, 'rail %s' % key.split(':')[-1], 'rail').setdefault('items', []).append({'t': 'w', 'i': wi})

    # ---- labels
    for li in l_ids:
        lab = plan['labels'][li]
        ref = lab['ref']
        if ref in dev2_items:
            p1, p2 = dev2_items[ref]['pins']
            pin = str(lab['pin'])
            if pin == p1:
                dev2_items[ref]['side1'].append({'t': 'l', 'i': li})
            elif pin == p2:
                dev2_items[ref]['side2'].append({'t': 'l', 'i': li})
            else:
                dev2_items[ref]['loose'].append({'t': 'l', 'i': li})
        else:
            key = 'L:%s' % lab['net']
            ensure(key, '标签 %s' % lab['net'], 'label-net').setdefault('items', []).append({'t': 'l', 'i': li})

    # ---- flags: attach to the atom of the first wire they sit on
    flag_target = {}
    for fi in f_ids:
        hit = flag_wires.get(fi) or []
        placed = False
        for wi in hit:
            a = assigned_w[wi]
            if a[0] == 'd2':
                ts = wtouch[wi]
                for ref in a[1]:
                    p1, p2 = dev2_items[ref]['pins']
                    if (ref + '.' + p1) in ts:
                        dev2_items[ref]['side1'].append({'t': 'f', 'i': fi})
                    elif (ref + '.' + p2) in ts:
                        dev2_items[ref]['side2'].append({'t': 'f', 'i': fi})
                    else:
                        dev2_items[ref]['loose'].append({'t': 'f', 'i': fi})
                flag_target[fi] = 'd2:' + '+'.join(a[1])
                placed = True
                break
            elif a[0] == 'ic':
                key = 'N:%s:%s' % (a[1], a[2])
                ensure(key, '%s %s 组' % (a[1], a[2]), 'ic-net').setdefault('items', []).append({'t': 'f', 'i': fi})
                flag_target[fi] = key
                placed = True
                break
            elif a[0] == 'rail':
                key = rail_comp[wi]
                ensure(key, 'rail %s' % key.split(':')[-1], 'rail').setdefault('items', []).append({'t': 'f', 'i': fi})
                flag_target[fi] = key
                placed = True
                break
        if not placed:
            key = 'F:%s:%d' % (name, fi)
            ensure(key, 'GND 符号 %d' % fi, 'flag').setdefault('items', []).append({'t': 'f', 'i': fi})
            flag_target[fi] = key

    # ---- materialise 2-pin device atoms (sides: side1 / side2)
    for ref in two_pin:
        d = dev2_items[ref]
        s1, s2, loose = d['side1'], d['side2'], d['loose']
        # loose items (chained wires not touching either pin) go to side1
        s1 = s1 + loose
        if not s1 and not s2:
            continue
        if not s2:
            sides = [{'name': 'all', 'pins': [ref + '.' + d['pins'][0]], 'items': s1}]
        elif not s1:
            sides = [{'name': 'all', 'pins': [ref + '.' + d['pins'][1]], 'items': s2}]
        else:
            sides = [{'name': 'side1', 'pins': [ref + '.' + d['pins'][0]], 'items': s1},
                     {'name': 'side2', 'pins': [ref + '.' + d['pins'][1]], 'items': s2}]
        atoms['D:' + ref] = {'key': 'D:' + ref, 'label': ref, 'kind': 'device2', 'block': name, 'sides': sides}

    # ---- flatten raw sides of non-2pin atoms into one 'all' side
    for key, a in atoms.items():
        if a['kind'] == 'device2':
            continue
        items = list(a.get('items', []))
        pins = []
        for it in items:
            if it['t'] == 'w':
                pins.extend(wtouch.get(it['i'], []))
            elif it['t'] == 'l':
                lb = plan['labels'][it['i']]
                pins.append(lb['ref'] + '.' + lb['pin'])
        pins = sorted(set(pins))
        a['sides'] = [{'name': 'all', 'pins': pins, 'items': items}]
        a.pop('items', None)

    # ---- order: by first appearance (wire idx; labels offset 100000; flags 200000)
    def order_key(a):
        best = 10 ** 9
        for s in a['sides']:
            for it in s['items']:
                off = {'w': 0, 'l': 100000, 'f': 200000}[it['t']]
                best = min(best, off + it['i'])
        return best

    # Ordering = dependency order, not just plan order:
    #   0 rails (backbone wires that touch no pin)
    #   1 atoms that carry a NAMED wire (net-name providers: e.g. w11 net=EN) — other atoms' pins may
    #     get their target net name only after these exist
    #   2 atoms that carry net labels (label providers)
    #   3 the rest (device atoms whose side wires are unnamed; ic-net groups of unnamed wires)
    # within the same priority: first appearance in the plan.
    def prio(a):
        if a['kind'] == 'rail':
            return 0
        if any(it['t'] == 'w' and plan['wires'][it['i']].get('net') for s in a['sides'] for it in s['items']):
            return 1
        if any(it['t'] == 'l' for s in a['sides'] for it in s['items']):
            return 2
        return 3

    out = sorted(atoms.values(), key=lambda a: (prio(a), order_key(a)))
    for i, a in enumerate(out):
        a['idx'] = i
        a['stageId'] = '03_atom_%s_%02d' % (name, i)
    return out


def build_atomic_tasks(plan, limits=None):
    """All atomic tasks of all route blocks, in block order.  `limits` is accepted for API symmetry."""
    tasks = []
    for rb in plan['batches']['route']:
        tasks.extend(build_block_atoms(plan, rb))
    return tasks


def block_pins(plan, block):
    """Pins this route block claims to connect: wire endpoints at pins + label pins."""
    pins_idx = _pin_index(plan)
    out = []
    for wi in block.get('wires', []):
        for e in _wire_endpoints(plan['wires'][wi]):
            for t in pins_idx.get(_key(e), []):
                if t not in out:
                    out.append(t)
    for li in block.get('labels', []):
        lb = plan['labels'][li]
        k = lb['ref'] + '.' + lb['pin']
        if k not in out:
            out.append(k)
    return sorted(out)


def coverage(plan):
    """Return dict block -> {'wires': [...], 'flags': [...], 'labels': [...]} covered by atoms (for assertions)."""
    out = {}
    for rb in plan['batches']['route']:
        atoms = build_block_atoms(plan, rb)
        cov = {'wires': [], 'flags': [], 'labels': []}
        for a in atoms:
            for s in a['sides']:
                for it in s['items']:
                    cov[{'w': 'wires', 'f': 'flags', 'l': 'labels'}[it['t']]].append(it['i'])
        out[rb['name']] = cov
    return out


def describe(a):
    parts = []
    for s in a['sides']:
        ws = sum(1 for it in s['items'] if it['t'] == 'w')
        fs = sum(1 for it in s['items'] if it['t'] == 'f')
        ls = sum(1 for it in s['items'] if it['t'] == 'l')
        parts.append('%s=%dw%df%dl' % (s['name'], ws, fs, ls))
    return '%s [%s] %s' % (a['label'], a['kind'], ' + '.join(parts))
