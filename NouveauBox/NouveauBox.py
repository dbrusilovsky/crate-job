"""
Art Nouveau Plank Crate (under-bed) -- CNC-cut plywood
Fusion 360 script: Utilities > Add-Ins > Scripts and Add-Ins > (+) > pick this folder > Run.

Every joint is an open notch on an EDGE -- no slots through the middle of a panel:
  2x end board  -- the pull face: ogee crest, hand hole, pierced tulip-and-whiplash
                   motif, open notches down both vertical edges for the planks and
                   along the bottom edge for the floor fingers
  8x long plank -- 4 per side, each a different height; every plank edge has its own
                   mix of dip, S-skew and ripple, so the gaps swell and pinch like
                   ribbons. Each end is a shouldered tab that drops into an end-board notch.
  1x floor      -- sits on the ground; finger joints on all four edges (long edges into
                   the bottom planks, short edges into the end boards)

Assembly: lower the two bottom planks onto the floor fingers, stand the upper
planks above them, then slide both end boards on from the ends (lowering them
onto the floor's end fingers). Glue everything.

All dimensions in mm. Edit the parameters and re-run.
"""
import math
import traceback

try:
    import adsk.core
    import adsk.fusion
except ImportError:  # lets the geometry be checked outside Fusion
    adsk = None

# ============================ PARAMETERS (mm) ============================
T = 20.0            # plywood thickness: measured 20 mm sheet (previous sheet was 12.8)
BIT_D = 6.35        # end mill for the cut-out (1/4") -- sets dogbone size; the V-carve clearing still uses the 1/8"
CLR = 0.15          # clearance per side in the floor slots

BOX_L = 14 * 25.4   # outside length (plank length) -- 14" deep under the bed
BOX_W = 10 * 25.4   # outside width (end boards) -- 10"
BOX_TOTAL_H = 7 * 25.4   # overall height including the end crests -- 7"
END_CREST = 14.0    # how far the end boards rise above the planks

PLANKS = (42.0, 30.0, 36.0, 26.0)   # plank heights at the ends, bottom to top
# One (dip, skew, ripple) per plank edge, bottom-to-top: bottom of plank 1, top of
# plank 1, bottom of plank 2, ... dip pulls the middle down, skew tilts it into an
# S (+ raises the left half), ripple adds two humps. The very first edge sits on
# the floor joint and must stay (0, 0, 0).
EDGE_WAVES = [(0, 0, 0), (4, 8, 0),
              (7, 11, 3), (11, -2, 6),
              (13, -7, 7), (20, -10, 0),
              (18, -8, 2), (22, -6, -1)]
TAB_SHOULDER = 5.0  # plank tab shoulders (lock the planks against the end boards)
FLOOR_FINGERS = 9   # finger count along each long floor edge (odd)
FLOOR_FINGERS_END = 5   # finger count along each short floor edge (odd)

HANDLE = (112.0, 34.0, 10.0)  # hand hole length, height (lily: pointed), gap below corner height
DECOR = 'art'       # end boards: 'art' (traced AI artwork from END_ART), 'lily', 'mixed',
                    # 'vcarve' (all carved lines), 'pierced', 'none'
END_ART = 'art_end_fullbleed.json'   # full-bleed V-carve for the end boards (alt: art_end_fullbleed_alt.json;
                                    # older bordered design: art_end_whiplash.json)
PLANK_ART = 'art_planks_fitted.json'  # composed for these exact plank shapes, full bleed (alt: art_planks_fitted_alt.json)
                                     # older: art_planks_whiplash_panel.json (sliced wallpaper), art_planks_whiplash.json (bent friezes)
MOTIF_SCALE = 1.0   # size of the end-board motif
MOTIF_BASE = 46.0   # where the bud stem starts (keep above the floor at T)
CREST_LINE_OFFSET = 8.0   # carved line following the crest, this far below the top edge
HAND_Y = 143.0      # lily design: height of the pointed hand hole's centre line
LILY_BASE = 50.0    # lily design: where the lily petals start
LEAF_Y = 30.0       # lily design: where the leaves leave the stem
FRAME_SIDE = 26.0   # carved frame: distance in from the side edges (mixed design)
FRAME_BOTTOM = 23.0 # carved frame: height of its bottom run
FRAME_TOP = 10.0    # carved frame: distance below the crest

PLANK_CUTOUTS = 'none'     # 'accent' = one slender sweep on ACCENT_PLANKS only,
                           # 'pods' = pods along every plank, 'none' = plain planks
ACCENT_PLANKS = (2,)       # which planks get the accent sweep (0 = bottom)
ACCENT_HW = 5.0            # half-width cap of the accent sweep (keeps it a line, not a hole)
PLANK_WEB = 7.0         # minimum wood left above and below each pod
PLANK_CUT_MAX = 95.0    # longest single pod; longer stretches get split
PLANK_CUT_BRIDGE = 16.0 # wood left between neighbouring pods
PLANK_CUT_MARGIN = 22.0 # keep pods this far from the end-board faces

# V-carving (outer faces only; every carve is a tapered stroke with pointed tips)
PLANK_VCARVE = 'art'    # 'art' (PLANK_ART friezes), 'lines' (flowing line + ribbon), 'none'
PLANK_TENDRILS = False  # little spiral tendrils on the widest planks
PLANK_EDGE_BEVEL = False # (off: the full-bleed art already runs off the edges) tapering V-bevel along the wavy top edge of every plank
CUTOUT_STYLE = 'bevel'  # how through-cuts are dressed: 'bevel' (tapering V-bevel on the edge),
                        # 'echo' (carved line following them), 'both', 'none'
VBIT_ANGLE = 90.0       # included angle of your V-bit: 90 or 60
VCARVE_MAX_DEPTH = 3.5  # deepest the bit may go (wide strokes are capped to respect this)
VCARVE_MAX_W = 7.0      # widest line
VCARVE_MARGIN = 5.0     # wood kept between a carve and the part edge
GROOVE_PREVIEW = True   # also cut the V-grooves into the Fusion bodies (looks only;
                        # the CAM toolpath comes from the V-CARVE sketch)
ART_PREVIEW = 'terraces'  # how traced art is previewed: 'taper' (true V walls: each region cut
                        # with a 45 deg draft to max depth, shallower where it is too narrow),
                        # 'terraces' (5 flat steps; fast and always builds), 'none'

LAYOUT = 'assembled'    # 'assembled' or 'flat'
SHEET_W = 1220.0
GAP = 12.0
# =========================================================================

DB_R = BIT_D / 2.0 + 0.1
BOX_H = BOX_TOTAL_H - END_CREST                       # height at the corners
PLANK_GAP = (BOX_H - sum(PLANKS)) / (len(PLANKS) - 1)  # gap between planks at the ends
VHALF = min(VCARVE_MAX_W / 2, VCARVE_MAX_DEPTH * math.tan(math.radians(VBIT_ANGLE / 2)))


# ----------------------------- 2D geometry -------------------------------
class Loop:
    """Closed path: start point, then segments
    ('L', end) line | ('A', mid, end) 3-point arc | ('S', [fit pts], end) spline |
    ('C', [pts]) a whole closed smooth spline (only segment of its loop)."""

    def __init__(self, start):
        self.start = start
        self.segs = []

    def line(self, p):
        self.segs.append(('L', p))
        return self

    def arc(self, mid, end):
        self.segs.append(('A', mid, end))
        return self

    def spline(self, pts, end):
        self.segs.append(('S', list(pts), end))
        return self


class Part:
    def __init__(self, name, qty=1):
        self.name = name
        self.qty = qty
        self.thick = T
        self.ref = False
        self.loops = []     # loops[0] = outline, others = cutouts
        self.circles = []   # (center, radius, name-or-None): holes and dogbones
        self.carves = []    # V-carve strokes on the top face (z = T)


def unit(v):
    n = math.hypot(v[0], v[1])
    return (v[0] / n, v[1] / n)


def bezier_pts(p0, p1, p2, p3, n):
    out = []
    for i in range(1, n):
        t = i / float(n)
        u = 1 - t
        out.append(tuple(u ** 3 * p0[k] + 3 * u * u * t * p1[k] + 3 * u * t * t * p2[k] + t ** 3 * p3[k]
                         for k in (0, 1)))
    return out


class Path:
    """Pen that tracks its heading, so curves can leave and arrive tangentially."""

    def __init__(self, start, heading=(1, 0)):
        self.loop = Loop(start)
        self.cur = start
        self.h = unit(heading)

    def line(self, p):
        if math.hypot(p[0] - self.cur[0], p[1] - self.cur[1]) < 1e-9:
            return self
        self.h = unit((p[0] - self.cur[0], p[1] - self.cur[1]))
        self.loop.line(p)
        self.cur = p
        return self

    def spline(self, pts, end):
        self.loop.spline(pts, end)
        self.cur = end
        return self

    def curve(self, p, d_end, k0, k1=None, d_start=None):
        """Cubic Bezier to p; leaves along d_start (default: current heading),
        arrives travelling along d_end; k0/k1 are the handle lengths."""
        k1 = k0 if k1 is None else k1
        h0 = unit(d_start) if d_start else self.h
        h1 = unit(d_end)
        p1 = (self.cur[0] + k0 * h0[0], self.cur[1] + k0 * h0[1])
        p2 = (p[0] - k1 * h1[0], p[1] - k1 * h1[1])
        n = max(8, int(math.hypot(p[0] - self.cur[0], p[1] - self.cur[1]) / 5))
        self.loop.spline(bezier_pts(self.cur, p1, p2, p, n), p)
        self.h, self.cur = h1, p
        return self


def closed_curve(pts):
    lp = Loop(pts[0])
    lp.segs.append(('C', list(pts)))
    return lp


def lens(c, length, height, N=40):
    """Hand hole: a superellipse, so the ends stay round enough for the bit."""
    a, b = length / 2.0, height / 2.0
    pts = []
    for i in range(N):
        s = 2 * math.pi * i / N
        cs, sn = math.cos(s), math.sin(s)
        x = a * math.copysign(abs(cs) ** 0.8, cs)
        y = b * math.copysign(abs(sn) ** 1.0, sn)
        pts.append((c[0] + x, c[1] + y))
    return closed_curve(pts)


def stroke_sides(pts, width, M=10):
    """Boundary of a round-capped stroke as (side_a, end cap, side_b reversed, start cap)."""
    n = len(pts)
    side_a, side_b, nrm = [], [], []
    for i, p in enumerate(pts):
        q0, q1 = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        d = unit((q1[0] - q0[0], q1[1] - q0[1]))
        nv = (-d[1], d[0])
        w = width(i / float(n - 1))
        nrm.append((nv, w))
        side_a.append((p[0] + w * nv[0], p[1] + w * nv[1]))
        side_b.append((p[0] - w * nv[0], p[1] - w * nv[1]))

    def cap(i, flip):
        (nv, w), p = nrm[i], pts[i]
        a0 = math.atan2(nv[1], nv[0]) + (math.pi if flip else 0)
        return [(p[0] + w * math.cos(a0 - math.pi * k / M), p[1] + w * math.sin(a0 - math.pi * k / M))
                for k in range(1, M)]
    return side_a, cap(n - 1, False), side_b[::-1], cap(0, True)


def stroke_path(pts, width, M=10):
    """Calligraphic cut-out along a polyline centreline (dense points).
    width(s) = half-width at fraction s (0..1) along it; both ends get round caps.
    Keep width >= 3.6 everywhere so the end mill fits."""
    n = len(pts)
    side_a, side_b, nrm = [], [], []
    for i, p in enumerate(pts):
        q0, q1 = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        d = unit((q1[0] - q0[0], q1[1] - q0[1]))
        nv = (-d[1], d[0])
        w = width(i / float(n - 1))
        nrm.append((nv, w))
        side_a.append((p[0] + w * nv[0], p[1] + w * nv[1]))
        side_b.append((p[0] - w * nv[0], p[1] - w * nv[1]))

    def cap(i, flip):
        (nv, w), p = nrm[i], pts[i]
        a0 = math.atan2(nv[1], nv[0]) + (math.pi if flip else 0)
        return [(p[0] + w * math.cos(a0 - math.pi * k / M), p[1] + w * math.sin(a0 - math.pi * k / M))
                for k in range(1, M)]

    return closed_curve(side_a + cap(n - 1, False) + side_b[::-1] + cap(0, True))


def bez(ctrl, N=36):
    return [ctrl[0]] + bezier_pts(ctrl[0], ctrl[1], ctrl[2], ctrl[3], N) + [ctrl[3]]


def spiral(c, r0, r1, a0, sweep, N=40):
    """Centreline of a curl: radius r0 -> r1 while the angle turns by sweep (deg, - = clockwise)."""
    return [(c[0] + (r0 + (r1 - r0) * i / N) * math.cos(math.radians(a0 + sweep * i / N)),
             c[1] + (r0 + (r1 - r0) * i / N) * math.sin(math.radians(a0 + sweep * i / N)))
            for i in range(N + 1)]


def stroke(ctrl, width, N=36):
    return stroke_path(bez(ctrl, N), width)


def end_motif(W):
    """Whiplash composition (end-board coordinates, mirrored about the centre):
    a tulip bud cupped by two petals under a halo arc, two whiplash stems that
    sweep out from the stem foot and roll up into curls, a pair of seed pods."""
    cx, s, b = W / 2, MOTIF_SCALE, MOTIF_BASE

    def P(pts, mirror=False):
        return [(cx + s * (-dx if mirror else dx), b + s * dy) for dx, dy in pts]

    loops = []
    # bud: slim stem swelling into a rounded head
    loops.append(stroke_path(P(bez([(0, 0), (0, 15), (0, 30), (0, 44)])),
                             lambda t: 3.6 + 4.6 * math.sin(math.pi * min(1.0, t * 1.2) / 2) ** 3))
    # halo arc framing the bud
    halo = [(50 * math.cos(math.radians(a)), 26 + 50 * math.sin(math.radians(a)))
            for a in [28 + 124 * i / 48.0 for i in range(49)]]
    loops.append(stroke_path(P(halo), lambda t: 3.6 + 0.9 * math.sin(math.pi * t)))
    for m in (False, True):
        # cupping petal
        loops.append(stroke_path(P(bez([(-17, 20), (-33, 28), (-32, 46), (-18, 55)]), m),
                                 lambda t: 3.6 + 2.0 * math.sin(math.pi * t)))
        # whiplash stem rolling into a curl
        stem = bez([(-14, -5), (-50, -15), (-82, 0), (-80, 30)])
        curl = spiral((-66, 30), 14, 5.5, 180, -250)
        loops.append(stroke_path(P(stem + curl[1:], m),
                                 lambda t: 3.6 + 3.2 * math.sin(math.pi * min(1.0, t * 1.6)) ** 2 * (1 - t)))
        # seed pod tucked between stem and petal
        loops.append(stroke_path(P(bez([(-28, 6), (-37, 7), (-44, 12), (-49, 20)]), m),
                                 lambda t: 3.6 + 1.6 * math.sin(math.pi * t)))
    return loops


def plank_cutouts(bot, top, single=False, cap=None):
    """Pods that follow a plank's own curve wherever it is fat enough.
    bot/top: functions x -> edge height (bot already includes any finger notches)."""
    L = BOX_L
    xs = [T + PLANK_CUT_MARGIN + i * 2.0 for i in range(int((L - 2 * T - 2 * PLANK_CUT_MARGIN) / 2) + 1)]
    avail = [((top(x) - bot(x)) / 2 - PLANK_WEB, x) for x in xs]
    runs, cur = [], []
    for av, x in avail:
        if av >= 4.2:
            cur.append(x)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    if single and runs:
        runs = [max(runs, key=len)]
    loops = []
    for run in runs:
        a0, a1 = run[0] + 4, run[-1] - 4
        if a1 - a0 < 24:
            continue
        n = 1 if single else max(1, int(math.ceil((a1 - a0 + PLANK_CUT_BRIDGE) /
                                                   (PLANK_CUT_MAX + PLANK_CUT_BRIDGE))))
        seg = (a1 - a0 - (n - 1) * PLANK_CUT_BRIDGE) / n
        for i in range(n):
            x0 = a0 + i * (seg + PLANK_CUT_BRIDGE)
            px = [x0 + seg * j / 40.0 for j in range(41)]
            mid = [(x, (top(x) + bot(x)) / 2) for x in px]
            av = [max(3.6, min(cap or 1e9, (top(x) - bot(x)) / 2 - PLANK_WEB)) for x in px]

            def width(t, av=av):
                v = av[int(round(t * 40))]
                return 3.6 + (v - 3.6) * math.sin(math.pi * t) ** 0.8
            loops.append(stroke_path(mid, width))
    return loops


class Carve:
    """Tapered V-carve stroke: centreline points + half-widths. Tips are true points,
    so the outline is two splines meeting at sharp corners."""

    def __init__(self, pts, ws, kind='line'):
        self.pts, self.ws, self.kind = list(pts), list(ws), kind   # kind 'bevel' = sits on an edge
        n = len(pts)
        self.nrm = []
        for i in range(n):
            q0, q1 = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
            d = unit((q1[0] - q0[0], q1[1] - q0[1]))
            self.nrm.append((-d[1], d[0]))
        a = [(p[0] + w * v[0], p[1] + w * v[1]) for p, w, v in zip(pts, ws, self.nrm)]
        b = [(p[0] - w * v[0], p[1] - w * v[1]) for p, w, v in zip(pts, ws, self.nrm)]
        self.loop = Loop(pts[0]).spline(a[1:-1], pts[-1]).spline(b[-2:0:-1], pts[0])


def poly_loop(pts, corner_deg=32.0):
    """Closed polyline -> Loop of splines, split at sharp corners (kept crisp for the V-bit)."""
    pts = [tuple(q) for q in pts]
    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1e-6:
        pts = pts[:-1]
    n = len(pts)
    if n < 3:
        return None

    def turn(i):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        a1 = math.atan2(b[1] - a[1], b[0] - a[0])
        a2 = math.atan2(c[1] - b[1], c[0] - b[0])
        return abs((math.degrees(a2 - a1) + 180) % 360 - 180)
    corners = [i for i in range(n) if turn(i) > corner_deg]
    if not corners:
        return closed_curve(pts)
    pts = pts[corners[0]:] + pts[:corners[0]]
    corners = [(c - corners[0]) % n for c in corners] + [n]
    lp = Loop(pts[0])
    for a, b in zip(corners[:-1], corners[1:]):
        run = pts[a:b + 1] if b < n else pts[a:] + [pts[0]]
        if len(run) <= 2:
            lp.line(run[-1])
        else:
            lp.spline(run[1:-1], run[-1])
    return lp


class ArtCarve:
    """Traced artwork region(s): outlines with islands, carved by the V-bit with a flat
    floor at VCARVE_MAX_DEPTH (Carbide Create: Advanced V-carve with a pocket tool)."""
    kind = 'art'

    def __init__(self, polys, terraces=None):
        self.polys = [(list(map(tuple, o)), [list(map(tuple, h)) for h in hs]) for o, hs in polys]
        self.terraces = terraces or []
        self.loops, self.islands = [], []
        for o, hs in self.polys:
            lp = poly_loop(o)
            if lp:
                self.loops.append(lp)
            for h in hs:
                lh = poly_loop(h)
                if lh:
                    self.loops.append(lh)
                    self.islands.append(lh)

    def mirrored(self, X):
        m = lambda pts: [(X - x, y) for x, y in pts]
        terr = [{'depth': t['depth'], 'polys': [{'outer': m(q['outer']), 'holes': [m(h) for h in q['holes']]}
                                                for q in t['polys']]} for t in self.terraces]
        return ArtCarve([(m(o), [m(h) for h in hs]) for o, hs in self.polys], terr)


def load_art(name):
    import json
    import os
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name)) as f:
        return json.load(f)


def taper(t, p=0.7):
    return math.sin(math.pi * min(1.0, max(0.0, t))) ** p


def vstroke(pts, frac, kind='line'):
    """frac(t, point) -> 0..1 of the widest allowed half-width; must be 0 at both ends."""
    n = len(pts)
    return Carve(pts, [VHALF * max(0.0, min(1.0, frac(i / float(n - 1), pts[i]))) for i in range(n)], kind)


def bevel(pts, frac):
    """A V-carve centred ON an edge (cutout or part outline): half of the V is in air,
    the other half bevels the edge -- a lip that swells and tapers with frac."""
    return vstroke(pts, frac, 'bevel')


def mirror_loop(lp, X):
    m = lambda p: (X - p[0], p[1])
    out = Loop(m(lp.start))
    for seg in lp.segs:
        if seg[0] == 'L':
            out.segs.append(('L', m(seg[1])))
        elif seg[0] == 'A':
            out.segs.append(('A', m(seg[1]), m(seg[2])))
        elif seg[0] == 'S':
            out.segs.append(('S', [m(q) for q in seg[1]], m(seg[2])))
        else:
            out.segs.append(('C', [m(q) for q in seg[1]]))
    return out


def mirror_part(part, X, name):
    """Left-right mirror image, so a pair can carry its carving on its outer face."""
    q = Part(name, part.qty)
    q.loops = [mirror_loop(lp, X) for lp in part.loops]
    q.circles = [((X - c[0], c[1]), r, nm) for c, r, nm in part.circles]
    q.carves = [cv.mirrored(X) if cv.kind == 'art' else Carve([(X - p[0], p[1]) for p in cv.pts], cv.ws, cv.kind)
                for cv in part.carves]
    return q


def dogbone(part, corner, d):
    """Relief at a concave corner; d points diagonally into material.
    The bit centre sits on the bisector one radius from the corner on the open side."""
    n = math.hypot(*d)
    part.circles.append(((corner[0] - d[0] / n * DB_R, corner[1] - d[1] / n * DB_R), DB_R, None))


# ------------------------------- parts -----------------------------------
def _t(x):
    return min(1.0, max(0.0, (x - T) / (BOX_L - 2 * T)))   # 0..1 between the tab zones


def edge_z(j, x):
    """Height of plank edge j (0 = bottom of the lowest plank) at position x.
    Flat over the tab zones, with zero slope where the curve starts."""
    t = _t(x)
    dip, skew, ripple = EDGE_WAVES[j]
    sn = math.sin(math.pi * t)
    return (plank_levels_flat()[j] - dip * sn * sn + skew * 2.6 * sn * sn * math.cos(math.pi * t)
            + ripple * math.sin(2 * math.pi * t) ** 2)


def plank_levels_flat():
    out, z = [], 0.0
    for h in PLANKS:
        out += [z, z + h]
        z += h + PLANK_GAP
    return out


def plank_levels():
    e = plank_levels_flat()
    return [(e[2 * k], e[2 * k + 1]) for k in range(len(PLANKS))]


def fingers(lo, hi, n):
    return [lo + i * (hi - lo) / n for i in range(n + 1)]   # odd segments = floor fingers


def floor_xs():
    return fingers(T, BOX_L - T, FLOOR_FINGERS)


def floor_ys():
    return fingers(T, BOX_W - T, FLOOR_FINGERS_END)


def tab_range(k, b, t):
    """Height range of plank k's end tab; no shoulder at the very bottom or top."""
    return (b if k == 0 else b + TAB_SHOULDER), (t if k == len(PLANKS) - 1 else t - TAB_SHOULDER)


def plank_carves(k, bot, top):
    """One flowing line down the middle of the plank, swelling and thinning like a
    brush stroke, plus a curling tendril wherever the plank is wide enough."""
    L, N, m = BOX_L, 110, VCARVE_MARGIN
    x0, x1 = T + 24, L - T - 24
    mid = lambda x: (top(x) + bot(x)) / 2
    room = lambda x: (top(x) - bot(x)) / 2 - m       # half-width that keeps the margin
    phase = (0.0, 2.1, 4.2, 1.0)[k % 4]
    pts = [(x0 + (x1 - x0) * i / N, mid(x0 + (x1 - x0) * i / N)) for i in range(N + 1)]
    main = vstroke(pts, lambda t, p: min(taper(t, 0.75) * (0.62 + 0.38 * math.cos(3 * math.pi * t + phase)),
                                         room(p[0]) / VHALF))
    out = [main]

    def w_main(x):
        i = int(round((x - x0) / (x1 - x0) * N))
        return main.ws[max(0, min(N, i))]

    # companion ribbon: a thinner line peeling off the main one where there is room
    wc, gap = 0.5 * VHALF, 1.8
    comp_side = 0
    for sd in ((1, -1) if k % 2 == 0 else (-1, 1)):
        free = [x for x, _ in pts if room(x) - w_main(x) - gap - 2 * wc >= 0.5]
        runs, cur = [], []
        for x in free:
            if cur and x - cur[-1] > 4:
                runs.append(cur)
                cur = []
            cur.append(x)
        if cur:
            runs.append(cur)
        runs = [r for r in runs if r[-1] - r[0] >= 50]
        if runs:
            r = max(runs, key=lambda r: r[-1] - r[0])
            xa, xb = r[0] + 2, r[-1] - 2
            cp = [(x, mid(x) + sd * (w_main(x) + gap + wc))
                  for x in [xa + (xb - xa) * i / 40.0 for i in range(41)]]
            out.append(vstroke(cp, lambda t, p: 0.5 * taper(t, 0.6)))
            comp_side = sd
            break

    # tendrils at the widest spots, alternating sides
    if PLANK_EDGE_BEVEL:
        ex = [T + 6 + (L - 2 * T - 12) * i / 120.0 for i in range(121)]
        out.append(bevel([(x, top(x)) for x in ex], lambda t, p: 0.55 * taper(t, 0.5)))
        if k > 0:   # the bottom plank's lower edge is the floor joint
            out.append(bevel([(x, bot(x)) for x in ex], lambda t, p: 0.35 * taper(t, 0.5)))
    if not PLANK_TENDRILS:
        return out
    hs = [(top(x) - bot(x), x) for x, _ in pts[8:-8]]
    peaks = [hx for i, hx in enumerate(hs[1:-1], 1) if hx[0] >= hs[i - 1][0] and hx[0] >= hs[i + 1][0]]
    chosen = []
    for h, x in sorted(peaks, reverse=True):
        if h >= 30 and all(abs(x - c) > 80 for c in chosen):
            chosen.append(x)
        if len(chosen) == 2:
            break
    wt = 0.55 * VHALF
    for j, xs in enumerate(sorted(chosen)):
        sd = -comp_side if comp_side else (1 if (j + k) % 2 == 0 else -1)
        gap = 2.0 + wt
        r0 = min(9.0, ((top(xs) - bot(xs)) / 2 - w_main(xs) - gap - wt - m) / 2)
        if r0 < 4.0:
            continue
        lead = [(x, mid(x) + sd * (w_main(x) + gap)) for x in [xs - 22 + 22 * i / 10.0 for i in range(11)]]
        c = (xs, lead[-1][1] + sd * r0)
        curl = spiral(c, r0, r0 * 0.35, -90 * sd, 320 * sd, N=36)
        out.append(vstroke(lead + curl[1:], lambda t, p: taper(t, 0.55) * 0.55 * (1.15 - 0.5 * t)))
    return out


def end_carves(W, H):
    """The end-board motif redrawn as carved line art."""
    cx, s, b = W / 2, MOTIF_SCALE, MOTIF_BASE

    def P(pts, mirror=False):
        return [(cx + s * (-dx if mirror else dx), b + s * dy) for dx, dy in pts]

    out = []
    add = lambda pts, f: out.append(vstroke(pts, f))
    add(P(bez([(0, -6), (0, 2), (0, 9), (0, 15)], 16)), lambda t, p: 0.6 * taper(t, 0.5))        # stem
    add(P(bez([(0, 24), (0, 32), (0, 40), (0, 47)], 16)), lambda t, p: 0.4 * taper(t, 0.6))       # vein
    halo = [(50 * math.cos(math.radians(a)), 26 + 50 * math.sin(math.radians(a)))
            for a in [26 + 128 * i / 60.0 for i in range(61)]]
    add(P(halo), lambda t, p: taper(t, 0.6))
    for m in (False, True):
        add(P(bez([(-2.5, 17), (-15, 26), (-13, 47), (-2.5, 58)]), m), lambda t, p: 0.85 * taper(t, 0.8))  # bud
        add(P(bez([(-17, 20), (-33, 28), (-32, 46), (-18, 55)]), m), lambda t, p: 0.8 * taper(t, 0.8))      # petal
        stem = bez([(-14, -5), (-50, -15), (-82, 0), (-80, 30)])
        curl = spiral((-66, 30), 14, 4.0, 180, -280)
        add(P(stem + curl[1:], m), lambda t, p: min(1.0, 1.25 * taper(t, 0.5) * (1 - t) ** 0.5))         # whiplash
        add(P(bez([(-28, 6), (-37, 7), (-44, 12), (-49, 20)]), m), lambda t, p: 0.7 * taper(t, 0.8))       # seed pod
        add(P(bez([(-22, -12), (-38, -22), (-58, -22), (-72, -14)]), m), lambda t, p: 0.55 * taper(t, 0.8))  # under-sweep
    # a line following the crest, framing the hand hole
    ins = T if plank_levels()[-1][1] >= H else 0.0
    k = W * 0.22
    half = bez([(W - ins, H), (W - ins - k, H), (W / 2 + k, H + END_CREST), (W / 2, H + END_CREST)], 40)
    crest = half + [(W - x, y) for x, y in reversed(half[:-1])]
    crest = [(x, y - CREST_LINE_OFFSET) for x, y in crest if ins + 26 <= x <= W - ins - 26]
    add(crest[::-1], lambda t, p: 0.75 * taper(t, 0.5))
    return out


def end_mixed(W, H):
    """Through-cut bud and petals, each traced by a carved echo line; carved halo,
    whiplash curls and seed pods; a carved frame that wraps the panel and follows the crest.
    Returns (through-cut loops, carves)."""
    cx, s, b = W / 2, MOTIF_SCALE, MOTIF_BASE
    gap = 4.5                       # wood between a through-cut and its echo line
    we = 0.4 * VHALF                # echo line half-width

    def P(pts, mirror=False):
        return [(cx + s * (-dx if mirror else dx), b + s * dy) for dx, dy in pts]

    holes, carves = [], []
    # --- through-cut bud: slim stem swelling into a rounded head
    bud_c = bez([(0, 0), (0, 15), (0, 30), (0, 44)], 40)
    bud_w = lambda t: 3.6 + 4.6 * math.sin(math.pi * min(1.0, t * 1.2) / 2) ** 3
    holes.append(stroke_path(P(bud_c), bud_w))
    echo_on = CUTOUT_STYLE in ('echo', 'both')
    bevel_on = CUTOUT_STYLE in ('bevel', 'both')
    if bevel_on:   # up one side of the bud, round its head, down the other; fullest at the top
        sa, cap1, sb, _ = stroke_sides(P(bud_c), bud_w, M=24)
        j0 = int(len(sa) * 0.3)
        carves.append(bevel(sa[j0:] + cap1 + sb[:len(sb) - j0],
                            lambda t, p: taper(t, 0.55) * (0.55 + 0.45 * math.sin(math.pi * t))))
    top_r = bud_w(1.0) + gap + we
    for m in (False, True):
        # echo up the side of the bud, over the shoulder of its round head, to the apex
        side = [(-(bud_w(i / 40.0) + gap + we), y) for i, (_, y) in enumerate(bud_c) if i >= 10]
        cap = [(top_r * math.cos(math.radians(a)), 44 + top_r * math.sin(math.radians(a)))
               for a in [180 - 84 * j / 16.0 for j in range(1, 17)]]
        if echo_on:
            carves.append(vstroke(P(side + cap, m), lambda t, p: 0.4 * taper(t, 0.6)))
        # --- through-cut petal with a carved echo on its outer side
        pc = bez([(-24, 19), (-35, 28), (-35, 40), (-24, 47)], 36)
        pw = lambda t: 3.6 + 1.8 * math.sin(math.pi * t)
        holes.append(stroke_path(P(pc, m), pw))
        ec = Carve(pc, [0] * len(pc))          # just for the normals
        if echo_on:
            echo = [(p[0] + v[0] * (pw(i / 36.0) + gap + we), p[1] + v[1] * (pw(i / 36.0) + gap + we))
                    for i, (p, v) in enumerate(zip(pc, ec.nrm))]
            carves.append(vstroke(P(echo, m), lambda t, p: 0.4 * taper(t, 0.6)))
        if bevel_on:   # along the petal's outer curve, swelling at its belly
            outer = [(p[0] + v[0] * pw(i / 36.0), p[1] + v[1] * pw(i / 36.0))
                     for i, (p, v) in enumerate(zip(pc, ec.nrm))]
            carves.append(bevel(P(outer, m), lambda t, p: 0.9 * taper(t, 0.7)))
        # --- carved whiplash stem rolling into a curl, and a seed pod
        stem = bez([(-14, -5), (-50, -15), (-82, 0), (-80, 30)])
        curl = spiral((-66, 30), 14, 4.0, 180, -280)
        carves.append(vstroke(P(stem + curl[1:], m),
                              lambda t, p: min(1.0, 1.25 * taper(t, 0.5) * (1 - t) ** 0.5)))
        carves.append(vstroke(P(bez([(-30, 4), (-38, 5), (-45, 10), (-50, 18)]), m),
                              lambda t, p: 0.7 * taper(t, 0.8)))
    # --- carved halo
    halo = [(56 * math.cos(math.radians(a)), 20 + 56 * math.sin(math.radians(a)))
            for a in [26 + 128 * i / 60.0 for i in range(61)]]
    carves.append(vstroke(P(halo), lambda t, p: taper(t, 0.6)))

    # --- carved frame: two mirrored whiplash strokes, bottom centre -> up the side -> along the crest
    ins = T if plank_levels()[-1][1] >= H else 0.0
    k = W * 0.22
    half = bez([(W - ins, H), (W - ins - k, H), (W / 2 + k, H + END_CREST), (W / 2, H + END_CREST)], 60)
    crest = sorted((W - x, y - FRAME_TOP) for x, y in half)             # left half, left->right
    fx, fy, R = FRAME_SIDE, FRAME_BOTTOM, 14.0
    left = [(x, fy) for x in [cx - 34 - (cx - 34 - fx - R) * i / 30.0 for i in range(31)]]
    left += [(fx + R + R * math.cos(math.radians(a)), fy + R + R * math.sin(math.radians(a)))
             for a in [-90 - 90 * j / 10.0 for j in range(1, 11)]]
    y_top = min(y for x, y in crest if x >= fx + R) - R
    left += [(fx, fy + R + (y_top - fy - R) * i / 30.0) for i in range(1, 31)]
    c2 = (fx + R, y_top)
    left += [(c2[0] + R * math.cos(math.radians(a)), c2[1] + R * math.sin(math.radians(a)))
             for a in [180 - 90 * j / 10.0 for j in range(1, 11)]]
    left += [(x, y) for x, y in crest if fx + R + 2 < x <= cx - 7]
    for m in (False, True):
        pts = left if not m else [(W - x, y) for x, y in left]
        carves.append(vstroke(pts, lambda t, p: 0.62 * taper(t, 0.45) *
                              (0.75 + 0.25 * math.sin(2 * math.pi * t))))
    return holes, carves


def lobe(t, a, b):
    """0 at both ends, 1 at t = a/(a+b): a leaf/petal width profile with pointed tips."""
    if t <= 0 or t >= 1:
        return 0.0
    m = a / (a + b)
    return (t ** a * (1 - t) ** b) / (m ** a * (1 - m) ** b)


def piercing(pts, width):
    """Pointed pierced shape. The V-bit carves the full pointed outline (depth capped at
    VCARVE_MAX_DEPTH), so its tips are truly sharp; the end mill cuts a through-hole set in
    by the bevel width, wherever that is wide enough for it. Returns (carve, hole loop)."""
    n = len(pts)
    ws = [width(i / float(n - 1)) for i in range(n)]
    cv = Carve(pts, ws, 'pierce')
    r_min = BIT_D / 2 + 0.3
    inner = [w - VHALF for w in ws]
    ok = [i for i, w in enumerate(inner) if w >= r_min + 0.6]
    if len(ok) < 3:
        return cv, None
    i0, i1 = ok[0], ok[-1]
    sub = inner[i0:i1 + 1]
    m = len(sub) - 1
    return cv, stroke_path(pts[i0:i1 + 1], lambda t: max(r_min, sub[int(round(t * m))] - 0.6), M=12)


def end_lily(W, H):
    """Lily between two sweeping leaves, whiplash tendrils curling under a pointed hand hole.
    Coordinates: x from the board centre, y up from the floor."""
    cx = W / 2
    holes, carves = [], []

    def X(pts, m=False):
        return [(cx + (-x if m else x), y) for x, y in pts]

    def pierce(pts, width):
        cv, hole = piercing(pts, width)
        carves.append(cv)
        if hole:
            holes.append(hole)

    # pointed hand hole (vesica) and a brow line echoing its top
    hy, hl, hw = HAND_Y, HANDLE[0], HANDLE[1] / 2
    hp = [(cx - hl / 2 + hl * i / 80.0, hy) for i in range(81)]
    pierce(hp, lambda t: hw * math.sin(math.pi * t) ** 0.85)
    brow = [(x, hy + hw * math.sin(math.pi * t) ** 0.85 + 7.5)
            for t, (x, _) in [(i / 80.0, hp[i]) for i in range(12, 69)]]
    carves.append(vstroke(brow, lambda t, p: 0.5 * taper(t, 0.6)))

    # lily: a tall flame petal flanked by two recurved petals
    b = LILY_BASE
    pierce(X(bez([(0, b), (1, b + 22), (-1, b + 46), (0, b + 70)], 60)),
           lambda t: 11.5 * lobe(t, 0.75, 1.35))
    for m in (False, True):
        pierce(X(bez([(-13, b + 8), (-34, b + 14), (-52, b + 56), (-66, b + 38)], 50), m),
               lambda t: 9.0 * lobe(t, 0.8, 1.3))
        # long leaf sweeping out along the bottom and up the side
        pierce(X(bez([(-12, LEAF_Y), (-62, LEAF_Y - 10), (-98, LEAF_Y + 18), (-92, LEAF_Y + 84)], 70), m),
               lambda t: 9.0 * lobe(t, 0.9, 1.5))
        # whiplash tendril rising from the leaf tip and curling in under the hand hole
        rise = bez([(-92, LEAF_Y + 88), (-93.5, LEAF_Y + 94), (-93, LEAF_Y + 98), (-91, LEAF_Y + 100)], 12)
        c = (-78, LEAF_Y + 99)
        curl = spiral(c, 13, 4.0, 175, -320, N=56)
        carves.append(vstroke(X(rise + curl[1:], m), lambda t, p: 0.85 * taper(t, 0.5) * (1.1 - 0.6 * t)))
    return holes, carves


def plank(k, b, t):
    tag = 'bottom' if k == 0 else ('top' if k == len(PLANKS) - 1 else 'middle %d' % k)
    p = Part('Plank %d (%s)' % (k + 1, tag), 2)
    L, N = BOX_L, 72
    lo, hi = tab_range(k, b, t)
    xs = [T + (L - 2 * T) * i / N for i in range(1, N)]
    pa = Path((0.0, lo))
    pa.line((T, lo)).line((T, b))
    if k == 0:   # straight bottom edge, notched for the floor fingers
        X = floor_xs()
        for i in range(1, FLOOR_FINGERS, 2):
            pa.line((X[i], b)).line((X[i], b + T)).line((X[i + 1], b + T)).line((X[i + 1], b))
            dogbone(p, (X[i], b + T), (-1, 1))
            dogbone(p, (X[i + 1], b + T), (1, 1))
        pa.line((L - T, b))
    else:
        pa.spline([(x, edge_z(2 * k, x)) for x in xs], (L - T, b))
    pa.line((L - T, lo)).line((L, lo)).line((L, hi)).line((L - T, hi)).line((L - T, t))
    pa.spline([(x, edge_z(2 * k + 1, x)) for x in reversed(xs)], (T, t))
    pa.line((T, hi)).line((0.0, hi)).line((0.0, lo))
    p.loops.append(pa.loop)
    lift = T if k == 0 else 0.0
    bot_f, top_f = (lambda x: edge_z(2 * k, x) + lift), (lambda x: edge_z(2 * k + 1, x))
    if PLANK_CUTOUTS == 'pods':
        p.loops += plank_cutouts(bot_f, top_f)
    elif PLANK_CUTOUTS == 'accent' and k in ACCENT_PLANKS:
        p.loops += plank_cutouts(bot_f, top_f, single=True, cap=ACCENT_HW)
    if PLANK_VCARVE == 'art':
        a = load_art(PLANK_ART)[str(k)]
        if a['carves']:
            p.carves.append(ArtCarve([(c['outer'], c['holes']) for c in a['carves']], a['terraces']))
    elif PLANK_VCARVE in ('lines', True):
        p.carves += plank_carves(k, bot_f, top_f)
    if lo > b:
        dogbone(p, (T, lo), (1, 1))
        dogbone(p, (L - T, lo), (-1, 1))
    if hi < t:
        dogbone(p, (T, hi), (1, -1))
        dogbone(p, (L - T, hi), (-1, -1))
    return p


def end_board():
    """Sketch x = world Y (0..W), sketch y = world Z (floor on the ground)."""
    W, H = BOX_W, BOX_H
    p = Part('End Board', 2)
    notches = [(lo - CLR if lo > 0 else 0.0, hi + CLR if hi < H else H)
               for k, (b, t) in enumerate(plank_levels()) for lo, hi in [tab_range(k, b, t)]]
    Y = floor_ys()
    ins_b = T if notches[0][0] <= 0 else 0.0
    pa = Path((ins_b, 0.0))
    for i in range(1, FLOOR_FINGERS_END, 2):     # bottom edge, notched for the floor
        pa.line((Y[i], 0.0)).line((Y[i], T)).line((Y[i + 1], T)).line((Y[i + 1], 0.0))
        dogbone(p, (Y[i], T), (-1, 1))
        dogbone(p, (Y[i + 1], T), (1, 1))
    pa.line((W - ins_b, 0.0))
    for n0, n1 in notches:                       # right edge, going up
        if n0 > 0:
            pa.line((W, n0)).line((W - T, n0))
        pa.line((W - T, n1))
        if n1 < H:
            pa.line((W, n1))
    ins = T if notches[-1][1] >= H else 0.0
    pa.line((W - ins, H))
    k = W * 0.22
    pa.curve((W / 2, H + END_CREST), (-1, 0), k, k, d_start=(-1, 0))
    pa.curve((ins, H), (-1, 0), k, k)
    for n0, n1 in reversed(notches):             # left edge, going down
        if n1 < H:
            pa.line((0.0, n1)).line((T, n1))
        pa.line((T, n0))
        if n0 > 0:
            pa.line((0.0, n0))
    pa.line((ins_b, 0.0))
    p.loops.append(pa.loop)
    for n0, n1 in notches:
        if n0 > 0:
            dogbone(p, (T, n0), (1, -1))
            dogbone(p, (W - T, n0), (-1, -1))
        if n1 < H:
            dogbone(p, (T, n1), (1, 1))
            dogbone(p, (W - T, n1), (-1, 1))
    hl, hh, hgap = HANDLE
    hand = lens((W / 2, H - hgap - hh / 2 + END_CREST * 0.5), hl, hh, N=120)
    if DECOR not in ('lily', 'art'):
        p.loops.append(hand)
    if DECOR == 'mixed' and CUTOUT_STYLE in ('bevel', 'both'):
        hp = hand.segs[0][1]
        p.carves.append(bevel(hp[:61], lambda t, p_: 0.6 * taper(t, 0.8)))                 # top edge
        p.carves.append(bevel(hp[60:] + [hp[0]], lambda t, p_: 1.0 * taper(t, 0.8)))       # finger edge
    if DECOR == 'pierced':
        p.loops += end_motif(W)
    elif DECOR == 'vcarve':
        p.carves += end_carves(W, H)
    elif DECOR == 'art':
        hs, cs = end_lily(W, H)             # just for the pointed hand hole
        p.loops.append(hs[0])
        p.carves.append(cs[0])
        art = load_art(END_ART)
        p.loops += [closed_curve([tuple(q) for q in h[:-1]]) for h in art['through']]
        p.carves.append(ArtCarve([(c['outer'], c['holes']) for c in art['carves']], art['terraces']))
    elif DECOR == 'lily':
        hs, cs = end_lily(W, H)
        p.loops += hs
        p.carves += cs
    elif DECOR == 'mixed':
        hs, cs = end_mixed(W, H)
        p.loops += hs
        p.carves += cs
    return p


def floor_part():
    """World X/Y. Fingers (odd segments) reach the outside faces on all four edges."""
    L, W = BOX_L, BOX_W
    X, Y = floor_xs(), floor_ys()
    nx, ny = FLOOR_FINGERS, FLOOR_FINGERS_END
    p = Part('Floor')
    pa = Path((T, T))
    for i in range(nx):                                   # front edge, left to right
        y = 0.0 if i % 2 else T
        pa.line((X[i], y)).line((X[i + 1], y))
    for i in range(ny):                                   # right end, going up
        x = L if i % 2 else L - T
        pa.line((x, Y[i])).line((x, Y[i + 1]))
    for i in reversed(range(nx)):                         # back edge, right to left
        y = W if i % 2 else W - T
        pa.line((X[i + 1], y)).line((X[i], y))
    for i in reversed(range(ny)):                         # left end, going down
        x = 0.0 if i % 2 else T
        pa.line((x, Y[i + 1])).line((x, Y[i]))
    p.loops.append(pa.loop)
    for k in range(1, nx):
        d = 1 if k % 2 else -1                  # material lies in the floor-owned segment
        dogbone(p, (X[k], T), (d, 1))
        dogbone(p, (X[k], W - T), (d, -1))
    for k in range(1, ny):
        d = 1 if k % 2 else -1
        dogbone(p, (T, Y[k]), (1, d))
        dogbone(p, (L - T, Y[k]), (-1, d))
    return p


def make_parts():
    """Pairs are split into mirror-image components so the carved face always
    ends up outside (and faces UP in the flat layout -- one carving setup)."""
    e = end_board()
    e.qty, e.name = 1, 'End Board A'
    P = {'end_a': e, 'end_b': mirror_part(e, BOX_W, 'End Board B'), 'floor': floor_part()}
    for k, (b, t) in enumerate(plank_levels()):
        f = plank(k, b, t)
        f.qty, nm = 1, f.name
        f.name = nm + ' front'
        P['plank%d_f' % k] = f
        P['plank%d_b' % k] = mirror_part(f, BOX_L, nm + ' back')
    return P


# ----------------------------- 3D placement ------------------------------
def xf(R=None, t=(0, 0, 0)):
    return (R or [[1, 0, 0], [0, 1, 0], [0, 0, 1]], list(t))


LONG_R = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]    # sketch x->X, y->Z, thickness -> -Y
END_R = [[0, 0, 1], [1, 0, 0], [0, 1, 0]]      # sketch x->Y, y->Z, thickness -> +X


END_B_R = [[0, 0, -1], [-1, 0, 0], [0, 1, 0]]  # mirrored end: x->-Y, y->Z, thickness -> -X
BACK_R = [[-1, 0, 0], [0, 0, 1], [0, 1, 0]]    # mirrored plank: x->-X, y->Z, thickness -> +Y


def assembled(P):
    """Each part's top face (local z = T, the carved one) points outward."""
    out = {'end_a': [xf(END_R, (BOX_L - T, 0, 0))],
           'end_b': [xf(END_B_R, (T, BOX_W, 0))],
           'floor': [xf()]}
    for k in range(len(PLANKS)):
        out['plank%d_f' % k] = [xf(LONG_R, (0, T, 0))]
        out['plank%d_b' % k] = [xf(BACK_R, (BOX_L, BOX_W - T, 0))]
    return out


def _arc_pts(p1, p2, p3, n):
    (x1, y1), (x2, y2), (x3, y3) = p1, p2, p3
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    ux = ((x1**2 + y1**2) * (y2 - y3) + (x2**2 + y2**2) * (y3 - y1) + (x3**2 + y3**2) * (y1 - y2)) / d
    uy = ((x1**2 + y1**2) * (x3 - x2) + (x2**2 + y2**2) * (x1 - x3) + (x3**2 + y3**2) * (x2 - x1)) / d
    r = math.hypot(x1 - ux, y1 - uy)
    a1, a2, a3 = (math.atan2(y - uy, x - ux) for x, y in (p1, p2, p3))
    sweep = (a3 - a1) % (2 * math.pi)
    if (a2 - a1) % (2 * math.pi) > sweep:
        sweep -= 2 * math.pi
    return [(ux + r * math.cos(a1 + sweep * k / n), uy + r * math.sin(a1 + sweep * k / n))
            for k in range(1, n + 1)]


def loop_points(lp, n=24):
    """Polyline approximation (bounding boxes, layout, local checks)."""
    pts = [lp.start]
    cur = lp.start
    for seg in lp.segs:
        if seg[0] == 'L':
            pts.append(seg[1])
        elif seg[0] == 'A':
            pts += _arc_pts(cur, seg[1], seg[2], n)
        elif seg[0] == 'S':
            pts += seg[1] + [seg[2]]
        else:
            pts = list(seg[1]) + [seg[1][0]]
        cur = pts[-1]
    return pts


def bbox2d(part):
    pts = loop_points(part.loops[0])
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def flat(P):
    """Shelf-pack every part flat onto a sheet at z=0."""
    out = {k: [] for k in P}
    items = []
    for k, p in P.items():
        items += [k] * p.qty
    items.sort(key=lambda k: -(bbox2d(P[k])[3] - bbox2d(P[k])[1]))
    x, y, row_h = GAP, GAP, 0
    for k in items:
        x0, y0, x1, y1 = bbox2d(P[k])
        w, h = x1 - x0, y1 - y0
        if x + w + GAP > SHEET_W:
            x, y, row_h = GAP, y + row_h + GAP, 0
        out[k].append(xf(t=(x - x0, y - y0, 0)))
        x += w + GAP
        row_h = max(row_h, h)
    return out


# ------------------------------- Fusion ----------------------------------
def _p(xy):
    return adsk.core.Point3D.create(xy[0] / 10.0, xy[1] / 10.0, 0)  # API units are cm


def _nearest(ent, xy):
    a, b = ent.startSketchPoint, ent.endSketchPoint
    da = math.hypot(a.geometry.x * 10 - xy[0], a.geometry.y * 10 - xy[1])
    db = math.hypot(b.geometry.x * 10 - xy[0], b.geometry.y * 10 - xy[1])
    return a if da < db else b


def _spline(sk, start, pts, end, P=_p):
    """Fitted spline whose ends are the given SketchPoints/Point3Ds."""
    splines = sk.sketchCurves.sketchFittedSplines

    def coll(a, b):
        c = adsk.core.ObjectCollection.create()
        c.add(a)
        for q in pts:
            c.add(P(q))
        c.add(b)
        return c

    try:
        return splines.add(coll(start, end))
    except Exception:  # Point3D only, then merge the ends
        g = lambda s: s.geometry if hasattr(s, 'geometry') else s
        spl = splines.add(coll(g(start), g(end)))
        for sp_pt, tgt in ((spl.startSketchPoint, start), (spl.endSketchPoint, end)):
            if hasattr(tgt, 'geometry'):
                try:
                    tgt.merge(sp_pt)
                except Exception:
                    pass
        return spl


def _draw_loop(sk, lp, P=_p, near=None):
    """P maps 2D part coordinates to sketch points; near(ent, xy) picks an entity end."""
    near = near or _nearest
    curves = sk.sketchCurves
    ents = []
    if lp.segs[0][0] == 'C':
        c = adsk.core.ObjectCollection.create()
        for q in lp.segs[0][1]:
            c.add(P(q))
        spl = curves.sketchFittedSplines.add(c)
        try:
            spl.isClosed = True
        except Exception:
            spl.deleteMe()
            c.add(P(lp.segs[0][1][0]))
            spl = curves.sketchFittedSplines.add(c)
        return [spl]
    first, cur = None, P(lp.start)
    for i, seg in enumerate(lp.segs):
        last = i == len(lp.segs) - 1
        end = first if last else P(seg[-1])
        if seg[0] == 'L':
            ent = curves.sketchLines.addByTwoPoints(cur, end)
        elif seg[0] == 'A':
            ent = curves.sketchArcs.addByThreePoints(cur, P(seg[1]), end)
        else:
            ent = _spline(sk, cur, seg[1], end, P)
        ents.append(ent)
        if first is None:
            first = near(ent, lp.start)
        cur = near(ent, seg[-1])
    return ents


def _on_face(sk, z):
    """Point mapper + end picker for a sketch whose plane sits at local height z."""
    def P(xy):
        return sk.modelToSketchSpace(adsk.core.Point3D.create(xy[0] / 10.0, xy[1] / 10.0, z / 10.0))

    def near(ent, xy):
        q = P(xy)
        a, b = ent.startSketchPoint, ent.endSketchPoint
        return a if a.geometry.distanceTo(q) < b.geometry.distanceTo(q) else b
    return P, near


def _groove(comp, plane, cv, idx, warnings):
    """Model one tapered V-groove: a V-shaped profile swept along the stroke's centreline,
    scaled by a guide rail on the stroke edge (similar triangles = a true V-carve)."""
    vi = adsk.core.ValueInput.createByReal
    sk = comp.sketches.add(plane)
    sk.name = 'groove %d (preview helper)' % idx
    P, near = _on_face(sk, T)
    keep = [i for i, w in enumerate(cv.ws) if w >= 0.35]
    if len(keep) < 4:
        sk.deleteMe()
        return
    i0, i1 = keep[0], keep[-1]

    def spl(pts):
        c = adsk.core.ObjectCollection.create()
        for q in pts:
            c.add(P(q))
        return sk.sketchCurves.sketchFittedSplines.add(c)
    rail_pts = [(p[0] + w * v[0], p[1] + w * v[1]) for p, w, v in
                zip(cv.pts[i0:i1 + 1], cv.ws[i0:i1 + 1], cv.nrm[i0:i1 + 1])]
    try:
        path_c = spl(cv.pts[i0:i1 + 1])
        rail_c = spl(rail_pts)
        pin = comp.constructionPlanes.createInput()
        pin.setByDistanceOnPath(path_c, vi(0))
        npl = comp.constructionPlanes.add(pin)
        npl.isLightBulbOn = False
        tsk = comp.sketches.add(npl)
        tsk.name = 'groove %d profile (preview helper)' % idx
        c, w, v = cv.pts[i0], cv.ws[i0], cv.nrm[i0]
        d = w / math.tan(math.radians(VBIT_ANGLE / 2))
        M = lambda x, y, z: tsk.modelToSketchSpace(adsk.core.Point3D.create(x / 10.0, y / 10.0, z / 10.0))
        A = M(c[0] + w * v[0], c[1] + w * v[1], T)
        B = M(c[0] - w * v[0], c[1] - w * v[1], T)
        C = M(c[0], c[1], T - d)
        lines = tsk.sketchCurves.sketchLines
        l1 = lines.addByTwoPoints(A, B)
        l2 = lines.addByTwoPoints(l1.endSketchPoint, C)
        lines.addByTwoPoints(l2.endSketchPoint, l1.startSketchPoint)
        si = comp.features.sweepFeatures.createInput(
            tsk.profiles.item(0), comp.features.createPath(path_c, False),
            adsk.fusion.FeatureOperations.CutFeatureOperation)
        si.guideRail = comp.features.createPath(rail_c, False)
        si.profileScaling = adsk.fusion.SweepProfileScalingOptions.SweepProfileScaleOption
        comp.features.sweepFeatures.add(si)
        tsk.isVisible = False
    except Exception as e:
        # fallback: a shallow flat recess of the stroke shape, so it still shows
        try:
            _draw_loop(sk, cv.loop, P, near)
            profs = adsk.core.ObjectCollection.create()
            for i in range(sk.profiles.count):
                profs.add(sk.profiles.item(i))
            comp.features.extrudeFeatures.addSimple(
                profs, vi(-0.06), adsk.fusion.FeatureOperations.CutFeatureOperation)
            warnings.append('%s groove %d: shown as a flat recess (%s)' % (comp.name, idx, str(e)[:60]))
        except Exception as e2:
            warnings.append('%s groove %d: no preview (%s)' % (comp.name, idx, str(e2)[:60]))
    sk.isVisible = False


def _terraces(comp, plane, cv, warnings):
    """Preview a flat-bottomed V-carve as stepped terraces (each step = the region inset to
    where the V reaches that depth). Island profiles are left standing."""
    vi = adsk.core.ValueInput.createByReal
    for j, ter in enumerate(cv.terraces):
        try:
            sk = comp.sketches.add(plane)
            sk.name = 'carve depth %.1f (preview helper)' % ter['depth']
            P, near = _on_face(sk, T)
            sk.isComputeDeferred = True
            island = set()
            for q in ter['polys']:
                lo = poly_loop(q['outer'])
                if lo:
                    _draw_loop(sk, lo, P, near)
                for h in q['holes']:
                    lh = poly_loop(h)
                    if lh:
                        island.update(e.entityToken for e in _draw_loop(sk, lh, P, near))
            sk.isComputeDeferred = False
            profs = adsk.core.ObjectCollection.create()
            for i in range(sk.profiles.count):
                pr = sk.profiles.item(i)
                outer = [pl for pl in pr.profileLoops if pl.isOuter]
                if outer and outer[0].profileCurves.item(0).sketchEntity.entityToken in island:
                    continue
                profs.add(pr)
            if profs.count:
                comp.features.extrudeFeatures.addSimple(
                    profs, vi(-ter['depth'] / 10.0), adsk.fusion.FeatureOperations.CutFeatureOperation)
            sk.isVisible = False
        except Exception as e:
            warnings.append('%s carve preview step %d: %s' % (comp.name, j + 1, str(e)[:70]))


_TAPER_SIGN = []   # which sign of draft angle narrows a downward cut (learned on the first region)


def _body_volume(comp):
    return sum(comp.bRepBodies.item(i).volume for i in range(comp.bRepBodies.count))


def _vcut(comp, plane, cv, warnings):
    """True V-carve preview: cut every art region down with the V-bit's half-angle as draft,
    so the walls slope like the real cut and wide regions get a flat floor at max depth.
    A region too narrow to reach max depth makes Fusion's draft collapse, so it is retried
    shallower (a narrow stroke's true V depth is only its half-width anyway)."""
    vi = adsk.core.ValueInput.createByReal
    sk = comp.sketches.add(plane)
    sk.name = 'V-carve regions (preview helper)'
    P, near = _on_face(sk, T)
    sk.isComputeDeferred = True
    isl = set(id(lp) for lp in cv.islands)
    island = set()
    for lp in cv.loops:
        ents = _draw_loop(sk, lp, P, near)
        if id(lp) in isl:
            island.update(e.entityToken for e in ents)
    sk.isComputeDeferred = False
    profs = []
    for i in range(sk.profiles.count):
        pr = sk.profiles.item(i)
        outer = [pl for pl in pr.profileLoops if pl.isOuter]
        if outer and outer[0].profileCurves.item(0).sketchEntity.entityToken in island:
            continue                                   # standing island of wood
        profs.append(pr)
    ext = comp.features.extrudeFeatures
    half = VBIT_ANGLE / 2.0
    depths = [VCARVE_MAX_DEPTH] + [d for d in (3.0, 2.5, 2.0, 1.5, 1.0, 0.6, 0.3) if d < VCARVE_MAX_DEPTH]

    def cut(pr, d, sign):
        try:
            inp = ext.createInput(pr, adsk.fusion.FeatureOperations.CutFeatureOperation)
            inp.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(vi(d / 10.0)),
                                 adsk.fusion.ExtentDirections.NegativeExtentDirection,
                                 adsk.core.ValueInput.createByString('%g deg' % (sign * half)))
            return ext.add(inp)
        except Exception:
            return None

    shallow = failed = 0
    for pr in profs:
        done = False
        for d in depths:
            if not _TAPER_SIGN:
                # learn the narrowing sign: the inward draft removes less wood than the outward one
                removed = {}
                for sign in (-1, 1):
                    v0 = _body_volume(comp)
                    f = cut(pr, d, sign)
                    if f:
                        removed[sign] = v0 - _body_volume(comp)
                        f.deleteMe()
                if len(removed) < 2:
                    continue                           # only the outward draft built: go shallower
                _TAPER_SIGN.append(min(removed, key=removed.get))
            if cut(pr, d, _TAPER_SIGN[0]):
                done = True
                shallow += d < VCARVE_MAX_DEPTH
                break
        failed += not done
    sk.isVisible = False
    if failed:
        warnings.append('%s: %d of %d carve regions could not be previewed (CAM is unaffected)'
                        % (comp.name, failed, len(profs)))


def _build_carves(comp, part, warnings):
    pin = comp.constructionPlanes.createInput()
    pin.setByOffset(comp.xYConstructionPlane, adsk.core.ValueInput.createByReal(part.thick / 10.0))
    top = comp.constructionPlanes.add(pin)
    top.name = 'Carved face'
    top.isLightBulbOn = False
    sk = comp.sketches.add(top)
    sk.name = 'V-CARVE (%g deg V-bit, Engrave)' % VBIT_ANGLE
    P, near = _on_face(sk, part.thick)
    sk.isComputeDeferred = True
    for cv in part.carves:
        for lp in (cv.loops if cv.kind == 'art' else [cv.loop]):
            _draw_loop(sk, lp, P, near)
    sk.isComputeDeferred = False
    if GROOVE_PREVIEW:
        for i, cv in enumerate(part.carves):
            if cv.kind == 'art':
                if ART_PREVIEW == 'taper':
                    _vcut(comp, top, cv, warnings)
                elif ART_PREVIEW == 'terraces':
                    _terraces(comp, top, cv, warnings)
            else:
                _groove(comp, top, cv, i + 1, warnings)


def _build_part(comp, part):
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = part.name + ' profile'
    sk.isComputeDeferred = True
    for lp in part.loops:
        _draw_loop(sk, lp)
    for c, r, nm in part.circles:
        sk.sketchCurves.sketchCircles.addByCenterRadius(_p(c), r / 10.0)
    sk.isComputeDeferred = False

    # Part face = region with the largest bounding box (already excludes all cutouts).
    best, best_d = None, -1
    for i in range(sk.profiles.count):
        bb = sk.profiles.item(i).boundingBox
        d = math.hypot(bb.maxPoint.x - bb.minPoint.x, bb.maxPoint.y - bb.minPoint.y)
        if d > best_d:
            best, best_d = sk.profiles.item(i), d
    ext = comp.features.extrudeFeatures.addSimple(
        best, adsk.core.ValueInput.createByReal(part.thick / 10.0),
        adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    ext.bodies.item(0).name = part.name


def _matrix(t):
    R, tr = t
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(
        adsk.core.Point3D.create(tr[0] / 10.0, tr[1] / 10.0, tr[2] / 10.0),
        adsk.core.Vector3D.create(R[0][0], R[1][0], R[2][0]),
        adsk.core.Vector3D.create(R[0][1], R[1][1], R[2][1]),
        adsk.core.Vector3D.create(R[0][2], R[1][2], R[2][2]))
    return m


def run(context):
    ui = None
    del _TAPER_SIGN[:]
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        root = design.rootComponent

        P = make_parts()
        places = assembled(P) if LAYOUT == 'assembled' else flat(P)
        warnings = []
        for key, part in P.items():
            xfs = places[key]
            occ = root.occurrences.addNewComponent(_matrix(xfs[0]))
            occ.component.name = part.name
            _build_part(occ.component, part)
            if part.carves:
                try:
                    _build_carves(occ.component, part, warnings)
                except Exception as e:
                    warnings.append('%s carving: %s' % (part.name, e))
            for t in xfs[1:]:
                root.occurrences.addExistingComponent(occ.component, _matrix(t))

        app.activeViewport.fit()
        cut = '\n'.join('%d x %s' % (p.qty, p.name) for p in P.values())
        ncv = sum(len(p.carves) for p in P.values())
        if ncv:
            cut += ('\n\nV-carving: %d strokes on the outer faces, sketch "V-CARVE" in each part.\n'
                    'Manufacture > Milling > 2D > Engrave, chamfer mill %g deg, tip 0.\n'
                    'Heights > Bottom height: %.1f mm below stock top -- this caps the pointed\n'
                    'piercings, whose through-holes the end mill cuts. Simulate to check.\n'
                    'In the flat layout every carved face is up.'
                    % (ncv, VBIT_ANGLE, VCARVE_MAX_DEPTH))
        if warnings:
            cut += '\n\nWARNINGS:\n' + '\n'.join(warnings[:15]) + ('\n...' if len(warnings) > 15 else '')
        ui.messageBox('Art Nouveau plank crate built (%s layout).\n\nCut list (%.1f mm ply):\n%s\n\n'
                      'Outside %.0f x %.0f mm, %.0f mm at the planks (+%.0f mm end crests).\n'
                      'Assemble: bottom planks onto the floor fingers, stack the upper planks,\n'
                      'slide both end boards on over the floor end fingers. Glue all joints.'
                      % (LAYOUT, T, cut, BOX_L, BOX_W, BOX_H, END_CREST))
    except Exception:
        if ui:
            ui.messageBox('Failed:\n{}'.format(traceback.format_exc()))
