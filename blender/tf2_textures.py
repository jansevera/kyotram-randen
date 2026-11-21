"""Textures for the Kyotram: a one-row colour atlas (one 32 px cell per material) plus matching metal/gloss/AO,
a flat normal map and the emissive strip for the lights. Writes PNG previews and DXT5 .dds via ImageMagick.
Run: python3 tf2_textures.py <out_dir>   (reads <out_dir>/parts.json)"""
import json, os, subprocess, sys
from PIL import Image

OUT = sys.argv[1]
info = json.load(open(os.path.join(OUT, 'parts.json')))
TEX = os.path.join(OUT, 'res/textures/models/vehicle/tram/kyotram')
os.makedirs(TEX, exist_ok=True)
N, CW, H = info['ncell'], 32, 32
alb = Image.new('RGBA', (N * CW, H), (128, 128, 128, 255))
mga = Image.new('RGBA', (N * CW, H), (0, 128, 255, 255))
for name, c in info['atlas'].items():
    x0 = c['cell'] * CW
    rgb = tuple(int(round(max(0, min(1, v)) * 255)) for v in c['rgb'])
    a = int(round(c['alpha'] * 255))
    gloss = max(0.0, min(1.0, c['gloss']))
    for x in range(x0, x0 + CW):
        for y in range(H):
            alb.putpixel((x, y), rgb + (a,))
            mga.putpixel((x, y), (int(c['metal'] * 255), int(gloss * 255), 255, 255))
# colour-blend map for the game's vehicle colour: R 0 = paintable (the purple body cell only), G dirt, B rust
cbl = Image.new('RGBA', (N * CW, H), (255, 128, 0, 255))
paint = info['atlas']['KT_Purple']['cell'] * CW
for x in range(paint, paint + CW):
    for y in range(H):
        cbl.putpixel((x, y), (0, 128, 0, 255))
nrm = Image.new('RGBA', (32, 32), (128, 128, 255, 255))
# emissive strip: 8 cells of 32 px: 0 warm white head lamps, 1 red tail lamps
emi = Image.new('RGBA', (8 * 32, 32), (0, 0, 0, 255))
for k, col in ((0, (255, 244, 220)), (1, (255, 24, 16)), (2, (255, 140, 10))):
    for x in range(k * 32, k * 32 + 32):
        for y in range(32):
            emi.putpixel((x, y), col + (255,))

def save(img, stem):
    png = os.path.join(OUT, 'textures_png'); os.makedirs(png, exist_ok=True)
    p = os.path.join(png, stem + '.png'); img.save(p)
    subprocess.run(['convert', p, '-define', 'dds:compression=dxt5',
                    os.path.join(TEX, stem + '.dds')], check=True)

save(alb, 'kyotram_albedo_opacity')
save(mga, 'kyotram_metal_gloss_ao')
save(nrm, 'kyotram_normal')
save(cbl, 'kyotram_cblend_dirt_rust')
save(emi, 'kyotram_emissive')
print('textures written to', TEX)
