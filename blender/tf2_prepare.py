"""Stage 3: turn the approved Kyotram parts model into TF2 game meshes (LOD0/1/2) and export them.

Input : kyotram_parts.blend (build_kyotram.py without the final join)
Output: <out>/res/models/mesh/vehicle/tram/kyotram/*.msh(+.blob), <out>/parts.json (atlas, labels, seats, bounds),
        <out>/game_meshes.blend (the LOD meshes, for preview renders)
Run   : python tf2_prepare.py <parts.blend> <out_dir>
"""
import bpy, bmesh, sys, os, re, json, math
import numpy as np
from mathutils import Vector, Matrix

SRC, OUT = sys.argv[-2], sys.argv[-1]
MESH_DIR = os.path.join(OUT, 'res/models/mesh/vehicle/tram/kyotram')
os.makedirs(MESH_DIR, exist_ok=True)
WR, BC, WB = 0.38, 4.05, 1.40          # wheel radius, bogie centre x, bogie wheelbase (layout.json)

bpy.ops.wm.open_mainfile(filepath=SRC)

WHEEL = {'WheelTread', 'WheelFlange', 'WheelDisc', 'WheelHub', 'Axle'}
BOGIE = {'Motor', 'Gearbox', 'AxleGuide', 'AxleGuideFoot', 'AxleGuideRib', 'AxleCover', 'AxleBolt', 'BrakeShoe',
         'BrakeHanger', 'BrakeShoeLink', 'BrakeCyl', 'BogieFrame', 'DamperBody', 'DamperRod', 'DamperEye',
         'VDamperBody', 'VDamperRod', 'VDamperEye', 'Transom', 'Bolster'}
INTERIOR = {'StrapRing', 'StrapBand', 'StrapRail', 'StrapRailHanger', 'CeilLine', 'Ceiling', 'CeilChannel', 'CeilLight',
            'CeilLightTrim', 'GrabArch', 'PillFrame', 'PillFabric', 'PillFoot', 'PillIcon', 'PillMount', 'SmallSepFrame',
            'SmallSepFabric', 'SeatBack', 'SeatCushion', 'SeatKick', 'SeatPlinth', 'Floor', 'LowerWall', 'WallRail',
            'DoorPole', 'DoorPoleArm', 'DoorScreen', 'DoorScreenBox', 'Counter', 'CounterTop', 'CabFloor', 'CabConsole',
            'CabConsoleTop', 'CabGauge', 'CabHandle', 'CabHandleBase', 'CabHandleKnob', 'CabPartition', 'CabPartitionTop',
            'CabPurple', 'CabScreen', 'CabScreenBox', 'CabSeat', 'CabSeatBack', 'CabSeatPost', 'CabWin', 'CabWinFrame',
            'CrewDoorLining'}
DOOR = {'DoorLeafA', 'DoorLeafB', 'DoorWin', 'DoorLining'}   # passenger door leaves: own meshes, animated in the .mdl
SMALL_LOD1 = {'AxleBolt', 'WiperClip', 'WiperCap', 'WiperBoss', 'CouplerPadStripe', 'CouplerSocket', 'UnderLatch',
              'UnderSeam', 'CrewStepRib', 'CrewStepGusset', 'Logo', 'PantoSpring', 'PantoHeadLink', 'BrakeShoeLink',
              'DamperEye', 'VDamperEye', 'DamperRod', 'VDamperRod', 'AxleGuideRib',
              'SignGlass'}   # far LODs: leave the sign pocket open so the line name stays readable (no glass mesh there)
GLASS = {'KT_GlassClear', 'KT_SignGlass'}     # see-through materials: own sorted-glass mesh in LOD0
TO_LOD = {g: 'KT_GlassLOD' for g in GLASS}

def base(o):
    return re.sub(r'\.\d+$', '', o.name)

def centre(o):
    vs = [o.matrix_world @ v.co for v in o.data.vertices]
    return sum(vs, Vector()) / len(vs)

objs = [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.polygons)]
# apply transforms so every vertex is in car space
for o in objs:
    o.data.transform(o.matrix_world); o.matrix_world = Matrix.Identity(4)

# ---------- material atlas: one colour cell per Blender material ----------
def principled(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
def lin2srgb(c):
    return (12.92 * c) if c <= 0.0031308 else (1.055 * c ** (1 / 2.4) - 0.055)
mats = sorted({m.name for o in objs for m in o.data.materials if m})
mats.append('KT_GlassLOD')            # opaque dark glass used by the far LODs
ATLAS = {}
for i, name in enumerate(mats):
    if name == 'KT_GlassLOD':
        ATLAS[name] = dict(cell=i, rgb=[0.08, 0.09, 0.10], alpha=1.0, metal=0.0, gloss=0.85); continue
    p = principled(bpy.data.materials[name])
    rgb = [lin2srgb(c) for c in p.inputs['Base Color'].default_value[:3]]
    alpha = p.inputs['Alpha'].default_value
    ATLAS[name] = dict(cell=i, rgb=rgb, alpha=alpha, metal=p.inputs['Metallic'].default_value,
                       gloss=1 - p.inputs['Roughness'].default_value)
NCELL = 64
assert len(mats) <= NCELL
def cell_uv(name):
    return ((ATLAS[name]['cell'] + 0.5) / NCELL, 0.5)

# ---------- helpers ----------
def tri_faces(o, keep=None):
    """[(mat, [(co, normal) x3])] for faces of o whose material passes keep()."""
    me = o.data
    me.calc_loop_triangles()
    cn = me.corner_normals
    out = []
    for t in me.loop_triangles:
        mname = me.materials[t.material_index].name
        if keep and not keep(mname, t):
            continue
        out.append((mname, [(Vector(me.vertices[me.loops[l].vertex_index].co), Vector(cn[l].vector)) for l in t.loops]))
    return out

def build_obj(name, objlist, keep=None, offset=Vector(), remap=None):
    """Join selected faces of several objects into one new object (part-local: minus offset)."""
    bm = bmesh.new()
    mlist = []
    for o in objlist:
        tmp = o.data.copy()
        tmp.transform(Matrix.Translation(-offset))
        bm_o = bmesh.new(); bm_o.from_mesh(tmp)
        drop = [f for f in bm_o.faces if keep and not keep(o.data.materials[f.material_index].name, f)]
        bmesh.ops.delete(bm_o, geom=drop, context='FACES')
        for f in bm_o.faces:
            mname = o.data.materials[f.material_index].name
            if remap: mname = remap.get(mname, mname)
            if mname not in mlist: mlist.append(mname)
        # remap material indices to the joined list
        rn = [(remap or {}).get(m.name, m.name) for m in o.data.materials]
        idx = [mlist.index(n) if n in mlist else 0 for n in rn]
        for f in bm_o.faces:
            f.material_index = idx[f.material_index]
        me_o = bpy.data.meshes.new('tmp'); bm_o.to_mesh(me_o); bm_o.free()
        # mark sharp edges so smooth/flat shading survives
        bm.from_mesh(me_o)
        bpy.data.meshes.remove(me_o); bpy.data.meshes.remove(tmp)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for m in mlist:
        me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob

# from_mesh into an existing bmesh appends geometry but keeps per-face material indices relative to each
# source; since every source was remapped to the shared mlist above that is consistent.

def decimate(ob, ratio=None, planar=None):
    if planar:
        m = ob.modifiers.new('dis', 'DECIMATE'); m.decimate_type = 'DISSOLVE'; m.angle_limit = math.radians(planar)
        m.delimit = {'MATERIAL', 'SHARP'}
    if ratio and ratio < 1:
        t = ob.modifiers.new('tri', 'TRIANGULATE')
        m = ob.modifiers.new('col', 'DECIMATE'); m.decimate_type = 'COLLAPSE'; m.ratio = ratio
        m.use_symmetry = True; m.symmetry_axis = 'Y'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear(); old = ob.data; ob.data = me; bpy.data.meshes.remove(old)
    return ob

def ntris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)

# ---------- classify ----------
groups = {'wheel': [], 'b1': [], 'b2': [], 'interior': [], 'body': [], 'door': []}
x_axle = BC + WB / 2
for o in objs:
    b = base(o); c = centre(o)
    if b in DOOR:
        groups['door'].append(o)
    elif b in WHEEL:
        if abs(c.x - x_axle) < 0.3:
            groups['wheel'].append(o)
    elif b in BOGIE:
        groups['b1' if c.x > 0 else 'b2'].append(o)
    elif b in INTERIOR:
        groups['interior'].append(o)
    else:
        groups['body'].append(o)

OFF = {'wheel': Vector((x_axle, 0, WR)), 'b1': Vector((BC, 0, WR)), 'b2': Vector((-BC, 0, WR))}
not_glass = lambda m, f: m not in GLASS
only_glass = lambda m, f: m in GLASS

meshes = {}   # name -> object (part-local)
def add(name, ob):
    meshes[name] = ob; ob.name = name
    print(f'{name:22s} {ntris(ob):7d} tris')

# LOD0 ------------------------------------------------------------------------------------------
shell = [o for o in groups['body'] if base(o) == 'Body']
rest = [o for o in groups['body'] if base(o) != 'Body']
_a = decimate(build_obj('_shell', shell, not_glass), planar=0.5)          # carbody shell: lossless only (smooth shading)
_b = decimate(build_obj('_rest', rest, not_glass), ratio=float(os.environ.get('R_BODY', 0.45)), planar=0.5)
add('body_lod0', build_obj('body_lod0', [_a, _b]))
bpy.data.objects.remove(_a); bpy.data.objects.remove(_b)
add('interior_lod0', decimate(build_obj('interior_lod0', groups['interior'], not_glass), ratio=float(os.environ.get('R_INT', 0.35)), planar=0.5))
add('glass_lod0', build_obj('glass_lod0', groups['body'] + groups['interior'], only_glass))
add('bogie1_lod0', decimate(build_obj('bogie1_lod0', groups['b1'], offset=OFF['b1']), ratio=0.6, planar=0.5))
add('bogie2_lod0', decimate(build_obj('bogie2_lod0', groups['b2'], offset=OFF['b2']), ratio=0.6, planar=0.5))
add('wheel_lod0', build_obj('wheel_lod0', groups['wheel'], offset=OFF['wheel']))

# LOD1: no interior, opaque glass, small details dropped, collapsed ----------------------------------
ext = [o for o in groups['body'] if base(o) not in SMALL_LOD1]
b1 = build_obj('body_lod1', ext, remap=TO_LOD)
add('body_lod1', decimate(b1, ratio=0.22, planar=1.0))
for k in ('b1', 'b2'):
    nm = 'bogie%s_lod1' % k[1]
    add(nm, decimate(build_obj(nm, [o for o in groups[k] if base(o) not in SMALL_LOD1], offset=OFF[k]), ratio=0.25, planar=1.0))
add('wheel_lod1', decimate(build_obj('wheel_lod1', [o for o in groups['wheel'] if base(o) in ('WheelTread', 'WheelFlange', 'Axle')], offset=OFF['wheel']), ratio=0.35))

# passenger door leaves (LOD0 + LOD1), in car space; the .mdl slides each one open along x ---------------
def bbox(o):
    vs = [v.co for v in o.data.vertices]
    return [min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]
leaves = []
for o in groups['door']:
    if base(o) in ('DoorLeafA', 'DoorLeafB'):
        mn, mx = bbox(o); leaves.append(dict(obj=o, mn=mn, mx=mx, parts=[o]))
for o in groups['door']:
    if base(o) in ('DoorLeafA', 'DoorLeafB'): continue
    c = centre(o)
    lf = [l for l in leaves if l['mn'][0] - 0.01 <= c.x <= l['mx'][0] + 0.01 and c.y * (l['mn'][1] + l['mx'][1]) > 0]
    assert len(lf) == 1, (o.name, len(lf))
    lf[0]['parts'].append(o)
door_info = []
for l in sorted(leaves, key=lambda l: (-(l['mn'][0] + l['mx'][0]), -(l['mn'][1] + l['mx'][1]))):
    cx, cy = (l['mn'][0] + l['mx'][0]) / 2, (l['mn'][1] + l['mx'][1]) / 2
    # the door's centre line is the middle between this leaf and its partner (same side, nearest other leaf)
    mate = min((m for m in leaves if m is not l and (m['mn'][1] + m['mx'][1]) * cy > 0),
               key=lambda m: abs((m['mn'][0] + m['mx'][0]) / 2 - cx))
    dc = ((l['mn'][0] + l['mx'][0]) / 2 + (mate['mn'][0] + mate['mx'][0]) / 2) / 2
    name = 'door%d' % len(door_info)
    add(name + '_lod0', build_obj(name + '_lod0', l['parts'], not_glass))
    add(name + '_glass_lod0', build_obj(name + '_glass_lod0', l['parts'], only_glass))
    add(name + '_lod1', build_obj(name + '_lod1', [p for p in l['parts'] if base(p) != 'DoorLining'], remap=TO_LOD))
    width = l['mx'][0] - l['mn'][0]
    door_info.append(dict(name=name, side='left' if cy > 0 else 'right', dir=1 if cx > dc else -1, width=width,
                          centre=[cx, cy, (l['mn'][2] + l['mx'][2]) / 2]))
print('door leaves', len(door_info))

# LOD2: one mesh, everything exterior incl. running gear, heavily collapsed ------------------------------
far = [o for o in groups['body'] if base(o) not in SMALL_LOD1 and not base(o).startswith(('Wiper', 'Coupler', 'Panto'))]
panto = [o for o in groups['body'] if base(o) in ('PantoFrame', 'PantoLowerArm', 'PantoUpperArm', 'PantoHeadBeam', 'PantoHorn', 'PantoStrip')]
gear = [o for o in groups['b1'] + groups['b2'] if base(o) in ('BogieFrame',)]
wheels_all = [o for o in objs if base(o) == 'WheelTread']
b2_ = build_obj('body_lod2', far + panto + gear + wheels_all + [o for o in groups['door'] if base(o) != 'DoorLining'], remap=TO_LOD)
add('body_lod2', decimate(b2_, ratio=float(os.environ.get('R_LOD2', 0.08)), planar=2.0))

# ---------- emissive light meshes (white head ring + centre, red outer ring) for both ends ----------
def light_mesh(name, mat, end_sign, mirror=False, push=0.002):
    tris = []
    for o in groups['body']:
        for m, t in tri_faces(o, lambda mm, tt: mm == mat):
            xs = sum(c.x for c, n in t) / 3
            if xs * end_sign > 0:
                tris.append(t)
    if mirror:
        tris = [[(Vector((-c.x, c.y, c.z)), Vector((-n.x, n.y, n.z))) for c, n in reversed(t)] for t in tris]
    bm = bmesh.new()
    for t in tris:
        fn = (t[1][0] - t[0][0]).cross(t[2][0] - t[0][0]).normalized()
        vs = [bm.verts.new(c + fn * push) for c, n in t]
        bm.faces.new(vs)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials.get(mat))
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob

add('headlight_front', light_mesh('headlight_front', 'KT_Lamp', +1))
add('headlight_back', light_mesh('headlight_back', 'KT_Lamp', +1, mirror=True))
add('taillight_back', light_mesh('taillight_back', 'KT_RedLamp', -1))
add('taillight_front', light_mesh('taillight_front', 'KT_RedLamp', -1, mirror=True))
def side_mesh(name, mat, side_sign, push=0.002):
    bm = bmesh.new()
    for o in groups['body']:
        for m, t in tri_faces(o, lambda mm, tt: mm == mat):
            if sum(c.y for c, n in t) / 3 * side_sign > 0:
                fn = (t[1][0] - t[0][0]).cross(t[2][0] - t[0][0]).normalized()
                bm.faces.new([bm.verts.new(c + fn * push) for c, n in t])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(bpy.data.materials.get(mat))
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob

add('blink_left', side_mesh('blink_left', 'KT_TurnSignal', +1))     # +y = left side when running forward
add('blink_right', side_mesh('blink_right', 'KT_TurnSignal', -1))
EMISSIVE_CELL = {'KT_Lamp': 0, 'KT_RedLamp': 1, 'KT_TurnSignal': 2}

# ---------- TF2 .msh writer ----------
def arb_tangent(n):
    a = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0))
    t = (a - n * a.dot(n)).normalized()
    return (t.x, t.y, t.z, 1.0)

def write_msh(name, ob, emissive=False):
    me = ob.data
    me.calc_loop_triangles()
    cn = me.corner_normals
    P, N, U, T = {}, {}, {}, {}
    def idx(d, key):
        if key not in d: d[key] = len(d)
        return d[key]
    ip, iu, inn, it = [], [], [], []
    for t in me.loop_triangles:
        mname = me.materials[t.material_index].name
        if emissive:
            uv = ((EMISSIVE_CELL.get(mname, 0) + 0.5) / 8, 0.5)
        else:
            uv = cell_uv(mname)
        for l in t.loops:
            co = me.vertices[me.loops[l].vertex_index].co
            n = Vector(cn[l].vector).normalized()
            ip.append(idx(P, (round(co.x, 5), round(co.y, 5), round(co.z, 5))))
            inn.append(idx(N, (round(n.x, 4), round(n.y, 4), round(n.z, 4))))
            iu.append(idx(U, uv))
            it.append(idx(T, tuple(round(v, 4) for v in arb_tangent(n))))
    arrs = []
    def f32(d): return np.array(list(d.keys()), dtype='<f4').ravel()
    blob = b''; attr = {}; inds = {}
    for key, d in (('position', P), ('uv0', U), ('normal', N), ('tangent', T)):
        a = f32(d).tobytes(); attr[key] = (len(a), len(next(iter(d))), len(blob)); blob += a
    for key, lst in (('position', ip), ('uv0', iu), ('normal', inn), ('tangent', it)):
        a = np.array(lst, dtype='<u4').tobytes(); inds[key] = (len(a), len(blob)); blob += a
    open(os.path.join(MESH_DIR, name + '.msh.blob'), 'wb').write(blob)
    L = ['function data()', 'return {', '\tsubMeshes = {', '\t\t{', '\t\t\tindices = {']
    for key in sorted(inds):
        c, o = inds[key]
        L += ['\t\t\t\t%s = {' % key, '\t\t\t\t\tcount = %d,' % c, '\t\t\t\t\toffset = %d,' % o, '\t\t\t\t},']
    L += ['\t\t\t},', '\t\t},', '\t},', '\tvertexAttr = {']
    for key in sorted(attr):
        c, nc, o = attr[key]
        L += ['\t\t%s = {' % key, '\t\t\tcount = %d,' % c, '\t\t\tnumComp = %d,' % nc, '\t\t\toffset = %d,' % o, '\t\t},']
    L += ['\t},', '}', 'end', '']
    open(os.path.join(MESH_DIR, name + '.msh'), 'w', newline='\n').write('\n'.join(L))
    return len(ip) // 3

stats = {}
for name, ob in meshes.items():
    stats[name] = write_msh(name, ob, emissive=name.startswith(('headlight', 'taillight', 'blink')))

# ---------- metadata for the .mdl writer ----------
def obj_info(o, mat):
    me = o.data; pts = []; nsum = Vector()
    for p in me.polygons:
        if me.materials[p.material_index].name == mat:
            nsum += p.normal * p.area; pts += [me.vertices[v].co for v in p.vertices]
    mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
    return dict(min=list(mn), max=list(mx), normal=list(nsum.normalized()))

signs = [obj_info(o, 'KT_Sign') for o in groups['body'] if base(o) == 'DestSign']
screens = [obj_info(o, 'KT_Screen') for o in groups['interior'] if base(o) in ('DoorScreen', 'CabScreen')]
cushions = [list(centre(o)) for o in groups['interior'] if base(o) == 'SeatCushion']
cush_top = max(v.co.z for o in groups['interior'] if base(o) == 'SeatCushion' for v in o.data.vertices)
allv = [v.co for o in objs for v in o.data.vertices]
bb_min = [min(v[i] for v in allv) for i in range(3)]; bb_max = [max(v[i] for v in allv) for i in range(3)]
info = dict(doors=door_info, atlas=ATLAS, ncell=NCELL, tris=stats, signs=signs, screens=screens, cushions=cushions, cushion_top=cush_top,
            bb_min=bb_min, bb_max=bb_max, WR=WR, BC=BC, WB=WB)
json.dump(info, open(os.path.join(OUT, 'parts.json'), 'w'), indent=1)

# keep only the game meshes, placed at their in-car positions, for preview renders
for o in objs: bpy.data.objects.remove(o)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'game_meshes.blend'))
print('total LOD0', sum(v for k, v in stats.items() if k.endswith('lod0')) + 2 * stats['wheel_lod0'] * 1 + 0)
