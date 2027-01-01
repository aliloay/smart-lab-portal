"""Score the stored detections against the author's boxes, exactly as PROTOCOL.md says. Writes results/score.json and score.txt.
SCORE_DIR = other folder (only for the self-test with made-up boxes)."""
import collections
import csv
import json
import os
import random

T = os.environ.get('SCORE_DIR') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SMALL = 60


def iou(a, b):
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    i = max(0, w) * max(0, h)
    return i / (a[2] * a[3] + b[2] * b[3] - i) if i else 0.0


def score(labels, dets):
    """labels: [(box, kind)], dets: [(conf, box)]; returns the found flag per counted label, and the number of extra boxes."""
    good = [(b, k) for b, k in labels if k != 'unsure']
    skip = [b for b, k in labels if k == 'unsure']
    found, extra = [False] * len(good), 0
    for _, d in sorted(dets, key=lambda x: -x[0]):
        best = max(((iou(d, b), i) for i, (b, _) in enumerate(good) if not found[i]), default=(0, -1))
        if best[0] >= 0.5:
            found[best[1]] = True
        elif not any(iou(d, b) >= 0.5 for b in skip):
            extra += 1
    return [(b, k, f) for (b, k), f in zip(good, found)], extra


def total(rows):
    n = sum(len(r['people']) for r in rows)
    tp = sum(f for r in rows for _, _, f in r['people'])
    fp = sum(r['extra'] for r in rows)
    return {'pictures': len(rows), 'people': n, 'found': tp, 'missed': n - tp, 'extra': fp,
            'recall': round(tp / n, 3) if n else None, 'precision': round(tp / (tp + fp), 3) if tp + fp else None}


def interval(rows, key, runs=10000):
    blocks = collections.defaultdict(list)
    for r in rows:
        blocks[r['block']].append(r)
    names, rnd, out = sorted(blocks), random.Random(20261229), []
    for _ in range(runs):
        v = total([r for _ in names for r in blocks[rnd.choice(names)]])[key]
        if v is not None:
            out.append(v)
    out.sort()
    return [out[int(.025 * len(out))], out[int(.975 * len(out)) - 1]], len(names)


def main():
    det = json.load(open(os.path.join(T, 'results', 'detections_gpu.json')))
    det = det.get('detections', det)
    rows, open_, unsure = [], [], 0
    for f in csv.DictReader(open(os.path.join(T, 'frames.csv'), encoding='utf-8')):
        try:
            lab = json.load(open(os.path.join(T, 'labels', f['name'] + '.json')))
        except OSError:
            lab = {}
        if not lab.get('done'):
            open_.append(f['name'])
            continue
        s = int(f['small_width']) / int(f['width'])
        labels = [([v * s for v in (b.get('box') or b.get('xywh'))], b['kind']) for b in lab['boxes']]
        unsure += sum(k == 'unsure' for _, k in labels)
        people, extra = score(labels, [(d[0], d[1:5]) for d in det[f['name']]])
        rec = f['name'].rsplit('_', 1)[0]
        rows.append({'name': f['name'], 'camera': f['camera'], 'day': f['day'], 'block': f"{rec}/{int(f['second']) // 120}",
                     'people': people, 'extra': extra})
    if open_:
        print(f'NOT FINISHED: {len(open_)} pictures have no finished boxes yet. No result is computed.')
        return
    out = {'all': total(rows), 'not_sure_boxes': unsure}
    for k in ('recall', 'precision'):
        out['all'][k + '_95'], out['blocks'] = interval(rows, k)
    for k in ('camera', 'day'):
        for v in sorted({r[k] for r in rows}):
            out[v] = total([r for r in rows if r[k] == v])
    everyone = [p for r in rows for p in r['people']]
    for name, test in (('partly hidden', lambda p: p[1] == 'hidden'), ('not hidden', lambda p: p[1] == 'normal'),
                       ('lower than 60 px', lambda p: p[0][3] < SMALL), ('60 px or higher', lambda p: p[0][3] >= SMALL)):
        part = [p for p in everyone if test(p)]
        out[name] = {'people': len(part), 'found': sum(p[2] for p in part),
                     'recall': round(sum(p[2] for p in part) / len(part), 3) if part else None}
    out['pictures_without_people'] = sum(not r['people'] for r in rows)
    out['per_picture'] = {r['name']: [len(r['people']), sum(p[2] for p in r['people']), r['extra']] for r in rows}
    json.dump(out, open(os.path.join(T, 'results', 'score.json'), 'w'), indent=1)
    text = '\n'.join(f'{k}: {v}' for k, v in out.items() if k != 'per_picture')
    open(os.path.join(T, 'results', 'score.txt'), 'w', encoding='utf-8').write(text + '\n')
    print(text)


if __name__ == '__main__':
    main()
