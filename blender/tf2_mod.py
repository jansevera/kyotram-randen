"""Assemble the Kyotram TF2 mod: .mdl (single car + coupled pair), .mtl materials, mod.lua.
Meshes and textures come from tf2_prepare.py / tf2_textures.py in <game_dir>.
Run: python3 tf2_mod.py <game_dir> <mod_dir>"""
import json, os, shutil, sys, math

GAME, MOD = sys.argv[1], sys.argv[2]
info = json.load(open(os.path.join(GAME, 'parts.json')))
WR, BC, WB = info['WR'], info['BC'], info['WB']
P = 'vehicle/tram/kyotram/'
# CAP is the file value: TF2 shows a quarter of it in game (vanilla Skoda 10T: 100 in file, 25 in game),
# so 76 shows as 19 per car (38 for the pair), ~1.25 passengers per metre like vanilla
SPEED_KMH, CAP = 70, 76
# price per car: between the vanilla Be 4/6 Tram 2000 (16 pax, $420k) and CAF Urbos 3 (24 pax, $740k);
# running cost 1/6 of the price, as for vanilla vehicles
PRICE, RUNNING = 500000, 83000
SEAT_DROP = 0.43       # seat transf sits this far below the cushion top (matches vanilla trams)
MENU = P + 'kyotram_menu.mdl'

# ---------------- Lua writer ----------------
class Raw(str): pass
def lua(v, ind=0):
    t = '\t'
    if isinstance(v, Raw): return str(v)
    if isinstance(v, bool): return 'true' if v else 'false'
    if isinstance(v, (int,)): return str(v)
    if isinstance(v, float): return repr(round(v, 6)) if v != int(v) or abs(v) > 1e15 else str(int(v))
    if isinstance(v, str): return '"%s"' % v.replace('\\', '\\\\').replace('"', '\\"')
    if isinstance(v, (list, tuple)):
        if all(not isinstance(x, (dict, list, tuple)) for x in v):
            return '{ ' + ''.join(lua(x) + ', ' for x in v) + '}'
        return '{\n' + ''.join(t * (ind + 1) + lua(x, ind + 1) + ',\n' for x in v) + t * ind + '}'
    if isinstance(v, dict):
        if not v: return '{ }'
        return '{\n' + ''.join(t * (ind + 1) + k + ' = ' + lua(x, ind + 1) + ',\n' for k, x in v.items()) + t * ind + '}'
    raise TypeError(v)

def write_lua(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', newline='\n').write('function data()\nreturn ' + lua(value) + '\nend\n')

def T(x=0.0, y=0.0, z=0.0, rot180=False):
    if rot180:
        return [-1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0, x, y, z, 1]
    return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]

def basis(right, up, normal, origin, s=0.01):
    return [right[0] * s, right[1] * s, right[2] * s, 0, up[0] * s, up[1] * s, up[2] * s, 0,
            normal[0] * s, normal[1] * s, normal[2] * s, 0, origin[0], origin[1], origin[2], 1]

# ---------------- materials ----------------
MTL = 'res/models/material/' + P
TEXP = 'models/vehicle/tram/kyotram/'
def tex(name, red_green=False):
    d = dict(fileName=TEXP + name, type='TWOD', wrapS='REPEAT', wrapT='REPEAT')
    if red_green: d['redGreen'] = True
    return d
def phys(sorted_glass):
    return dict(__version='', order=0, type='PHYS_TRANSPARENT_NRML_MAP', params=dict(
        albedo_scale=dict(albedoScale=[1, 1, 1]), alpha_scale=dict(alphaScale=1),
        alpha_test=dict(a2CThreshold=0 if sorted_glass else 0.9, alphaThreshold=0.5, cutout=not sorted_glass,
                        disableDepthAndNormalWrite=sorted_glass, sorted=sorted_glass),
        fade_out_range=dict(fadeOutEndDist=20000, fadeOutStartDist=10000),
        map_albedo_opacity=tex('kyotram_albedo_opacity.dds'), map_metal_gloss_ao=tex('kyotram_metal_gloss_ao.dds'),
        map_normal=tex('kyotram_normal.dds', True), normal_scale=dict(normalScale=1),
        polygon_offset=dict(factor=0.01 if sorted_glass else 0, forceDepthWrite=False, units=0.01 if sorted_glass else 0),
        two_sided=dict(flipNormal=True, twoSided=sorted_glass)))
def phys_paint():
    """Body material that takes the game's vehicle colour (per vehicle or per line), like vanilla caf_urbos3_body.mtl.
    The cblend map's red channel is 0 on the purple cell (paintable) and 255 elsewhere; with no colour picked the
    game keeps the purple from the albedo atlas. Green = dirt amount, blue = rust (none)."""
    m = phys(False)
    m['type'] = 'PHYS_TRANSPARENT_NRML_MAP_CBLEND_DIRT'
    vt = lambda f, rg=False: dict(fileName='models/vehicle/' + f, type='TWOD', wrapS='REPEAT', wrapT='REPEAT', **({'redGreen': True} if rg else {}))
    m['params'].update(
        color_blend=dict(albedoScales=[0.8], colors=[]),
        dirt_rust=dict(age=0, dirtColor=[0.294, 0.266, 0.233], dirtOpacity=0.16, dirtScale=11.5,
                       rustColor=[0.667, 0.273, 0.118], rustOpacity=0.5, rustScale=8.5),
        map_cblend_dirt_rust=tex('kyotram_cblend_dirt_rust.dds'),
        map_dirt=vt('dirt_albedo.dds'), map_dirt_normal=vt('dirt_normal.dds', True),
        map_rust=vt('rust_albedo.dds'), map_rust_normal=vt('rust_normal.dds', True))
    return m
write_lua(os.path.join(MOD, MTL, 'kyotram_body.mtl'), phys_paint())
write_lua(os.path.join(MOD, MTL, 'kyotram_glass.mtl'), phys(True))
write_lua(os.path.join(MOD, MTL, 'kyotram_lights.mtl'), dict(__version='', order=0, type='EMISSIVE', params=dict(
    emissive_scale=dict(emissiveScale=[20, 20, 20]), fade_out_range=dict(fadeOutEndDist=20000, fadeOutStartDist=10000),
    map_emissive=tex('kyotram_emissive.dds'), polygon_offset=dict(factor=-1, forceDepthWrite=False, units=-1),
    two_sided=dict(flipNormal=False, twoSided=False))))
# brake lights: the same red ring as the tail light, drawn on top of it much brighter while braking
write_lua(os.path.join(MOD, MTL, 'kyotram_brake.mtl'), dict(__version='', order=0, type='EMISSIVE', params=dict(
    emissive_scale=dict(emissiveScale=[250, 250, 250]), fade_out_range=dict(fadeOutEndDist=20000, fadeOutStartDist=10000),
    map_emissive=tex('kyotram_emissive.dds'), polygon_offset=dict(factor=-3, forceDepthWrite=False, units=-3),
    two_sided=dict(flipNormal=False, twoSided=False))))
# turn signals: brighter than the head/tail lights so they read at a distance
write_lua(os.path.join(MOD, MTL, 'kyotram_blink.mtl'), dict(__version='', order=0, type='EMISSIVE', params=dict(
    emissive_scale=dict(emissiveScale=[75, 75, 75]), fade_out_range=dict(fadeOutEndDist=20000, fadeOutStartDist=10000),
    map_emissive=tex('kyotram_emissive.dds'), polygon_offset=dict(factor=-2, forceDepthWrite=False, units=-2),
    two_sided=dict(flipNormal=False, twoSided=False))))
M_BODY, M_GLASS, M_LIGHT = P + 'kyotram_body.mtl', P + 'kyotram_glass.mtl', P + 'kyotram_lights.mtl'
# tail light: same red ring, kept dim so the brake light (250) is clearly brighter; at 20 both saturate to the same red
write_lua(os.path.join(MOD, MTL, 'kyotram_tail.mtl'), dict(__version='', order=0, type='EMISSIVE', params=dict(
    emissive_scale=dict(emissiveScale=[3, 3, 3]), fade_out_range=dict(fadeOutEndDist=20000, fadeOutStartDist=10000),
    map_emissive=tex('kyotram_emissive.dds'), polygon_offset=dict(factor=-1, forceDepthWrite=False, units=-1),
    two_sided=dict(flipNormal=False, twoSided=False))))
M_BRAKE, M_BLINK, M_TAIL = P + 'kyotram_brake.mtl', P + 'kyotram_blink.mtl', P + 'kyotram_tail.mtl'
LIGHT_MESH = {'brakelight_back': ('brakelight_back', M_BRAKE), 'taillight_back': ('taillight_back', M_TAIL), 'blink_left': ('blink_left', M_BLINK),
              'blink_right': ('blink_right', M_BLINK)}

# ---------------- node trees ----------------
def mesh(name, file, mat, transf=None):
    return dict(materials=[mat], mesh=P + file + '.msh', name=name, transf=transf or T())

DOOR_MS = 1400      # time for a door leaf to slide fully open or shut (ms)
def door_anim(d, opening):
    """Keyframes in car space: each leaf slides along the body side, away from the door centre, into the wall
    pocket (leaving 3 cm in the opening as a grab edge), at constant speed."""
    dx = d['dir'] * (d['width'] - 0.03)
    pts = [(0, 0.0), (DOOR_MS // 2, 0.5), (DOOR_MS, 1.0)] if opening else [(0, 1.0), (DOOR_MS // 2, 0.5), (DOOR_MS, 0.0)]
    return dict(params=dict(keyframes=[dict(rot=[0, 0, 0], time=t, transl=[dx * f, 0, 0]) for t, f in pts],
                            origin=[0, 0, 0]), type='KEYFRAME')

def door_nodes(pre, lod):
    """Passenger door leaves with open/close animations (all doors, or only the platform side)."""
    out = []
    for d in info['doors']:
        side = d['side']
        anims = {'close_all_doors': door_anim(d, False), 'close_doors_' + side: door_anim(d, False),
                 'open_all_doors': door_anim(d, True), 'open_doors_' + side: door_anim(d, True)}
        nd = mesh(pre + d['name'], '%s_lod%d' % (d['name'], lod), M_BODY)
        nd['animations'] = dict(sorted(anims.items()))
        if lod == 0:
            nd['children'] = [mesh(pre + d['name'] + '_glass', d['name'] + '_glass_lod0', M_GLASS)]
        out.append(nd)
    return out

def car_nodes(pre, lod, lights):
    """Children of one car. lights: which emissive meshes this car carries."""
    n = []
    if lod == 0:
        n += [mesh(pre + 'body', 'body_lod0', M_BODY), mesh(pre + 'interior', 'interior_lod0', M_BODY),
              mesh(pre + 'glass', 'glass_lod0', M_GLASS)]
    elif lod == 1:
        n += [mesh(pre + 'body', 'body_lod1', M_BODY)]
    else:
        n += [mesh(pre + 'body', 'body_lod2', M_BODY)]
    if lod < 2:
        for k, s in ((1, 1), (2, -1)):
            n.append(dict(name=pre + 'b%d_grp' % k, transf=T(s * BC, 0, WR), children=[
                mesh(pre + 'b%d' % k, 'bogie%d_lod%d' % (k, lod), M_BODY),
                mesh(pre + 'w%d' % (2 * k - 1), 'wheel_lod%d' % lod, M_BODY, T(WB / 2, 0, 0)),
                mesh(pre + 'w%d' % (2 * k), 'wheel_lod%d' % lod, M_BODY, T(-WB / 2, 0, 0))]))
    if lod < 2:
        n += door_nodes(pre, lod)
    for l in lights:
        f, m = LIGHT_MESH.get(l, (l, M_LIGHT))
        n.append(mesh(pre + l, f, m))
    return n

def index_nodes(root):
    idx = {}
    def walk(nd):
        idx[nd['name']] = len(idx)
        for c in nd.get('children', []): walk(c)
    walk(root); return idx

def order(nd):
    """Lua key order like the vanilla files: children, materials, mesh, name, transf."""
    out = {}
    if 'animations' in nd: out['animations'] = nd['animations']
    if 'children' in nd: out['children'] = [order(c) for c in nd['children']]
    for k in ('materials', 'mesh', 'name', 'transf'):
        if k in nd: out[k] = nd[k]
    return out

LODS = [(0, 0, 100), (1, 100, 400), (2, 400, 1600)]

def build(kind):
    cars = [('', 0.0)] if kind != 'pair' else [('a_', 7.36), ('b_', -7.36)]
    lods, configs = [], []
    for lod, vf, vt in LODS:
        children = []
        for i, (pre, x) in enumerate(cars):
            lights = []
            if i == 0: lights.append('headlight_front')
            if i == len(cars) - 1: lights += ['taillight_back', 'brakelight_back']
            lights += ['blink_left', 'blink_right']
            nodes = car_nodes(pre, lod, lights)
            children += nodes if kind != 'pair' else [dict(name=pre + 'grp', transf=T(x), children=nodes)]
        root = dict(name='RootNode', transf=T(), children=children)
        idx = index_nodes(root)
        first, last = cars[0][0], cars[-1][0]
        fake = []
        if kind == 'pair':
            for pre, x in cars:
                fake += [dict(group=idx[pre + 'grp'], offset=0, position=x + BC, upright=False),
                         dict(group=idx[pre + 'grp'], offset=0, position=x - BC, upright=False)]
        elif lod == 2:
            fake = [dict(group=0, offset=0, position=BC, upright=False), dict(group=0, offset=0, position=-BC, upright=False)]
        configs.append(dict(axles=[P + 'wheel_lod%d.msh' % lod] if lod < 2 else [], backBackwardParts=[],
                            backForwardParts=[idx[last + 'taillight_back']],
                            blinkLightsLeft0=[idx[p + 'blink_left'] for p, _ in cars], blinkLightsLeft1=[],
                            blinkLightsRight0=[idx[p + 'blink_right'] for p, _ in cars], blinkLightsRight1=[],
                            blinkingLights0=[], blinkingLights1=[],
                            brakeLights=[idx[last + 'brakelight_back']], fakeBogies=fake, frontBackwardParts=[],
                            frontForwardParts=[idx[first + 'headlight_front']], innerBackwardParts=[], innerForwardParts=[]))
        lods.append(dict(node=order(root), static=False, visibleFrom=vf, visibleTo=vt))
    idx0 = index_nodes(lods[0]['node'])

    # labels: amber line name on the destination signs, warm white next stop on the saloon screens
    labels = []
    def add_label(kind_, box, colour, pre):
        n = box['normal']; mn, mx = box['min'], box['max']
        if abs(n[0]) + abs(n[1]) < 0.5:     # thin box seen from both sides: face the car's centre line
            c = [(a + b) / 2 for a, b in zip(mn, mx)]
            n = (-math.copysign(1, c[0]), 0, 0) if (mx[0] - mn[0]) < (mx[1] - mn[1]) else (0, -math.copysign(1, c[1]), 0)
        if abs(n[0]) > 0.7:               # faces +-x: width runs along y
            s = 1 if n[0] > 0 else -1
            right = (0, s, 0); w = mx[1] - mn[1]; x = (mx[0] if s > 0 else mn[0]) + s * 0.004
            o = (x, -s * w / 2 + (mn[1] + mx[1]) / 2, mn[2])
            normal = (s, 0, 0)
        else:                              # faces +-y: width runs along x
            s = 1 if n[1] > 0 else -1
            right = (-s, 0, 0); w = mx[0] - mn[0]; y = (mx[1] if s > 0 else mn[1]) + s * 0.004
            o = ((mn[0] + mx[0]) / 2 + s * w / 2, y, mn[2])
            normal = (0, s, 0)
        h = mx[2] - mn[2]
        inset = 0.01
        o = (o[0] + right[0] * inset, o[1] + right[1] * inset, o[2] + inset)
        labels.append(dict(alignment='CENTER', alpha=1, alphaMode='CUTOUT', childId=pre + 'body', color=colour,
                           filter='NONE', fitting='SCALE', nLines=1, params={}, renderMode='EMISSIVE',
                           size=[round((w - 2 * inset) * 100, 2), round((h - 2 * inset) * 100, 2)],
                           transf=basis(right, (0, 0, 1), normal, o), type=kind_, verticalAlignment='BOTTOM'))
    for pre, x in cars:
        for b in info['signs']: add_label('LINE_NAME', b, [0.97, 0.58, 0.13], pre)
        for b in info['screens']: add_label('NEXT_STOP', b, [1.0, 0.94, 0.77], pre)

    # seats: one per bench cushion facing the aisle, the driver in the front cab
    seats = []
    for i, (pre, x) in enumerate(cars):
        g = 0 if kind != 'pair' else idx0[pre + 'grp']
        if i == 0:
            seats.append(dict(animation='driving_upright', crew=True, forward=True, group=g,
                              transf=T(6.24, 0, round(1.315 - SEAT_DROP, 3))))
        for c in sorted(info['cushions']):
            s = 1 if c[1] > 0 else -1
            seats.append(dict(animation='sitting', crew=False, forward=True, group=g,
                              transf=[0, -s, 0, 0, s, 0, 0, 0, 0, 0, 1, 0, round(c[0], 3), round(c[1] - s * 0.05, 3),
                                      round(info['cushion_top'] - SEAT_DROP, 3), 1]))

    n = len(cars); half = 7.36 * n
    bbmin = [-half, info['bb_min'][1], 0.0]; bbmax = [half, info['bb_max'][1], info['bb_max'][2]]
    name = {'single': 'Kyotram (Randen), 1 car', 'pair': 'Kyotram (Randen), 2-car set', 'menu': 'Kyotram (Randen)'}[kind]
    desc = {'single': 'Keifuku Randen KYOTRAM (Mobo 1 type), a single-car tram from Kyoto. ',
            'pair': 'Two Randen KYOTRAM cars coupled as one unit. ',
            'menu': 'Keifuku Randen KYOTRAM (Mobo 1 type) from Kyoto, as one car or a coupled 2-car set. '}[kind] + \
        'Top speed raised to %d km/h for use outside Kyoto.' % SPEED_KMH
    return dict(
        boundingInfo=dict(bbMax=bbmax, bbMin=bbmin),
        collider=dict(params=dict(halfExtents=[half, bbmax[1], bbmax[2] / 2]), transf=T(), type='BOX'),
        lods=lods,
        metadata=dict(
            availability=dict(yearFrom=2025, yearTo=0),
            cost=dict(price=PRICE * n, priceScale=1),
            description=dict(description=desc, name=name),
            emission=dict(idleEmission=-1, powerEmission=-1, speedEmission=-1),
            labelList=dict(labels=labels),
            maintenance=dict(lifespan=25568, runningCostScale=1, runningCosts=RUNNING * n),
            railVehicle=dict(blinkInterval=500, configs=configs,
                             engines=[dict(power=120 * n, tractiveEffort=40 * n, type='ELECTRIC')],
                             soundSet=dict(horn='vehicle/tram_old/bell3.wav', name='tram_modern'),
                             topSpeed=round(SPEED_KMH / 3.6, 4), weight=22 * n),
            seatProvider=dict(crewModels=[], drivingLicense='TRAM', seats=seats),
            transportVehicle=dict(carrier='TRAM', compartmentsList=[dict(loadConfigs=[dict(
                cargoEntries=[dict(capacity=CAP * n, seats=[], type='PASSENGERS')], toHide=[])])],
                groupFileName='' if kind == 'menu' else MENU, loadSpeed=3, multipleUnitOnly=kind == 'menu',
                reversible=False),
            versioning=dict(__version='_v01')),
        version=1)

for kind in ('single', 'pair', 'menu'):
    write_lua(os.path.join(MOD, 'res/models/model', P, 'kyotram_%s.mdl' % kind), build(kind))

# brake light: its own mesh (like vanilla back_brakelights), a copy of the tail-lamp ring pushed 4 mm outwards so it
# never shares a surface with the tail light
def make_brake_mesh(mdir):
    import re, numpy as np
    s = open(os.path.join(mdir, 'taillight_back.msh')).read()
    va = s[s.index('vertexAttr'):]
    g = lambda k, f: int(re.search(k + r' = \{[^}]*?' + f + r' = (\d+)', va, re.S).group(1))
    blob = bytearray(open(os.path.join(mdir, 'taillight_back.msh.blob'), 'rb').read())
    sub = s[s.index('subMeshes'):s.index('vertexAttr')]
    gi = lambda k, f: int(re.search(k + r' = \{[^}]*?' + f + r' = (\d+)', sub, re.S).group(1))
    P_ = np.frombuffer(blob, '<f4', g('position', 'count') // 4, g('position', 'offset')).reshape(-1, 3).copy()
    N_ = np.frombuffer(blob, '<f4', g('normal', 'count') // 4, g('normal', 'offset')).reshape(-1, 3)
    ip = np.frombuffer(blob, '<u4', gi('position', 'count') // 4, gi('position', 'offset'))
    inn = np.frombuffer(blob, '<u4', gi('normal', 'count') // 4, gi('normal', 'offset'))
    push = np.zeros_like(P_)
    push[ip] = N_[inn]                     # each position gets the normal of a corner that uses it
    P_ += 0.004 * push
    blob[g('position', 'offset'):g('position', 'offset') + P_.nbytes] = P_.astype('<f4').tobytes()
    open(os.path.join(mdir, 'brakelight_back.msh.blob'), 'wb').write(bytes(blob))
    open(os.path.join(mdir, 'brakelight_back.msh'), 'w', newline='\n').write(s.replace('taillight_back.msh.blob', 'brakelight_back.msh.blob'))
make_brake_mesh(os.path.join(GAME, 'res/models/mesh/' + P))

# meshes + textures
for sub in ('res/models/mesh/' + P, 'res/textures/models/' + P):
    src, dst = os.path.join(GAME, sub), os.path.join(MOD, sub)
    shutil.rmtree(dst, ignore_errors=True); shutil.copytree(src, dst)

write_lua(os.path.join(MOD, 'mod.lua.tmp'), {})  # placeholder to make the dir
os.remove(os.path.join(MOD, 'mod.lua.tmp'))
open(os.path.join(MOD, 'mod.lua'), 'w', newline='\n').write('''function data()
return {
	info = {
		minorVersion = 0,
		severityAdd = "NONE",
		severityRemove = "CRITICAL",
		name = "Kyotram (Randen)",
		description = "The purple KYOTRAM of the Keifuku Randen line in Kyoto (Mobo 1 type). Single car or coupled 2-car set, 70 km/h, 19 passengers per car.",
		tags = { "Tram", "Vehicle" },
		authors = {
			{ name = "Jan", role = "CREATOR" },
		},
		visible = true,
	},
}
end
''')
prev = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'previews', 'game-lod0-threequarter.png')
if not os.path.exists(prev): prev = '/tmp/claude-0/work/renders/lod0-threequarter.png'
import subprocess
from PIL import Image  # 32-bit RGBA, bottom-left origin like working TF2 mods; ImageMagick's 24-bit TGA showed upside down
Image.open(prev).convert('RGBA').resize((320, 180), Image.LANCZOS).save(os.path.join(MOD, 'image_00.tga'))
print('mod written to', MOD)
