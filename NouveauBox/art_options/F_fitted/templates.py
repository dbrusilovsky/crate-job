import sys
from PIL import Image, ImageDraw
import fbgeom as G
L = G.load(sys.argv[1])
GRAY = (150, 150, 150)
for which in ('side', 'end'):
    sc = G.scene(L, which)
    img = Image.new('RGB', (G.W, G.H), GRAY); d = ImageDraw.Draw(img)
    mask = Image.new('RGBA', (G.W, G.H), (0, 0, 0, 255)); md = ImageDraw.Draw(mask)
    for w in sc['wood']:
        for g in getattr(w, 'geoms', [w]):
            d.polygon([G.to_px(sc, *q) for q in g.exterior.coords], fill=(255, 255, 255))
            md.polygon([G.to_px(sc, *q) for q in g.exterior.coords], fill=(0, 0, 0, 0))
            for h in g.interiors:
                d.polygon([G.to_px(sc, *q) for q in h.coords], fill=GRAY)
                md.polygon([G.to_px(sc, *q) for q in h.coords], fill=(0, 0, 0, 255))
    img.save(f'tpl_{which}.png'); mask.save(f'mask_{which}.png')
    print(which, 'px/mm', round(sc['s'], 2))
