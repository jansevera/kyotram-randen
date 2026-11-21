import bpy, math, sys
from mathutils import Vector
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.open_mainfile(filepath='/tmp/claude-0/work/kyotram.blend')
sc = bpy.context.scene
# destination sign shown dark, as in game (no orange glow)
for n in bpy.data.materials['KT_Sign'].node_tree.nodes:
    if n.type == 'BSDF_PRINCIPLED':
        n.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1)
        n.inputs['Emission Strength'].default_value = 0.0
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 96
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.75, 0.82, 0.92, 1); bg.inputs[1].default_value = 0.8
sun = bpy.data.lights.new('Sun', 'SUN'); sun.energy = 3.5; sun.angle = 0.1
so = bpy.data.objects.new('Sun', sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(50), 0, math.radians(-35))
bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, -0.001))
gm = bpy.data.materials.new('G'); gm.use_nodes = True
gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.35, 0.35, 0.36, 1)
bpy.context.object.data.materials.append(gm)
for y in (-0.7175, 0.7175):
    bpy.ops.mesh.primitive_cube_add(location=(0, y, 0.0), scale=(30, 0.035, 0.002))
cam = bpy.data.cameras.new('C'); co = bpy.data.objects.new('C', cam); sc.collection.objects.link(co); sc.camera = co
views = {
    'threequarter': ((14.0, -12.5, 4.0), (0.8, 0, 1.0), 50),
    'side': ((0, -30, 1.9), (0, 0, 1.9), 50),
    'front': ((22, 0, 1.9), (0, 0, 1.9), 85),
    'rear34': ((-12, 9, 5.5), (-1, 0, 1.7), 35),
    'top': ((0, 0, 40), (0, 0.0001, 0), 95),
    'capclose': ((3.0, -5.5, 5.2), (5.6, 0, 3.2), 45),
    'capcorner': ((4.6, -3.6, 4.3), (5.5, -0.9, 3.3), 40),
    'sideortho': ((0, -30, 1.85), (0, 0, 1.85), 50),
    'doorclose': ((7.4, -3.2, 1.7), (4.8, -1.2, 1.7), 30),
    'frontclose': ((11.0, -3.8, 2.3), (7.0, 0, 1.9), 35),
    'hltop': ((8.6, -2.2, 3.4), (7.1, -0.75, 1.5), 40),
    'hlclose': ((8.3, -1.9, 1.75), (7.15, -0.75, 1.47), 45),
    'wiper': ((9.0, -0.9, 2.05), (7.1, -0.28, 1.76), 40),
    'roofseam': ((-2.2, -6.8, 6.6), (-1.2, 0, 3.6), 35),
    'trimjoint': ((7.75, 0.05, 1.80), (7.12, 0.60, 1.49), 50),
    'hlrear': ((-8.3, 1.9, 1.75), (-7.15, 0.75, 1.47), 45),
    'stepclose': ((8.6, -3.0, 1.3), (6.35, -1.25, 0.8), 40),
    'endtop': ((5.6, 0, 20), (5.6, 0.0001, 0), 60),
    'stepfront': ((7.6, -2.3, 1.2), (6.3, -1.2, 0.8), 40),
    'skirtlow': ((9.6, -2.6, 1.3), (7.2, -0.2, 0.4), 32),
    'skirtfront': ((11.5, 0, 0.55), (7.2, 0, 0.45), 70),
    'skirttip': ((7.9, -2.2, 1.0), (6.5, -1.0, 0.42), 45),
    'spoilertop': ((6.85, 0, 20.0), (6.85, 0.0001, 0), 50),
    'capfront': ((8.8, -0.9, 2.6), (7.2, 0, 2.9), 40),
    'roofclose': ((7.5, -6.5, 7.0), (0, 0, 3.4), 40),
    'underlow': ((2.0, -7.5, 0.35), (0.5, 0, 0.45), 50),
    'bogieclose': ((-1.5, -4.2, 0.6), (-4.05, -0.6, 0.45), 45),
    'underlevel': ((-1.2, -9.0, 0.18), (-1.2, 0, 0.30), 30),
    'bracketfront': ((9.5, -1.05, 0.42), (6.3, -1.05, 0.42), 30),
    'pantoside': ((-4.5, -9.0, 4.1), (-4.3, 0, 4.1), 40),
    'panto34': ((-1.6, -4.2, 5.4), (-4.3, 0, 4.0), 40),
    'pantorear': ((-11.0, -3.0, 5.2), (-4.5, 0, 4.1), 30),
    'interior': ((5.85, -0.12, 2.35), (-3.0, 0.08, 1.95), 15),
    'interiorseat': ((-0.6, -0.55, 2.25), (1.9, 1.05, 1.35), 20),
    'interiordoor': ((1.0, 0.55, 2.3), (4.8, -1.1, 1.6), 18),
    'sidewin': ((1.5, -6.0, 1.9), (1.0, 0, 1.7), 35),
    'interiorcab': ((2.2, 0.0, 2.3), (6.08, 0.0, 2.0), 20),
    'cabinside': ((6.15, -0.45, 2.35), (7.0, 0.25, 1.7), 14),
    'couplerclose': ((8.6, -1.5, 0.75), (7.05, 0, 0.45), 35),
    'couplerside': ((7.0, -3.2, 0.5), (7.0, 0, 0.45), 35),
}
# saloon lighting: two long area lights under the ceiling light strips
for yl in (0.33, -0.33):
    ld = bpy.data.lights.new('SaloonLight', 'AREA'); ld.shape = 'RECTANGLE'; ld.size = 0.06; ld.size_y = 11.0; ld.energy = 900
    lo = bpy.data.objects.new('SaloonLight', ld); sc.collection.objects.link(lo); lo.location = (0, yl, 3.05)
import os
sel = os.environ.get('VIEWS')
for name, (loc, tgt, lens) in views.items():
    if sel and name not in sel.split(','): continue
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam.lens = lens
    cam.type = 'PERSP'
    cam.clip_start = 0.1
    if name == 'spoilertop':                      # straight down, body cut away above the spoiler
        cam.type = 'ORTHO'; cam.ortho_scale = 2.6
        cam.clip_start = 20.0 - 0.62
        sc.render.resolution_x, sc.render.resolution_y = 1000, 1400
    elif name == 'top':
        cam.type = 'ORTHO'; cam.ortho_scale = 15.8
        sc.render.resolution_x, sc.render.resolution_y = 2000, 400
    elif name == 'endtop':
        cam.type = 'ORTHO'; cam.ortho_scale = 3.4
        sc.render.resolution_x, sc.render.resolution_y = 1100, 1200
    elif name == 'sideortho':
        cam.type = 'ORTHO'; cam.ortho_scale = 15.6
        sc.render.resolution_x, sc.render.resolution_y = 2400, 840
    elif name == 'front':
        sc.render.resolution_x, sc.render.resolution_y = 900, 1000
    else:
        sc.render.resolution_x, sc.render.resolution_y = 1200, 1200
    sc.render.filepath = f'{out}/{name}.png'
    bpy.ops.render.render(write_still=True)
