"""Procedural Kyotram (Keifuku Mobo 1) model. Units: metres. Origin at rail top centre, +X forward."""
import bpy, bmesh, math, json, sys
from mathutils import Vector

L = json.load(open('/tmp/claude-0/work/layout.json'))
mm = 0.001
A = L['carbody_length'] / 2 * mm   # half length 7.13
B = L['body_width'] / 2 * mm       # half width 1.2275
LE_MM = L['end_plan_length']
Z_BOT = L['body_bottom'] * mm
Z_PURPLE = L['purple_top'] * mm
Z_ROOF = L['roof_height'] * mm
FLOOR = L['floor_height'] * mm

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- materials ----------
def mat(name, rgb, rough=0.4, metal=0.0, alpha=1.0, emit=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*rgb, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if alpha < 1:
        p.inputs['Alpha'].default_value = alpha
    if emit:
        p.inputs['Emission Color'].default_value = (*emit, 1)
        p.inputs['Emission Strength'].default_value = 2.0
    return m

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

M = {
    'purple': mat('KT_Purple', srgb('7c1a92'), 0.22),
    'white': mat('KT_White', srgb('eeeef0'), 0.3),
    'black': mat('KT_Black', srgb('070708'), 0.25),
    'glass': mat('KT_Glass', srgb('34495a'), 0.04, 0.6),
    'grey': mat('KT_RoofGrey', srgb('8e9094'), 0.5),
    'greydark': mat('KT_RoofGreyDark', srgb('5c5e62'), 0.6),
    'under': mat('KT_Under', srgb('2a2a2c'), 0.7),
    'metal': mat('KT_Metal', srgb('5a5c60'), 0.4, 0.8),
    'chrome': mat('KT_Chrome', srgb('dcdcdc'), 0.1, 1.0),
    'lamp': mat('KT_Lamp', srgb('ffffff'), 0.1, emit=srgb('fff6e0')),
    'sign': mat('KT_Sign', srgb('202020'), 0.3, emit=srgb('ffb040')),
    'redlamp': mat('KT_RedLamp', srgb('c01818'), 0.15, emit=srgb('ff1010')),
    'lens': mat('KT_Lens', srgb('e8e8ea'), 0.08),
    'turn': mat('KT_TurnSignal', srgb('f0d8a8'), 0.08),
    'stripe': mat('KT_Stripe', srgb('c8c0d0'), 0.3, 0.5),
    'floor': mat('KT_Floor', srgb('dcc49c'), 0.5),
    'seat': mat('KT_Seat', srgb('8a3a6e'), 0.8),
    'seatback': mat('KT_SeatBack', srgb('f1edef'), 0.85),
    'interior': mat('KT_Interior', srgb('cfcac4'), 0.6),
    'yellow': mat('KT_Yellow', srgb('e8c020'), 0.4),
    'bogie': mat('KT_Bogie', srgb('5f666e'), 0.6, 0.2),
    'glassclear': mat('KT_GlassClear', srgb('000000'), 0.03, 0.0, alpha=0.70),   # 70 % black tint
    'signglass': mat('KT_SignGlass', srgb('000000'), 0.03, 0.0, alpha=0.40),     # lighter tint over the destination sign
    'wall': mat('KT_Wall', srgb('c4c3c6'), 0.5),
    'walldark': mat('KT_WallDark', srgb('3e3f43'), 0.55),
    'ceiling': mat('KT_CeilingWood', srgb('e0c6a2'), 0.5),
    'archline': mat('KT_ArchLine', srgb('5e5a5c'), 0.5),
    'cushion': mat('KT_Cushion', srgb('e4c6d4'), 0.85),
    'fabric': mat('KT_PillFabric', srgb('c49db4'), 0.9),
    'wood': mat('KT_Wood', srgb('c8a272'), 0.45),
    'strap': mat('KT_Strap', srgb('8a3c88'), 0.5),
    'lightstrip': mat('KT_LightStrip', srgb('ffffff'), 0.3, emit=srgb('fff8ec')),
    'screen': mat('KT_Screen', srgb('0c0e12'), 0.2, emit=srgb('203850')),
}

def new_obj(name, bm, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    for m in mats:
        me.materials.append(M[m])
    return ob

# ---------- plan outline ----------
LE = L['end_plan_length'] * mm   # length of the rounded end in plan (fitted to the top view)
PE = L['end_plan_exponent']      # superellipse exponent of the end curve

def outline(a, b, le, n_end=16, pe=None):
    """Plan outline: straight sides with superellipse ends. CCW from front centre (+a, 0)."""
    pe = pe or PE
    le = max(le, 0.08)
    xc = a - le
    def end_curve(sign_x, sign_y, rev):
        pts = []
        for i in range(n_end + 1):
            th = (math.pi / 2) * i / n_end
            c, sn = math.cos(th), math.sin(th)
            pts.append((sign_x * (xc + le * c ** (2 / pe)), sign_y * b * sn ** (2 / pe)))
        return pts[::-1] if rev else pts
    pts = end_curve(1, 1, False)          # (+a,0) -> (+xc,+b)
    pts += end_curve(-1, 1, True)[0:]     # (-xc,+b) -> (-a,0)
    pts += end_curve(-1, -1, False)[1:]   # -> (-xc,-b)
    pts += end_curve(1, -1, True)         # (+xc,-b) -> (+a,0)
    return pts[:-1]

def half_width_at(x):
    """Body half-width at position x (on the plan outline)."""
    d = A - abs(x)
    if d >= LE:
        return B
    t = 1 - d / LE
    return B * max(1 - t ** PE, 0) ** (1 / PE)

def x_at_half_width(y, end=1):
    y = min(abs(y), B - 1e-6)
    t = (1 - (y / B) ** PE) ** (1 / PE)
    return end * (A - LE * (1 - t))

def ring_profile():
    """(z, inset, material) rings from bottom to top of shell."""
    rings = []
    rings.append((Z_BOT, 0.03, 'white'))      # skirt lip bottom (tucked in)
    rings.append((Z_BOT + 0.02, -0.02, 'white'))
    rings.append((Z_BOT + 0.07, -0.02, 'white'))
    rings.append((Z_BOT + 0.09, 0.0, 'purple'))
    rings.append((Z_PURPLE - 0.05, 0.0, 'purple'))
    rings.append((Z_PURPLE - 0.03, -0.035, 'white'))  # eave lip / visor
    H = Z_ROOF - (Z_PURPLE - 0.03)
    n = 9
    for i in range(1, n + 1):
        th = math.pi / 2 * i / n
        z = (Z_PURPLE - 0.03) + H * math.sin(th) ** 0.85
        inset = -0.035 + (B * 0.92) * (1 - math.cos(th))
        rings.append((z, inset, 'white'))
    return rings

ROOF_GREY_FROM = 8  # ring index from which the roof (not the end caps) is grey

def build_shell():
    bm = bmesh.new()
    rings = ring_profile()
    loops = []
    for z, inset, _ in rings:
        pts = outline(A - inset, B - inset, LE - inset)
        loops.append([bm.verts.new((x, y, z)) for x, y in pts])
    n = len(loops[0])
    for k in range(len(loops) - 1):
        mi = 0 if rings[k + 1][2] == 'purple' and rings[k][2] == 'purple' else 1
        if rings[k][2] == 'purple' or (rings[k + 1][2] == 'purple'):
            mi = 0 if rings[k][2] == 'purple' else 1
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((loops[k][i], loops[k][j], loops[k + 1][j], loops[k + 1][i]))
            f.material_index = mi
            f.smooth = True
    top = bm.faces.new(loops[-1]); top.material_index = 1
    bot = bm.faces.new(list(reversed(loops[0]))); bot.material_index = 2
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj('Body', bm, ['purple', 'white', 'under', 'grey'])
    ob.data.shade_auto_smooth(angle=math.radians(40)) if hasattr(ob.data, 'shade_auto_smooth') else None
    return ob

# ---------- surface patches following the outline ----------
OUT = outline(A, B, LE, n_end=48)
OUT.append(OUT[0])
CUM = [0.0]
for i in range(1, len(OUT)):
    CUM.append(CUM[-1] + math.dist(OUT[i - 1], OUT[i]))
PERIM = CUM[-1]

def at_s(s):
    s %= PERIM
    for i in range(1, len(CUM)):
        if CUM[i] >= s:
            t = (s - CUM[i - 1]) / (CUM[i] - CUM[i - 1] + 1e-12)
            (x0, y0), (x1, y1) = OUT[i - 1], OUT[i]
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            tx, ty = x1 - x0, y1 - y0
            ln = math.hypot(tx, ty)
            return x, y, ty / ln, -tx / ln  # outward normal for CCW
    return OUT[0][0], OUT[0][1], 1, 0

def _s_search(pred_val, key, half):
    """Arc position where key(point) == pred_val on the given half of the outline."""
    for i in range(1, len(OUT)):
        p0, p1 = OUT[i - 1], OUT[i]
        if not half(p0) or not half(p1):
            continue
        k0, k1 = key(p0), key(p1)
        if (k0 - pred_val) * (k1 - pred_val) <= 0 and k0 != k1:
            t = (pred_val - k0) / (k1 - k0)
            return CUM[i - 1] + t * (CUM[i] - CUM[i - 1])
    raise ValueError(pred_val)

def s_side(x, side=1):
    """Arc position of the point with this x on the +y (side=1) or -y (side=-1) half."""
    return _s_search(x, lambda p: p[0], lambda p: p[1] * side >= -1e-9)

def s_end(y, end=1):
    """Arc position of the point with this y on the +x (end=1) or -x end."""
    s = _s_search(y, lambda p: p[1], lambda p: p[0] * end > A - LE - 1e-6)
    if end == 1 and y < 0:
        s -= PERIM   # keep the +x nose continuous across the outline seam
    return s

def patch(name, s0, s1, z0, z1, m, off=0.006, depth=0.0, step=0.05):
    """Thin panel following the body outline between arc positions s0..s1 (may wrap)."""
    if s1 < s0:
        s0, s1 = s1, s0
    n = max(2, int((s1 - s0) / step) + 1)
    bm = bmesh.new()
    lo, hi = [], []
    for i in range(n):
        s = s0 + (s1 - s0) * i / (n - 1)
        x, y, nx, ny = at_s(s)
        lo.append(bm.verts.new((x + nx * off, y + ny * off, z0)))
        hi.append(bm.verts.new((x + nx * off, y + ny * off, z1)))
    for i in range(n - 1):
        bm.faces.new((lo[i], lo[i + 1], hi[i + 1], hi[i]))
    if depth:
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=depth)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, [m])
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob

def box(name, x0, x1, y0, y1, z0, z1, m, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0)))
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect='EDGES')
    return new_obj(name, bm, [m])

def prism_xy(name, pts, z0, z1, m, bevel=0.0):
    bm = bmesh.new()
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    n = len(pts)
    bm.faces.new(lo[::-1]); bm.faces.new(hi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect='EDGES')
    return new_obj(name, bm, [m])

def cyl(name, loc, r, depth, axis='Y', m='metal', verts=16):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=depth)
    rot = {'X': (0, math.pi / 2, 0), 'Y': (math.pi / 2, 0, 0), 'Z': (0, 0, 0)}[axis]
    from mathutils import Euler
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Euler(rot).to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(loc))
    return new_obj(name, bm, [m])

def tube(name, loc, r_out, r_in, depth, m='chrome', verts=32):
    """Short ring along X (headlight rim)."""
    bm = bmesh.new()
    cx, cy, cz = loc
    rings = []
    for xo, r in ((-depth / 2, r_out), (depth / 2, r_out), (depth / 2, r_in), (-depth / 2, r_in)):
        rings.append([bm.verts.new((cx + xo, cy + r * math.cos(2 * math.pi * k / verts), cz + r * math.sin(2 * math.pi * k / verts))) for k in range(verts)])
    for a_, b_ in zip(rings, rings[1:] + rings[:1]):
        for k in range(verts):
            k2 = (k + 1) % verts
            bm.faces.new((a_[k], a_[k2], b_[k2], b_[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, [m])
    for pl in ob.data.polygons:
        pl.use_smooth = abs(pl.normal.x) < 0.5
    return ob

def lathe(name, end, y, z, prof, m, verts=48, smooth_side=True):
    """Revolve a profile [(x_local, r)] around an X-parallel axis at (y, z); x_local is measured along +X for
    end=+1 and mirrored for end=-1."""
    bm = bmesh.new()
    rings = []
    for xl, r in prof:
        rings.append([bm.verts.new((end * xl, y + r * math.cos(2 * math.pi * k / verts), z + r * math.sin(2 * math.pi * k / verts))) for k in range(verts)])
    for a_, b_ in zip(rings, rings[1:]):
        for k in range(verts):
            k2 = (k + 1) % verts
            bm.faces.new((a_[k], a_[k2], b_[k2], b_[k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, [m])
    for pl in ob.data.polygons:
        pl.use_smooth = smooth_side and abs(pl.normal.x) < 0.9
    return ob

def sphere(name, loc, r, m, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0] + loc[0], v.co.y * scale[1] + loc[1], v.co.z * scale[2] + loc[2]))
    ob = new_obj(name, bm, [m])
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob

# ---------- build ----------
BODY = build_shell()
wz0, wz1 = [z * mm for z in L['windows_z']]
DOOR_Z0, DOOR_Z1 = FLOOR - 0.06, 2.80

HL_Z = 1.47                    # headlight centre height
CAB_WIN_Z0 = HL_Z + 0.015      # cab side windows, crew door and passenger door windows share this bottom line
CAB_WIN_Z1 = 2.62
CDOOR_Z0 = DOOR_Z0 + 0.11
PDOOR_Z0, PDOOR_Z1 = DOOR_Z0 + 0.11, CAB_WIN_Z1   # passenger doors share the crew door's top and bottom lines
RECESS = 0.08                  # black front section is set back into the body
RECESS_HW = 0.60               # half width of the black section
RECESS_Z0, RECESS_Z1 = Z_BOT + 0.09, Z_PURPLE - 0.05
# destination sign: a flat display set back in a pocket behind the curved black glass (labels in the game are flat,
# so the sign plane sits behind the glass across its whole width)
SIGN_HW, SIGN_Z0, SIGN_Z1 = 0.45, 2.70, 2.86            # glass-covered opening in the black face
SIGN_BACK = 0.173                                       # sign plane: this far behind the nose tip (x = A - SIGN_BACK)
DOOR_R = 0.08                  # top corner radius of the passenger door openings
CREW_POCKET = 0.035             # depth of the crew door opening
CREW_RECESS = 0.012             # crew door face set back this far from the body surface
DOOR_POCKET = 0.05             # depth of the passenger door opening; leaves sit inside it
WIN_R = 0.09                   # window corner radius
WIN_R_SMALL = 0.06

def rpatch(name, s0, s1, z0, z1, m, off=0.006, r=WIN_R, step=0.02, r_bot=None):
    """Rounded-corner panel following the body outline (arc s0..s1, height z0..z1)."""
    if s1 < s0:
        s0, s1 = s1, s0
    r = min(r, (s1 - s0) / 2, (z1 - z0) / 2)
    cols = sorted(set([s0 + (s1 - s0) * i / max(2, int((s1 - s0) / step)) for i in range(max(2, int((s1 - s0) / step)) + 1)]
                      + [s0 + r * (1 - math.cos(math.pi / 2 * k / 8)) for k in range(9)]
                      + [s1 - r * (1 - math.cos(math.pi / 2 * k / 8)) for k in range(9)]))
    bm = bmesh.new()
    lo, hi = [], []
    for sc in cols:
        e = min(sc - s0, s1 - sc)
        dz = r - math.sqrt(max(r * r - (r - e) ** 2, 0)) if e < r else 0.0
        rb = r if r_bot is None else r_bot
        dzb = rb - math.sqrt(max(rb * rb - (rb - e) ** 2, 0)) if e < rb else 0.0
        x, y, nx, ny = at_s(sc)
        lo.append(bm.verts.new((x + nx * off, y + ny * off, z0 + dzb)))
        hi.append(bm.verts.new((x + nx * off, y + ny * off, z1 - dz)))
    for i in range(len(cols) - 1):
        bm.faces.new((lo[i], lo[i + 1], hi[i + 1], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, [m])
    for pl in ob.data.polygons:
        pl.use_smooth = True
    return ob

def chrome_fin(s0, s1, z0, z1, proud, n=40, m=12):
    """Silver bar with a rounded section: stands out 'proud' at s0 (beside the headlight) and tapers into the
    body at s1, so it reads as a thin triangle from above."""
    bm = bmesh.new()
    hz = (z1 - z0) / 2; zc = (z0 + z1) / 2
    rings = []
    for i in range(n + 1):
        t = i / n
        sc = s0 + (s1 - s0) * t
        x, y, nx, ny = at_s(sc)
        o = 0.004 + proud * (1 - t)               # how far the bar stands out of the body here
        k = min(1.0, math.sqrt(max(t, 0.0) / 0.06)) if t < 0.06 else 1.0   # rounded front end
        k = max(k, 0.25)
        cen = o * 0.5 - 0.004
        ra, rz = (o * 0.5 + 0.004) * (0.6 + 0.4 * k), hz * k
        ring = []
        for j in range(m):
            th = 2 * math.pi * j / m
            oo = cen + ra * math.cos(th)
            ring.append(bm.verts.new((x + nx * oo, y + ny * oo, zc + rz * math.sin(th))))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for j in range(m):
            j2 = (j + 1) % m
            bm.faces.new((r0[j], r0[j2], r1[j2], r1[j]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj('ChromeSide', bm, ['chrome'])
    for pl in ob.data.polygons:
        pl.use_smooth = True
    return ob

SP_TIP_BACK = 6.10        # the spoiler's side tips run back under the crew step (to carry the rear bracket)
def spoiler_xb(u, xf, x_back=A - 0.55):
    s_ = min(max((u - 0.55) / 0.07, 0.0), 1.0)
    s_ = s_ * s_ * (3 - 2 * s_)
    return min(x_back, xf - 0.24, x_back - (x_back - SP_TIP_BACK) * s_)

def front_skirt(end, hw=0.90 * B, x_back=A - 0.55, ahead=0.10, z0=0.18, thick=0.03, flat_hw=0.72, lift=0.0, rt=0.0):
    """White spoiler under the coupler (90 % of the body width). The front edge follows the nose curve in plan;
    the flat centre turns up into the two outer wings, which end in rounded tips (as in the photo)."""
    def plan(y):
        u = abs(y)
        xf = x_at_half_width(y) + ahead
        xb = spoiler_xb(u, xf, x_back)
        if rt > 0 and u > hw - rt:                        # rounded tips in plan
            k = math.sqrt(max(1 - ((u - (hw - rt)) / rt) ** 2, 0.0))
            xm = (xf + xb) / 2
            xf, xb = xm + (xf - xm) * max(k, 0.02), xm + (xb - xm) * max(k, 0.02)
        dz = lift * (max(u - flat_hw, 0.0) / (hw - flat_hw)) ** 1.5 if u > flat_hw else 0.0
        return xf, xb, z0 + dz
    n = 96
    rows = []
    for i in range(n + 1):
        y = -hw + 2 * hw * i / n
        u = abs(y)
        xf = x_at_half_width(y) + ahead
        xb = spoiler_xb(u, xf, x_back)
        if rt > 0 and u > hw - rt:                        # rounded tips in plan
            k = math.sqrt(max(1 - ((u - (hw - rt)) / rt) ** 2, 0.0))
            xm = (xf + xb) / 2
            xf, xb = xm + (xf - xm) * max(k, 0.02), xm + (xb - xm) * max(k, 0.02)
        dz = lift * (max(u - flat_hw, 0.0) / (hw - flat_hw)) ** 1.5 if u > flat_hw else 0.0
        rows.append((y, xf, xb, z0 + dz))
    bm = bmesh.new()
    top = [(bm.verts.new((end * xf, end * y, z + thick)), bm.verts.new((end * xb, end * y, z + thick))) for y, xf, xb, z in rows]
    bot = [(bm.verts.new((end * xf, end * y, z)), bm.verts.new((end * xb, end * y, z))) for y, xf, xb, z in rows]
    for i in range(n):
        bm.faces.new((top[i][0], top[i + 1][0], top[i + 1][1], top[i][1]))
        bm.faces.new((bot[i][1], bot[i + 1][1], bot[i + 1][0], bot[i][0]))
        bm.faces.new((bot[i][0], bot[i + 1][0], top[i + 1][0], top[i][0]))   # front edge
        bm.faces.new((top[i][1], top[i + 1][1], bot[i + 1][1], bot[i][1]))   # back edge
    for j in (0, n):
        bm.faces.new((top[j][0], top[j][1], bot[j][1], bot[j][0]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    front = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(50)]
    bmesh.ops.bevel(bm, geom=front, offset=0.008, segments=3, affect='EDGES', profile=0.5)
    ob = new_obj('FrontSkirt', bm, ['white'])
    for pl in ob.data.polygons:
        pl.use_smooth = True
    # end wings on both tips: a 10 cm high chamfer along the front edge, leaning in towards the spoiler's centre
    span, hmax, t, ang = 0.40, 0.10, 0.03, math.radians(30)   # 10 cm above the plate, face at 30 deg to the plate
    cot = 1 / math.tan(ang)
    u0, u1 = hw - rt - span, hw
    for sg in (1, -1):
        wb = bmesh.new()
        cols = []
        # inner end chamfered at 45 deg: within the first hmax of the wing its height grows 1:1 with distance
        us = [u0 + hmax * i / 12 for i in range(12)] + [u0 + hmax + (u1 - u0 - hmax) * i / 30 for i in range(31)]
        for u in us:
            xf, xb, z = plan(u)
            xf2, _, _ = plan(u - 0.002)
            tx, ty = xf - xf2, 0.002                      # edge tangent in plan (x, |y|)
            ln = math.hypot(tx, ty); tx, ty = tx / ln, ty / ln
            nx, ny = -ty, tx                              # inward (towards the plate) normal
            if nx > 0: nx, ny = -nx, -ny
            # the chamfer face starts on the plate's lower front edge and runs on up past the plate top,
            # so the plate's front edge and the wing are one surface (no seam)
            px, py = xf, u
            zs = z + thick - 0.008                                # the wing face starts on the plate top front edge (below its rounding)
            ztop = z + thick + max(min(hmax, u - u0), 0.004)
            run = (ztop - zs) * cot
            zi = z + thick - 0.006                                 # inner foot buried in the plate
            ri = t
            P = lambda d, zz: wb.verts.new((end * (px + nx * d), end * sg * (py + ny * d), zz))
            cols.append([P(0.0, zs), P(run, ztop), P(run + t, ztop), P(ri, zi)])
        # carry the wing on along the tip's end edge, straight back to the rear corner of the plate,
        # at full height (as in Jan's sketch); the face turns from the front edge to face the car centre
        xf_t, xb_t, z_t = plan(u1)
        nx0, ny0 = nx, ny
        ext = xf_t - xb_t - 0.004
        for i in range(1, 13):
            f_ = i / 12
            b_ = min(f_ * 3, 1.0)                                  # normal settles within the first third
            nx, ny = nx0 * (1 - b_), ny0 * (1 - b_) - b_
            ln = math.hypot(nx, ny); nx, ny = nx / ln, ny / ln
            px, py = xf_t - ext * f_, u1
            zs = z_t + thick - 0.008
            ztop = z_t + thick + hmax
            run = (ztop - zs) * cot
            zi = z_t + thick - 0.006
            P = lambda d, zz: wb.verts.new((end * (px + nx * d), end * sg * (py + ny * d), zz))
            cols.append([P(0.0, zs), P(run, ztop), P(run + t, ztop), P(t, zi)])
        for a_, b_ in zip(cols, cols[1:]):
            for k in range(4):
                k2 = (k + 1) % 4
                wb.faces.new((a_[k], b_[k], b_[k2], a_[k2]))
        wb.faces.new(cols[0]); wb.faces.new(list(reversed(cols[-1])))
        bmesh.ops.recalc_face_normals(wb, faces=wb.faces)
        top_edges = [e for e in wb.edges if len(e.link_faces) == 2 and all(v.co.z > z0 + thick + 0.01 for v in e.verts)
                     and e.calc_face_angle(0) > math.radians(30)]
        bmesh.ops.bevel(wb, geom=top_edges, offset=0.006, segments=2, affect='EDGES', profile=0.5)
        # merge the wing into the plate so they are a single piece
        mod = ob.modifiers.new('wing', 'BOOLEAN'); mod.operation = 'UNION'; mod.solver = 'EXACT'
        w = new_obj('SkirtWingTmp', wb, ['white']); mod.object = w
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        ob.modifiers.remove(mod); old = ob.data; ob.data = me; bpy.data.meshes.remove(old); bpy.data.objects.remove(w)
    _b = bmesh.new(); _b.from_mesh(ob.data)
    for e in _b.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(35))
    _b.to_mesh(ob.data); _b.free()
    for pl in ob.data.polygons:
        pl.use_smooth = True
    return ob

def crew_step(end, side, x_in, x_out, z0, z1, proud):
    """Small step under the crew door. Seen from above it is a triangle: the outer edge runs straight,
    parallel to the car, from the back end (x_in, standing 'proud' out of the body) for ~58% of its length,
    then a straight diagonal back into the body at the cab end (x_out). The turn signal is set into the
    diagonal front face; all edges get a small radius."""
    y_out = half_width_at(x_in) + proud
    x_k = x_in + 0.58 * (x_out - x_in)
    tip = half_width_at(x_out) + 0.004
    plan = [(x_in, half_width_at(x_in) - 0.03), (x_in, y_out), (x_k, y_out), (x_out, tip), (x_out, half_width_at(x_out) - 0.03)]
    for i in range(1, 8):
        x = x_out + (x_in - x_out) * i / 8
        plan.append((x, half_width_at(x) - 0.03))
    bm = bmesh.new()
    vb = [bm.verts.new((end * x, side * y, z0)) for x, y in plan]
    vt = [bm.verts.new((end * x, side * y, z1)) for x, y in plan]
    n = len(plan)
    bm.faces.new(vb); bm.faces.new(vt)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # direction of the diagonal front face's outward normal (in plan)
    dx, dy = (x_out - x_k), (tip - y_out)
    nx, ny = dy, -dx
    ln = math.hypot(nx, ny); nx, ny = nx / ln, ny / ln
    if nx < 0:
        nx, ny = -nx, -ny
    fnorm = Vector((end * nx, side * ny, 0.0))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.007, segments=3, affect='EDGES', profile=0.5, clamp_overlap=True)
    front = max((f for f in bm.faces if f.normal.dot(fnorm) > 0.98), key=lambda f: f.calc_area())
    res = bmesh.ops.inset_individual(bm, faces=[front], thickness=0.012, depth=-0.008)
    front.material_index = 1
    ob = new_obj('CrewStep', bm, ['purple', 'turn'])
    return ob

def side_rect(name, x0, x1, z0, z1, m, side, off=0.006, r=0.0):
    if r:
        return rpatch(name, s_side(max(x0, x1), side), s_side(min(x0, x1), side), z0, z1, m, off, r)
    return patch(name, s_side(max(x0, x1), side), s_side(min(x0, x1), side), z0, z1, m, off)

def end_s(y, end):
    return s_end(y, end)

# ---------- cut the front recesses and door openings into the body ----------
def cutter_shell(bm, s0, s1, z0, z1, inner, outer=0.3, step=0.03):
    """Closed solid between offsets inner..outer from the outline, arc s0..s1, height z0..z1."""
    n = max(2, int(abs(s1 - s0) / step) + 1)
    ring = []
    for i in range(n):
        sc = s0 + (s1 - s0) * i / (n - 1)
        x, y, nx, ny = at_s(sc)
        ring.append([bm.verts.new((x + nx * o, y + ny * o, z)) for o, z in ((inner, z0), (outer, z0), (outer, z1), (inner, z1))])
    for i in range(n - 1):
        for k in range(4):
            k2 = (k + 1) % 4
            bm.faces.new((ring[i][k], ring[i][k2], ring[i + 1][k2], ring[i + 1][k]))
    bm.faces.new([ring[0][k] for k in range(4)])
    bm.faces.new([ring[-1][k] for k in reversed(range(4))])

def cutter_rounded(bm, s0, s1, z0, z1, inner, outer=0.3, r=0.1, seg=12, r_bot=0.0):
    """Like cutter_shell, but the top corners of the opening are rounded with radius r (bottom ones with r_bot)."""
    a, b = min(s0, s1), max(s0, s1)
    prof = []
    corners = ((b - r, z1 - r, 0.0, r), (a + r, z1 - r, 90.0, r), (a + r_bot, z0 + r_bot, 180.0, r_bot), (b - r_bot, z0 + r_bot, 270.0, r_bot))
    for cs, cz, ang0, rr in corners:
        if rr <= 0:
            prof.append((cs, cz))
            continue
        for i in range(seg + 1):
            t = math.radians(ang0 + 90.0 * i / seg)
            prof.append((cs + rr * math.cos(t), cz + rr * math.sin(t)))
    # straight runs along the arc are subdivided so they follow the body's curve
    pts = []
    for (sa, za), (sb, zb) in zip(prof, prof[1:] + prof[:1]):
        k = max(1, int(abs(sb - sa) / 0.03))
        for i in range(k):
            pts.append((sa + (sb - sa) * i / k, za + (zb - za) * i / k))
    def v(sc, z, o):
        x, y, nx, ny = at_s(sc)
        return bm.verts.new((x + nx * o, y + ny * o, z))
    vin = [v(sc, z, inner) for sc, z in pts]
    vout = [v(sc, z, outer) for sc, z in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((vin[i], vin[j], vout[j], vout[i]))
    bm.faces.new(vin)
    bm.faces.new(list(reversed(vout)))

def boolean_cut(target, cutter_bm, mat_name, transfer=False):
    cut = new_obj('Cutter', cutter_bm, [mat_name])
    bmesh_fix = bmesh.new(); bmesh_fix.from_mesh(cut.data)
    bmesh.ops.recalc_face_normals(bmesh_fix, faces=bmesh_fix.faces); bmesh_fix.to_mesh(cut.data); bmesh_fix.free()
    mod = target.modifiers.new('cut', 'BOOLEAN')
    mod.operation = 'DIFFERENCE'; mod.solver = 'EXACT'; mod.object = cut
    if transfer:
        mod.material_mode = 'TRANSFER'   # new faces keep the cutter's material (older cuts keep the slot mapping)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(target.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    target.modifiers.remove(mod)
    old = target.data; target.data = me; bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cut)

cb = bmesh.new()
for end in (1, -1):
    cutter_shell(cb, end_s(-RECESS_HW, end), end_s(RECESS_HW, end), RECESS_Z0, RECESS_Z1, -RECESS)
boolean_cut(BODY, cb, 'black')
cb = bmesh.new()
for end in (1, -1):
    for side in (1, -1):
        dx0, dx1 = [end * v * mm for v in L['passenger_door_x']]
        cutter_rounded(cb, s_side(max(dx0, dx1), side), s_side(min(dx0, dx1), side), PDOOR_Z0, PDOOR_Z1, -DOOR_POCKET, r=DOOR_R)
        # crew door opening: the door sits slightly back in the body, the 12 mm gap around it reads as the seam
        c0, c1 = sorted(end * v * mm for v in L['crew_door_x'])
        cutter_shell(cb, s_side(c1 + 0.012, side), s_side(c0 - 0.012, side), CDOOR_Z0 - 0.01, CAB_WIN_Z1 + 0.012, -CREW_POCKET, step=0.05)
boolean_cut(BODY, cb, 'black')
for pl in BODY.data.polygons:
    pl.use_smooth = True
# windows sit in shallow pockets, set slightly back into the body (not the windscreen)
WIN_DEPTH = 0.025
cb = bmesh.new()
for side in (1, -1):
    for a_, b_ in L['big_windows_x'] + [L['small_window_x'], [-v for v in L['small_window_x']]]:
        cutter_rounded(cb, s_side(max(a_, b_) * mm, side), s_side(min(a_, b_) * mm, side), wz0, wz1, -WIN_DEPTH, r=WIN_R, r_bot=WIN_R)
for end in (1, -1):
    for sgn in (1, -1):
        s_in, s_out = end_s(sgn * 0.64, end), end_s(sgn * 0.95, end)
        dirn = math.copysign(1.0, s_out - s_in)
        s_in += dirn * 0.04; s_out -= dirn * 0.04
        cutter_rounded(cb, s_in, s_out, CAB_WIN_Z0, CAB_WIN_Z1, -WIN_DEPTH, r=WIN_R)
boolean_cut(BODY, cb, 'purple')
# ---------- hollow saloon: the body becomes a shell, passenger windows and doors are cut through ----------
SALOON_X = A - 1.05            # the saloon runs between the two cab partitions
WALL_T = 0.06                  # side wall thickness
CAV_RINGS = [(FLOOR - 0.02, 0.06), (2.70, 0.06), (2.85, 0.10), (2.97, 0.20), (3.06, 0.35), (3.12, 0.55)]

def saloon_plan(ins, xe=SALOON_X, step=0.12):
    """Plan polygon of the saloon at inset ins from the body side, clipped at |x| = xe (CCW)."""
    xs = [-xe + 2 * xe * i / int(2 * xe / step) for i in range(int(2 * xe / step) + 1)]
    right = [(x, half_width_at(x) - ins) for x in xs]
    return [(x, -y) for x, y in right] + [(x, y) for x, y in reversed(right)]

def cavity_bm():
    bm = bmesh.new()
    loops = []
    for z, ins in CAV_RINGS:
        loops.append([bm.verts.new((x, y, z)) for x, y in saloon_plan(ins)])
    n = len(loops[0])
    for k in range(len(loops) - 1):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((loops[k][i], loops[k][j], loops[k + 1][j], loops[k + 1][i]))
    bm.faces.new(list(reversed(loops[0])))
    bm.faces.new(loops[-1])
    return bm

boolean_cut(BODY, cavity_bm(), 'wall', True)
# through openings: windows keep their outer pocket, the hole behind it is 2 cm smaller all round (glass ledge)
cb = bmesh.new()
for side in (1, -1):
    for a_, b_ in L['big_windows_x'] + [L['small_window_x'], [-v for v in L['small_window_x']]]:
        hi, lo = max(a_, b_) * mm - 0.02, min(a_, b_) * mm + 0.02
        cutter_rounded(cb, s_side(hi, side), s_side(lo, side), wz0 + 0.02, wz1 - 0.02, -0.30, -0.012, r=WIN_R - 0.02, r_bot=WIN_R - 0.02)
boolean_cut(BODY, cb, 'black', True)
cb = bmesh.new()
for end in (1, -1):
    for side in (1, -1):
        d0, d1 = sorted(end * v * mm for v in L['passenger_door_x'])
        cutter_rounded(cb, s_side(d1, side), s_side(d0, side), PDOOR_Z0, PDOOR_Z1, -0.30, -0.04, r=DOOR_R)
boolean_cut(BODY, cb, 'wall', True)
# ---------- hollow crew cabs: windscreen, cab side windows and crew door windows become see-through ----------
CAB_NOSE_INS = 0.20            # extra inset at the nose (the black front section is recessed 8 cm)
CAB_RINGS = [(FLOOR - 0.02, 0.06), (2.70, 0.06), (2.84, 0.10)]
def cab_plan(ins, end, x0=SALOON_X - 0.01, n=28):
    """Plan polygon of a cab at side inset ins: from x0 to the nose (inset CAB_NOSE_INS at the centre)."""
    b, le = B - ins, LE - CAB_NOSE_INS
    xc = (A - CAB_NOSE_INS) - le
    th0 = math.acos(min(1.0, max(0.0, (x0 - xc) / le)) ** (PE / 2))
    pts = []
    for i in range(n + 1):                                   # +y half, from the partition to the nose tip
        t = th0 * (1 - i / n)
        c, sn = math.cos(t), math.sin(t)
        pts.append((xc + le * c ** (2 / PE), b * sn ** (2 / PE)))
    pts += [(x, -y) for x, y in reversed(pts[:-1])]
    return [(end * x, y) for x, y in pts]

for end in (1, -1):
    bm = bmesh.new()
    loops = [[bm.verts.new((x, y, z)) for x, y in cab_plan(ins, end)] for z, ins in CAB_RINGS]
    n = len(loops[0])
    for k in range(len(loops) - 1):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((loops[k][i], loops[k][j], loops[k + 1][j], loops[k + 1][i]))
    bm.faces.new(list(reversed(loops[0]))); bm.faces.new(loops[-1])
    boolean_cut(BODY, bm, 'wall', True)
cb = bmesh.new()
for end in (1, -1):
    # windscreen opening behind the glass
    cutter_shell(cb, end_s(-0.52, end), end_s(0.52, end), 1.64, 2.64, -0.40, -RECESS + 0.004)
    # destination sign pocket: flat back wall, open towards the glass
    _xb, _xf = end * (A - SIGN_BACK), end * (A + 0.30)
    _v = [cb.verts.new((xx, yy, zz)) for xx in (_xb, _xf) for yy in (-SIGN_HW, SIGN_HW) for zz in (SIGN_Z0, SIGN_Z1)]
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        cb.faces.new([_v[i] for i in f])
    # cab side windows on the curved nose (same span as the glass, 2 cm smaller all round)
    for sgn in (1, -1):
        s_in, s_out = end_s(sgn * 0.64, end), end_s(sgn * 0.95, end)
        dirn = math.copysign(1.0, s_out - s_in)
        s_in += dirn * 0.04; s_out -= dirn * 0.04
        cutter_rounded(cb, s_in + dirn * 0.02, s_out - dirn * 0.02, CAB_WIN_Z0 + 0.02, CAB_WIN_Z1 - 0.02, -0.30, -0.012, r=WIN_R - 0.02)
    # crew door openings
    for side in (1, -1):
        c0, c1 = sorted(end * v * mm for v in L['crew_door_x'])
        cutter_shell(cb, s_side(c1, side), s_side(c0, side), CDOOR_Z0, CAB_WIN_Z1, -0.30, -0.03, step=0.05)
boolean_cut(BODY, cb, 'black', True)
for pl in BODY.data.polygons:
    pl.use_smooth = True
# keep the door and recess openings as crisp edges, so smooth shading does not bulge the flat side panels
_bm = bmesh.new(); _bm.from_mesh(BODY.data)
for e in _bm.edges:
    if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(35):
        e.smooth = False
_bm.to_mesh(BODY.data); _bm.free()

for end in (1, -1):  # +x and -x ends; car is point-symmetric
    for side in (1, -1):
        sx = lambda v: end * v * mm
        # passenger doors: two leaves set inside the opening (they slide into the body wall)
        dx0, dx1 = L['passenger_door_x']
        mid = (dx0 + dx1) / 2
        leaf_off = -DOOR_POCKET + 0.025
        for a0, a1, nm in ((dx0, mid - 6, 'DoorLeafA'), (mid + 6, dx1, 'DoorLeafB')):
            w = a1 - a0
            lb = bmesh.new()
            cutter_shell(lb, s_side(max(sx(a0), sx(a1)), side), s_side(min(sx(a0), sx(a1)), side), PDOOR_Z0 + 0.005, PDOOR_Z1 - 0.005, leaf_off - 0.02, leaf_off, step=0.05)
            bmesh.ops.recalc_face_normals(lb, faces=lb.faces)
            leaf = new_obj(nm, lb, ['purple'])
            wb = bmesh.new()
            wsa, wsb = s_side(max(sx(a0 + 0.2 * w), sx(a1 - 0.2 * w)), side), s_side(min(sx(a0 + 0.2 * w), sx(a1 - 0.2 * w)), side)
            cutter_shell(wb, wsa, wsb, CAB_WIN_Z0, CAB_WIN_Z1 - 0.09, leaf_off - 0.05, leaf_off + 0.1, step=0.05)
            boolean_cut(leaf, wb, 'purple')
            side_rect('DoorWin', sx(a0 + 0.2 * w), sx(a1 - 0.2 * w), CAB_WIN_Z0, CAB_WIN_Z1 - 0.09, 'glassclear', side, leaf_off - 0.011)
            # inner face of the leaf: light grey lining around the window
            xa_, xb_ = sorted((sx(a0), sx(a1))); wa_, wb_ = sorted((sx(a0 + 0.2 * w), sx(a1 - 0.2 * w)))
            zl0, zl1, zw0, zw1 = PDOOR_Z0 + 0.005, PDOOR_Z1 - 0.005, CAB_WIN_Z0, CAB_WIN_Z1 - 0.09
            for (pa, pb, pz0, pz1) in ((xa_, xb_, zl0, zw0), (xa_, xb_, zw1, zl1), (xa_, wa_, zw0, zw1), (wb_, xb_, zw0, zw1)):
                side_rect('DoorLining', pa, pb, pz0, pz1, 'wall', side, leaf_off - 0.022)
        side_rect('DoorStep', sx(dx0), sx(dx1), PDOOR_Z0 + 0.001, PDOOR_Z0 + 0.004, 'yellow', side, -0.002)
        # crew door
        cx0, cx1 = L['crew_door_x']
        # crew door: a solid leaf set back in its opening, with its window set into the leaf
        c_off = -CREW_RECESS
        lb = bmesh.new()
        cutter_shell(lb, s_side(max(sx(cx0), sx(cx1)), side), s_side(min(sx(cx0), sx(cx1)), side), CDOOR_Z0, CAB_WIN_Z1, c_off - 0.02, c_off, step=0.05)
        bmesh.ops.recalc_face_normals(lb, faces=lb.faces)
        leaf = new_obj('CrewDoor', lb, ['purple'])
        wb = bmesh.new()
        cutter_shell(wb, s_side(max(sx(cx0 + 90), sx(cx1 - 90)), side), s_side(min(sx(cx0 + 90), sx(cx1 - 90)), side), CAB_WIN_Z0, CAB_WIN_Z1 - 0.09, c_off - 0.05, c_off + 0.1, step=0.05)
        boolean_cut(leaf, wb, 'purple')
        side_rect('CrewWin', sx(cx0 + 90), sx(cx1 - 90), CAB_WIN_Z0, CAB_WIN_Z1 - 0.09, 'glassclear', side, c_off - 0.011)
        xa_, xb_ = sorted((sx(cx0), sx(cx1))); wa_, wb_ = sorted((sx(cx0 + 90), sx(cx1 - 90)))
        zw0, zw1 = CAB_WIN_Z0, CAB_WIN_Z1 - 0.09
        for (pa, pb, pz0, pz1) in ((xa_, xb_, CDOOR_Z0, zw0), (xa_, xb_, zw1, CAB_WIN_Z1), (xa_, wa_, zw0, zw1), (wb_, xb_, zw0, zw1)):
            side_rect('CrewDoorLining', pa, pb, pz0, pz1, 'wall', side, c_off - 0.022)
        crew_step(end, side, (cx0 - 40) * mm, (cx1 + 40) * mm, Z_BOT + 0.10, DOOR_Z0 + 0.10, 0.06)
        # small window
        side_rect('SmallWin', sx(L['small_window_x'][0]), sx(L['small_window_x'][1]), wz0, wz1, 'glassclear', side, -WIN_DEPTH + 0.003, WIN_R)
        side_rect('Stripe', sx(dx0 - 150), sx(200), 1.43, 1.45, 'stripe', side, 0.007)
    # front: recessed black section with the windscreen, cab side windows on the curved nose
    def end_rpatch(name, y0, y1, z0, z1, m, off, r=WIN_R):
        return rpatch(name, end_s(y0, end), end_s(y1, end), z0, z1, m, off, r)
    for sgn in (1, -1):
        s_in, s_out = end_s(sgn * 0.64, end), end_s(sgn * 0.95, end)
        dirn = math.copysign(1.0, s_out - s_in)
        s_in += dirn * 0.08                                # 8 cm narrower, trimmed on the inner edge
        s_in -= dirn * 0.04; s_out -= dirn * 0.04          # and 4 cm closer to the centre
        rpatch('CabCornerWin', s_in, s_out, CAB_WIN_Z0, CAB_WIN_Z1, 'glassclear', -WIN_DEPTH + 0.003, WIN_R, r_bot=0.0)   # square bottom corners on the silver bar
        # silver bar from the headlight out along the bottom edge of the cab side window
        s_hl = end_s(sgn * 0.672, end)
        chrome_fin(s_hl + math.copysign(0.06, s_out - s_hl), s_out, HL_Z - 0.016, HL_Z + 0.016, 0.15)
    back = -RECESS
    # black recess face, framed around the windscreen opening
    fy, fz0, fz1 = RECESS_HW - 0.002, RECESS_Z0 + 0.002, RECESS_Z1 - 0.002
    for (ya, yb, za, zb) in ((-fy, fy, fz0, 1.64), (-fy, fy, 2.64, SIGN_Z0), (-fy, fy, SIGN_Z1, fz1),
                             (-fy, -SIGN_HW, SIGN_Z0, SIGN_Z1), (SIGN_HW, fy, SIGN_Z0, SIGN_Z1),
                             (-fy, -0.52, 1.64, 2.64), (0.52, fy, 1.64, 2.64)):
        end_rpatch('FrontBlack', ya, yb, za, zb, 'black', back + 0.002, 0.0)
    end_rpatch('Windscreen', -0.54, 0.54, 1.62, 2.66, 'glassclear', back + 0.008, 0.0)
    # destination sign: curved tinted glass flush with the windscreen, flat display panel in the pocket behind it
    end_rpatch('SignGlass', -SIGN_HW - 0.005, SIGN_HW + 0.005, SIGN_Z0 - 0.005, SIGN_Z1 + 0.005, 'signglass', back + 0.008, 0.0)
    _bm = bmesh.new()
    _xs = end * (A - SIGN_BACK + 0.002)
    _q = [_bm.verts.new((_xs, end * yy, zz)) for yy, zz in ((-0.43, 2.71), (0.43, 2.71), (0.43, 2.85), (-0.43, 2.85))]
    _bm.faces.new(_q)                                    # counter-clockwise seen from outside: normal points out (+x*end)
    new_obj('DestSign', _bm, ['sign'])
    # chrome bar between the headlights: 1 cm thick strip 3 cm proud of the nose, ends inside the housings
    _cb = []
    for i in range(61):
        yy = -0.615 + 1.23 * i / 60          # ends buried in the recess side walls and the headlight housings
        _cb.append((x_at_half_width(yy, end), yy))
    _nb = []
    for i, (xx, yy) in enumerate(_cb):
        (xa, ya), (xb, yb) = _cb[max(i - 1, 0)], _cb[min(i + 1, 60)]
        tx, ty = xb - xa, yb - ya
        ln = math.hypot(tx, ty)
        nx, ny = ty / ln, -tx / ln
        if nx * end < 0:
            nx, ny = -nx, -ny
        _nb.append((nx, ny))
    # cross-section: from the windscreen glass plane out to 2 cm proud, 4.2 cm tall, fully rounded (half-round) front
    TB_BACK, TB_FRONT, TB_H = -RECESS + 0.005, 0.02, 0.042
    TB_R = TB_H / 2
    prof = [(TB_BACK, -TB_H / 2)]
    for k in range(17):
        t = -math.pi / 2 + math.pi * k / 16
        prof.append((TB_FRONT - TB_R + TB_R * math.cos(t), TB_R * math.sin(t)))
    prof.append((TB_BACK, TB_H / 2))
    bm = bmesh.new()
    # where the bar runs into the headlight housings, keep it behind the lamp cavity so it never shows in the lamp face
    _hx = abs(x_at_half_width(0.672, end)) + 0.10 - 0.035
    def _tb_pt(xx, yy, nx, ny, o, dz):
        px = xx + nx * o
        if abs(yy) > 0.50 and abs(px) > _hx:
            px = math.copysign(_hx, px)
        return (px, yy + ny * o, HL_Z + dz)
    rings = [[bm.verts.new(_tb_pt(xx, yy, nx, ny, o, dz)) for o, dz in prof] for (xx, yy), (nx, ny) in zip(_cb, _nb)]
    m_ = len(prof)
    for ra, rb in zip(rings, rings[1:]):
        for k in range(m_):
            k2 = (k + 1) % m_
            bm.faces.new((ra[k], ra[k2], rb[k2], rb[k]))
    bm.faces.new(rings[0]); bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _ob = new_obj('ChromeBar', bm, ['chrome'])
    for pl in _ob.data.polygons:
        pl.use_smooth = len(pl.vertices) == 4   # 1 cm thick, ends inside the headlight housings
    # headlights sit at the edges of the recess, chrome bar runs between them
    for sgn in (1, -1):
        y = sgn * 0.672
        xh = x_at_half_width(y, end) + end * 0.05
        # purple housing runs back into the body (the nose curves away behind it), silver rim of the same
        # diameter with a rounded front edge, lamp set inside
        R_HL = 0.165
        x_back = min(x_at_half_width(abs(y) + R_HL, end) * end, x_at_half_width(abs(y), end) * end) - 0.12
        x_front = xh * end + 0.05
        lathe('HeadlightHousing', end, y, HL_Z, [(x_back, 0.0), (x_back, R_HL), (x_front, R_HL), (x_front, R_HL - 0.04), (x_front - 0.03, R_HL - 0.04), (x_front - 0.03, 0.0)], 'purple', smooth_side=True)
        rim = [(x_front - 0.005, R_HL), (x_front + 0.03, R_HL)]
        for k in range(1, 13):
            th = math.pi * k / 12
            rim.append((x_front + 0.03 + 0.02 * math.sin(th), R_HL - 0.02 + 0.02 * math.cos(th)))
        rim += [(x_front + 0.01, R_HL - 0.04), (x_front - 0.02, R_HL - 0.04)]
        lathe('HeadlightRim', end, y, HL_Z, rim, 'chrome', smooth_side=True)
        # lamp face, centre outwards: small centre light, thin black ring, headlight ring, thin chrome divider,
        # outer brake/tail ring. The +x end is the front in the game (headlights), the -x end the back (red ring).
        xl = x_front - 0.005   # lamp face set back inside the rim
        lit = 'lamp' if end > 0 else 'lens'
        cyl('LampCentre', (end * (xl + 0.004), y, HL_Z), 0.035, 0.008, 'X', lit, 32)
        lathe('LampBlackRing', end, y, HL_Z, [(xl + 0.006, 0.035), (xl + 0.006, 0.046)], 'black', smooth_side=False)
        lathe('LampHeadRing', end, y, HL_Z, [(xl + 0.003, 0.046), (xl + 0.003, 0.090)], lit, smooth_side=False)
        lathe('LampDivider', end, y, HL_Z, [(xl - 0.002, 0.094), (xl + 0.010, 0.094), (xl + 0.010, 0.090), (xl - 0.002, 0.090)], 'chrome', smooth_side=True)
        lathe('LampBrakeRing', end, y, HL_Z, [(xl, 0.094), (xl, R_HL - 0.04)], 'redlamp' if end < 0 else 'lens', smooth_side=False)
    xm = L['crew_door_x'][0] * mm                       # above the back top corner of the crew door
    sphere('MarkerLamp', (end * xm, end * (half_width_at(xm) + 0.035), 2.78), 0.12, 'purple', (1.35, 0.75, 0.85))
    front_skirt(end)

# big passenger windows (both sides)
for side in (1, -1):
    for a_, b_ in L['big_windows_x']:
        side_rect('BigWin', a_ * mm, b_ * mm, wz0, wz1, 'glassclear', side, -WIN_DEPTH + 0.003, WIN_R)
        side_rect('BigWinBar', a_ * mm + 0.03, b_ * mm - 0.03, 2.285, 2.345, 'black', side, -WIN_DEPTH + 0.008)
        xm_ = (a_ + b_) / 2 * mm                    # vertical bar splitting the upper pane in two
        side_rect('BigWinMullion', xm_ - 0.03, xm_ + 0.03, 2.345, wz1 - 0.003, 'black', side, -WIN_DEPTH + 0.008)
    side_rect('Logo', -0.9, 0.9, 1.42, 1.46, 'stripe', side, 0.008)


# ---------- white end caps (visor), traced from the drawing's side and front views ----------
CAP_OVER_END = 0.12      # overhang beyond the body end (over the windscreen)
CAP_OVER_SIDE = 0.035    # flush with the body's eave lip at the sides
CAP_PEAK = 0.575         # crest height above the eave (drawing: 0.545 above the purple top)
CAP_LIP = 0.08           # height at the tip (drawing: about 0.05 above the purple top)
CAP_K = 2.32             # rise exponent, fitted to the drawing's side profile
CAP_DROP = 0.15          # horizontal run of the concave step from the crest down to the grey roof

GREY_HALF_LEN = A - 1.40      # grey roof panel (top view): half length; the cap's concave step ends on its edge
GREY_HALF_W = B - 0.06        #                              half width
GREY_CORNER = 0.49            #                              corner radius

def cap_rise(t):
    """Height of the white cap above the eave at t = d / d_crest (0 = tip, 1 = crest)."""
    t = min(max(t, 0.0), 1.0)
    return CAP_LIP + (CAP_PEAK - CAP_LIP) * (1 - (1 - t) ** CAP_K)

def grey_edge_x(y):
    """x of the grey panel's end outline at lateral position y (end = +1)."""
    ay = abs(y)
    flat = GREY_HALF_W - GREY_CORNER
    if ay <= flat:
        return GREY_HALF_LEN
    if ay >= GREY_HALF_W:
        return GREY_HALF_LEN - GREY_CORNER
    return GREY_HALF_LEN - GREY_CORNER + math.sqrt(max(GREY_CORNER ** 2 - (ay - flat) ** 2, 0))

from mathutils.bvhtree import BVHTree
_BODY_TREE = BVHTree.FromObject(BODY, bpy.context.evaluated_depsgraph_get())

def end_cap(end):
    def dome_z(x, y):
        hit = _BODY_TREE.ray_cast(Vector((x, y, 6.0)), Vector((0, 0, -1)))
        return hit[0].z if hit[0] else Z_PURPLE - 0.03
    tip = A + CAP_OVER_END
    le = LE + CAP_OVER_END
    bw = B + CAP_OVER_SIDE
    z0 = Z_PURPLE - 0.03
    q = 3.2
    def width(d):
        if d >= le:
            return bw
        t = 1 - d / le
        return bw * max(1 - t ** PE, 0) ** (1 / PE)
    def white_z(d, u, d_crest):
        c = max(1 - abs(u) ** q, 0) ** (1 / q)
        # at the very side the lip thins out towards the crest so the cap blends into the eave lip
        edge = 0.4 * max(0.0, 1 - d / d_crest) ** 0.7
        return z0 + CAP_LIP * (edge + (1 - edge) * c) + (cap_rise(d / d_crest) - CAP_LIP) * c
    m, n_rise, n_drop = 128, 40, 14
    bm = bmesh.new()
    rise_cols, drop_cols = [], []
    for j in range(m + 1):
        u = -1 + 2 * j / m
        d_e = tip - GREY_HALF_LEN
        for _ in range(4):   # the step ends exactly on the grey outline; the crest runs parallel to it
            d_e = tip - grey_edge_x(u * width(d_e))
        d_b = d_e - CAP_DROP
        # the crest step fades out around the grey corners, so the edge dies away smoothly at the sides
        y_b = abs(u) * width(d_b)
        yf0, yf1 = GREY_HALF_W - 0.39, bw
        f = min(max((y_b - yf0) / (yf1 - yf0), 0.0), 1.0)
        w = 1 - f * f * (3 - 2 * f)
        z_end = max(dome_z(end * (tip - d_e), u * width(d_e)), z0) + 0.001
        zc_full = white_z(d_b, u, d_b)
        zc = z_end + (zc_full - z_end) * w
        rc = []
        for i in range(n_rise + 1):
            d = max(d_b * (i / n_rise) ** 1.1, 0.004)
            t = d / d_b
            z = white_z(d, u, d_b) + (zc - zc_full) * t * t * (3 - 2 * t)
            rc.append(bm.verts.new((end * (tip - d), u * width(d), z)))
        dc = [rc[-1]]   # shared vertex: one smooth surface over the crest (no hard seam down the sides)
        for k in range(1, n_drop + 1):
            s = (k / n_drop) ** 1.4      # rows bunched at the crest keep it crisp but smooth
            d = d_b + CAP_DROP * s
            x, y = end * (tip - d), u * width(d)
            zt = max(dome_z(x, y), z0) + 0.001
            z = zt + (zc - zt) * (1 - s) ** 2      # steep at the crest, runs out tangent to the roof
            dc.append(bm.verts.new((x, y, z)))
        rise_cols.append(rc); drop_cols.append(dc)
    for cols in (rise_cols, drop_cols):
        for a_, b_ in zip(cols, cols[1:]):  # drop columns start on the crest vertex of the rise columns
            for i in range(len(a_) - 1):
                f = bm.faces.new((a_[i], a_[i + 1], b_[i + 1], b_[i]))
                f.smooth = True
    # close the two long edges down to the eave
    for j in (0, m):
        col = rise_cols[j] + drop_cols[j][1:]
        base = [bm.verts.new((v.co.x, v.co.y, z0)) for v in col]
        for i in range(len(col) - 1):
            bm.faces.new((col[i], col[i + 1], base[i + 1], base[i]))
    # close the short front edge (first row, just behind the tip) down to the eave too
    front = [rise_cols[j][0] for j in range(m + 1)]
    fbase = [bm.verts.new((v.co.x, v.co.y, z0)) for v in front]
    for i in range(m):
        bm.faces.new((front[i], front[i + 1], fbase[i + 1], fbase[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < -0.5:
            f.normal_flip()
    ob = new_obj('EndCap', bm, ['white'])
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob

CAPS = [end_cap(e) for e in (1, -1)]

# keep the body's roof dome below the caps (it used to poke through near the windscreen)
def _sink_body_under(caps, gap=0.02):
    dg = bpy.context.evaluated_depsgraph_get()
    trees = [BVHTree.FromObject(c, dg) for c in caps]
    me = BODY.data
    for v in me.vertices:
        co = BODY.matrix_world @ v.co
        if abs(co.x) < grey_edge_x(co.y) + 0.02 or co.z < Z_PURPLE - 0.02:
            continue
        for t in trees:
            hit = t.ray_cast(Vector((co.x, co.y, 6.0)), Vector((0, 0, -1)))
            if hit[0] and co.z > hit[0].z - gap:
                v.co.z = (BODY.matrix_world.inverted() @ Vector((co.x, co.y, hit[0].z - gap))).z
    me.update()

# ---------- grey roof panel (white caps stay at the ends) ----------
def rrect(a, b, r, n=16):
    pts = []
    for (cx, cy), st in [((a - r, b - r), 0), ((-(a - r), b - r), 90), ((-(a - r), -(b - r)), 180), ((a - r, -(b - r)), 270)]:
        for i in range(n + 1):
            t = math.radians(st + 90 * i / n)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return pts

def resample(pts, count):
    closed = pts + [pts[0]]
    cum = [0.0]
    for i in range(1, len(closed)):
        cum.append(cum[-1] + math.dist(closed[i - 1], closed[i]))
    out = []
    for k in range(count):
        s_ = cum[-1] * k / count
        i = next(j for j in range(1, len(cum)) if cum[j] >= s_)
        t = (s_ - cum[i - 1]) / (cum[i] - cum[i - 1] + 1e-12)
        out.append((closed[i - 1][0] + (closed[i][0] - closed[i - 1][0]) * t, closed[i - 1][1] + (closed[i][1] - closed[i - 1][1]) * t))
    return out

def roof_panel(name, half_len, half_w, corner, m, lift=0.006):
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(BODY, dg)
    bm = bmesh.new()
    rings = []
    nr, npts = 14, 160
    for j in range(nr):
        d = (half_w - 0.02) * (j / nr) ** 1.3
        pts = resample(rrect(half_len - d, half_w - d, max(corner - d, 0.02)), npts)
        ring = []
        for x, y in pts:
            hit = tree.ray_cast(Vector((x, y, 6.0)), Vector((0, 0, -1)))
            z = hit[0].z if hit[0] else Z_ROOF
            ring.append(bm.verts.new((x, y, z + lift)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(npts):
            k = (i + 1) % npts
            bm.faces.new((r0[i], r0[k], r1[k], r1[i]))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    ob = new_obj(name, bm, [m])
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return ob

roof_panel('RoofPanel', GREY_HALF_LEN, GREY_HALF_W, GREY_CORNER, 'grey')
_sink_body_under(CAPS)   # after the grey panel, which is fitted to the original roof

# ---------- roof equipment ----------
def rounded_hood(name, cx, half_len, half_w, end_len, z_base, z_top, ramp, shoulder, m, n=10, n_end=12):
    """Smooth streamlined hood: stacked plan outlines that shrink towards the top.
    ramp = how far the ends pull back at the top (lengthwise), shoulder = side inset at the top."""
    bm = bmesh.new()
    loops = []
    zs = []
    for i in range(n + 1):
        th = (math.pi / 2) * i / n
        z = z_base + (z_top - z_base) * math.sin(th)
        k = 1 - math.cos(th)
        pts = outline(half_len - ramp * k, half_w - shoulder * k, end_len - ramp * k * 0.6, n_end)
        loops.append([bm.verts.new((x + cx, y, z)) for x, y in pts])
    nn = len(loops[0])
    for a_, b_ in zip(loops, loops[1:]):
        for i in range(nn):
            j = (i + 1) % nn
            f = bm.faces.new((a_[i], a_[j], b_[j], b_[i])); f.smooth = True
    top = bm.faces.new(loops[-1]); top.smooth = True
    bm.faces.new(list(reversed(loops[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, [m])
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return ob

# main roof fairing (cooling unit cover), traced from the three-view drawing.
# Side view: flat horizontal top over the whole length, straight sloped ends.
# Top view: elliptical ends, each an open well with a rim; a straight-sided box in the middle.
top_z = L['roof_unit_top'] * mm
FAIR_Z0 = Z_ROOF - 0.12          # base, sunk into the roof dome
FAIR_TOP = Z_ROOF + 0.41         # flat top edge (side view)
BOX_X = 1.27                     # half-length of the centre box
OUTER_BASE = dict(a=2.87, b=0.715, le=2.87 - BOX_X)   # plan at the roof
OUTER_TOP = dict(a=2.38, b=0.690, le=2.38 - BOX_X)    # plan at the top edge
INNER_TOP = dict(a=2.26, b=0.560, le=2.26 - BOX_X)    # well opening (rim inner edge)

def _ol(d, n_end=24):
    return outline(d['a'], d['b'], d['le'], n_end, pe=2.0)

def _lerp(d0, d1, t):
    return {k: d0[k] + (d1[k] - d0[k]) * t for k in d0}

def fairing(name):
    bm = bmesh.new()
    rings = []   # (outline dict, z, material)
    shoulder = 0.06
    # outer wall: straight slope, then a rounded shoulder into the flat rim
    for t in (0.0, 0.5, 1.0):
        d = _lerp(OUTER_BASE, OUTER_TOP, t * 0.88)
        rings.append((d, FAIR_Z0 + (FAIR_TOP - shoulder - FAIR_Z0) * t, 0))
    for i in range(1, 4):
        th = (math.pi / 2) * i / 3
        d = _lerp(_lerp(OUTER_BASE, OUTER_TOP, 0.88), OUTER_TOP, math.sin(th))
        rings.append((d, FAIR_TOP - shoulder + shoulder * math.sin(th), 0))
    # flat rim, then the inner wall of the well down to its floor
    rings.append((_lerp(OUTER_TOP, INNER_TOP, 0.5), FAIR_TOP, 0))
    rings.append((INNER_TOP, FAIR_TOP, 0))
    rings.append((INNER_TOP, FAIR_TOP - 0.02, 1))
    floor_d = _lerp(INNER_TOP, dict(a=2.10, b=0.50, le=2.10 - BOX_X), 1.0)
    rings.append((floor_d, Z_ROOF + 0.06, 1))
    loops = [[bm.verts.new((x, y, z)) for x, y in _ol(d)] for d, z, _ in rings]
    n = len(loops[0])
    for k in range(len(loops) - 1):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((loops[k][i], loops[k][j], loops[k + 1][j], loops[k + 1][i]))
            f.material_index = rings[k + 1][2]
            f.smooth = rings[k + 1][2] == 0
    fl = bm.faces.new(loops[-1]); fl.material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, ['grey', 'greydark'])
    for poly, f in zip(ob.data.polygons, range(len(ob.data.polygons))):
        pass
    return ob

fairing('RoofFairing')
# centre box: vertical sides, top flush with the fairing's top edge
# lid between the two wells only: it stays inside the fairing's flat rim, so the fairing's own smooth sloped wall
# forms the sides all the way round (no seam where the round ends meet the straight middle)
box('RoofBox', -BOX_X, BOX_X, -0.60, 0.60, Z_ROOF - 0.05, FAIR_TOP - 0.002, 'grey')
box('RoofBoxPlate', -0.65, 0.65, -0.56, 0.56, FAIR_TOP, FAIR_TOP + 0.012, 'grey', 0.005)
box('RoofBoxCover', -0.41, 0.41, -0.40, 0.40, FAIR_TOP + 0.012, FAIR_TOP + 0.045, 'grey', 0.008)
# equipment inside the wells (as seen in the drawing's left well)
for e in (-1, 1):
    box('WellEquip', e * 2.05, e * 1.75, 0.18, 0.48, Z_ROOF + 0.06, Z_ROOF + 0.30, 'grey', 0.01)
    box('WellEquip', e * 2.15, e * 1.65, -0.20, 0.12, Z_ROOF + 0.06, Z_ROOF + 0.25, 'grey', 0.01)
    box('WellEquip', e * 2.00, e * 1.70, -0.45, -0.26, Z_ROOF + 0.06, Z_ROOF + 0.22, 'grey', 0.01)

# ---------- pantograph (single arm, raised to TF2 wire height) ----------
px = L['pantograph_x'] * mm
base_z = Z_ROOF
def strut(name, p0, p1, r, m='metal', seg=10):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    ob = cyl(name, (0, 0, 0), r, d.length, 'Z', m, seg)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    ob.location = (p0 + p1) / 2
    return ob
def path(name, pts, r, m='metal', seg=10):
    for a_, b_ in zip(pts, pts[1:]):
        strut(name, a_, b_, r, m, seg)
    for p in pts[1:-1]:
        cyl(name + 'Joint', p, r * 1.05, r * 2.1, 'Y', m, seg)
def sweep_tube(name, pts, r, m='metal', seg=10):
    """One smooth tube along a polyline (no joint caps between segments)."""
    pts = [Vector(p) for p in pts]
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))
        n1 = t.cross(u).normalized(); n2 = t.cross(n1)
        rings.append([bm.verts.new(p + r * (math.cos(2 * math.pi * k / seg) * n1 + math.sin(2 * math.pi * k / seg) * n2)) for k in range(seg)])
    for ra, rb in zip(rings, rings[1:]):
        for k in range(seg):
            bm.faces.new((ra[k], ra[(k + 1) % seg], rb[(k + 1) % seg], rb[k]))
    bm.faces.new(rings[0]); bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, [m])
    for poly in ob.data.polygons:
        poly.use_smooth = len(poly.vertices) == 4
    return ob
# insulators: four stacks of discs on short pedestals
INS_X, INS_Y = 0.42, 0.40
frame_z0 = base_z + 0.20
for ix in (-1, 1):
    for iy in (-1, 1):
        x, y = px + ix * INS_X, iy * INS_Y
        cyl('PantoInsPed', (x, y, base_z + 0.01), 0.05, 0.10, 'Z', 'metal', 12)
        cyl('PantoInsCore', (x, y, base_z + 0.115), 0.032, 0.17, 'Z', 'white', 12)
        for k in range(3):
            cyl('PantoInsShed', (x, y, base_z + 0.07 + k * 0.045), 0.062, 0.012, 'Z', 'white', 16)
        cyl('PantoInsCap', (x, y, frame_z0 - 0.01), 0.04, 0.02, 'Z', 'metal', 12)
# base frame: two side rails and two cross members (square tube)
for iy in (-1, 1):
    box('PantoFrame', px - INS_X - 0.08, px + INS_X + 0.08, iy * INS_Y - 0.035, iy * INS_Y + 0.035, frame_z0, frame_z0 + 0.07, 'metal', 0.006)
for ix in (-1, 1):
    box('PantoFrame', px + ix * INS_X - 0.035, px + ix * INS_X + 0.035, -INS_Y, INS_Y, frame_z0 + 0.005, frame_z0 + 0.065, 'metal', 0.006)
ftop = frame_z0 + 0.07
# main pivot shaft with bearing blocks, drive/spring box and damper
PIV_X = px - 0.30
piv = (PIV_X, 0, ftop + 0.07)
cyl('PantoShaft', piv, 0.035, 2 * INS_Y, 'Y', 'metal', 14)
for iy in (-1, 1):
    box('PantoBearing', PIV_X - 0.06, PIV_X + 0.06, iy * INS_Y - 0.04, iy * INS_Y + 0.04, ftop, ftop + 0.10, 'metal', 0.008)
box('PantoDrive', px + 0.05, px + 0.40, -0.22, 0.22, ftop, ftop + 0.14, 'under', 0.015)
for iy in (-1, 1):
    strut('PantoSpring', (px + 0.30, iy * 0.17, ftop + 0.07), (PIV_X + 0.05, iy * 0.17, ftop + 0.12), 0.028, 'metal', 10)
strut('PantoDamper', (px + 0.36, 0, ftop + 0.10), (PIV_X + 0.10, 0, ftop + 0.20), 0.022, 'under', 10)
# arms: lower arm rises toward the car centre to the knee, upper arm comes back over the base
HEAD_TOP = 4.81                      # TF2 vanilla trams reach ~4.81 m
HEAD_X = px - 0.05
knee = Vector((px + 0.88, 0, 3.98))
head_c = Vector((HEAD_X, 0, HEAD_TOP - 0.075))
# lower arm: one straight tube from the pivot shaft to the knee
strut('PantoLowerArm', piv, knee, 0.045, 'metal', 14)
cyl('PantoKnee', knee, 0.05, 0.16, 'Y', 'metal', 14)
# guide rod beside the lower arm (lifts the upper arm)
strut('PantoGuideRod', (px + 0.05, 0.10, piv[2] - 0.02), (knee.x - 0.08, 0.07, knee.z - 0.06), 0.012)
# upper arm: one straight tube from the knee up to the head, plus a thin guide rod
strut('PantoUpperArm', knee, (head_c.x, 0, head_c.z - 0.045), 0.032, 'metal', 14)
strut('PantoUpperRod', (knee.x - 0.06, 0.07, knee.z - 0.03), (head_c.x + 0.04, 0.05, head_c.z - 0.07), 0.01)
# head: cross tube, two collector strips with carbon tops, bent horns at both ends
cyl('PantoHeadTube', (head_c.x, 0, head_c.z - 0.045), 0.025, 0.62, 'Y', 'metal', 12)
for iy in (-1, 1):
    strut('PantoHeadLink', (head_c.x, iy * 0.26, head_c.z - 0.045), (head_c.x, iy * 0.30, head_c.z - 0.005), 0.014)
STRIP_HW, STRIP_DX = 0.62, 0.11
for sx_ in (-1, 1):
    xs = head_c.x + sx_ * STRIP_DX
    box('PantoStrip', xs - 0.025, xs + 0.025, -STRIP_HW, STRIP_HW, head_c.z - 0.02, head_c.z + 0.035, 'metal', 0.006)
    box('PantoCarbon', xs - 0.018, xs + 0.018, -STRIP_HW + 0.02, STRIP_HW - 0.02, head_c.z + 0.035, HEAD_TOP, 'under', 0.004)
    for iy in (-1, 1):
        y0 = iy * STRIP_HW
        hp = [(xs, y0, head_c.z + 0.008), (xs, iy * (STRIP_HW + 0.05), head_c.z + 0.008)]
        # front strip (+x): short horns; rear strip (-x, car end): long horns
        R_H, N_H, A_H = (0.10, 10, math.radians(75)) if sx_ > 0 else (0.21, 14, math.radians(85))
        cy_, cz_ = STRIP_HW + 0.05, head_c.z + 0.008 - R_H
        for k in range(1, N_H + 1):
            t = A_H * k / N_H
            hp.append((xs, iy * (cy_ + R_H * math.sin(t)), cz_ + R_H * math.cos(t)))
        sweep_tube('PantoHorn', hp, 0.013)
for iy in (-1, 1):
    box('PantoHeadBeam', head_c.x - STRIP_DX - 0.02, head_c.x + STRIP_DX + 0.02, iy * 0.30 - 0.02, iy * 0.30 + 0.02, head_c.z - 0.025, head_c.z - 0.0, 'metal', 0.004)

# crew steps and spoiler brackets: on each side two grey K brackets hang from the body bottom down to the
# spoiler tip (which runs under the crew door), and the step tread sits between them
STEP_Z = 0.47
SP_Z0, SP_T, SP_HW, SP_FLAT, SP_LIFT = 0.18, 0.03, 0.90 * B, 0.72, 0.0     # same as front_skirt()
def spoiler_top(u):
    dz = SP_LIFT * (max(u - SP_FLAT, 0.0) / (SP_HW - SP_FLAT)) ** 1.5 if u > SP_FLAT else 0.0
    return SP_Z0 + SP_T + dz
def spoiler_band(x):
    """(y_in, y_out) of the spoiler under position x (x > 0), from the same plan as front_skirt()."""
    ys = [SP_HW * i / 200 for i in range(201)]
    inside = [y for y in ys if spoiler_xb(y, x_at_half_width(y) + 0.10) <= x <= x_at_half_width(y) + 0.10]
    return (min(inside), max(inside)) if inside else (SP_HW - 0.02, SP_HW)
BR_X = (6.18, 6.58)
def tri_plate(name, pts_yz, x_a, x_b, P, m='grey'):
    """Thin triangular plate in the cross-section (y-z) plane, between x_a and x_b."""
    bm = bmesh.new()
    vs = [[bm.verts.new((*P(xx, y), z)) for y, z in pts_yz] for xx in (x_a, x_b)]
    bm.faces.new(vs[0]); bm.faces.new(vs[1][::-1])
    for k in range(3):
        j = (k + 1) % 3
        bm.faces.new((vs[0][k], vs[1][k], vs[1][j], vs[0][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm, [m])
def square_strut(name, p0, p1, w, m='grey'):
    """Square tube between two points lying in a cross-section plane (faces aligned with the car's x axis)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    a = Vector((1, 0, 0))
    b = d.cross(a).normalized()
    bm = bmesh.new()
    rings = [[bm.verts.new(p + a * sa * (w - 0.006) / 2 + b * sb * w / 2) for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for p in (p0, p1)]   # a hair thinner than the post: no coplanar faces
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[1])
    for k in range(4):
        j = (k + 1) % 4
        bm.faces.new((rings[0][k], rings[0][j], rings[1][j], rings[1][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm, [m])
def square_strut_cut(name, p0, p1, w, cut0, cut1, m='grey'):
    """Square tube along p0->p1 whose two ends are cut by planes cut0/cut1 = (point, normal), so the top can sit
    flat on the body bottom and the lower end can stop inside the vertical post."""
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    a = Vector((1, 0, 0))
    b = d.cross(a).normalized()
    offs = [a * sa * (w - 0.006) / 2 + b * sb * w / 2 for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    def hit(o, cut):
        q, n = Vector(cut[0]), Vector(cut[1])
        t = (q - (p0 + o)).dot(n) / d.dot(n)
        return p0 + o + d * t
    bm = bmesh.new()
    rings = [[bm.verts.new(hit(o, cut)) for o in offs] for cut in (cut0, cut1)]
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[1])
    for k in range(4):
        j = (k + 1) % 4
        bm.faces.new((rings[0][k], rings[0][j], rings[1][j], rings[1][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm, [m])
POST_W = 0.05
# both brackets on one line along the car (seen from the front the rear one hides behind the front one):
# vertical posts 15 cm further in than the inner step edge at the front bracket, tilted posts from the body
# bottom near the side at the front bracket
Y_POST = half_width_at(BR_X[1]) - 0.18 + POST_W / 2 - 0.15
TILT_ANG = math.radians(30)                       # angle between the vertical and the tilted post
Y_TILT = Y_POST - POST_W / 2 + (Z_BOT - (STEP_Z - 0.10)) * math.tan(TILT_ANG)
STEP_Y0, STEP_Y1 = Y_POST + POST_W / 2, 1.03      # straight step, parallel to the tram side, from the posts outward
for end in (1, -1):
    for side in (1, -1):
        P = lambda x, y: (end * x, side * y)
        x0, x1 = BR_X
        for bx in BR_X:
            hw_b = half_width_at(bx)
            yp = Y_POST                                # vertical post (square tube) on the inner edge of the step
            yb0, yb1 = spoiler_band(bx)
            zf = spoiler_top(min(max(yp, yb0), yb1))
            px_, py_ = P(bx, yp)
            box('SpoilerBracket', px_ - POST_W / 2, px_ + POST_W / 2, py_ - POST_W / 2, py_ + POST_W / 2, zf, Z_BOT, 'grey')
            box('SpoilerBracketTop', px_ - 0.05, px_ + 0.05, py_ - 0.05, py_ + 0.05, Z_BOT - 0.012, Z_BOT, 'grey', 0.003)
            box('SpoilerBracketFoot', px_ - 0.05, px_ + 0.05, py_ - 0.05, py_ + 0.05, zf - 0.004, zf + 0.012, 'grey', 0.003)
            # tilted post (square tube): from the outer edge of the body bottom down to the vertical post,
            # meeting it below the step
            zj = STEP_Z - 0.10
            yt = Y_TILT
            # axis from the body bottom at the outer edge to the vertical post; top cut flat on the body bottom,
            # lower end cut on the post's centre plane so nothing sticks out of the post
            square_strut_cut('SpoilerBracketTilt', (*P(bx, yt), Z_BOT), (*P(bx, yp - POST_W / 2), zj), POST_W,
                             ((0, 0, Z_BOT + 0.002), (0, 0, 1)), ((0, side * yp, 0), (0, 1, 0)))
            # triangle between the step top and the tilted post, outward of where the post passes the step
            y_j = yp - POST_W / 2
            z_at = lambda y: zj + (Z_BOT - zj) * (y - y_j) / (yt - y_j)
            y_c = y_j + (STEP_Z - zj) / (Z_BOT - zj) * (yt - y_j)
            y_o = min(y_c + 0.10, yt - 0.005)
            d = 1 if bx == x0 else -1
            tri_plate('CrewStepGusset', [(y_c, STEP_Z), (y_o, STEP_Z), (y_o, z_at(y_o))], bx - 0.007, bx + 0.007, P)   # centred in the tilted post (no coplanar faces)
        # step tread between the two brackets: a straight plate along the car, from the posts outward
        xa_, xb_ = x0 - POST_W / 2 - 0.003, x1 + POST_W / 2 + 0.003
        def rect(ya, yb, xa=xa_, xb=xb_):
            pts = [P(xa, ya), P(xb, ya), P(xb, yb), P(xa, yb)]
            return pts if end * side > 0 else pts[::-1]
        prism_xy('CrewStep', rect(STEP_Y0, STEP_Y1), STEP_Z - 0.025, STEP_Z, 'grey')
        prism_xy('CrewStepLip', rect(STEP_Y1 - 0.02, STEP_Y1 + 0.002, xa_ + 0.003, xb_ - 0.003), STEP_Z - 0.06, STEP_Z - 0.001, 'grey')
        for k in range(5):                                  # anti-slip ribs along the step
            o = STEP_Y0 + 0.05 + k * 0.06
            prism_xy('CrewStepRib', rect(o - 0.008, o + 0.008, x0 + 0.03, x1 - 0.03), STEP_Z, STEP_Z + 0.006, 'metal')

# ---------- running gear ----------
bc = L['bogie_centre_x'] * mm
wb = L['bogie_wheelbase'] * mm
wr = L['wheel_diameter'] / 2 * mm
g = L['gauge'] * mm / 2 + 0.035
def prism_xz(name, prof, y0, y1, m, bevel=0.0):
    """Polygon in the XZ plane (list of (x, z)), extruded from y0 to y1."""
    bm = bmesh.new()
    a_ = [bm.verts.new((x, y0, z)) for x, z in prof]
    b_ = [bm.verts.new((x, y1, z)) for x, z in prof]
    n = len(prof)
    bm.faces.new(a_[::-1]); bm.faces.new(b_)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a_[i], a_[j], b_[j], b_[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect='EDGES')
    return new_obj(name, bm, [m])
def coil(name, loc, rc, h, turns, rw, m='bogie'):
    n = int(turns * 14)
    pts = [(loc[0] + rc * math.cos(2 * math.pi * turns * k / n), loc[1] + rc * math.sin(2 * math.pi * turns * k / n), loc[2] + h * k / n) for k in range(n + 1)]
    sweep_tube(name, pts, rw, m, 6)
def wheel(loc):
    x, y, z = loc
    s = 1 if y > 0 else -1
    cyl('WheelTread', (x, y, z), wr, 0.10, 'Y', 'metal', 32)
    cyl('WheelFlange', (x, y - s * 0.06, z), wr + 0.025, 0.02, 'Y', 'metal', 32)
    cyl('WheelDisc', (x, y + s * 0.03, z), wr - 0.06, 0.08, 'Y', 'bogie', 24)
    cyl('WheelHub', (x, y + s * 0.06, z), 0.10, 0.06, 'Y', 'bogie', 16)
for e in (1, -1):
    c = e * bc
    for wx in (c - wb / 2, c + wb / 2):
        for sgn in (1, -1):
            wheel((wx, sgn * g, wr))
        cyl('Axle', (wx, 0, wr), 0.065, 2 * g, 'Y', 'under', 12)
        # motor and gearbox hung on each axle
        box('Motor', wx + (0.18 if wx > c else -0.48), wx + (0.48 if wx > c else -0.18), -0.42, 0.30, wr - 0.20, wr + 0.17, 'under', 0.03)
        cyl('Gearbox', (wx, 0.45, wr), 0.20, 0.14, 'Y', 'under', 20)
        sx = 1 if wx > c else -1          # outer side of this wheel
        for sgn in (1, -1):
            # axle-box guide: grey trapezoid plate on the frame, with a foot and the round axle cover
            ya, yb = sorted((sgn * (g + 0.23), sgn * (g + 0.28)))
            prism_xz('AxleGuide', [(wx - 0.24, wr - 0.16), (wx + 0.24, wr - 0.16), (wx + 0.09, wr + 0.21), (wx - 0.09, wr + 0.21)], ya, yb, 'bogie', 0.008)
            fa, fb = sorted((sgn * (g + 0.21), sgn * (g + 0.31)))
            box('AxleGuideFoot', wx - 0.28, wx + 0.28, fa, fb, wr - 0.20, wr - 0.15, 'bogie', 0.008)
            box('AxleGuideRib', wx - 0.015, wx + 0.015, *sorted((sgn * (g + 0.28), sgn * (g + 0.31))), wr + 0.08, wr + 0.21, 'bogie')
            cyl('AxleCover', (wx, sgn * (g + 0.30), wr), 0.075, 0.05, 'Y', 'bogie', 20)
            for k in range(6):
                a = 2 * math.pi * k / 6
                cyl('AxleBolt', (wx + 0.05 * math.cos(a), sgn * (g + 0.33), wr + 0.05 * math.sin(a)), 0.009, 0.015, 'Y', 'metal', 6)
            # brake shoe on the outer side of the wheel: curved shoe on the tread and a tall hanger
            Rs = wr + 0.035
            sweep_tube('BrakeShoe', [(wx + sx * Rs * math.cos(math.radians(a)), sgn * g, wr + Rs * math.sin(math.radians(a))) for a in range(-30, 31, 6)], 0.032, 'under', 4)
            # hanger runs just outside the wheel face (clear of the tread) down to the back of the shoe
            yh = sgn * (g + 0.075)
            strut('BrakeHanger', (wx + sx * 0.31, yh, wr + 0.24), (wx + sx * (wr + 0.07), yh, wr), 0.018, 'bogie', 8)
            box('BrakeShoeLink', wx + sx * (wr + 0.055) - 0.02, wx + sx * (wr + 0.055) + 0.02, *sorted((sgn * g, yh)), wr - 0.025, wr + 0.025, 'bogie')
            cyl('BrakeCyl', (wx + sx * 0.22, sgn * (g - 0.05), wr + 0.21), 0.05, 0.16, 'X', 'under', 12)
    for sgn in (1, -1):
        y0, y1 = sorted((sgn * (g + 0.11), sgn * (g + 0.23)))
        # side frame: a dark plate over the wheel tops with rounded ends and a low "U" between the wheels
        zt, R, L0, hw_ = wr + 0.24, 0.16, wb / 2 + wr - 0.02, wb / 2
        right = [(L0 - R + R * math.sin(math.radians(t)), zt - R + R * math.cos(math.radians(t))) for t in range(0, 91, 15)]
        right += [(L0, wr - 0.02), (hw_ - 0.24, wr - 0.02), (hw_ - 0.30, wr - 0.08), (hw_ - 0.34, wr - 0.15),
                  (hw_ - 0.40, wr - 0.19), (hw_ - 0.48, wr - 0.20)]
        prof = right + [(-x, z) for x, z in reversed(right)]
        prism_xz('BogieFrame', [(c + x, z) for x, z in prof], y0, y1, 'under', 0.01)
        yd = sgn * (g + 0.27)
        # horizontal damper between the axle guides
        cyl('DamperBody', (c - 0.12, yd, wr + 0.05), 0.045, 0.34, 'X', 'bogie', 14)
        cyl('DamperRod', (c + 0.12, yd, wr + 0.05), 0.018, 0.30, 'X', 'metal', 10)
        for ex in (c - 0.42, c + 0.27):
            cyl('DamperEye', (ex, yd, wr + 0.05), 0.045, 0.07, 'Y', 'bogie', 14)
        # vertical damper / traction link in the middle of the U
        cyl('VDamperBody', (c + 0.33, yd, wr - 0.02), 0.04, 0.24, 'Z', 'bogie', 14)
        cyl('VDamperRod', (c + 0.33, yd, wr + 0.16), 0.016, 0.14, 'Z', 'metal', 10)
        for ez in (wr - 0.15, wr + 0.22):
            cyl('VDamperEye', (c + 0.33, yd, ez), 0.035, 0.06, 'Y', 'bogie', 12)
    # transoms between the two side frames and the bolster
    for tx in (-0.30, 0.30):
        box('Transom', c + tx - 0.07, c + tx + 0.07, -g - 0.12, g + 0.12, wr + 0.06, wr + 0.20, 'bogie', 0.01)
    box('Bolster', c - 0.22, c + 0.22, -g - 0.12, g + 0.12, wr + 0.20, wr + 0.27, 'bogie', 0.01)

# ---------- underfloor equipment (between the bogies, per the three-view) ----------
UB_Z0 = wr - 0.20                  # all underfloor boxes end level with the bottom of the bogie axle-box guides (feet)
def ubox(x0, x1, y0, y1, depth, m='under', ribs=0):
    depth = Z_BOT - UB_Z0              # (the drawn depths are kept in the calls for reference only)
    z0 = UB_Z0
    box('UnderBox', x0, x1, y0, y1, z0, Z_BOT, m, 0.012)
    # hanger brackets at both ends
    for xx in (x0 + 0.04, x1 - 0.04):
        for yy in (y0, y1):
            box('UnderHanger', xx - 0.025, xx + 0.025, yy - 0.02, yy + 0.02, Z_BOT - 0.07, Z_BOT, 'bogie')
    # vertical stiffening ribs on the outer face
    for side_y in ((y0, -1), (y1, 1)):
        yy, s = side_y
        if abs(yy) < 0.6:
            continue
        for k in range(ribs):
            xx = x0 + (x1 - x0) * (k + 1) / (ribs + 1)
            box('UnderRib', xx - 0.012, xx + 0.012, yy - 0.012 if s > 0 else yy - 0.012, yy + 0.012, z0 + 0.02, Z_BOT - 0.01, m)
        # lid seam and latch handles
        box('UnderSeam', x0 + 0.03, x1 - 0.03, yy + s * 0.004 - 0.004, yy + s * 0.004 + 0.004, z0 + depth * 0.55, z0 + depth * 0.55 + 0.012, 'black')
        for xx in (x0 + 0.12, x1 - 0.12):
            box('UnderLatch', xx - 0.03, xx + 0.03, yy + s * 0.008 - 0.008, yy + s * 0.008 + 0.008, z0 + depth * 0.3, z0 + depth * 0.3 + 0.03, 'metal')
SIDE_Y = 1.05
for s in (-1, 1):
    yy = sorted((s * 0.30, s * SIDE_Y))
    # outer row (seen from the side), sizes taken from the three-view; bottoms ~0.10 m above the rail
    ubox(-2.55, -1.85, yy[0], yy[1], 0.54, ribs=1)
    ubox(-1.75, -0.65, yy[0], yy[1], 0.56, 'greydark', ribs=3)
    ubox(-0.58, -0.05, yy[0], yy[1], 0.50, ribs=1)
    ubox(0.00, 0.62, sorted((s * 0.30, s * 0.90))[0], sorted((s * 0.30, s * 0.90))[1], 0.40, ribs=0)
    cyl('Blower', (0.32, s * 0.93, Z_BOT - 0.24), 0.17, 0.10, 'Y', 'greydark', 28)
    cyl('BlowerGrille', (0.32, s * 0.985, Z_BOT - 0.24), 0.13, 0.012, 'Y', 'black', 28)
    ubox(0.68, 0.95, yy[0], yy[1], 0.42, ribs=0)
    ubox(1.00, 1.45, yy[0], yy[1], 0.56, 'greydark', ribs=1)
    ubox(1.50, 2.45, yy[0], yy[1], 0.56, ribs=2)
# centre line: air reservoirs and cable conduits
for ty in (-0.18, 0.18):
    cyl('AirTank', (-1.0 if ty < 0 else 1.0, ty, Z_BOT - 0.17), 0.13, 1.6, 'X', 'greydark', 20)
    for tx in ((-1.6, -0.4) if ty < 0 else (0.4, 1.6)):
        box('TankStrap', tx - 0.02, tx + 0.02, ty - 0.14, ty + 0.14, Z_BOT - 0.31, Z_BOT, 'under')
for cy_ in (-0.32, 0.32):
    cyl('Conduit', (0, cy_, Z_BOT - 0.05), 0.025, 6.2, 'X', 'under', 8)
box('Underframe', -A + 1.0, A - 1.0, -1.1, 1.1, Z_BOT - 0.08, Z_BOT, 'under')
# side sills: dark channel just under the white body bottom
for s in (-1, 1):
    y0, y1 = sorted((s * 1.08, s * 1.13))
    box('SideSill', -A + 1.2, A - 1.2, y0, y1, Z_BOT - 0.10, Z_BOT, 'under')

# ---------- couplers (after the photos): tight-lock head tucked under the black front, its face about flush
# with the body end; a striped buffer pad below it, draw bar and mounting bracket behind, an air hose
CPL_FACE = A + 0.16                                         # 15 cm ahead of the body end, so two cars can couple
def xbox(name, xa, xb, y0, y1, z0, z1, m, bevel=0.0):
    return box(name, min(xa, xb), max(xa, xb), y0, y1, z0, z1, m, bevel)
for e in (1, -1):
    X = lambda d: e * (CPL_FACE - d)                         # d = distance back from the coupler face
    xbox('CouplerMount', X(0.62), X(0.40), -0.20, 0.20, 0.56, Z_BOT + 0.01, 'under', 0.01)
    xbox('CouplerDrawBar', X(0.55), X(0.16), -0.06, 0.06, 0.46, 0.56, 'under', 0.01)
    xbox('CouplerHousing', X(0.32), X(0.16), -0.13, 0.13, 0.42, 0.60, 'bogie', 0.01)
    xbox('CouplerHead', X(0.16), X(0.006), -0.17, 0.17, 0.38, 0.62, 'under', 0.012)
    xbox('CouplerFace', X(0.008), X(0.0), -0.165, 0.165, 0.385, 0.615, 'greydark')
    # guide cone on one side, socket on the other (point-symmetric, so two cars mate), four air ports
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.045, radius2=0.004, depth=0.07)
    from mathutils import Euler, Matrix
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Euler((0, 0, math.pi / 4)).to_matrix())
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Euler((0, e * math.pi / 2, 0)).to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((e * (CPL_FACE + 0.035), e * 0.075, 0.50)))
    new_obj('CouplerCone', bm, ['metal'])
    xbox('CouplerSocket', X(0.05), X(-0.001), -e * 0.075 - 0.045, -e * 0.075 + 0.045, 0.455, 0.545, 'black')
    for yy in (-0.12, 0.12):
        for zz in (0.42, 0.58):
            cyl('CouplerPort', (X(-0.002), yy, zz), 0.016, 0.008, 'X', 'black', 12)
    # buffer pad: dark block with three purple stripes on its face
    xbox('CouplerPad', X(0.14), X(-0.02), -0.17, 0.17, 0.28, 0.37, 'black', 0.008)
    for k in range(3):
        zz = 0.295 + k * 0.027
        xbox('CouplerPadStripe', X(-0.02), X(-0.024), -0.155, 0.155, zz, zz + 0.012, 'purple')
    xbox('CouplerPadArm', X(0.30), X(0.14), -0.05, 0.05, 0.30, 0.42, 'bogie', 0.008)
    # air hose from the side of the head back under the body
    sweep_tube('CouplerHose', [(X(0.10), -e * 0.18, 0.44), (X(0.18), -e * 0.24, 0.40), (X(0.32), -e * 0.28, 0.42), (X(0.50), -e * 0.28, 0.52), (X(0.62), -e * 0.26, 0.60)], 0.022, 'black', 10)

# ---------- windshield wiper (after the front photos): one wiper per end, pivot on the black band just
# below the windscreen a little off centre, parked diagonally up toward the outer edge of the glass on the
# driver's left, arm and blade side by side, following the curve of the glass
def nose_frame(y, end):
    x0 = x_at_half_width(y, end)
    xa, xb = x_at_half_width(y - 0.005, end), x_at_half_width(y + 0.005, end)
    tx, ty = xb - xa, 0.01
    ln = math.hypot(tx, ty)
    nx, ny = ty / ln, -tx / ln
    if nx * end < 0:
        nx, ny = -nx, -ny
    return x0, nx, ny

def surf_strip(name, end, p0, p1, w, off0, off1, m, n=24):
    """Flat bar from p0 to p1 (y, z on the nose), w wide, between offsets off0..off1 from the nose surface."""
    dy, dz = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dy, dz); dy, dz = dy / ln, dz / ln
    py, pz = -dz, dy
    bm = bmesh.new(); rings = []
    for i in range(n + 1):
        t = i / n
        yc, zc = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
        ring = []
        for (sw, so) in ((-1, off0), (1, off0), (1, off1), (-1, off1)):
            yy, zz = yc + sw * w / 2 * py, zc + sw * w / 2 * pz
            x0, nx, ny = nose_frame(yy, end)
            ring.append(bm.verts.new((x0 + nx * so, yy + ny * so, zz)))
        rings.append(ring)
    for ra, rb in zip(rings, rings[1:]):
        for k in range(4):
            bm.faces.new((ra[k], ra[(k + 1) % 4], rb[(k + 1) % 4], rb[k]))
    bm.faces.new(rings[0]); bm.faces.new(rings[-1][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm, [m])

WIPER_GLASS = -RECESS + 0.008                     # windscreen glass plane (offset from the nose surface)
for e in (1, -1):
    piv = (-0.13 * e, 1.555)                      # on the black band between the glass and the silver bar
    tip = (-0.49 * e, 1.93)
    # pivot boss and spindle cap
    x0, nx, ny = nose_frame(piv[0], e)
    for (r_, o0, o1, nm) in ((0.030, -RECESS + 0.001, -RECESS + 0.022, 'WiperBoss'), (0.016, -RECESS + 0.022, WIPER_GLASS + 0.036, 'WiperCap')):
        oc = (o0 + o1) / 2
        ob = cyl(nm, (x0 + nx * oc, piv[0] + ny * oc, piv[1]), r_, o1 - o0, 'X', 'black', 24)
    # arm: from the spindle to the tip, standing off the glass
    surf_strip('WiperArm', e, piv, tip, 0.022, WIPER_GLASS + 0.018, WIPER_GLASS + 0.030, 'black')
    # blade: vertical rubber strip on the glass, centred on the arm tip (half above, half below), held by a clip
    BL = 0.50
    surf_strip('WiperBlade', e, (tip[0], tip[1] - BL / 2), (tip[0], tip[1] + BL / 2), 0.012, WIPER_GLASS + 0.001, WIPER_GLASS + 0.012, 'black', n=8)
    surf_strip('WiperClip', e, (tip[0], tip[1] - 0.03), (tip[0], tip[1] + 0.03), 0.026, WIPER_GLASS + 0.006, WIPER_GLASS + 0.030, 'black', n=4)

# ---------- interior (after the Mobo 1 saloon rendering): longitudinal benches in bays between
# pill-shaped partitions, wood floor, dark lower walls, curved ceiling with a dark centre channel and
# light strips, hand straps on two rails, standing counters by the doors, cab partitions with a purple door
BIN = B - WALL_T                       # inner face of the side wall (straight part)
FL = FLOOR

def ybox(name, x0, x1, ya, yb, z0, z1, m, bevel=0.0):
    return box(name, x0, x1, min(ya, yb), max(ya, yb), z0, z1, m, bevel)

def prism_yz(name, prof, x0, x1, m, bevel=0.0):
    """Polygon in the YZ plane (list of (y, z)), extruded from x0 to x1."""
    bm = bmesh.new()
    a_ = [bm.verts.new((x0, y, z)) for y, z in prof]
    b_ = [bm.verts.new((x1, y, z)) for y, z in prof]
    n = len(prof)
    bm.faces.new(a_[::-1]); bm.faces.new(b_)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a_[i], a_[j], b_[j], b_[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=2, affect='EDGES')
    return new_obj(name, bm, [m])

def stadium(yc, w, z0, z1, n=14):
    r = w / 2
    pts = []
    for i in range(n + 1):                                   # top half circle
        t = math.pi * i / n
        pts.append((yc + r * math.cos(t), z1 - r + r * math.sin(t)))
    for i in range(n + 1):                                   # bottom half circle
        t = math.pi + math.pi * i / n
        pts.append((yc + r * math.cos(t), z0 + r + r * math.sin(t)))
    return pts

def torus_x(name, c, R, r, m, seg=16, rs=6):
    """Ring standing in the YZ plane (hand strap ring)."""
    bm = bmesh.new()
    rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        cy, cz = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((c[0] + r * math.sin(2 * math.pi * k / rs),
                                    c[1] + (R + r * math.cos(2 * math.pi * k / rs)) * cy,
                                    c[2] + (R + r * math.cos(2 * math.pi * k / rs)) * cz)) for k in range(rs)])
    for i in range(seg):
        ra, rb = rings[i], rings[(i + 1) % seg]
        for k in range(rs):
            bm.faces.new((ra[k], ra[(k + 1) % rs], rb[(k + 1) % rs], rb[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_obj(name, bm, [m])
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob

# floor
prism_xy('Floor', saloon_plan(WALL_T - 0.002), FL - 0.02, FL, 'floor')

# ceiling liner: coves from the window tops up to a flat ceiling, scaled in y where the body narrows
CEIL = [(1.160, 2.62), (1.145, 2.74), (1.115, 2.83), (1.065, 2.905), (0.99, 2.965), (0.88, 3.025), (0.74, 3.07), (0.56, 3.095), (0.36, 3.10)]
def ceiling_liner():
    bm = bmesh.new()
    xs = [-SALOON_X + 2 * SALOON_X * i / 120 for i in range(121)]
    prof = [(y, z) for y, z in CEIL] + [(-y, z) for y, z in reversed(CEIL)]
    rows = []
    for x in xs:
        k = half_width_at(x) / B
        rows.append([bm.verts.new((x, y * k, z)) for y, z in prof])
    for ra, rb in zip(rows, rows[1:]):
        for i in range(len(prof) - 1):
            if prof[i][0] > 0 and prof[i + 1][0] < 0:
                continue                                     # leave the centre channel open
            bm.faces.new((ra[i], ra[i + 1], rb[i + 1], rb[i]))
    ob = new_obj('Ceiling', bm, ['ceiling'])
    for p in ob.data.polygons:
        p.use_smooth = True
ceiling_liner()
# arch outlines on the wood coves, one over each window and door (drawn as thin dark lines on the liner)
_CL = [0.0]
for (ya, za), (yb, zb) in zip(CEIL, CEIL[1:]):
    _CL.append(_CL[-1] + math.dist((ya, za), (yb, zb)))
def cove_pt(h):
    """Point on the cove profile at arc length h from the window top, and the inward unit normal."""
    for i in range(1, len(_CL)):
        if _CL[i] >= h or i == len(_CL) - 1:
            t = (h - _CL[i - 1]) / (_CL[i] - _CL[i - 1])
            (ya, za), (yb, zb) = CEIL[i - 1], CEIL[i]
            ty, tz = yb - ya, zb - za
            ln = math.hypot(ty, tz)
            return ya + ty * t, za + tz * t, -tz / ln, ty / ln
def cove_arch(xc, R, side, hl=0.12, h0=0.02, n=40):
    pts = []
    legs = [(xc - R, h0), (xc - R, hl)]
    arc = [(xc - R * math.cos(math.pi * i / n), hl + R * math.sin(math.pi * i / n)) for i in range(1, n)]
    for x, h in legs + arc + [(xc + R, hl), (xc + R, h0)]:
        y, z, ny, nz = cove_pt(h)
        k = half_width_at(x) / B
        pts.append((x, side * (y * k + 0.006 * ny), z + 0.006 * nz))
    sweep_tube('CeilArch', pts, 0.011, 'archline', 8)
for side in (1, -1):
    # straight lines across the cove, from the window top to the ceiling centre, at the window piers and door edges
    for xl in (0.92, 2.75, 3.875, 4.28, 5.31):
        for xx in (xl, -xl):
            pts = []
            for i in range(25):
                h = 0.02 + (_CL[-1] - 0.03) * i / 24
                y, z, ny, nz = cove_pt(h)
                k = half_width_at(xx) / B
                pts.append((xx, side * (y * k + 0.006 * ny), z + 0.006 * nz))
            sweep_tube('CeilLine', pts, 0.011, 'archline', 8)
box('CeilChannel', -SALOON_X, SALOON_X, -0.36, 0.36, 3.105, 3.115, 'walldark')
for sy in (1, -1):
    ybox('CeilLight', -SALOON_X + 0.15, SALOON_X - 0.15, sy * 0.30, sy * 0.355, 3.090, 3.100, 'lightstrip')
    ybox('CeilLightTrim', -SALOON_X + 0.15, SALOON_X - 0.15, sy * 0.355, sy * 0.37, 3.085, 3.103, 'walldark')

d0, d1 = [v * mm for v in L['passenger_door_x']]
BAYS = [(-2.75, -0.92), (-0.92, 0.92), (0.92, 2.75)]    # seat bays between the window piers
PILL_T = 0.06
for side in (1, -1):
    Y = lambda off: side * (BIN - off)
    # dark lower wall between the doors and between door and cab partition
    for xa, xb in ((-d0 + 0.02, d0 - 0.02), (d1 + 0.02, SALOON_X), (-SALOON_X, -d1 - 0.02)):
        patch('LowerWall', s_side(xb, side), s_side(xa, side), FL, wz0 - 0.03, 'walldark', -(WALL_T + 0.004))
        patch('WallRail', s_side(xb, side), s_side(xa, side), wz0 - 0.035, wz0 - 0.005, 'black', -(WALL_T + 0.010))
    # benches: one continuous bench per side between the two big separators, twelve seats in three groups of
    # four; small separators between the groups pass down through the bench and the cushions fit around them
    BX0, BX1 = BAYS[0][0] + PILL_T / 2 + 0.005, BAYS[-1][1] - PILL_T / 2 - 0.005
    SEP_T, SEP_GAP = 0.04, 0.006
    ws = (BX1 - BX0 - 2 * (SEP_T + 2 * SEP_GAP)) / 12
    ybox('SeatPlinth', BX0 + 0.02, BX1 - 0.02, Y(0.0), Y(0.40), FL, FL + 0.33, 'walldark', 0.01)
    ybox('SeatKick', BX0 + 0.02, BX1 - 0.02, Y(0.40), Y(0.42), FL + 0.02, FL + 0.08, 'black')
    seps = []
    x = BX0
    for g in range(3):
        for k in range(4):
            sa, sb = x + 0.004, x + ws - 0.004
            ybox('SeatCushion', sa, sb, Y(0.05), Y(0.50), FL + 0.33, FL + 0.45, 'cushion', 0.045)
            # back: leaning cushion from the seat up to the window sill
            bm = bmesh.new()
            zb, zt = FL + 0.47, wz0 - 0.045
            yb_in, yt_in, th = 0.15, 0.07, 0.10
            corners = []
            for xx in (sa, sb):
                for zz, yin in ((zb, yb_in), (zt, yt_in)):
                    for o in (0.0, th):
                        corners.append((xx, Y(yin - o), zz))
            vs = [bm.verts.new(c) for c in corners]
            q = lambda a, b, c_, d: bm.faces.new((vs[a], vs[b], vs[c_], vs[d]))
            q(0, 1, 3, 2); q(4, 6, 7, 5); q(0, 4, 5, 1); q(2, 3, 7, 6); q(0, 2, 6, 4); q(1, 5, 7, 3)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.04, segments=3, affect='EDGES')
            ob = new_obj('SeatBack', bm, ['seatback'])
            for p in ob.data.polygons:
                p.use_smooth = True
            x += ws
        if g < 2:
            seps.append(x + SEP_GAP + SEP_T / 2)
            x += SEP_T + 2 * SEP_GAP
    for xp in seps:                                          # small separators: pill reaching the window sill
        yc, w = side * (BIN - 0.19), 0.15
        z0, z1 = FL + 0.22, wz0 - 0.03
        prism_yz('SmallSepFrame', stadium(yc, w, z0, z1), xp - SEP_T / 2, xp + SEP_T / 2, 'black', 0.006)
        prism_yz('SmallSepFabric', stadium(yc, w - 0.05, z0 + 0.025, z1 - 0.025), xp - SEP_T / 2 - 0.003, xp + SEP_T / 2 + 0.003, 'fabric')
    # big separators at both ends of the bench: up to the middle of the window
    for xp in (BAYS[0][0], BAYS[-1][1]):
        yc, w = side * (BIN - 0.30), 0.58
        z0, z1 = FL + 0.10, (wz0 + wz1) / 2
        prism_yz('PillFrame', stadium(yc, w, z0, z1), xp - PILL_T / 2, xp + PILL_T / 2, 'black', 0.008)
        prism_yz('PillFabric', stadium(yc, w - 0.09, z0 + 0.045, z1 - 0.045), xp - PILL_T / 2 - 0.004, xp + PILL_T / 2 + 0.004, 'fabric')
        ybox('PillFoot', xp - 0.04, xp + 0.04, Y(0.0), Y(0.40), FL, FL + 0.12, 'black')
        ybox('PillMount', xp - 0.025, xp + 0.025, Y(-0.004), Y(0.03), FL + 0.40, z1 - 0.30, 'black')
        # pictogram on both faces of the big separator (black bar, three ticks, two feet)
        zi = z1 - 0.42
        for fx in (xp - PILL_T / 2 - 0.006, xp + PILL_T / 2 + 0.004):
            ybox('PillIcon', fx, fx + 0.002, yc - 0.08, yc + 0.08, zi, zi + 0.018, 'black')
            for dy in (-0.065, 0.0, 0.065):
                ybox('PillIcon', fx, fx + 0.002, yc + dy - 0.009, yc + dy + 0.009, zi + 0.018, zi + 0.05, 'black')
            for dy in (-0.07, 0.07):
                ybox('PillIcon', fx, fx + 0.002, yc + dy - 0.009, yc + dy + 0.009, zi - 0.035, zi, 'black')
    # black grab bars: up from the floor at the bench front, bending over to the ceiling centre duct
    for xg in [BX0 + 0.25] + seps + [BX1 - 0.25]:
        yb_, yt_, zt_ = BIN - 0.55, 0.37, 3.10
        ry, rz = yb_ - yt_, 0.50                             # wide elliptic bend from about window top into the duct
        pts = [(xg, side * yb_, FL)]
        pts += [(xg, side * yb_, FL + 0.4 + (zt_ - rz - FL - 0.4) * i / 6) for i in range(7)]
        pts += [(xg, side * (yt_ + ry * math.cos(math.pi / 2 * i / 14)), zt_ - rz + rz * math.sin(math.pi / 2 * i / 14)) for i in range(1, 15)]
        sweep_tube('GrabArch', pts, 0.016, 'black', 10)
    # standing counters under the small windows by the doors
    for e in (1, -1):
        xa, xb = sorted((e * 2.95, e * 3.95))
        CT = wz0 - 0.05                                      # counter top ends below the window
        ybox('Counter', xa, xb, Y(0.0), Y(0.30), FL, CT - 0.035, 'walldark', 0.02)
        prism_xy('CounterTop', [(xa - 0.03, Y(-0.004)), (xb + 0.03, Y(-0.004)), (xb + 0.03, Y(0.36)), (xa - 0.03, Y(0.36))][::side], CT - 0.035, CT, 'wood', 0.008)
        # door jamb grab poles (black) on both sides of the door, with wall stand-offs
        for xg in (e * (d0 - 0.07), e * (d1 + 0.07)):
            cyl('DoorPole', (xg, Y(0.08), (FL + 0.10 + 2.55) / 2), 0.017, 2.55 - FL - 0.10, 'Z', 'black', 12)
            for zz in (FL + 0.10, 2.55):
                strut('DoorPoleArm', (xg, Y(0.08), zz), (xg, Y(-0.004), zz), 0.014, 'black', 8)
        # passenger information screen above the door
        xa, xb = sorted((e * (d0 + 0.20), e * (d1 - 0.20)))
        ybox('DoorScreenBox', xa, xb, Y(0.045), Y(0.085), 2.64, 2.80, 'black', 0.006)
        ybox('DoorScreen', xa + 0.03, xb - 0.03, Y(0.084), Y(0.088), 2.66, 2.78, 'screen')
    # hand strap rail along the aisle side of the benches, hung from the ceiling
    RY, RZ = side * 0.66, FL + 1.93
    strut('StrapRail', (-SALOON_X + 0.25, RY, RZ), (SALOON_X - 0.25, RY, RZ), 0.016, 'black', 10)
    for xh in (-5.6, -3.7, -1.85, 0.0, 1.85, 3.7, 5.6):
        strut('StrapRailHanger', (xh, RY, RZ), (xh, RY, 3.06), 0.012, 'black', 8)
    # straps: above each bench 3 purple (priority) + 9 black + 3 purple; 6 black, hung higher, in each
    # counter and door area
    def strap(xs_, m, band):
        ybox('StrapBand', xs_ - 0.012, xs_ + 0.012, RY - 0.004, RY + 0.004, RZ - band, RZ, 'black')
        torus_x('StrapRing', (xs_, RY, RZ - band - 0.068), 0.068, 0.011, m)
    for k in range(15):
        strap(-2.55 + 5.10 * k / 14, 'strap' if k < 3 or k > 11 else 'black', 0.25)
    for e in (1, -1):
        for k in range(6):
            strap(e * (3.05 + 2.75 * k / 5), 'black', 0.12)

# cab partitions: light panel with a purple section in the middle and windows into the cab
for e in (1, -1):
    hw = half_width_at(SALOON_X) - WALL_T
    xa, xb = sorted((e * (SALOON_X - 0.03), e * (SALOON_X - 0.002)))
    wz_a, wz_b, yi = FL + 1.95 / 2, FL + 1.95, hw - 0.10
    for (ya, yb, za, zb) in ((-hw + 0.002, hw - 0.002, FL, wz_a), (-hw + 0.002, hw - 0.002, wz_b, 2.80), (-0.48, 0.48, wz_a, wz_b),
                             (-hw + 0.002, -yi, wz_a, wz_b), (yi, hw - 0.002, wz_a, wz_b)):
        ybox('CabPartition', xa, xb, ya, yb, za, zb, 'wall')
    ybox('CabPartitionTop', xa, xb, -(hw - 0.03), hw - 0.03, 2.79, 2.87, 'wall')
    # cab: floor, driver's console under the windscreen with controller and brake handle, driver's seat
    prism_xy('CabFloor', cab_plan(WALL_T - 0.002, e), FL - 0.02, FL, 'walldark')
    cx_a, cx_b = sorted((e * 6.40, e * 6.78))
    prism_xz('CabConsole', [(e * 6.40, FL), (e * 6.78, FL), (e * 6.78, FL + 0.80), (e * 6.40, FL + 0.72)], -0.60, 0.60, 'walldark', 0.01)
    prism_xz('CabConsoleTop', [(e * 6.40, FL + 0.72), (e * 6.78, FL + 0.80), (e * 6.78, FL + 0.815), (e * 6.40, FL + 0.735)], -0.58, 0.58, 'black')
    for yy in (-0.28, 0.28):                                 # master controller (left) and brake handle (right)
        cyl('CabHandleBase', (e * 6.50, yy, FL + 0.77), 0.06, 0.06, 'Z', 'black', 16)
        strut('CabHandle', (e * 6.50, yy, FL + 0.80), (e * 6.50 - e * 0.10, yy, FL + 0.86), 0.012, 'chrome', 8)
        sphere('CabHandleKnob', (e * 6.50 - e * 0.10, yy, FL + 0.86), 0.022, 'black')
    for yy in (-0.10, 0.10):                                 # two gauges
        cyl('CabGauge', (e * 6.66, yy, FL + 0.81), 0.05, 0.012, 'Z', 'chrome', 20)
    cyl('CabSeatPost', (e * 6.24, 0.0, FL + 0.22), 0.04, 0.44, 'Z', 'chrome', 12)
    sx0, sx1 = sorted((e * 6.10, e * 6.38))
    ybox('CabSeat', sx0, sx1, -0.22, 0.22, FL + 0.44, FL + 0.52, 'black', 0.02)
    bx0, bx1 = sorted((e * 6.10, e * 6.15))
    ybox('CabSeatBack', bx0, bx1, -0.21, 0.21, FL + 0.52, FL + 0.95, 'black', 0.02)
    xa, xb = sorted((e * (SALOON_X - 0.045), e * (SALOON_X - 0.03)))
    ybox('CabPurple', xa, xb, -0.40, 0.40, FL, FL + 1.95, 'purple', 0.004)
    # windows into the crew cab on both sides of the purple section: top level with its top edge,
    # bottom halfway between the floor and that edge
    xf = e * (SALOON_X - 0.031)                              # saloon face of the partition
    for sy in (1, -1):
        ya, yb = sorted((sy * 0.48, sy * (hw - 0.10)))
        ybox('CabWin', xf - 0.002, xf + 0.002, ya, yb, wz_a, wz_b, 'glassclear')
        for (p0, p1, q0, q1) in ((ya - 0.03, yb + 0.03, wz_a - 0.03, wz_a), (ya - 0.03, yb + 0.03, wz_b, wz_b + 0.03),
                                 (ya - 0.03, ya, wz_a, wz_b), (yb, yb + 0.03, wz_a, wz_b)):
            ybox('CabWinFrame', xf - 0.008, xf + 0.008, p0, p1, q0, q1, 'black')
    ybox('CabScreenBox', xa - 0.01, xb, -0.45, 0.45, FL + 2.02, FL + 2.22, 'black', 0.006)
    ybox('CabScreen', xa - 0.013, xa - 0.009, -0.42, 0.42, FL + 2.04, FL + 2.20, 'screen') if e > 0 else \
        ybox('CabScreen', xb + 0.009, xb + 0.013, -0.42, 0.42, FL + 2.04, FL + 2.20, 'screen')

# join everything into one object per material group later; for now one object
bpy.ops.object.select_all(action='SELECT')
bpy.context.view_layer.objects.active = bpy.data.objects['Body']
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.object.join()
car = bpy.context.view_layer.objects.active
car.name = 'Kyotram'
bpy.ops.wm.save_as_mainfile(filepath='/tmp/claude-0/work/kyotram.blend')
print('verts', len(car.data.vertices), 'faces', len(car.data.polygons))
print('bbox', [round(v, 3) for v in car.dimensions])
