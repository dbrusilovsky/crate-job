"""Full-bleed AI art (RGBA, gaps transparent) -> registered to the true parts -> V-carve JSON + relief.
usage: process_fb.py <crate.py> <side|end> <gen.png> <out.json> <relief.png>"""
import sys, json, math, numpy as np
from PIL import Image
import potrace
from shapely.geometry import Polygon, box, LineString
from shapely.ops import unary_union, transform
from shapely import affinity
import shapely
from scipy.ndimage import median_filter, gaussian_filter1d, distance_transform_edt
import fbgeom as G
L = G.load(sys.argv[1]); WHICH, SRC, OUTJ, OUTR = sys.argv[2:6]
sc = G.scene(L, WHICH); s, ox, oy = sc['s'], sc['ox'], sc['oy']
EXT = 4.5                      # carve continues past the part edge (> V half-width) so it is full depth at the edge
tanh = math.tan(math.radians(L.VBIT_ANGLE / 2))
polys_of = lambda g: [q for q in getattr(g, 'geoms', [g]) if q.geom_type == 'Polygon' and not q.is_empty]

rgba = np.array(Image.open(SRC).convert('RGBA')).astype(int)
H, W = rgba.shape[:2]
DIRECT = 'dark' in SRC                  # unmasked edit of the dark template: planks stay put, no registration
ink = (rgba[..., 3] >= 128) & (rgba[..., :3].mean(2) < 110)
if DIRECT:
    from PIL import ImageDraw
    pm = Image.new('L', (rgba.shape[1], rgba.shape[0]), 0); dr = ImageDraw.Draw(pm)
    for w_ in sc['wood']:
        dr.polygon([G.to_px(sc, *q) for q in w_.buffer(-0.7, join_style=2).exterior.coords], fill=255)
    ink &= np.array(pm) > 0
    ink &= (rgba[..., 2] - rgba[..., 0]) < 25
plist = potrace.Bitmap(ink).trace(turdsize=30, alphamax=1.0, opticurve=True, opttolerance=0.2)
T2 = lambda q: (q.x, q.y)
def bez(p0, p1, p2, p3, n=10):
    return [tuple((1-t)**3*np.array(p0) + 3*(1-t)**2*t*np.array(p1) + 3*(1-t)*t*t*np.array(p2) + t**3*np.array(p3)) for t in np.linspace(0, 1, n)[1:]]
art = Polygon()
for c in plist:
    pts = [T2(c.start_point)]; cur = pts[0]
    for sg in c.segments:
        pts += [T2(sg.c), T2(sg.end_point)] if sg.is_corner else bez(cur, T2(sg.c1), T2(sg.c2), T2(sg.end_point))
        cur = T2(sg.end_point)
    if len(pts) >= 3:
        art = art.symmetric_difference(Polygon(pts).buffer(0))
if art.area > 1.5 * ink.sum():                  # tracer wrapped the image frame: flip back
    art = box(0, 0, W, H).difference(art)
print(f'  traced {art.area / max(ink.sum(), 1):.2f} x the ink pixel area')

def runs(col, n):
    """y-extents of the solid (wood) runs in one column, ignoring specks."""
    r, i = [], 0
    while i < len(col):
        if col[i]:
            j = i
            while j < len(col) and col[j]: j += 1
            if j - i > 4: r.append((i, j))
            i = j
        else:
            i += 1
    out = []                                       # merge runs split by < 4 px of transparency
    for a, b in r:
        if out and a - out[-1][1] < 4: out[-1] = (out[-1][0], b)
        else: out.append((a, b))
    return [v for ab in out for v in ab] if len(out) == n else None

if WHICH == 'side' and not DIRECT:
    # per-column piecewise-linear vertical registration: the AI's plank bands -> the true ones
    tpl = np.array(Image.open('tpl_side.png').convert('L')) > 200
    gen = rgba[..., 3] >= 128
    nk = len(L.PLANKS)
    cols = np.arange(W)
    K = np.full((W, 2 * nk), np.nan); Kt = np.full((W, 2 * nk), np.nan)
    for x in cols:
        a, b = runs(gen[:, x], nk), runs(tpl[:, x], nk)
        if a and b: K[x], Kt[x] = a, b
    ok = ~np.isnan(K[:, 0])
    xs0, xs1 = np.where(ok)[0][[0, -1]]
    D = K - Kt
    for j in range(2 * nk):                         # smooth the offsets, fill odd columns
        d = np.interp(cols, cols[ok], D[ok, j]); t = np.interp(cols, cols[ok], Kt[ok, j])
        D[:, j] = gaussian_filter1d(median_filter(d, 31, mode='nearest'), 6, mode='nearest'); Kt[:, j] = t
    K = Kt + D
    # never squash, stretch <= 10%: align each band on its centre line and crop the excess
    for j in range(nk):
        cm, hm = (K[:, 2*j] + K[:, 2*j+1]) / 2, (K[:, 2*j+1] - K[:, 2*j]) / 2
        ht = (Kt[:, 2*j+1] - Kt[:, 2*j]) / 2
        sc_ = np.clip(ht / hm, 1.0, 1.10)
        K[:, 2*j], K[:, 2*j+1] = cm - ht / sc_, cm + ht / sc_
    short = sum(np.maximum(0, (Kt[:, 1::2] - Kt[:, ::2]) - (K[:, 1::2] - K[:, ::2]) * 1.10).max(0)) / s
    for x in range(W):                               # keep the knots strictly increasing
        for j in range(1, 2 * nk): K[x, j] = max(K[x, j], K[x, j - 1] + 0.5)
    hm, ht = K[:, 1::2] - K[:, ::2], Kt[:, 1::2] - Kt[:, ::2]
    rng = (slice(xs0 + 20, xs1 - 20),)
    ratio = (ht / hm)[rng]  # after clamping
    for k in range(nk):
        r = ratio[:, k]; bad = np.where((r < 0.85) | (r > 1.15))[0] + xs0 + 20
        print(f'    plank {k + 1}: scale {np.percentile(r, 5):.2f}..{np.percentile(r, 95):.2f} (5-95%), outside 0.85-1.15 over {len(bad) / s:.0f} mm' + (f' near x={bad.min() / s - ox / s:.0f}..{bad.max() / s - ox / s:.0f}' if len(bad) else ''))
    print(f'  registration: max shift {np.abs(D[rng]).max() / s:.1f} mm, art scale now {ratio.min():.2f}..{ratio.max():.2f}')
    def remap(x, y, z=None):
        x = np.asarray(x, float); y = np.asarray(y, float)
        xi = np.clip(np.round(x).astype(int), 0, W - 1)
        out = y.copy()
        for i in range(len(y)):
            km, kt = K[xi[i]], Kt[xi[i]]
            if y[i] <= km[0]: out[i] = y[i] + kt[0] - km[0]
            elif y[i] >= km[-1]: out[i] = y[i] + kt[-1] - km[-1]
            else:
                j = np.searchsorted(km, y[i]) - 1
                out[i] = kt[j] + (y[i] - km[j]) * (kt[j + 1] - kt[j]) / max(km[j + 1] - km[j], 1e-6)
        return x, out
    art = transform(remap, shapely.segmentize(art, 2.0)).buffer(0)

art = affinity.affine_transform(art, [1 / s, 0, 0, -1 / s, -ox / s, (H - oy) / s])   # px -> mm
if WHICH == 'end':                                  # board is symmetric: mirror the left half
    cx = L.BOX_W / 2; half = art.intersection(box(-50, -50, cx, 999))
    art = unary_union([half, affinity.scale(half, xfact=-1, origin=(cx, 0))]).buffer(0.05).buffer(-0.05)
    art = art.difference(sc['keepout'])

def carve_for(ol):
    """art inside outline ol, edge slivers absorbed, extended EXT mm straight out past every edge it touches."""
    a = art.intersection(ol)
    wood = ol.difference(a)
    thin = wood.difference(wood.buffer(-0.8).buffer(0.8)).intersection(ol.difference(ol.buffer(-2.5)))
    if sc['keepout'] is not None: thin = thin.difference(sc['keepout'])
    a = unary_union([a, thin])
    a = unary_union([q for q in polys_of(a.buffer(0)) if q.area > 4.0])
    edge = LineString(ol.exterior.coords)
    touch = edge.intersection(a.buffer(0.05))
    ring = ol.buffer(EXT, join_style=2).difference(ol)
    ext = touch.buffer(EXT, cap_style=2).intersection(ring) if not touch.is_empty else Polygon()
    reg = unary_union([a, ext]).buffer(0.02).buffer(-0.02).simplify(0.05)
    terr = []
    for j in range(1, 6):
        d = L.VCARVE_MAX_DEPTH * j / 5
        t = reg.buffer(-d * tanh + 0.25 * tanh).intersection(ol.buffer(0.3, join_style=2)).simplify(0.06)
        terr.append({'depth': d, 'polys': [{'outer': list(q.exterior.coords), 'holes': [list(h.coords) for h in q.interiors]}
                                           for q in polys_of(t) if q.area > 0.5]})
    return reg, {'carves': [{'outer': list(q.exterior.coords), 'holes': [list(h.coords) for h in q.interiors]} for q in polys_of(reg)],
                 'terraces': terr, 'bleed': EXT}

regs = []
if WHICH == 'side':
    out = {}
    for k, ol in enumerate(sc['wood']):
        reg, out[str(k)] = carve_for(ol); regs.append(reg)
        print(f'  plank {k + 1}: {len(out[str(k)]["carves"])} regions, {reg.intersection(ol).area / ol.area * 100:.0f}% carved')
    faces = sc['wood']
else:
    board = Polygon(sc['wood'][0].exterior.coords)
    reg, out = carve_for(board); out['through'] = []; regs.append(reg)
    print(f'  end board: {len(out["carves"])} regions, {reg.intersection(board).area / board.area * 100:.0f}% carved')
    faces = sc['wood']
json.dump(out, open(OUTJ, 'w'))

# relief (true V depth, flat floor at max depth), hillshaded
from matplotlib.path import Path as MPath
px = 0.25
x0, y0, x1, y1 = unary_union(faces).bounds; x0 -= 3; y0 -= 3; x1 += 3; y1 += 3
nx, ny = int((x1 - x0) / px), int((y1 - y0) / px)
X, Y = np.meshgrid(x0 + (np.arange(nx) + .5) * px, y0 + (np.arange(ny) + .5) * px); PP = np.c_[X.ravel(), Y.ravel()]
def mask(g):
    o = np.zeros(ny * nx, bool)
    for q in polys_of(g):
        mm = MPath(np.array(q.exterior.coords)).contains_points(PP)
        for h in q.interiors: mm &= ~MPath(np.array(h.coords)).contains_points(PP)
        o |= mm
    return o.reshape(ny, nx)
inside = mask(unary_union(faces))
cv = unary_union(regs)
if WHICH == 'end':
    P = L.make_parts()['end_a']; cv = unary_union([cv, Polygon(L.loop_points(P.carves[0].loop)).buffer(0)])
carv = mask(cv)
depth = np.minimum(distance_transform_edt(carv) * px / tanh, L.VCARVE_MAX_DEPTH)
gy, gx = np.gradient(-depth, px); light = np.array([-1, 1, 1.4]); light /= np.linalg.norm(light)
nrm = np.dstack([-gx, -gy, np.ones_like(depth)]); nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
rgb = np.array([0.80, 0.66, 0.46])[None, None] * (0.35 + 0.75 * np.clip(nrm @ light, 0, 1)[..., None]) * (1 - 0.06 * depth[..., None])
rgb[~inside] = [0.16, 0.16, 0.18]
Image.fromarray((np.clip(rgb, 0, 1)[::-1] * 255).astype(np.uint8)).resize((nx // 2, ny // 2), Image.LANCZOS).save(OUTR)
