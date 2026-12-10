#!/bin/bash
set -a; source ~/.config/api-keys/openai.env; set +a
cd "$(dirname "$0")"
NAME=$1; EXTRA=$2
PROMPT="This image shows four white wavy wooden planks (the side of a crate, in profile) on a dark blue background. Decorate the planks with carved Art Nouveau ornament, drawn as solid pure black shapes on the white, in the whiplash style of the second image: flowing tendrils that swell, taper to crisp points and curl into spirals, bold strokes, no gray, no shading, no text. Each plank gets its own frieze designed for its shape: main lines follow the plank's waves, motifs larger where it is tall and slimmer where it narrows, a spiral or flourish at each end; the four friezes belong together. Full bleed: ornament runs off the plank edges, no white border strip along edges, no line tracing an edge. CRITICAL: this is an edit of an exact technical drawing. Do NOT move, resize, reshape or redraw the planks, the gaps or the background in any way; every plank edge must stay pixel-exact where it is. Only add black ornament inside the white areas. $EXTRA"
curl -s https://api.openai.com/v1/images/edits -H "Authorization: Bearer $OPENAI_API_KEY" \
  -F "image[]=@tpl_dark.png" -F "image[]=@gen_end_b.png" \
  --form-string "model=gpt-image-2.6-sunburst" --form-string "prompt=$PROMPT" \
  --form-string "size=1536x1024" --form-string "quality=high" -o "resp_dark_$NAME.json"
/usr/bin/python3 - "$NAME" <<'PY'
import sys, json, base64
n = sys.argv[1]; d = json.load(open(f'resp_dark_{n}.json'))
if 'error' in d: print(n, 'ERROR', d['error'].get('message')); sys.exit()
open(f'gen_dark_{n}.png', 'wb').write(base64.b64decode(d['data'][0]['b64_json'])); print(n, 'ok')
PY
