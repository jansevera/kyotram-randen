import bpy, bmesh, math, sys
from mathutils import Vector
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.open_mainfile(filepath='/tmp/claude-0/work/kyotram.blend')
car = bpy.data.objects['Kyotram']
wi = [i for i, m in enumerate(car.data.materials) if m and m.name == 'KT_White']
print('white idx', wi, [m.name for m in car.data.materials if m and 'hite' in m.name])
me = car.data
bm = bmesh.new(); bm.from_mesh(me)
keep = set()
for f in bm.faces:
    c = f.calc_center_median()
    if f.material_index in wi and c.z < 0.45 and c.x > 5.5:
        keep.add(f.index)
dele = [f for f in bm.faces if f.index not in keep]
bmesh.ops.delete(bm, geom=dele, context='FACES')
sp = bpy.data.meshes.new('Spoiler'); bm.to_mesh(sp)
for m in me.materials: sp.materials.append(m)
ob = bpy.data.objects.new('Spoiler', sp); bpy.context.scene.collection.objects.link(ob)
car.hide_render = True
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name not in ('Spoiler',): o.hide_render = True
lo = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
mn = Vector((min(v.x for v in lo), min(v.y for v in lo), min(v.z for v in lo)))
mx = Vector((max(v.x for v in lo), max(v.y for v in lo), max(v.z for v in lo)))
print('spoiler bbox', [round(v, 3) for v in mn], [round(v, 3) for v in mx])
cx, cy, cz = (mn + mx) / 2
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.device = 'CPU'
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
sc.render.film_transparent = True
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.82, 0.84, 0.88, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.0
sun = bpy.data.lights.new('Sun', 'SUN'); sun.energy = 3.0; so = bpy.data.objects.new('Sun', sun); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(40), 0, math.radians(-30))
cam = bpy.data.cameras.new('C'); co = bpy.data.objects.new('C', cam); sc.collection.objects.link(co); sc.camera = co
def look(loc, tgt):
    co.location = loc
    co.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
views = {
    'spoiler-top': ('ORTHO', (cx, cy, 10), (cx, cy + 0.0001, 0), 3.7),
    'spoiler-side': ('ORTHO', (cx, -10, cz), (cx, 0, cz), 1.7),
    'spoiler-front': ('ORTHO', (cx + 10, cy, cz), (0, cy, cz), 2.6),
    'spoiler-34': ('PERSP', (cx + 2.4, cy - 2.4, cz + 1.3), (cx, cy, cz), 35),
    'spoiler-under': ('PERSP', (cx + 2.2, cy - 2.0, cz - 0.9), (cx, cy, cz), 35),
}
for name, (kind, loc, tgt, s) in views.items():
    cam.type = kind
    if kind == 'ORTHO': cam.ortho_scale = s
    else: cam.lens = s
    look(loc, tgt)
    sc.render.filepath = f'{out}/{name}.png'
    bpy.ops.render.render(write_still=True)
