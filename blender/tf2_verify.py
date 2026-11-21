"""Read the exported TF2 .msh/.msh.blob files back (independent of the exporter's Blender data), colour them from the
atlas PNGs by their UVs, place them like the single-car .mdl, and render previews per LOD.
Run: python tf2_verify.py <game_dir> <lod 0|1|2> <out_png_dir> [views,comma]"""
import bpy, sys, os, struct, math, re
import numpy as np
from mathutils import Vector
from PIL import Image

GAME, LOD, OUTD = sys.argv[-4], int(sys.argv[-3]), sys.argv[-2]
VIEWS = sys.argv[-1].split(',')
MESH = os.path.join(GAME, 'res/models/mesh/vehicle/tram/kyotram')
alb = np.asarray(Image.open(os.path.join(GAME, 'textures_png/kyotram_albedo_opacity.png')).convert('RGBA')) / 255.0
mga = np.asarray(Image.open(os.path.join(GAME, 'textures_png/kyotram_metal_gloss_ao.png')).convert('RGBA')) / 255.0
emi = np.asarray(Image.open(os.path.join(GAME, 'textures_png/kyotram_emissive.png')).convert('RGBA')) / 255.0

def read_lua_msh(path):
    s = open(path).read()
    def block(sec):
        i = s.index(sec + ' = {'); return s[i:]
    sub = s[s.index('subMeshes'):s.index('vertexAttr')]
    va = s[s.index('vertexAttr'):]
    get = lambda txt, key, fld: int(re.search(key + r' = \{[^}]*?' + fld + r' = (\d+)', txt, re.S).group(1))
    attrs = {k: (get(va, k, 'count'), get(va, k, 'numComp'), get(va, k, 'offset')) for k in ('position', 'normal', 'uv0', 'tangent')}
    inds = {k: (get(sub, k, 'count'), get(sub, k, 'offset')) for k in ('position', 'normal', 'uv0', 'tangent')}
    return attrs, inds

def load_msh(name):
    attrs, inds = read_lua_msh(os.path.join(MESH, name + '.msh'))
    blob = open(os.path.join(MESH, name + '.msh.blob'), 'rb').read()
    A = {k: np.frombuffer(blob, '<f4', c // 4, o).reshape(-1, nc) for k, (c, nc, o) in attrs.items()}
    I = {k: np.frombuffer(blob, '<u4', c // 4, o) for k, (c, o) in inds.items()}
    assert len({len(v) for v in I.values()}) == 1, 'index streams differ in length'
    for k in I: assert I[k].max() < len(A[k]), k
    return A, I

def sample(img, u, v):
    h, w = img.shape[:2]
    return img[min(h - 1, int(v * h)), min(w - 1, int(u * w))]

mats = {}
def material(key, rgba, metal, gloss, emissive=False):
    if key in mats: return mats[key]
    m = bpy.data.materials.new(str(key)); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*[c ** 2.2 for c in rgba[:3]], 1)
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = 1 - gloss
    if rgba[3] < 0.99:
        p.inputs['Alpha'].default_value = rgba[3]
    if emissive:
        p.inputs['Emission Color'].default_value = (*[c ** 2.2 for c in rgba[:3]], 1)
        p.inputs['Emission Strength'].default_value = 4.0
    mats[key] = m
    return m

def place(name, loc=(0, 0, 0), emissive=False):
    A, I = load_msh(name)
    P = A['position'][I['position']]; Nn = A['normal'][I['normal']]; UV = A['uv0'][I['uv0']]
    ntri = len(P) // 3
    verts = [tuple(p) for p in P]
    faces = [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(ntri)]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    keys = []
    for i in range(ntri):
        u, v = UV[3 * i]
        if emissive:
            keys.append(('E', tuple(np.round(sample(emi, u, v), 3))))
        else:
            keys.append((tuple(np.round(sample(alb, u, v), 3)), tuple(np.round(sample(mga, u, v)[:2], 3))))
    uniq = sorted(set(keys), key=str)
    for k in uniq:
        if k[0] == 'E':
            me.materials.append(material(k, k[1], 0, 0.5, True))
        else:
            me.materials.append(material(k, k[0], k[1][0], k[1][1]))
    me.polygons.foreach_set('material_index', [uniq.index(k) for k in keys])
    me.polygons.foreach_set('use_smooth', [True] * ntri)
    me.normals_split_custom_set([tuple(n) for n in Nn])
    me.validate(clean_customdata=False)
    ob = bpy.data.objects.new(name, me); ob.location = loc
    bpy.context.scene.collection.objects.link(ob)
    return ntri

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
WR, BC, WB = 0.38, 4.05, 1.40
t = 0
if LOD == 0:
    for n in ('body_lod0', 'interior_lod0', 'glass_lod0'): t += place(n)
    for s, b in ((1, 'bogie1_lod0'), (-1, 'bogie2_lod0')):
        t += place(b, (s * BC, 0, WR))
        for dx in (WB / 2, -WB / 2): t += place('wheel_lod0', (s * BC + dx, 0, WR))
elif LOD == 1:
    t += place('body_lod1')
    for s, b in ((1, 'bogie1_lod1'), (-1, 'bogie2_lod1')):
        t += place(b, (s * BC, 0, WR))
        for dx in (WB / 2, -WB / 2): t += place('wheel_lod1', (s * BC + dx, 0, WR))
else:
    t += place('body_lod2')
# passenger door leaves (own meshes since the doors are animated); OPEN=1 shows them slid open
if LOD < 2:
    import json
    for d in json.load(open(os.path.join(GAME, 'parts.json')))['doors']:
        dx = d['dir'] * (d['width'] - 0.03) * (1 if os.environ.get('OPEN') else 0)
        t += place('%s_lod%d' % (d['name'], LOD), (dx, 0, 0))
        if LOD == 0: t += place(d['name'] + '_glass_lod0', (dx, 0, 0))
lit = os.environ.get('LIT', '')
if lit:
    for n in lit.split(','): t += place(n, emissive=True)
print('LOD', LOD, 'triangles', t)
# LABELS=<text>: stand-in for the game's LINE_NAME label (amber, emissive), placed like tf2_mod.add_label places it
if os.environ.get('LABELS'):
    import json
    lm = bpy.data.materials.new('LabelAmber'); lm.use_nodes = True
    lp = lm.node_tree.nodes['Principled BSDF']; lp.inputs['Base Color'].default_value = (0, 0, 0, 1)
    lp.inputs['Emission Color'].default_value = (0.93, 0.30, 0.016, 1); lp.inputs['Emission Strength'].default_value = 6.0
    for b in json.load(open(os.path.join(GAME, 'parts.json')))['signs']:
        mn, mx, n = b['min'], b['max'], b['normal']
        s_ = 1 if n[0] > 0 else -1
        x = (mx[0] if s_ > 0 else mn[0]) + s_ * 0.004
        cu = bpy.data.curves.new('Lbl', 'FONT'); cu.body = os.environ['LABELS']; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
        cu.size = (mx[2] - mn[2]) * 0.75
        ob = bpy.data.objects.new('Lbl', cu); sc.collection.objects.link(ob); ob.data.materials.append(lm)
        ob.location = (x, 0, (mn[2] + mx[2]) / 2)
        ob.rotation_euler = (math.radians(90), 0, math.radians(90 * s_))

sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 32; sc.cycles.use_denoising = True
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.75, 0.82, 0.92, 1); bg.inputs[1].default_value = 0.8
sun = bpy.data.lights.new('Sun', 'SUN'); sun.energy = 3.5; sun.angle = 0.1
so = bpy.data.objects.new('Sun', sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(50), 0, math.radians(-35))
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.001))
gm = bpy.data.materials.new('G'); gm.use_nodes = True
gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.35, 0.35, 0.36, 1)
bpy.context.object.data.materials.append(gm)
for yl in (0.33, -0.33):
    ld = bpy.data.lights.new('SaloonLight', 'AREA'); ld.shape = 'RECTANGLE'; ld.size = 0.06; ld.size_y = 11.0; ld.energy = 900
    lo = bpy.data.objects.new('SaloonLight', ld); sc.collection.objects.link(lo); lo.location = (0, yl, 3.05)
cam = bpy.data.cameras.new('C'); co = bpy.data.objects.new('C', cam); sc.collection.objects.link(co); sc.camera = co
V = {
    'threequarter': ((13.5, -10.5, 3.2), (1.5, 0, 1.6), 35),
    'side': ((0, -30, 1.9), (0, 0, 1.9), 50),
    'front': ((22, 0, 1.9), (0, 0, 1.9), 85),
    'rear34': ((-12, 9, 5.5), (-1, 0, 1.7), 35),
    'frontclose': ((11.0, -3.8, 2.3), (7.0, 0, 1.9), 35),
    'bogieclose': ((-1.5, -4.2, 0.6), (-4.05, -0.6, 0.45), 45),
    'interior': ((5.85, -0.12, 2.35), (-3.0, 0.08, 1.95), 15),
    'far': ((60, -45, 12), (0, 0, 1.6), 50),
    'mid': ((30, -22, 6), (0, 0, 1.6), 50),
    'doorout': ((7.5, -6.5, 1.8), (4.8, -1.2, 1.6), 35),
    'doorin': ((2.2, 0.3, 1.9), (4.8, -1.25, 1.5), 22),
    'doorinwide': ((1.5, 0.8, 1.7), (4.8, -1.25, 1.4), 30),
    'signfront': ((12.0, -1.2, 2.6), (7.0, 0, 2.6), 40),
    'signside': ((8.6, -2.6, 2.9), (7.0, 0, 2.75), 30),
}
os.makedirs(OUTD, exist_ok=True)
for name in VIEWS:
    if name not in V: continue
    loc, tgt, lens = V[name]
    co.location = loc; co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); cam.lens = lens
    cam.clip_start = 0.1
    sc.render.resolution_x, sc.render.resolution_y = (900, 1000) if name == 'front' else (1600, 900)
    sc.render.filepath = os.path.join(OUTD, f'lod{LOD}-{name}.png')
    bpy.ops.render.render(write_still=True)
