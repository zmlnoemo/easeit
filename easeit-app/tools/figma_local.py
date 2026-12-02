#!/usr/bin/env python3
"""Print a Figma node subtree with LOCAL coordinates (relative to the root)."""
import json
import sys

PATH = '/Users/zml/aiwork/easeit/prototype/screens/_struct/file_full.json'


def rgb(c):
    if isinstance(c, dict):
        c = [c.get('r', 0), c.get('g', 0), c.get('b', 0)]
    return '#%02X%02X%02X' % tuple(round(v * 255) for v in c[:3])


def walk(node, out, ox, oy, depth=0):
    box = node.get('absoluteBoundingBox') or {}
    x = box.get('x', 0) - ox
    y = box.get('y', 0) - oy
    w = box.get('width', 0)
    h = box.get('height', 0)
    name = node.get('name', '?')
    t = node.get('type')
    if t == 'TEXT':
        st = node.get('style', {})
        col = ''
        for f in node.get('fills') or []:
            if f.get('type') == 'SOLID':
                col = ' fill=' + rgb(f['color'])
        out.append(
            f"{'  ' * depth}TEXT {name!r} x={x:.1f} y={y:.1f} w={w:.1f} h={h:.1f} "
            f"sz={st.get('fontSize','')}{col} :: {node.get('characters','')!r}")
        return
    fills = []
    for f in node.get('fills') or []:
        if f.get('visible') is False:
            continue
        ft = f.get('type')
        if ft == 'SOLID':
            fills.append(rgb(f['color']))
        elif ft and ft.startswith('GRADIENT'):
            stops = [rgb(s['color']) for s in f.get('gradientStops', [])]
            fills.append(f"GRAD({','.join(stops)})")
        elif ft == 'IMAGE':
            fills.append('IMAGE')
    strokes = []
    for f in node.get('strokes') or []:
        if f.get('type') == 'SOLID':
            strokes.append(rgb(f['color']))
    extra = ''
    if fills:
        extra += ' fill=' + '|'.join(fills)
    if strokes:
        extra += ' stroke=' + '|'.join(strokes)
    if t in ('FRAME', 'COMPONENT', 'INSTANCE', 'GROUP', 'VECTOR', 'RECTANGLE', 'ELLIPSE', 'LINE'):
        out.append(f"{'  ' * depth}{t} {name!r} x={x:.1f} y={y:.1f} w={w:.1f} h={h:.1f}{extra}")
    for ch in node.get('children') or []:
        walk(ch, out, ox, oy, depth + 1)


def find(node, target):
    if node.get('id') == target:
        return node
    for ch in node.get('children') or []:
        r = find(ch, target)
        if r:
            return r
    return None


data = json.load(open(PATH))
doc = data['document']
for t in sys.argv[1:]:
    node = find(doc, t)
    print(f'===== {t} =====')
    if not node:
        print('  NOT FOUND')
        continue
    box = node.get('absoluteBoundingBox') or {}
    out = []
    walk(node, out, box.get('x', 0), box.get('y', 0))
    print('\n'.join(out))
