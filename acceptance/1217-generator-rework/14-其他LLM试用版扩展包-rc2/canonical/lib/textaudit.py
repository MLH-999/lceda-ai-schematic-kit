# -*- coding: utf-8 -*-
"""Attribute-text bounding-box overlap audit (uses `snapshot()` texts from the final readback).

lint's text rules do NOT cover arbitrary attribute-vs-attribute text overlap; this audit does.
"""


def text_overlaps(texts, min_w=0.5, min_h=0.5):
    """texts: [{text, box:[x0,y0,x1,y1], owner}] -> list of overlap dicts (owner part_attr or None = net label)."""
    if not isinstance(texts, list):
        return [{'err': 'texts unavailable'}]
    sel = [t for t in texts if t.get('box') and len(t['box']) == 4 and t.get('owner') in (None, 'part_attr')]
    out = []
    for i in range(len(sel)):
        a = sel[i]['box']
        for j in range(i + 1, len(sel)):
            b = sel[j]['box']
            w = min(a[2], b[2]) - max(a[0], b[0])
            h = min(a[3], b[3]) - max(a[1], b[1])
            if w > min_w and h > min_h:
                out.append({'a': sel[i]['text'], 'b': sel[j]['text'], 'w': round(w, 1), 'h': round(h, 1),
                            'a_owner': sel[i].get('owner'), 'b_owner': sel[j].get('owner')})
    return out
