"""Depot icons for the Kyotram: transparent orthographic side views like the vanilla ones
(models_small @2x: 16 px per metre, 96 px tall, vehicle standing on the bottom edge; models_20 @2x: 40 px tall).
Run: python tf2_icons.py <game_dir> <mod_dir>"""
import sys, os, subprocess
GAME, MOD = sys.argv[-2], sys.argv[-1]
sys.argv = [sys.argv[0], GAME, '0', '/tmp/claude-0/work/icons_tmp', 'none']
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tf2_verify.py')).read())
import bpy
from mathutils import Vector
sc = bpy.context.scene
for o in list(bpy.data.objects):
    if o.type == 'MESH' and o.name.startswith(('Plane', 'Cube')): bpy.data.objects.remove(o)
    elif o.type == 'LIGHT' and o.name.startswith('SaloonLight'): bpy.data.objects.remove(o)
sc.render.film_transparent = True
sc.cycles.samples = 64
sun = bpy.data.objects['Sun']; sun.rotation_euler = (1.0, 0, 3.1416 - 0.3)
car = [o for o in bpy.data.objects if o.type == 'MESH']
H, PXM = 5.0, 16                      # 96 px = 6 m at 16 px/m; vehicle on the bottom edge
cam = sc.camera; cam.data.type = 'ORTHO'
cam.rotation_euler = (1.5707963, 0, 3.1415927)  # looking -y: front (+x) on the left, pantograph end on the right
OUT = os.path.join(MOD, 'res/textures/ui')
def write_tga(src, h, dst):
    """Uncompressed 32-bit TGA laid out like the vanilla icons: rows stored bottom row first, origin bottom-left."""
    from PIL import Image
    im = Image.open(src).convert('RGBA'); im = im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)
    w = im.width
    px = im.transpose(Image.FLIP_TOP_BOTTOM).tobytes('raw', 'BGRA')
    hdr = bytes([0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, w & 255, w >> 8, h & 255, h >> 8, 32, 8])
    open(dst, 'wb').write(hdr + px)
PURPLE = (0.486, 0.102, 0.573)
def is_paint(m):
    """Materials made by tf2_verify are keyed by the atlas colour they sampled; the purple body cell is the painted one."""
    try: key = eval(m.name)
    except Exception: return False
    return key[0] != 'E' and all(abs(a - b) < 0.03 for a, b in zip(key[0][:3], PURPLE))
def mask_mode(on, saved={}):
    """Swap every material to flat white (paintable body) or flat black, for the colour-mask icon, and back."""
    for m in bpy.data.materials:
        if not m.use_nodes or 'Principled BSDF' not in m.node_tree.nodes: continue
        p = m.node_tree.nodes['Principled BSDF']
        names = ('Base Color', 'Emission Color', 'Emission Strength', 'Alpha', 'Metallic', 'Roughness')
        if on:
            saved[m.name] = [tuple(p.inputs[n].default_value) if hasattr(p.inputs[n].default_value, '__len__')
                             else p.inputs[n].default_value for n in names]
            w = 1.0 if is_paint(m) else 0.0
            for n, v in zip(names, ((0, 0, 0, 1), (w, w, w, 1), 1.0, 1.0, 0.0, 1.0)): p.inputs[n].default_value = v
        elif m.name in saved:
            for n, v in zip(names, saved[m.name]): p.inputs[n].default_value = v
def write_mask(src, h, dst):
    """8-bit grey TGA (type 3) like vanilla *_cblend@2x.tga: 255 where the game's chosen colour shows, rows bottom-up."""
    from PIL import Image
    import numpy as np
    im = Image.open(src).convert('RGBA'); im = im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)
    a = np.asarray(im).astype(float) / 255
    g = (np.where(a[..., 0] * a[..., 3] > 0.35, 255, 0)).astype(np.uint8)
    w = im.width
    hdr = bytes([0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, w & 255, w >> 8, h & 255, h >> 8, 8, 0])
    open(dst, 'wb').write(hdr + np.flipud(g).tobytes())
def shoot(stem, length):
    w = int(round(length * PXM)) + 4
    sc.render.resolution_x, sc.render.resolution_y = w, 96
    cam.data.ortho_scale = w / PXM
    cam.location = (0, 30, 96 / PXM / 2)
    tmp = f'/tmp/claude-0/work/icons_tmp/{stem}.png'
    sc.render.filepath = tmp; bpy.ops.render.render(write_still=True)
    mtmp = f'/tmp/claude-0/work/icons_tmp/{stem}_cblend.png'
    mask_mode(True); sc.render.filepath = mtmp; bpy.ops.render.render(write_still=True); mask_mode(False)
    for folder, h in (('models_small', 96), ('models_20', 40)):
        d = os.path.join(OUT, folder, 'vehicle/tram/kyotram'); os.makedirs(d, exist_ok=True)
        write_tga(tmp, h, os.path.join(d, f'{stem}@2x.tga'))
        write_mask(mtmp, h, os.path.join(d, f'{stem}_cblend@2x.tga'))
shoot('kyotram_single', 14.72)
shoot('kyotram_menu', 14.72)
for o in car:                          # second car behind the first
    o.location.x += 7.36
    c = o.copy(); sc.collection.objects.link(c); c.location.x -= 14.72
shoot('kyotram_pair', 29.44)
