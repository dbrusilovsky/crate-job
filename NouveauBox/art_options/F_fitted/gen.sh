#!/bin/bash
# gen.sh <side|end> <name> <extra>
set -a; source ~/.config/api-keys/openai.env; set +a
cd "$(dirname "$0")"
WHICH=$1; NAME=$2; EXTRA=$3
COMMON="Bold black stencil ornament: solid pure black filled shapes on pure white, no gray tones, no shading, no outline-only shapes, no text. Same Art Nouveau whiplash style as the second image: flowing Guimard-style tendrils that swell, taper to crisp sharp points and curl into spirals; bold strokes, never hairline thin. FULL BLEED: the ornament runs right off the edges of the white shapes and is cut by them, as if it was carved into a bigger board before the shape was cut out. Never leave a white margin or border strip along the edges, and never draw a line tracing an edge. Keep every gray area exactly as it is, flat gray, never draw on gray."
if [ "$WHICH" = side ]; then
PROMPT="The first image shows the four wavy planks (white) of one long side of a wooden crate, true to scale, with the gaps between them in gray. Design the carved ornament specifically for these planks: in each plank the ornament flows along the plank's own wave, its main lines running parallel to the plank and bending with it; motifs grow larger where the plank is tall and thin into slender tendrils where it narrows; spirals are sized to fit the plank's height. The four planks read together as one composed side (a shared rhythm, related motifs stacked in step), not as unrelated strips and not as an all-over wallpaper. $COMMON $EXTRA"
else
PROMPT="The first image shows the end board of a wooden crate (white), true to scale, with a pointed oval hand hole near the top (gray). Design the carved ornament specifically for this board: mirror-symmetric left to right, composed around the hand hole (leave just a thin even white ring directly around the hole), with large whiplash curves sweeping from the hole down and out to the edges and corners and running off them. $COMMON $EXTRA"
fi
curl -s https://api.openai.com/v1/images/edits -H "Authorization: Bearer $OPENAI_API_KEY" \
  -F "image[]=@tpl_$WHICH.png" -F "image[]=@ref.png" -F "mask=@mask_$WHICH.png" \
  --form-string "model=gpt-image-2.6-sunburst" --form-string "prompt=$PROMPT" \
  --form-string "size=1536x1024" --form-string "quality=high" -o "resp_${WHICH}_${NAME}.json"
/usr/bin/python3 - "$WHICH" "$NAME" <<'PY'
import sys, json, base64
w, n = sys.argv[1:3]; d = json.load(open(f'resp_{w}_{n}.json'))
if 'error' in d: print(w, n, 'ERROR', d['error'].get('message')); sys.exit()
open(f'gen_{w}_{n}.png', 'wb').write(base64.b64decode(d['data'][0]['b64_json'])); print(w, n, 'ok')
PY
