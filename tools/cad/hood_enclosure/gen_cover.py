# Front plate of the reusable bin (29 Dec 2026, owner's sketch): the curve of the printed base goes up to just under the bin's
# lid, LCD at the top, NFC below it behind the door box's 1.5 mm skin, and at the top the same curve goes on to the left over
# the wire box, so no wire is in view. One part. Two lugs stand on the flat corners of the box's curved side (screw or glue);
# the box lid stays free: its four screws are open and it slides out from under the plate. All numbers come from the printed parts: ..\dock_enclosure (curve, box, pedal cover), ..\bin_enclosure
# (LCD) and ..\door_enclosure (NFC). Reads them, never writes them. Frame = dock assembly: +X = user, Y up, +Z = wire box.
# Run: py -I gen_cover.py
import json, os
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
rd = lambda *p: json.load(open(os.path.join(HERE, "..", *p), encoding="utf-8"))
dock, cons, door = rd("dock_enclosure", "params.json"), rd("bin_enclosure", "params.json"), rd("door_enclosure", "params.json")
g, E, F = dock["geometry"], dock["envelope"], dock["fasteners"]
body = next(p for p in dock["assembly_parts"] if p["name"] == "Body"); TX, TZ = body["x"], body["z"]
R, OX, OZ, NX, NZ = 10, -150.0, -150.0, 3300, 3300
def ras(loop):
    m = np.zeros((NZ, NX), np.uint8); cv2.fillPoly(m, [np.array([[round((x - OX) * R), round((z - OZ) * R)] for x, z in loop], np.int32)], 255); return m
def grow(m, d): return np.where(cv2.distanceTransform(255 - m, cv2.DIST_L2, 5) / R <= d, 255, 0).astype(np.uint8)
def loops(m, eps=0.10):
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); out = []
    for c in cs:
        if cv2.contourArea(c) < 40 * R * R * 0.01: continue
        out.append([[round(p[0] / R + OX, 2), round(p[1] / R + OZ, 2)] for p in cv2.approxPolyDP(c, eps * R, True).reshape(-1, 2)])
    return out
def rect(x0, z0, x1, z1): return ras([[x0, z0], [x1, z0], [x1, z1], [x0, z1]])

zc = round((g["ears"][0][1] + g["ears"][1][1]) / 2, 2)          # middle of the pedal cover = middle of the plate
bodyx = [TX - E["width"] / 2, TX + E["width"] / 2]; lidY = E["height"] + dock["lid"]["thickness"]
B = grow(ras(g["bin_body"][0]), 0)
# Ruler photos of 29 Dec 2026 (+-2 mm): just under the lid the bin is about 185 wide and 151 deep (base trace 182 x 144) and the
# lower edge of the lid is 225 to 233 above the table. Worst case: all 7 mm of the extra depth lie in front.
BULGE_X, BULGE_Z, BIN_TOP = 7.0, 1.5, 225.0
gap, D, wall = 11.0, 18.0, 3.0
top, bot, roof = 214.0, 19.0, 3.0
z_right, x_back, z_back = zc - 58, -84.0, 56.0
xs = [x for x, z in g["bin_body"][0]]; xfront = max(xs)
window = cv2.bitwise_or(rect(0, z_right, 140, 140), rect(x_back, z_back, 0, 140))
inner_window = cv2.bitwise_or(rect(0, z_right + wall, 140, 140), rect(x_back - 5, z_back - 5, 0, 140))
outer = cv2.bitwise_and(grow(B, D), window)
hollow = cv2.bitwise_and(grow(B, D - wall), inner_window)
clear = cv2.bitwise_or(grow(B, gap), rect(-140, -140, 0, z_back) if False else np.zeros_like(B))
sad = ras([[x + TX, z + TZ] for x, z in g["saddle"]]); box = rect(bodyx[0], TZ, bodyx[1], TZ + E["depth"])
low150 = cv2.bitwise_or(cv2.bitwise_or(grow(sad, 0.6), grow(box, 0.6)), cv2.bitwise_or(rect(-140, -140, 0, 170), rect(-140, 63.2, 62.6, 170)))
low154 = grow(box, 0.6)
ears = [[x, z] for x, z in g["ears"]]
em = np.zeros_like(B)
for x, z in ears: cv2.circle(em, (round((x - OX) * R), round((z - OZ) * R)), round(g["ear_d"] / 2 * R), 255, -1)
cover = grow(cv2.bitwise_or(cv2.bitwise_or(ras(g["cover"][0]), em), cv2.bitwise_or(ras(g["hood_walls"][0]), grow(ras(g["rim"][0]), 0) if False else np.zeros_like(B))), 0.5)
cy = g["cover_y"] + g["cover_t"]

LC, NF = cons["lcd"], door["nfc"]
xl = round(xfront + 9.0 + 14.0 + 1.6 + LC["boss_h"] + 3.0, 1)     # bin + air + LCD adapter + board + boss + wall
xn = round(xfront + D + 1.0, 1)
H = {"_status": "VERSION 2, 2026-12-29, owner's sketch. Not printed.", "y_bot": bot, "y_top": top, "roof": roof, "wall": wall, "zc": zc,
     "outer": loops(outer), "hollow": loops(hollow), "bin_clear": loops(clear), "low150": loops(low150), "low154": loops(low154), "cover": loops(cover),
     "y150": E["height"] + 0.2, "y154": lidY + 1.0, "y_saddle": float(E["height"]), "y_cover": cy + 0.3, "x_in": 58.0,
     "ear_screws": ears, "ear_head_d": 10.0, "ear_head_top": cy + 6.0,
     "lcd": {"x": xl, "zc": zc, "half": 56.0, "y_low": 162.0, "yc": 184.0, "wall": 3.0, **{k: LC[k] for k in ("window_w", "window_h", "hole_dx", "hole_dy", "boss_d", "boss_h")}, "pcb_w": 80.0, "pcb_h": 36.0, "back_d": 14.0},
     "nfc": {"x": xn, "zc": zc, "half": 42.0, "y_low": 70.0, "y_high": 140.0, "yc": 113.0, "wall": NF["pocket_depth"] + NF["front_skin"], **{k: NF[k] for k in ("pocket_w", "pocket_h", "pocket_depth", "island_d", "island_dx", "island_dy", "pilot_depth", "tap_outline_margin", "tap_outline_groove")}},
     "pilot_m25_d": cons["fasteners"]["pilot_m25_d"], "groove_depth": door["front_panel"]["engrave_depth"], "raised": door["front_panel"]["raised_height"],
     "texts": [{"t": "REUSABLE BIN", "h": 7.0, "w": 60.7, "y": 204.8, "x": xl}, {"t": "SCAN ITEM", "h": 5.5, "w": 38.9, "y": 76.5, "x": xn}],
     "saddle_lugs": [], "bin_lid": {"y0": 228.0, "h": 24.1, "loop": loops(grow(B, 4.5)), "hinge": [-100.0, -70.0, -58.0, 48.0]}}
# two lugs on the flat corners of the box's curved side (top y 150, beside the lid, never on it): the lid opens without touching
# the plate. 12 wide, 4 thick, two 45-degree ribs each (washer 7 and screwdriver pass between them; prints without support).
free = cv2.bitwise_and(sad, rect(-140, 0, 140, TZ - 0.6)); ring_out = grow(B, D)
room = np.minimum(cv2.distanceTransform(free, cv2.DIST_L2, 5), cv2.distanceTransform(255 - ring_out, cv2.DIST_L2, 5)) / R
for a, b in ((-140, 0), (0, 140)):
    m = room * (rect(a, 0, b, 140) > 0); iz, ix = np.unravel_index(np.argmax(m), m.shape); x, z = round(ix / R + OX, 1), round(iz / R + OZ, 1)
    lug = cv2.bitwise_and(rect(x - 6, 40, x + 6, TZ - 0.6), cv2.bitwise_not(grow(B, D - wall + 0.2)))
    ribs = []
    for xr in (x - 5.2, x + 5.2):
        ci = round((xr - OX) * R); zz = lambda q: q[round((40 - OZ) * R):, ci].nonzero()[0].max() / R + 40      # outer z of a shape at this x
        ribs.append([round(xr, 2), round((zz(ring_out) + zz(grow(B, D - wall))) / 2, 2)])
    H["saddle_lugs"].append({"x": x, "z": z, "loop": loops(lug), "ribs": ribs, "z_end": round(TZ - 0.6, 2), "room": round(float(m.max()), 1)})
prm = {"_about": "generated by gen_cover.py - do not edit by hand", "kind": "dock", "name_prefix": "BinDock", "inside_views": False, "envelope": E, "fasteners": F,
       "print": dock["print"], "hood": H, "components": dock["components"],
       "assembly_parts": dock["assembly_parts"] + [{"name": n, "x": 0, "y": 0, "z": 0} for n in ("FrontCover", "ModulesReference", "BinLidReference")]}
json.dump(prm, open(os.path.join(HERE, "params.json"), "w", encoding="utf-8"), indent=1)
print("LCD face x %.1f, NFC face x %.1f, middle z %.1f, bin front x %.1f" % (xl, xn, zc, xfront))
print("loops outer %d hollow %d clear %d low150 %d cover %d" % tuple(len(H[k]) for k in ("outer", "hollow", "bin_clear", "low150", "cover")), [len(l) for l in H["outer"] + H["hollow"]])
a = np.array(H["outer"][0]); print("footprint x %.1f..%.1f z %.1f..%.1f height %.0f" % (a[:, 0].min(), max(a[:, 0].max(), xl), a[:, 1].min(), a[:, 1].max(), top - bot))
def bulged(y):                                                     # bin outline at height y in the worst case
    f = y / BIN_TOP; m = grow(B, BULGE_Z * f); n = round(BULGE_X * f * R); return cv2.dilate(m, np.ones((1, n + 1), np.uint8), anchor=(n, 0)) if n else m
def air(shape, y): return round(float((cv2.distanceTransform(255 - bulged(y), cv2.DIST_L2, 5) / R)[shape > 0].min()), 1)
ring = cv2.subtract(outer, cv2.bitwise_or(hollow, clear)); lip = cv2.subtract(outer, clear)
lb, nb = xl - 3.0 - LC["boss_h"] - 14.0, xn - NF["pocket_depth"] - NF["front_skin"] - 7.0        # rear of the LCD adapter; of the NFC board with its pins
print("bin front at y 214: x %.1f, at 140: x %.1f" % tuple(np.nonzero(bulged(y).any(0))[0].max() / R + OX for y in (214, 140)))
print("air to the bin in the worst case: top edge %.1f, wall %.1f, LCD rear %.1f, NFC rear %.1f mm" % (air(lip, top), air(ring, top - roof), air(rect(lb, zc - 40, lb + 1, zc + 40), 202), air(rect(nb, zc - 21, nb + 1, zc + 21), 135)))
print("lugs", [(e["x"], e["z"], e["room"], e["ribs"], len(e["loop"])) for e in H["saddle_lugs"]])
im = np.full((NZ, NX, 3), 255, np.uint8)
im[cv2.subtract(cv2.subtract(outer, hollow), clear) > 0] = (190, 190, 190); im[cv2.bitwise_and(cv2.subtract(cv2.subtract(outer, hollow), clear), cv2.bitwise_not(low150)) > 0] = (90, 160, 90)
for k, c in (("bin_clear", (0, 0, 0)), ("cover", (0, 180, 200))):
    for l in H[k]: cv2.polylines(im, [np.array([[round((x - OX) * R), round((z - OZ) * R)] for x, z in l], np.int32)], True, c, 5)
for e in H["saddle_lugs"]:
    for l in e["loop"]: cv2.polylines(im, [np.array([[round((x - OX) * R), round((z - OZ) * R)] for x, z in l], np.int32)], True, (200, 0, 200), 5)
cv2.rectangle(im, (round((bodyx[0] - OX) * R), round((TZ - OZ) * R)), (round((bodyx[1] - OX) * R), round((TZ + 75 - OZ) * R)), (160, 0, 160), 5)
cv2.imwrite(os.path.join(HERE, "out", "plan.png"), cv2.resize(np.rot90(im), (1100, 1100), interpolation=cv2.INTER_AREA))
