# crate-job

A CNC-cut plywood under-bed crate with Art Nouveau V-carving, plus a small test box
for checking the joints. Each design is one Python script. It runs as a Fusion 360 script
for a 3D preview, and `export_carbide.py` turns it into SVGs for Carbide Create.

## Layout

| Folder | What |
|---|---|
| `NouveauBox/` | The crate: 14" × 10" × 7" outside, 20 mm plywood, 1/4" end mill for the cut-out |
| `NouveauBox/carbide/` | One SVG per part, plus `_sheet_layout.svg` with all parts nested on one sheet (1115 × 460 mm) |
| `NouveauBox/art_*.json` | Traced V-carve art. Defaults: `art_planks_fitted.json`, `art_end_fullbleed.json` (`_alt` = alternate designs) |
| `NouveauBox/art_options/` | Art generation experiments (AI-generated images, scripts, relief previews) |
| `TestBox/` | 3" × 3" joint test box: 12.8 mm plywood, 1/8" end mill. Cut and fit-checked |

## Use

**Fusion 360:** Utilities → Scripts and Add-Ins → **+** → pick `NouveauBox/` (or
`TestBox/`) → Run. `ART_PREVIEW` switches the carve preview between `'terraces'` and `'taper'`.

**Carbide Create:**

```
cd NouveauBox && python3 export_carbide.py     # needs: pip install shapely
```

Then import `carbide/_sheet_layout.svg`. Each operation is its own SVG group:

| Group | Toolpath | Bit |
|---|---|---|
| `vcarve` (black fill) | Advanced V-Carve, max depth 3.5 mm | 90° V-bit, 1/8" end mill to clear |
| `through` (red) | Contour, inside, full depth | 1/4" end mill |
| `profile` (blue) | Contour, outside, full depth, add tabs. Cut **last** | 1/4" end mill |

The carve overruns past the part edges are deliberate (full-bleed art), and they only reach
into scrap.

## Key parameters (top of each script)

- `T`: measured plywood thickness. Re-measure each sheet and re-export.
- `BIT_D`: cut-out end mill diameter. Sets the dogbone size.
- `CLR`: slot clearance per side (0.15 mm fit well on the test box).
- `BOX_L`, `BOX_W`, `BOX_TOTAL_H`, `PLANKS`: size of the box and its planks.

The art generation scripts (`art_options/*/gen*.sh`) read an OpenAI key from
`~/.config/api-keys/openai.env`. No key is stored in this repo.
