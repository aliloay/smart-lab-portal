// Front plate of the reusable bin, 29 Dec 2026 (owner's sketch): see gen_cover.py for the numbers and where they come from.
// Compiled INSTEAD of DockParts.cs, with the helpers in door_enclosure/Build.cs and env_enclosure/EnvParts.cs.
// Frame = the dock assembly: +X = user, Y up, +Z = wire box. Sketches: Top family (x, -z), Front family (x, y), Right family (-z, y).
using System;
using System.Collections.Generic;
using SolidWorks.Interop.sldworks;
using SolidWorks.Interop.swconst;

public partial class Builder
{
    static partial void BuildDockKind(P p, string outDir, string which)
    {
        if (which == "all" || which == "cover") BuildFrontCover(p, outDir);
        if (which == "all" || which == "refs") { BuildModulesReference(p, outDir); BuildBinLidReference(p, outDir); }
    }

    static void HLoops(List<object> loops)
    {
        foreach (var lo in loops)
        {
            var l = (List<object>)lo; int n = l.Count;
            for (int i = 0; i < n; i++)
            {
                var a = (List<object>)l[i]; var b = (List<object>)l[(i + 1) % n];
                doc.SketchManager.CreateLine(Convert.ToDouble(a[0]) * MM, -Convert.ToDouble(a[1]) * MM, 0, Convert.ToDouble(b[0]) * MM, -Convert.ToDouble(b[1]) * MM, 0);
            }
        }
    }
    static double[] HXZ(object o) { var a = (List<object>)o; return new[] { Convert.ToDouble(a[0]), Convert.ToDouble(a[1]) }; }
    static void Poly2(params double[][] q)
    { for (int i = 0; i < q.Length; i++) { var a = q[i]; var b = q[(i + 1) % q.Length]; doc.SketchManager.CreateLine(a[0] * MM, a[1] * MM, 0, b[0] * MM, b[1] * MM, 0); } }

    /// Blind cut in the direction that removes more; stops the build when it removes nothing. draft: outward angle in degrees.
    static void CutMax(Feature sketch, double depth, string what, double draft = 0)
    {
        double v0 = Volume(); var removed = new double[2]; bool dr = draft > 0; double da = draft * Math.PI / 180;
        for (int k = 0; k < 3; k++)
        {
            bool flip = k == 2 ? removed[1] > removed[0] : k == 1;
            doc.ClearSelection2(true); sketch.Select2(false, 0);
            var f = doc.FeatureManager.FeatureCut4(true, false, flip, (int)swEndConditions_e.swEndCondBlind, 0, depth * MM, 0, dr, false, dr, false, da, 0,
                false, false, false, false, false, true, true, true, true, false, 0, 0, false, false);
            double rem = f == null ? 0 : v0 - Volume();
            if (k == 2) { if (f == null || rem < 1e-10) throw new Exception(what + ": cut removed nothing"); f.Name = what; L(string.Format("  ok {0}: {1:0.00} cm3 removed (other way {2:0.00})", what, rem * 1e6, Math.Min(removed[0], removed[1]) * 1e6)); return; }
            removed[k] = rem;
            if (f != null) { doc.ClearSelection2(true); f.Select2(false, 0); doc.EditDelete(); }
        }
    }
    /// Cut half of the depth to each side of the sketch: no direction to choose.
    static void CutMid(Feature sketch, double depth, string what)
    {
        double v0 = Volume(); doc.ClearSelection2(true); sketch.Select2(false, 0);
        var f = doc.FeatureManager.FeatureCut4(true, false, false, (int)swEndConditions_e.swEndCondMidPlane, 0, depth * MM, 0, false, false, false, false, 0, 0,
            false, false, false, false, false, true, true, true, true, false, 0, 0, false, false);
        if (f == null || v0 - Volume() < 1e-10) throw new Exception(what + ": cut removed nothing"); f.Name = what; L(string.Format("  ok {0}: {1:0.00} cm3 removed", what, (v0 - Volume()) * 1e6));
    }
    /// Boss half of the depth to each side of the sketch: no direction to choose.
    static void BossMid(Feature sketch, double depth, string what)
    {
        doc.ClearSelection2(true); sketch.Select2(false, 0);
        var f = doc.FeatureManager.FeatureExtrusion2(true, false, false, (int)swEndConditions_e.swEndCondMidPlane, 0, depth * MM, 0,
            false, false, false, false, 0, 0, false, false, false, false, true, true, true, 0, 0, false);
        if (f == null) throw new Exception(what + ": no block"); f.Name = what; L("  ok " + what);
    }
    /// Boss that must keep the part inside lo..hi on one axis (0 x, 1 y, 2 z): picks the direction, stops when neither fits.
    static void Boss(Feature sketch, double depth, string what, int axis, double lo, double hi)
    {
        double v0 = Volume();
        for (int k = 0; k < 2; k++)
        {
            doc.ClearSelection2(true); sketch.Select2(false, 0);
            var f = doc.FeatureManager.FeatureExtrusion2(true, false, k == 1, (int)swEndConditions_e.swEndCondBlind, 0, depth * MM, 0,
                false, false, false, false, 0, 0, false, false, false, false, true, true, true, 0, 0, false);
            if (f == null) continue;
            var bx = (double[])((PartDoc)doc).GetPartBox(true);
            if (bx[axis] / MM > lo - 0.02 && bx[axis + 3] / MM < hi + 0.02 && Volume() > v0 + 1e-12) { f.Name = what; L("  ok " + what); return; }
            doc.ClearSelection2(true); f.Select2(false, 0); doc.EditDelete();
        }
        throw new Exception(what + ": no direction fits");
    }
    static void TextLeft(double x, double y, string t, double h)
    {
        var st = (SketchText)doc.InsertSketchText(x * MM, y * MM, 0, t, 1, 0, 0, 100, 100); if (st == null) throw new Exception("text " + t);
        var tf = (TextFormat)st.GetTextFormat(); tf.CharHeight = h * MM; tf.Bold = true; st.SetTextFormat(false, tf);
    }
    static void RoundEdge(double[] q, double r, string what)
    {
        Entity best = null; double bd = 1e9;
        foreach (var bo in (object[])((PartDoc)doc).GetBodies2((int)swBodyType_e.swSolidBody, true))
            foreach (var eo in (object[])((Body2)bo).GetEdges())
            {
                var cp = (double[])((Edge)eo).GetClosestPointOn(q[0] * MM, q[1] * MM, q[2] * MM); if (cp == null) continue;
                double d = Math.Sqrt(Math.Pow(cp[0] / MM - q[0], 2) + Math.Pow(cp[1] / MM - q[1], 2) + Math.Pow(cp[2] / MM - q[2], 2));
                if (d < bd) { bd = d; best = (Entity)eo; }
            }
        double v0 = Volume(); object f = null; doc.ClearSelection2(true);
        if (best != null && bd < 0.05) { var sd = ((SelectionMgr)doc.SelectionManager).CreateSelectData(); sd.Mark = 1; if (best.Select4(false, sd)) f = doc.FeatureManager.FeatureFillet(195, r * MM, 0, 0, null, null, null); }
        if (f == null || Volume() >= v0) L("WARNING: " + what + " not rounded (nearest edge " + bd.ToString("0.00") + " mm away)"); else { ((Feature)f).Name = what; L("  ok " + what); }
    }

    static void BuildFrontCover(P p, string dir)
    {
        var H = p.O("hood"); var C = H.O("lcd"); var N = H.O("nfc"); var F = p.O("fasteners");
        double y0 = H.N("y_bot"), y1 = H.N("y_top"), yr = y1 - H.N("roof"), w = H.N("wall"), xi = H.N("x_in"), r2 = Math.Sqrt(2);
        double cx = C.N("x"), cz = C.N("zc"), ch = C.N("half"), cl = C.N("y_low"), ct = C.N("wall"), cy = C.N("yc");
        double nx = N.N("x"), nz = N.N("zc"), nh = N.N("half"), nl = N.N("y_low"), nu = N.N("y_high"), nt = N.N("wall"), ny = N.N("yc");
        NewPart(); Feature sk;
        // 1. solid: the base curve going up, a flat face for the LCD and one for the NFC, both running back into the curve at 45 degrees
        Open(Plane("Top Plane", y0)); HLoops(H.A("outer")); sk = Close(); Boss(sk, y1 - y0, "Curve", 1, y0, y1);
        Open(Plane("Front Plane", cz)); Poly2(new[] { xi, y1 }, new[] { cx, y1 }, new[] { cx, cl }, new[] { xi, cl - (cx - xi) }); sk = Close();
        BossMid(sk, 2 * ch, "LCD face");
        Open(Plane("Front Plane", nz)); Poly2(new[] { xi, nu + (nx - xi) }, new[] { nx, nu }, new[] { nx, nl }, new[] { xi, nl - (nx - xi) }); sk = Close();
        BossMid(sk, 2 * nh, "NFC face");
        RoundEdge(new[] { cx, cy, cz - ch }, 4, "LCD face right edge"); RoundEdge(new[] { cx, cy, cz + ch }, 4, "LCD face left edge");
        RoundEdge(new[] { nx, ny, nz - nh }, 2, "NFC face right edge"); RoundEdge(new[] { nx, ny, nz + nh }, 2, "NFC face left edge");
        // 2. make room for the parts already printed: wire box with its lid, pedal cover with its screws
        Open(Plane("Top Plane", y0 - 1)); HLoops(H.A("low150")); sk = Close(); CutMax(sk, H.N("y150") - y0 + 1, "Room for the wire box");
        Open(Plane("Top Plane", y0 - 1)); HLoops(H.A("low154")); sk = Close(); CutMax(sk, H.N("y154") - y0 + 1, "Room for the box lid");
        // 3. hollow, open to the bin and underneath
        Open(Plane("Top Plane", y0 - 1)); HLoops(H.A("hollow")); sk = Close(); CutMax(sk, yr - y0 + 1, "Hollow");
        double k = w * r2, xc = cx - ct, a = cl - cx + k, xn = nx - nt, b0 = nl - nx + k, b1 = nu + nx - k;
        Open(Plane("Front Plane", cz)); Poly2(new[] { xi, yr }, new[] { xc, yr }, new[] { xc, xc + a }, new[] { xi, xi + a }); sk = Close(); CutMid(sk, 2 * (ch - w), "LCD room");
        Open(Plane("Front Plane", nz)); Poly2(new[] { xi, b1 - xi }, new[] { xn, b1 - xn }, new[] { xn, xn + b0 }, new[] { xi, xi + b0 }); sk = Close(); CutMid(sk, 2 * (nh - w), "NFC room");
        Open(Plane("Top Plane", y0 - 1)); HLoops(H.A("bin_clear")); sk = Close(); CutMax(sk, y1 - y0 + 2, "Bin clearance");
        Open(Plane("Top Plane", y0 - 1)); HLoops(H.A("cover")); sk = Close(); CutMax(sk, H.N("y_cover") - y0 + 1, "Around the pedal cover");
        Open(Plane("Top Plane", y0 - 1)); foreach (var o in H.A("ear_screws")) { var q = HXZ(o); Circle(q[0], -q[1], H.N("ear_head_d")); } sk = Close();
        CutMax(sk, H.N("ear_head_top") - y0 + 1, "Pedal cover screw heads");
        // 4. LCD (consumables box): window, four bosses, pilots
        double hx = C.N("hole_dx") / 2, hy = C.N("hole_dy") / 2, bh = C.N("boss_h"); int[] pm = { -1, 1 };
        Open(Plane("Right Plane", cx)); Rect(-cz, cy, C.N("window_w"), C.N("window_h")); sk = Close(); CutMax(sk, ct + 0.5, "LCD window");
        Open(Plane("Right Plane", xc)); foreach (var i in pm) foreach (var j in pm) Circle(-cz + i * hx, cy + j * hy, C.N("boss_d")); sk = Close(); Boss(sk, bh, "LCD bosses", 0, -90, cx);
        Open(Plane("Right Plane", xc - bh)); foreach (var i in pm) foreach (var j in pm) Circle(-cz + i * hx, cy + j * hy, H.N("pilot_m25_d")); sk = Close(); CutMax(sk, bh + ct - 1.2, "LCD pilots");
        // 5. NFC (door box): 2.5 pocket behind a 1.5 skin, four islands, pilots, outline in front
        double ix = N.N("island_dx") / 2, iy = N.N("island_dy") / 2, m = N.N("tap_outline_margin"), g = N.N("tap_outline_groove");
        Open(Plane("Right Plane", xn)); Rect(-nz, ny, N.N("pocket_w"), N.N("pocket_h")); foreach (var i in pm) foreach (var j in pm) Circle(-nz + i * ix, ny + j * iy, N.N("island_d")); sk = Close();
        CutMax(sk, N.N("pocket_depth"), "NFC pocket");
        Open(Plane("Right Plane", xn)); foreach (var i in pm) foreach (var j in pm) Circle(-nz + i * ix, ny + j * iy, H.N("pilot_m25_d")); sk = Close(); CutMax(sk, N.N("pilot_depth"), "NFC pilots");
        Open(Plane("Right Plane", nx)); Rect(-nz, ny, N.N("pocket_w") + 2 * (m + g), N.N("pocket_h") + 2 * (m + g)); Rect(-nz, ny, N.N("pocket_w") + 2 * m, N.N("pocket_h") + 2 * m); sk = Close();
        CutMax(sk, H.N("groove_depth"), "NFC outline");
        // 6. lugs on the flat corners of the box's curved side, with two 45-degree ribs each; the box lid stays free
        foreach (var o in H.A("saddle_lugs"))
        {
            var e = new P((Dictionary<string, object>)o); double ex = e.N("x"), ez = e.N("z"), ze = e.N("z_end"), ey = H.N("y_saddle"); string s = ex < 0 ? " (back)" : " (front)";
            Open(Plane("Top Plane", ey)); HLoops(e.A("loop")); sk = Close(); Boss(sk, 4, "Lug" + s, 1, ey - 200, y1);
            foreach (var ro in e.A("ribs"))
            { var q = HXZ(ro); Open(Plane("Right Plane", q[0])); Poly2(new[] { -ze, ey + 3.9 }, new[] { -q[1], ey + 3.9 }, new[] { -q[1], ey + 3.9 + ze - q[1] }); sk = Close(); BossMid(sk, 1.6, "Lug rib" + s + " " + q[0]); }
            Open(Plane("Top Plane", ey - 1)); Circle(ex, -ez, F.N("screw_clear_d")); sk = Close(); CutMax(sk, 6, "Lug hole" + s);
        }
        // 7. words (raised as on the other boxes)
        foreach (var o in H.A("texts"))
        {
            var t = new P((Dictionary<string, object>)o);
            Open(Plane("Right Plane", t.N("x"))); TextLeft(-cz - t.N("w") / 2, t.N("y"), t.S("t"), t.N("h")); sk = Close();
            Boss(sk, H.N("raised"), "Text " + t.S("t"), 0, -90, cx + H.N("raised"));
        }
        var bodies = (object[])((PartDoc)doc).GetBodies2((int)swBodyType_e.swSolidBody, true); L("  bodies: " + bodies.Length);
        Save(dir, Prefix + "_FrontCover");
        foreach (var vw in new[] { new object[] { "*Right", swStandardViews_e.swRightView, "_user" }, new object[] { "*Front", swStandardViews_e.swFrontView, "_side" }, new object[] { "*Left", swStandardViews_e.swLeftView, "_behind" }, new object[] { "*Bottom", swStandardViews_e.swBottomView, "_below" } })
        { doc.ShowNamedView2((string)vw[0], (int)vw[1]); doc.ViewZoomtofit2(); doc.SaveBMP(System.IO.Path.Combine(dir, Prefix + "_FrontCover" + vw[2] + ".bmp"), 1400, 1000); }
    }

    /// Boards as blocks where they sit in the plate: for the overlap check and the pictures only.
    static void BuildModulesReference(P p, string dir)
    {
        var H = p.O("hood"); var C = H.O("lcd"); var N = H.O("nfc"); NewPart();
        Action<double, double, double, double, double, double, string> box = (x0, x1, yb, yt, z0, z1, what) => {
            Open(Plane("Right Plane", (x0 + x1) / 2)); RectXY(-z0, yb, -z1, yt); var sk = Close(); BossMid(sk, x1 - x0, what); };
        double xb = C.N("x") - C.N("wall") - C.N("boss_h") - 0.02, cy = C.N("yc"), cz = C.N("zc"), xn = N.N("x") - N.N("wall") - 0.02, ny = N.N("yc"), nz = N.N("zc");
        box(xb - 14, xb, cy - 1, cy + 18, cz - 4, cz + 38, "LCD adapter"); box(xb - 1.6, xb, cy - 18, cy + 18, cz - 40, cz + 40, "LCD board");
        box(xb, C.N("x") - 0.1, cy - 12.06, cy + 12.06, cz - 36.9, cz + 36.9, "LCD frame"); box(xb - 9, xb - 3, cy + 2, cy + 14, cz + 38, cz + 52, "LCD plug");
        box(xn - 1.6, xn, ny - 20.1, ny + 20.1, nz - 21.3, nz + 21.3, "NFC board"); box(xn - 7, xn - 1.6, ny - 15, ny + 15, nz - 14, nz + 18, "NFC parts"); box(xn - 7, xn - 1, ny - 6, ny + 6, nz + 21.3, nz + 38, "NFC plug");
        Save(dir, Prefix + "_ModulesReference");
    }
    static void BuildBinLidReference(P p, string dir)
    {
        var B = p.O("hood").O("bin_lid"); double y = B.N("y0"), h = B.N("h"); var hb = B.A("hinge"); NewPart();
        Open(Plane("Top Plane", y)); HLoops(B.A("loop")); var sk = Close(); Boss(sk, h, "Bin lid", 1, y, y + h);
        Open(Plane("Top Plane", y)); RectXY(Convert.ToDouble(hb[0]), -Convert.ToDouble(hb[2]), Convert.ToDouble(hb[1]), -Convert.ToDouble(hb[3])); sk = Close(); Boss(sk, h - 4, "Hinge block", 1, y, y + h);
        Save(dir, Prefix + "_BinLidReference");
    }
}
