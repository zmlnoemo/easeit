#!/usr/bin/env python3
"""Extract a Figma node subtree (absolute boxes, fills, text) from file_full.json."""
import json
import sys

PATH = '/Users/zml/aiwork/easeit/prototype/screens/_struct/file_full.json'


def rgb(c):
    if isinstance(c, dict):
        c = [c.get('r', 0), c.get('g', 0), c.get('b', 0)]
    return '#%02X%02X%02X' % tuple(round(v * 255) for v in c[:3])


def walk(node, out, depth=0):
    box = node.get('absoluteBoundingBox') or {}
    x = box.get('x', 0)
    y = box.get('y', 0)
    w = box.get('width', 0)
    h = box.get('height', 0)
    name = node.get('name', '?')
    t = node.get('type')
    if t == 'TEXT':
        chars = node.get('characters', '')
        style = node.get('style', {})
        fs = style.get('fontSize', '')
        out.append(
            f"{'  ' * depth}TEXT {name!r} x={x:.1f} y={y:.1f} w={w:.1f} h={h:.1f} "
            f"size={fs} :: {chars!r}")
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
    extra = ' fill=' + '|'.join(fills) if fills else ''
    if t in ('FRAME', 'COMPONENT', 'INSTANCE', 'GROUP', 'VECTOR', 'RECTANGLE', 'ELLIPSE', 'LINE'):
        out.append(f"{'  ' * depth}{t} {name!r} x={x:.1f} y={y:.1f} w={w:.1f} h={h:.1f}{extra}")
    for ch in node.get('children') or []:
        walk(ch, out, depth + 1)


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
    out = []
    walk(node, out)
    print('\n'.join(out))
