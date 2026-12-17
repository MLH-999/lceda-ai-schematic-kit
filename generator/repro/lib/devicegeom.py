# -*- coding: utf-8 -*-
"""devicegeom.py — device geometry data model for v3.1.0-rc2.

A device's geometry is acquired by `device_tool.py inspect` (read-only library API first, scratch
page fallback second) and is stored in a `rotation = 0` LOCAL frame:

    local = {
      "pins":   {"1": [dx, dy], ...},          # pin connection points relative to the symbol anchor
      "body":   [x0, y0, x1, y1],              # body bounding box relative to the anchor (rot 0)
      "pinRot": {"1": 0|90|180|270, ...},       # outward pin direction at rot 0 (0=+x, 90=+y, 180=-x, 270=-y)
      "pinName": {"1": "VIN", ...}              # optional, informational
    }

The program converts local -> plan coordinates with `to_plan(local, x, y, rot)`:

    rotation is applied CLOCKWISE on screen coordinates (y grows downward):
        rot   0 : (dx, dy)
        rot  90 : (-dy, dx)
        rot 180 : (-dx, -dy)
        rot 270 : (dy, -dx)
    absolute pin = (x + rdx, y + rdy);  body = rotated local bbox + (x, y)
    pinRot_abs  = (pinRot_local + rot) % 360

No LLM is allowed to guess pin offsets / body size / pin direction — those values come only from
inspect (library API or scratch readback).
"""

ROTS = (0, 90, 180, 270)
DIR_VEC = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def rot_pt(dx, dy, rot):
    """Rotate a local offset clockwise on screen (y down)."""
    rot = int(rot) % 360
    if rot == 0:
        return (dx, dy)
    if rot == 90:
        return (-dy, dx)
    if rot == 180:
        return (-dx, -dy)
    if rot == 270:
        return (dy, -dx)
    raise ValueError('rot must be one of 0/90/180/270, got %r' % (rot,))


def rot_rect(rect, rot):
    x0, y0, x1, y1 = rect
    pts = [rot_pt(x0, y0, rot), rot_pt(x1, y0, rot), rot_pt(x1, y1, rot), rot_pt(x0, y1, rot)]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return [min(xs), min(ys), max(xs), max(ys)]


def to_plan(local, x, y, rot):
    """local geometry (rot 0) + part position/rotation -> plan `pins` / `bodies` / `pinRot`."""
    rot = int(rot)
    if rot not in ROTS:
        raise ValueError('rot must be one of 0/90/180/270, got %r' % (rot,))
    pins = {}
    for pn, xy in (local.get('pins') or {}).items():
        rdx, rdy = rot_pt(xy[0], xy[1], rot)
        pins[str(pn)] = [x + rdx, y + rdy]
    body = None
    if local.get('body'):
        rb = rot_rect(local['body'], rot)
        body = [x + rb[0], y + rb[1], x + rb[2], y + rb[3]]
    pinrot = {}
    for pn, d in (local.get('pinRot') or {}).items():
        pinrot[str(pn)] = (int(d) + rot) % 360
    return {'pins': pins, 'bodies': body, 'pinRot': pinrot}


def geometry_problems(local):
    """Validate a local geometry dict; return list of {'code','path','message'} (empty = complete)."""
    probs = []

    def add(code, path, msg):
        probs.append({'code': code, 'path': path, 'message': str(msg)[:200]})

    if not isinstance(local, dict):
        add('GEOMETRY_INCOMPLETE', 'local', 'geometry must be an object')
        return probs
    pins = local.get('pins')
    if not isinstance(pins, dict) or not pins:
        add('GEOMETRY_INCOMPLETE', 'local.pins', 'no pins: symbol pin geometry is missing/empty')
    else:
        for pn, xy in pins.items():
            if not (isinstance(xy, list) and len(xy) == 2 and _num(xy[0]) and _num(xy[1])):
                add('PIN_COORD_INVALID', 'local.pins.%s' % pn, 'pin %r offset must be [dx, dy] numbers, got %r' % (pn, xy))
    body = local.get('body')
    if not (isinstance(body, list) and len(body) == 4 and all(_num(v) for v in body) and body[0] < body[2] and body[1] < body[3]):
        add('BODY_MISSING', 'local.body', 'body bounds missing/invalid: need [x0,y0,x1,y1] with x0<x1, y0<y1, got %r' % (body,))
    pr = local.get('pinRot')
    if not isinstance(pr, dict) or not pr:
        add('PIN_DIRECTION_MISSING', 'local.pinRot', 'pin directions missing: need {pin: 0|90|180|270}')
    else:
        for pn in (pins or {}):
            if pn not in pr:
                add('PIN_DIRECTION_MISSING', 'local.pinRot.%s' % pn, 'pin %r has no outward direction' % pn)
            elif pr[pn] not in ROTS:
                add('PIN_DIRECTION_INVALID', 'local.pinRot.%s' % pn, 'pinRot[%r]=%r not in 0/90/180/270' % (pn, pr[pn]))
        for pn in pr:
            if pins and pn not in pins:
                add('PIN_DIRECTION_EXTRA', 'local.pinRot.%s' % pn, 'pinRot names pin %r which is not in pins' % pn)
    return probs


def direction_from_center(pin_xy, body):
    """Outward direction heuristic: from body centre to the pin connection point (dominant axis)."""
    cx = (body[0] + body[2]) / 2.0
    cy = (body[1] + body[3]) / 2.0
    dx = pin_xy[0] - cx
    dy = pin_xy[1] - cy
    if abs(dx) >= abs(dy):
        return 0 if dx >= 0 else 180
    return 90 if dy >= 0 else 270


def local_from_scratch(origin_x, origin_y, pins_abs, bbox_abs, pin_rot_hint=None):
    """Build a rot-0 local geometry from a scratch placement at (origin_x, origin_y) rot 0.

    pins_abs: {'pin': [X, Y]} readback (absolute); bbox_abs: [minX,minY,maxX,maxY] readback.
    pinRot: from pin_rot_hint (pin -> dir) when available, else from body-centre direction.
    """
    pins = {str(pn): [xy[0] - origin_x, xy[1] - origin_y] for pn, xy in pins_abs.items()}
    body = [bbox_abs[0] - origin_x, bbox_abs[1] - origin_y, bbox_abs[2] - origin_x, bbox_abs[3] - origin_y]
    pr = {}
    for pn, xy in pins.items():
        if pin_rot_hint and pn in pin_rot_hint and pin_rot_hint[pn] in ROTS:
            pr[pn] = int(pin_rot_hint[pn])
        else:
            pr[pn] = direction_from_center(xy, body)
    return {'pins': pins, 'body': body, 'pinRot': pr}


def normalize_pin_rotation(raw, side=None, pin_xy=None, body=None):
    """Map a library pin `rotation` / `side` to the plan pinRot convention.

    side (ELIB_SymbolPinSide): LEFT -> 180, RIGHT -> 0, TOP -> 270, BOTTOM -> 90
    rotation: accepted only if it is already one of 0/90/180/270 (same convention).
    If neither is available the direction is UNKNOWN -> returns (None, None) and the caller must
    report PIN_DIRECTION_MISSING (BLOCKED).  No heuristic / no guessing on the library path.
    """
    s = str(side or '').upper()
    if s in ('LEFT', 'RIGHT', 'TOP', 'BOTTOM'):
        return {'LEFT': 180, 'RIGHT': 0, 'TOP': 270, 'BOTTOM': 90}[s], 'side'
    if isinstance(raw, (int, float)) and not isinstance(raw, bool) and int(raw) % 360 in ROTS:
        return int(raw) % 360, 'rotation'
    return None, None
