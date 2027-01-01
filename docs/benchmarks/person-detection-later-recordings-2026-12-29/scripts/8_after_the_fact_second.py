"""Second drawing. After-the-fact look at the misses (written AFTER the score was known, so it is not part of the fixed test).
Pairs each labelled person with the best detection, one to one, at several overlap limits; labels, detections and the 0.5 score stay unchanged."""
import csv, json, os, sys, statistics, importlib.util
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sp = importlib.util.spec_from_file_location('s', os.path.join(T, 'scripts', '3_score.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
det = json.load(open(os.path.join(T, 'results', 'detections_gpu.json'))); det = det.get('detections', det)
P = []
for f in csv.DictReader(open(os.path.join(T, 'frames.csv'), encoding='utf-8')):
    lab = json.load(open(os.path.join(T, 'second_pass', 'labels', f['name'] + '.json')))
    s = int(f['small_width']) / int(f['width'])
    P.append((f['name'], [([v * s for v in b['xywh']], b['kind']) for b in lab['boxes']], [(d[0], d[1:5]) for d in det[f['name']]]))
def match(lim):
    tp = fp = n = 0
    for _, L, D in P:
        used = set(); n += len(L)
        for _, d in sorted(D, key=lambda x: -x[0]):
            b = max(((m.iou(d, l), i) for i, (l, _) in enumerate(L) if i not in used), default=(0, -1))
            if b[0] >= lim and b[0] > 0: used.add(b[1]); tp += 1
            else: fp += 1
    return tp, n, fp
out = {'limits': {}}
for lim in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7):
    tp, n, fp = match(lim); out['limits'][lim] = [tp, n - tp, fp, round(tp / n, 3), round(tp / (tp + fp), 3)]
    print(lim, 'found', tp, 'missed', n - tp, 'extra', fp, 'recall', round(tp / n, 3), 'precision', round(tp / (tp + fp), 3))
# leftovers of the fixed 0.5 score: what do they touch?
miss = []; ext = []; pairs = []; wr = []; hr = []
for name, L, D in P:
    used = {}; left = []
    for _, d in sorted(D, key=lambda x: -x[0]):
        b = max(((m.iou(d, l), i) for i, (l, _) in enumerate(L) if i not in used), default=(0, -1))
        if b[0] >= 0.5: used[b[1]] = d; pairs.append(b[0]); l = L[b[1]][0]; wr.append(l[2] / d[2]); hr.append(l[3] / d[3])
        else: left.append(d)
    for i, (l, k) in enumerate(L):
        if i not in used: miss.append((max((m.iou(l, d) for d in left), default=0), max((m.iou(l, d) for _, d in D), default=0), k, l[3]))
    for d in left: ext.append((max((m.iou(l, d) for i, (l, _) in enumerate(L) if i not in used), default=0), max((m.iou(l, d) for l, _ in L), default=0)))
q = lambda v: [round(x, 2) for x in statistics.quantiles(v, n=4)]
print('right pairs', len(pairs), 'overlap quartiles', q(pairs), 'label/detection width', q(wr), 'height', q(hr))
print('missed', len(miss), 'touching an unused detection: >=0.3', sum(a >= .3 for a, *_ in miss), '0.1-0.3', sum(.1 <= a < .3 for a, *_ in miss), '<0.1', sum(a < .1 for a, *_ in miss))
print('  of those <0.1: no detection near at all', sum(a < .1 and b < .1 for a, b, *_ in miss), 'hidden', sum(a < .1 and k == 'hidden' for a, b, k, h in miss), 'lower than 60', sum(a < .1 and h < 60 for a, b, k, h in miss))
print('extra', len(ext), 'touching a missed person: >=0.3', sum(a >= .3 for a, _ in ext), '0.1-0.3', sum(.1 <= a < .3 for a, _ in ext), 'on an already found person (>=0.3)', sum(a < .1 and b >= .3 for a, b in ext), 'touching nobody', sum(b < .1 for _, b in ext))
json.dump(out, open(os.path.join(T, 'second_pass', 'results', 'after_the_fact.json'), 'w'), indent=1)
