"""How well do the author's two sets of boxes agree? One-to-one matching at overlap 0.5, largest overlap first. Writes second_pass/results/agreement.json."""
import importlib.util, json, os, statistics, sys
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sp = importlib.util.spec_from_file_location('s', os.path.join(T, 'scripts', '3_score.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
A, B = os.path.join(T, 'labels'), sys.argv[1] if len(sys.argv) > 1 else os.path.join(T, 'second_pass', 'labels')
n1 = n2 = both = 0; ov = []
for n in json.load(open(os.path.join(T, 'order.json'))):
    try: b = json.load(open(os.path.join(B, n + '.json')))
    except OSError: b = {}
    if not b.get('done'): sys.exit('NOT FINISHED')
    a = json.load(open(os.path.join(A, n + '.json')))
    a, b = [x['xywh'] for x in a['boxes'] if x['kind'] != 'unsure'], [x['xywh'] for x in b['boxes'] if x['kind'] != 'unsure']
    n1 += len(a); n2 += len(b); ua, ub = set(), set()
    for v, i, j in sorted(((m.iou(p, q), i, j) for i, p in enumerate(a) for j, q in enumerate(b)), reverse=True):
        if v > 0 and i not in ua and j not in ub: ua.add(i); ub.add(j); ov.append(v); both += v >= .5
out = {'first': n1, 'second': n2, 'agree_at_0.5': both, 'pairs': len(ov), 'overlap_quartiles': [round(x, 3) for x in statistics.quantiles(ov, n=4)]}
print(out)
if len(sys.argv) == 1: json.dump(out, open(os.path.join(T, 'second_pass', 'results', 'agreement.json'), 'w'))
