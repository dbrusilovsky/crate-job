"""Shared geometry for the full-bleed templates: wood regions in mm and the mm<->px mapping."""
import importlib.util
from shapely.geometry import Polygon
from shapely.ops import unary_union
W, H = 1536, 1024
def load(path):
    spec = importlib.util.spec_from_file_location('m', path); L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
    return L
def scene(L, which):
    P = L.make_parts()
    if which == 'side':
        wood = [Polygon(L.loop_points(P['plank%d_f' % k].loops[0], 64)).buffer(0) for k in range(len(L.PLANKS))]
        keepout = None
        x1, y1 = L.BOX_L, max(w.bounds[3] for w in wood)
        s = min((W - 60) / x1, (H - 60) / y1)
    else:
        p = P['end_a']
        board = Polygon(L.loop_points(p.loops[0], 64)).buffer(0)
        hand = Polygon(L.loop_points(p.loops[1], 64)).buffer(0)       # pointed hand hole
        bevel = Polygon(L.loop_points(p.carves[0].loop)).buffer(0)     # its V-bevel
        wood = [board.difference(hand)]
        keepout = unary_union([hand, bevel]).buffer(3.0)               # wood ring framing the hole
        x1, y1 = L.BOX_W, board.bounds[3]
        s = min((W - 80) / x1, (H - 40) / y1)
    ox, oy = (W - x1 * s) / 2, (H - y1 * s) / 2
    return dict(wood=wood, keepout=keepout, s=s, ox=ox, oy=oy)
def to_px(sc, x, y):
    return (sc['ox'] + x * sc['s'], H - (sc['oy'] + y * sc['s']))
