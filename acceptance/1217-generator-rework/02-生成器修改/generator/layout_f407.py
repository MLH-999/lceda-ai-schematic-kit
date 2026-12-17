# -*- coding: utf-8 -*-
"""F407 v2 layout definition + offline geometry check (before touching EDA)."""
import json, math, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = json.load(open(os.path.join(ROOT, '_gen', 'out', 'p0_baseline.json'), encoding='utf-8'))['value']
GEOM = json.load(open(os.path.join(ROOT, '_gen', 'out', 'p1_geom.json'), encoding='utf-8'))['value']['bodies']

# ---- symbol offsets from the frozen baseline (pin positions relative to part centre, rot0/rot90 as in baseline)
OFF = {}
BBOX = {}
for p in BASE['parts']:
    d = p['d']; cx, cy = p['x'], p['y']
    OFF[d] = {str(q['n']): (round(q['x'] - cx, 2), round(q['y'] - cy, 2)) for q in p['pins']}
    b = GEOM[d]['bb']
    BBOX[d] = [b[0] - cx, b[1] - cy, b[2] - cx, b[3] - cy]
# baseline rotation per part: U1=90, Y1=90, rest 0.  We reuse the same rotation for those two only.

PARTS = [
    # ref, lcsc, x, y, rot
    ("U1", "C5269943", 585, 450, 90),
    ("Y1", "C5310727", 340, 300, 90),
    ("C13", "C2167297", 410, 250, 0),
    ("C14", "C2167297", 390, 340, 0),
    ("C11", "C5348844", 490, 300, 0),
    ("C12", "C5348844", 490, 360, 0),
    ("R1", "C50097730", 660, 300, 0),
    ("C17", "C56174830", 740, 300, 0),
    ("R2", "C50097730", 620, 340, 0),
    ("R3", "C49238115", 900, 300, 0),
    ("D1", "C2286", 1000, 300, 180),
    ("J1", "C54876669", 1040, 470, 0),
    ("J2", "C54876669", 1040, 600, 0),
    ("C3", "C56174830", 170, 250, 180),
    ("C4", "C56174830", 170, 300, 180),
    ("C5", "C56174830", 170, 350, 180),
    ("C6", "C56174830", 170, 400, 180),
    ("C7", "C56174830", 170, 450, 180),
    ("C8", "C56174830", 170, 500, 180),
    ("C9", "C54824972", 170, 550, 180),
    ("C10", "C56174830", 170, 600, 180),
    ("U2", "C6186", 660, 600, 0),
    ("C1", "C56112064", 530, 600, 180),
    ("C2", "C56112064", 820, 600, 0),
    ("Y2", "C7496559", 350, 600, 0),
    ("C15", "C3887738", 280, 600, 180),
    ("C16", "C3887738", 430, 600, 0),
]
LCSC = {p[0]: p[1] for p in PARTS}
VALUE = {p['d']: next((a['value'] for a in BASE['attrs'] if a['key'] == 'Value' and a['parent'] == p['id']), '') for p in BASE['parts']}

def pin_pos(ref):
    """all pins of ref in the new layout"""
    x, y, rot = next((p[2], p[3], p[4]) for p in PARTS if p[0] == ref)
    out = {}
    for n, (dx, dy) in OFF[ref].items():
        if rot == 0:
            out[n] = (x + dx, y + dy)
        elif rot == 180:
            out[n] = (x - dx, y - dy)
        elif rot == 90:   # baseline rotation already 90
            out[n] = (x + dx, y + dy)
        else:
            raise SystemExit('rot?')
    return out

def body_rect(ref):
    x, y, rot = next((p[2], p[3], p[4]) for p in PARTS if p[0] == ref)
    b = BBOX[ref]
    if rot == 180:
        return [x - b[2], y - b[3], x - b[0], y - b[1]]
    return [x + b[0], y + b[1], x + b[2], y + b[3]]

# ---------------- wires ----------------
# each: dict(net=<name or None>, pts=[...], why=<text>)
WIRES = []
def W(net, pts, why=''):
    WIRES.append(dict(net=net, pts=list(pts), why=why))

# HSE
W('XI', [340, 400, 340, 380, 310, 380, 310, 250, 390, 250], 'U1.12 -> C13.1')
W(None, [350, 250, 350, 270], 'XI branch -> Y1.1 (follows XI)')
W('XO', [350, 400, 350, 390, 370, 390, 370, 340], 'U1.13 -> C14.1')
W(None, [370, 340, 330, 340, 330, 330], 'XO branch -> Y1.3 (follows XO)')
W(None, [430, 250, 450, 250, 450, 280], 'C13.2 -> GND flag')
W(None, [410, 340, 440, 340], 'C14.2 -> GND flag')
W(None, [350, 330, 350, 360], 'Y1.2 -> GND flag')
W(None, [330, 270, 330, 240, 280, 240, 280, 270], 'Y1.4 -> GND flag')
# VCAP
W('VCAP1', [420, 400, 420, 330, 470, 330, 470, 300], 'U1.49 -> C11.1')
W('VCAP2', [430, 400, 430, 370, 470, 370, 470, 360], 'U1.73 -> C12.1')
W(None, [510, 300, 570, 300], 'C11.2 -> GND flag')
W(None, [510, 360, 570, 360], 'C12.2 -> GND flag')
# Reset / BOOT
W('NRST', [470, 400, 470, 390, 680, 390, 680, 300], 'U1.14 -> R1.2')
W(None, [680, 300, 720, 300], 'R1.2 -> C17.1 (follows NRST)')
W(None, [760, 300, 790, 300, 790, 330], 'C17.2 -> GND flag')
W('BOOT0', [460, 400, 460, 380, 590, 380, 590, 340, 600, 340], 'U1.94 -> R2.1')
W(None, [640, 340, 660, 340], 'R2.2 -> GND flag')
# LED
W('LED', [920, 300, 980, 300], 'R3.2 -> D1.1')
W(None, [1020, 300, 1050, 300, 1050, 330], 'D1.2 -> GND flag')
# LSE
W('XI32', [470, 500, 470, 530, 300, 530, 300, 600], 'U1.8 -> C15.1')
W(None, [300, 600, 325, 600], 'C15.1 -> Y2.1 (follows XI32)')
W('XO32', [480, 500, 480, 560, 410, 560, 410, 600], 'U1.9 -> C16.1')
W(None, [365, 600, 410, 600], 'Y2.2 -> C16.1 (follows XO32)')
W(None, [260, 600, 240, 600, 240, 630], 'C15.2 -> GND flag')
W(None, [450, 600, 450, 630], 'C16.2 -> GND flag')
# LDO
W('5V', [615, 590, 570, 590, 570, 600, 550, 600], 'U2.3 -> C1.1')
W('3V3', [705, 600, 800, 600], 'U2.4 -> C2.1')
W(None, [510, 600, 480, 600, 480, 630], 'C1.2 -> GND flag')
W(None, [840, 600, 870, 600, 870, 630], 'C2.2 -> GND flag')
W(None, [615, 610, 590, 610, 590, 650], 'U2.1 -> GND flag')
# VSS rail (right of U1)
W(None, [920, 430, 920, 500], 'VSS rail')
for y in (430, 440, 450, 460, 470):
    W(None, [890, y, 920, y], 'U1 VSS pin -> rail')
# decoupling 3V3 rail + stubs
W('3V3', [230, 250, 230, 600], '3V3 rail (decoupling bank)')
for y in (250, 300, 350, 400, 450, 500, 550, 600):
    W(None, [190, y, 230, y], 'cap 3V3 pin -> rail')
for y in (420, 430, 440, 450, 460, 470, 480):
    W(None, [280, y, 230, y], 'U1 VDD/VDDA pin -> 3V3 rail')
# decoupling GND rail + stubs
W(None, [110, 250, 110, 630], 'GND rail (decoupling bank)')
for y in (250, 300, 350, 400, 450, 500, 550, 600):
    W(None, [150, y, 110, y], 'cap GND pin -> GND rail')

FLAGS = [(450, 280), (440, 340), (350, 360), (280, 270),   # HSE
         (570, 300), (570, 360),                          # VCAP
         (790, 330), (1050, 330),                         # C17, D1
         (240, 630), (450, 630),                          # LSE
         (480, 630), (870, 630), (590, 650),              # LDO
         (920, 500),                                      # VSS rail
         (110, 630),                                      # decoupling GND rail
         (660, 340), (960, 455), (970, 640)]              # R2.2, J1.4, J2 GND rail

# addNetLabel at pins: (net, ref, pin)
# J1.4 / J2.2 / J2.4 / R2.2 use wires + GND flags (GND text labels are lint LBL-GND once a ground symbol exists)
W(None, [1020, 455, 960, 455], 'J1.4 -> GND flag')
W(None, [1020, 605, 970, 605], 'J2.2 -> GND node')
W(None, [1020, 585, 970, 585], 'J2.4 -> GND node')
W(None, [970, 585, 970, 640], 'J2 GND node -> GND flag')
LABELS = [('3V3', 'U1', '6'), ('3V3', 'U1', '21'),
          ('3V3', 'R1', '1'), ('3V3', 'R3', '1'),
          ('3V3', 'U2', '2'), ('3V3', 'J2', '3'),
          ('5V', 'J2', '1'),
          ('SWIO', 'U1', '72'), ('SWCK', 'U1', '76'),
          ('SWIO', 'J1', '2'), ('SWCK', 'J1', '3'),
          ('3V3', 'J1', '1'),
          ]

# ---------------- geometry check ----------------
def overlap_rect(a, b):
    x0 = max(a[0], b[0]); y0 = max(a[1], b[1]); x1 = min(a[2], b[2]); y1 = min(a[3], b[3])
    if x1 > x0 and y1 > y0: return (x1 - x0) * (y1 - y0)
    return 0

def seg_rect_overlap(a, b, r):
    """length of axis-aligned segment a-b inside rect r"""
    x0, y0, x1, y1 = r
    if abs(a[0] - b[0]) < 1e-9:
        x = a[0]
        if x < x0 or x > x1: return 0
        lo, hi = sorted([a[1], b[1]]); return max(0, min(hi, y1) - max(lo, y0))
    y = a[1]
    if y < y0 or y > y1: return 0
    lo, hi = sorted([a[0], b[0]]); return max(0, min(hi, x1) - max(lo, x0))

def wire_segs(w):
    p = w['pts']; return [((p[i], p[i+1]), (p[i+2], p[i+3])) for i in range(0, len(p) - 3, 2)]

def flag_rect(fx, fy):
    return [fx - 10, fy, fx + 10, fy + 19]

problems = []
bodies = {p[0]: body_rect(p[0]) for p in PARTS}
refs = [p[0] for p in PARTS]
for i in range(len(refs)):
    for j in range(i + 1, len(refs)):
        a, b = bodies[refs[i]], bodies[refs[j]]
        if overlap_rect(a, b) > 0: problems.append('BODY-BODY %s %s %s %s' % (refs[i], refs[j], a, b))
for w in WIRES:
    for a, b in wire_segs(w):
        for r in refs:
            o = seg_rect_overlap(a, b, bodies[r])
            if o > 0.01: problems.append('WIRE-BODY %s seg %s-%s x %s (%s)' % (w['net'], a, b, r, round(o,1)))
for i, (fx, fy) in enumerate(FLAGS):
    fr = flag_rect(fx, fy)
    for r in refs:
        if overlap_rect(fr, bodies[r]) > 0: problems.append('FLAG-BODY #%d %s x %s %s' % (i, (fx,fy), r, fr))
    for w in WIRES:
        for a, b in wire_segs(w):
            o = seg_rect_overlap(a, b, fr)
            # allowed: a wire whose endpoint is the anchor; only report if the overlap is more than a stub-touch
            if o > 0.01:
                near = (math.hypot(a[0]-fx, a[1]-fy) < 0.6) or (math.hypot(b[0]-fx, b[1]-fy) < 0.6)
                if not near: problems.append('FLAG-WIRE #%d %s x net %s seg %s-%s o=%s' % (i, (fx,fy), w['net'], a, b, round(o,1)))
for i in range(len(FLAGS)):
    for j in range(i + 1, len(FLAGS)):
        if overlap_rect(flag_rect(*FLAGS[i]), flag_rect(*FLAGS[j])) > 0: problems.append('FLAG-FLAG %s %s' % (FLAGS[i], FLAGS[j]))

# wire vs wire: same-net overlaps are fine; other-net overlap = short; endpoints landing on other wires = T connect
allsegs = []
for wi, w in enumerate(WIRES):
    for a, b in wire_segs(w): allsegs.append((wi, w['net'], a, b))
for i in range(len(allsegs)):
    wi, ni, a, b = allsegs[i]
    for j in range(i + 1, len(allsegs)):
        wj, nj, c, d = allsegs[j]
        if wi == wj: continue
        # collinear overlap?
        if abs(a[0]-b[0]) < 1e-9 and abs(c[0]-d[0]) < 1e-9 and abs(a[0]-c[0]) < 1e-9:
            lo = max(min(a[1],b[1]), min(c[1],d[1])); hi = min(max(a[1],b[1]), max(c[1],d[1]))
            if hi - lo > 0.01:
                if ni != nj: problems.append('WIRE-OVERLAP diff net %s/%s x %s-%s' % (ni, nj, a, b))
                elif ni is None: problems.append('WIRE-OVERLAP both unnamed x %s-%s' % (a, b))
                continue
        if abs(a[1]-b[1]) < 1e-9 and abs(c[1]-d[1]) < 1e-9 and abs(a[1]-c[1]) < 1e-9:
            lo = max(min(a[0],b[0]), min(c[0],d[0])); hi = min(max(a[0],b[0]), max(c[0],d[0]))
            if hi - lo > 0.01:
                if ni != nj: problems.append('WIRE-OVERLAP diff net %s/%s x %s-%s' % (ni, nj, a, b))
                continue
        # endpoint of one on interior of another?
        def on_seg(p, s, e):
            if abs(s[0]-e[0]) < 1e-9:
                return abs(p[0]-s[0]) < 0.01 and min(s[1],e[1]) - 0.01 <= p[1] <= max(s[1],e[1]) + 0.01
            return abs(p[1]-s[1]) < 0.01 and min(s[0],e[0]) - 0.01 <= p[0] <= max(s[0],e[0]) + 0.01
        hit = on_seg(a, c, d) or on_seg(b, c, d) or on_seg(c, a, b) or on_seg(d, a, b)
        if hit and ni != nj:
            problems.append('WIRE-TOUCH diff net %s/%s seg %s-%s vs %s-%s' % (ni, nj, a, b, c, d))
        # crossings (interior-interior) are allowed; count for info
print('parts', len(PARTS), 'wires', len(WIRES), 'flags', len(FLAGS), 'labels', len(LABELS))
print('PROBLEMS', len(problems))
for p in problems: print('  ', p)

# emit a compact json for the JS builder
out = {
    'parts': [dict(ref=p[0], lcsc=p[1], x=p[2], y=p[3], rot=p[4], value=VALUE[p[0]]) for p in PARTS],
    'wires': WIRES, 'flags': FLAGS,
    'labels': [dict(net=n, ref=r, pin=pin) for n, r, pin in LABELS],
    'pins': {r: pin_pos(r) for r in refs},
    'bodies': bodies,
}
json.dump(out, open(os.path.join(ROOT, '_gen', 'layout_f407.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote layout_f407.json')
