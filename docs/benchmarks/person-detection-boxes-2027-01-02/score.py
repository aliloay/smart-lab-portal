"""Compute the five person-detection results again from the stored boxes and detections. No picture is needed.

    python score.py

A detection is right if its overlap (intersection over union) with a box is at least 0.5; each box is used once.
The interval is a 95 % bootstrap over blocks of up to two minutes, because neighbouring pictures show the same people.
"""
import collections
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))


def iou(a, b):
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    i = max(0, w) * max(0, h)
    return i / (a[2] * a[3] + b[2] * b[3] - i) if i else 0.0


def match(boxes, dets):
    found, extra = [False] * len(boxes), 0
    for d in sorted(dets, key=lambda x: -x[0]):
        best = max(((iou(d[1:5], b), i) for i, b in enumerate(boxes) if not found[i]), default=(0, -1))
        if best[0] >= 0.5:
            found[best[1]] = True
        else:
            extra += 1
    return len(boxes), sum(found), extra


def rates(rows):
    n, tp, fp = (sum(r[k] for r in rows) for k in range(3))
    return tp / n, tp / (tp + fp)


def interval(blocks, key, runs=10000):
    names, rnd = sorted(blocks), random.Random(20261229)
    v = sorted(rates([r for _ in names for r in blocks[rnd.choice(names)]])[key] for _ in range(runs))
    return v[int(.025 * runs)], v[int(.975 * runs) - 1]


for name in ('first', 'later'):
    data = json.load(open(os.path.join(HERE, name + '.json'), encoding='utf-8'))
    for kind in data[0]['boxes']:
        blocks, rows, same, near = collections.defaultdict(list), [], 0, 0
        for p in data:
            r = match(p['boxes'][kind], p['detections'])
            rows.append(r)
            blocks[p['block']].append(r)
            d = abs(len(p['boxes'][kind]) - len(p['detections']))
            same, near = same + (d == 0), near + (d <= 1)
        rec, pre = rates(rows)
        a, b = interval(blocks, 0), interval(blocks, 1)
        print(f"{name} / {kind}: {len(rows)} pictures, {sum(r[1] for r in rows)} of {sum(r[0] for r in rows)} people, "
              f"recall {rec:.3f} ({a[0]:.3f}-{a[1]:.3f}), precision {pre:.3f} ({b[0]:.3f}-{b[1]:.3f}), "
              f"number of people exact in {same}, within one in {near}")
