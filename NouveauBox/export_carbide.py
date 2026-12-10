"""
Export the crate as true-scale SVGs for Carbide Create.

    python3 export_carbide.py          (needs:  pip install shapely)

Writes ./carbide/<part>.svg for every part, plus ./carbide/_sheet_layout.svg with all parts
nested on one sheet (the script's 'flat' layout, every carved face up). Layers / colours:

  vcarve   black fill   Advanced V-carve, 90 deg bit, max depth VCARVE_MAX_DEPTH,
                        your end mill (1/8") as the pocket (clearing) tool
  through  red line     Contour, INSIDE, full depth, 1/4" end mill (through-cuts incl. the hand hole)
  profile  blue line    Contour, OUTSIDE, full depth, 1/4" end mill, add tabs  (cut this LAST)

Units are millimetres; check one known size after import (an end board is BOX_W wide).
"""
import os
import importlib.util
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('crate', os.path.join(HERE, 'NouveauBox.py'))
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)


def face_of(part):
    outer = Polygon(L.loop_points(part.loops[0], 64)).buffer(0)
    cuts = [Polygon(L.loop_points(lp, 64)).buffer(0) for lp in part.loops[1:]]
    cuts += [Point(c).buffer(r, 48) for c, r, _ in part.circles]
    return outer.difference(unary_union(cuts)) if cuts else outer


def carve_polys(part):
    out = []
    for cv in part.carves:
        if cv.kind == 'art':
            out += [Polygon(o, hs).buffer(0) for o, hs in cv.polys]
        else:
            out.append(Polygon(L.loop_points(cv.loop)).buffer(0))
    return [g for p in out for g in getattr(p, 'geoms', [p]) if g.geom_type == 'Polygon']


def ring_d(coords, dx, dy, ymax):
    pts = [(x + dx, ymax - (y + dy)) for x, y in coords]
    return 'M' + ' L'.join('%.3f,%.3f' % q for q in pts) + ' Z'


def part_svg(part, dx=0.0, dy=0.0, ymax=0.0):
    """-> {'vcarve': [...], 'through': [...], 'profile': [...]} SVG path elements."""
    f = face_of(part)
    out = {'vcarve': [], 'through': [], 'profile': []}
    out['profile'].append('<path fill="none" stroke="#0000ff" stroke-width="0.3" d="%s"/>' % ring_d(f.exterior.coords, dx, dy, ymax))
    for r in f.interiors:
        out['through'].append('<path fill="none" stroke="#ff0000" stroke-width="0.3" d="%s"/>' % ring_d(r.coords, dx, dy, ymax))
    for g in carve_polys(part):
        d = ring_d(g.exterior.coords, dx, dy, ymax) + ''.join(' ' + ring_d(h.coords, dx, dy, ymax) for h in g.interiors)
        out['vcarve'].append('<path fill="#000000" fill-rule="evenodd" stroke="none" d="%s"/>' % d)
    return out


def grouped(ops):
    """One top-level group per operation: in Carbide Create one click selects a whole operation."""
    body = []
    for op in ('vcarve', 'through', 'profile'):
        if ops[op]:
            body += ['<g id="%s">' % op] + ops[op] + ['</g>']
    return body


def write_svg(path, w, h, body):
    with open(path, 'w') as fh:
        fh.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                 '<svg xmlns="http://www.w3.org/2000/svg" width="%.3fmm" height="%.3fmm" viewBox="0 0 %.3f %.3f">\n'
                 % (w, h, w, h))
        fh.write('\n'.join(body) + '\n</svg>\n')


def main():
    P = L.make_parts()
    os.makedirs(os.path.join(HERE, 'carbide'), exist_ok=True)
    for key, part in P.items():
        x0, y0, x1, y1 = face_of(part).bounds
        write_svg(os.path.join(HERE, 'carbide', key + '.svg'), x1 - x0, y1 - y0,
                  grouped(part_svg(part, -x0, -y0, y1 - y0)))
    places = L.flat(P)
    W, H = 0.0, 0.0
    for key, ts in places.items():
        for t in ts:
            x0, y0, x1, y1 = face_of(P[key]).bounds
            W, H = max(W, x1 + t[1][0] + L.GAP), max(H, y1 + t[1][1] + L.GAP)
    ops = {'vcarve': [], 'through': [], 'profile': []}
    for key, ts in places.items():
        for t in ts:
            for op, els in part_svg(P[key], t[1][0], t[1][1], H).items():
                ops[op] += els
    write_svg(os.path.join(HERE, 'carbide', '_sheet_layout.svg'), W, H, grouped(ops))
    print('wrote %d part SVGs + sheet layout (%.0f x %.0f mm) to %s'
          % (len(P), W, H, os.path.join(HERE, 'carbide')))


if __name__ == '__main__':
    main()
