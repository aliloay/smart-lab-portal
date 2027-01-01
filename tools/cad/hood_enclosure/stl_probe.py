# Reads a binary STL (mm) and lists where a line parallel to X crosses the part: py -I stl_probe.py <stl> y,z [y,z ...]
import sys, numpy as np
b = open(sys.argv[1], "rb").read(); n = int.from_bytes(b[80:84], "little")
t = np.frombuffer(b[84:84 + 50 * n], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))["v"].astype(float)
print("triangles", n, "box", t.reshape(-1, 3).min(0).round(2), t.reshape(-1, 3).max(0).round(2))
def hits(y, z):
    a, b_, c = t[:, 0], t[:, 1], t[:, 2]; d = (b_[:, 1] - a[:, 1]) * (c[:, 2] - a[:, 2]) - (c[:, 1] - a[:, 1]) * (b_[:, 2] - a[:, 2])
    ok = np.abs(d) > 1e-9; dd = np.where(ok, d, 1)
    u = ((y - a[:, 1]) * (c[:, 2] - a[:, 2]) - (c[:, 1] - a[:, 1]) * (z - a[:, 2])) / dd; v = ((b_[:, 1] - a[:, 1]) * (z - a[:, 2]) - (y - a[:, 1]) * (b_[:, 2] - a[:, 2])) / dd
    m = ok & (u >= 0) & (v >= 0) & (u + v <= 1); return np.unique((a[:, 0] + u * (b_[:, 0] - a[:, 0]) + v * (c[:, 0] - a[:, 0]))[m].round(2))
for q in sys.argv[2:]:
    y, z = map(float, q.split(",")); print(f"y {y:6.1f} z {z:6.1f}:", hits(y + 0.0137, z + 0.0171))
