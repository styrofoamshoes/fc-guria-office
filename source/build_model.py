"""FC Guria office - parametric model builder.
Builds every element as a textured mesh (world-scale UVs) and writes:
  - a pickle scene (for preview rendering)
  - a Rhino .3dm with layers + materials
Units: metres. x = along the building (west -> east), y = across (0 = back wall, 14 = window wall), z = up.
All dimensions are ESTIMATES read from photos/video.
"""
import math, pickle, sys
import numpy as np
import mapbox_earcut as earcut

# ------------------------------------------------------------------ materials
# name: (diffuse rgb 0-255, texture file or None, tile_u m, tile_v m, kind)
MATS = {
    'Floor - glossy brown wood': ((98, 50, 30), 'floor_wood_glossy.jpg', 3.0, 3.0, 'gloss'),
    'Brick - exposed':           ((172, 104, 70), 'brick.jpg', 2.0, 1.2, 'brick'),
    'Brick - vault (aged)':      ((120, 85, 65), 'brick_vault_aged.jpg', 2.0, 1.2, 'brick'),
    'Paint - anthracite':        ((70, 77, 83), 'anthracite_paint.jpg', 2.0, 2.0, 'matte'),
    'Paint - black recess':      ((30, 32, 34), None, 1, 1, 'matte'),
    'Paint - white':             ((232, 232, 228), None, 1, 1, 'matte'),
    'Timber - old beams':        ((78, 58, 42), 'timber_beam.jpg', 2.0, 2.0, 'matte'),
    'Wood - door orange':        ((168, 98, 50), None, 1, 1, 'satin'),
    'Wood - window frame':       ((150, 105, 70), None, 1, 1, 'satin'),
    'Door - dark':               ((45, 38, 35), None, 1, 1, 'satin'),
    'Glass':                     ((200, 220, 230), None, 1, 1, 'glass'),
    'Blinds - white':            ((228, 228, 222), None, 1, 1, 'matte'),
    'Metal - black':             ((22, 22, 22), None, 1, 1, 'satin'),
    'Metal - galvanised':        ((168, 172, 176), None, 1, 1, 'metal'),
    'Sign - F.C. GURIA':         ((238, 236, 232), 'fc_guria_sign.jpg', 1.8, 2.5, 'matte'),
    'Fabric - beige':            ((205, 196, 178), None, 1, 1, 'matte'),
    'Plastic - orange':          ((196, 83, 45), None, 1, 1, 'satin'),
    'Plastic - grey':            ((150, 150, 150), None, 1, 1, 'satin'),
    'Whiteboard':                ((245, 245, 245), None, 1, 1, 'gloss'),
    'Cardboard':                 ((184, 148, 102), None, 1, 1, 'matte'),
    'Kitchen - dark fronts':     ((58, 63, 67), None, 1, 1, 'satin'),
    'Kitchen - worktop/tile':    ((225, 225, 222), None, 1, 1, 'satin'),
    'Appliance - white':         ((235, 235, 235), None, 1, 1, 'satin'),
    'Light - warm LED':          ((255, 204, 128), None, 1, 1, 'emit'),
    'Light - lamp':              ((255, 236, 200), None, 1, 1, 'emit'),
}

OBJS = []   # dicts: name, layer, mat, V (n,3), F list of tuples, UV (n,2)


class MB:
    """mesh builder: each face gets its own vertices (flat shading, own UVs)"""
    def __init__(s, mat):
        s.V, s.F, s.UV = [], [], []
        su, sv = MATS[mat][2], MATS[mat][3]
        s.su, s.sv = su, sv

    def _uv(s, p, n):
        n = np.asarray(n, float)
        if abs(n[2]) > 0.7:           # horizontal face -> planks along x
            return (p[0] / s.su, p[1] / s.sv)
        h = np.array([-n[1], n[0], 0.0]); h /= np.linalg.norm(h)
        return ((p[0] * h[0] + p[1] * h[1]) / s.su, p[2] / s.sv)

    def poly(s, pts, uvs=None):
        pts = [np.asarray(p, float) for p in pts]
        n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
        if np.linalg.norm(n) < 1e-12 and len(pts) > 3:
            n = np.cross(pts[2] - pts[0], pts[3] - pts[0])
        nl = np.linalg.norm(n)
        if nl < 1e-12:
            return
        n /= nl
        i0 = len(s.V)
        for k, p in enumerate(pts):
            s.V.append(p)
            s.UV.append(uvs[k] if uvs is not None else s._uv(p, n))
        if len(pts) == 4:
            s.F.append((i0, i0 + 1, i0 + 2, i0 + 3))
        else:
            for k in range(1, len(pts) - 1):
                s.F.append((i0, i0 + k, i0 + k + 1))

    def tris(s, P, T, n):
        """indexed triangles sharing verts (planar face) with planar uv"""
        i0 = len(s.V)
        for p in P:
            s.V.append(np.asarray(p, float)); s.UV.append(s._uv(p, n))
        for a, b, c in T:
            s.F.append((i0 + a, i0 + b, i0 + c))


def add(name, layer, mat, mb):
    if not mb.F:
        return
    OBJS.append(dict(name=name, layer=layer, mat=mat, V=np.array(mb.V), F=mb.F, UV=np.array(mb.UV)))


def box(name, layer, mat, x0, y0, z0, x1, y1, z1, faces='all'):
    mb = MB(mat); box_into(mb, x0, y0, z0, x1, y1, z1, faces); add(name, layer, mat, mb)


def box_into(mb, x0, y0, z0, x1, y1, z1, faces='all'):
    x0, x1 = min(x0, x1), max(x0, x1); y0, y1 = min(y0, y1), max(y0, y1); z0, z1 = min(z0, z1), max(z0, z1)
    P = lambda x, y, z: (x, y, z)
    F = {
        'b': [P(x0, y0, z0), P(x0, y1, z0), P(x1, y1, z0), P(x1, y0, z0)],
        't': [P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)],
        'S': [P(x0, y0, z0), P(x1, y0, z0), P(x1, y0, z1), P(x0, y0, z1)],
        'N': [P(x1, y1, z0), P(x0, y1, z0), P(x0, y1, z1), P(x1, y1, z1)],
        'W': [P(x0, y1, z0), P(x0, y0, z0), P(x0, y0, z1), P(x0, y1, z1)],
        'E': [P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1)],
    }
    for k, f in F.items():
        if faces == 'all' or k in faces:
            mb.poly(f)


# --------------------------------------------------------------- 2D profiles
def arch_hole(a, b, spring, rise=None, seg=16):
    """opening from a to b (along wall), straight jambs up to spring, arch on top.
    rise=None -> semicircle; else segmental arch with given rise."""
    w = b - a; c = (a + b) / 2
    if rise is None:
        rise = w / 2
    r = (w * w / 4 + rise * rise) / (2 * rise)
    zc = spring + rise - r
    t0 = math.asin((w / 2) / r)
    pts = [(a, 0.0), (b, 0.0)]
    for i in range(seg + 1):
        t = -t0 + 2 * t0 * i / seg          # from right (b) to left (a)
        pts.append((c + r * math.sin(-t), zc + r * math.cos(t)))
    # pts currently: a,b, then from b side... fix ordering: build ccw: a(0) -> b(0) -> up b -> arc to a
    arc = [(c + r * math.sin(t), zc + r * math.cos(t)) for t in np.linspace(t0, -t0, seg + 1)]
    return [(a, 0.0), (b, 0.0)] + arc


def rect_hole(a, b, z0, z1):
    return [(a, z0), (b, z0), (b, z1), (a, z1)]


def ring_area(r):
    s = 0
    for i in range(len(r)):
        x0, y0 = r[i]; x1, y1 = r[(i + 1) % len(r)]
        s += x0 * y1 - x1 * y0
    return s / 2


def wall(name, layer, mat, origin, udir, ndir, outer, holes=(), thick=0.2, mat_back=None, sides=True):
    """Planar wall slab. outer/holes: 2D rings (u, z) in the wall plane.
    origin: 3D point at u=0,z=0 on the FRONT face; udir: unit along wall; ndir: unit normal pointing to FRONT side.
    slab extends from front face back by `thick` (along -ndir)."""
    o = np.asarray(origin, float); u = np.asarray(udir, float); nd = np.asarray(ndir, float)
    zv = np.array([0, 0, 1.0])
    outer = list(outer)
    if ring_area(outer) < 0: outer = outer[::-1]
    hs = []
    for h in holes:
        h = list(h)
        if ring_area(h) > 0: h = h[::-1]
        hs.append(h)
    rings = [outer] + hs
    flat = np.array([p for r in rings for p in r], float)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    T = earcut.triangulate_float64(flat, ends).reshape(-1, 3)
    to3 = lambda p, off: o + u * p[0] + zv * p[1] + nd * off
    front = [to3(p, 0) for p in flat]
    back = [to3(p, -thick) for p in flat]
    # orientation: (u, z) ccw with normal u x z ; front must face +nd
    sgn = np.dot(np.cross(u, zv), nd)
    Tf = [tuple(t) if sgn > 0 else (t[0], t[2], t[1]) for t in T]
    Tb = [(t[0], t[2], t[1]) for t in Tf]
    mbf = MB(mat); mbf.tris(front, Tf, nd)
    mbb = MB(mat_back or mat); mbb.tris(back, Tb, -nd)
    if sides:
        for r in rings:
            for i in range(len(r)):
                p, q = r[i], r[(i + 1) % len(r)]
                if p[1] <= 1e-6 and q[1] <= 1e-6 and o[2] <= 1e-6:
                    continue          # no faces lying on the floor
                quad = [to3(p, 0), to3(q, 0), to3(q, -thick), to3(p, -thick)]
                if sgn < 0: quad = quad[::-1]
                mbf.poly(quad)
    if mat_back and mat_back != mat:
        add(name + ' (front)', layer, mat, mbf); add(name + ' (back)', layer, mat_back, mbb)
    else:
        mbf.V += mbb.V; mbf.UV += mbb.UV; i0 = len(mbf.V) - len(mbb.V)
        mbf.F += [tuple(i + i0 for i in f) for f in mbb.F]
        add(name, layer, mat, mbf)


def wall_x(name, layer, mat, x_front, facing, y0, y1, z0, z1, holes=(), thick=0.2, **kw):
    """wall in a plane x = const. facing=+1 front faces +x. u = y."""
    wall(name, layer, mat, (x_front, 0, 0), (0, 1, 0), (facing, 0, 0),
         rect_hole(y0, y1, z0, z1), holes, thick, **kw)


def wall_y(name, layer, mat, y_front, facing, x0, x1, z0, z1, holes=(), thick=0.2, **kw):
    wall(name, layer, mat, (0, y_front, 0), (1, 0, 0), (0, facing, 0),
         rect_hole(x0, x1, z0, z1), holes, thick, **kw)


def arch_infill(name, layer, mat, plane, coord, a, b, spring, rise=None, thick=0.12, holes=()):
    ring = arch_hole(a, b, spring, rise)
    if plane == 'x':
        wall(name, layer, mat, (coord, 0, 0), (0, 1, 0), (1, 0, 0), ring, holes, thick)
    else:
        wall(name, layer, mat, (0, coord, 0), (1, 0, 0), (0, 1, 0), ring, holes, thick)


# ---------------------------------------------------------------- constants
L, D = 40.0, 14.0          # interior length / depth
T_EXT = 0.6                # exterior brick wall thickness
H_WALL = 4.45              # walls run up into the vaults
BEAM_BOT, BEAM_TOP = 3.95, 4.25
VAULT_SPRING, VAULT_CROWN = 4.12, 4.40
XW1 = 24.0                 # cross wall (hall | entry zone), thickness 0.6
Y_ARC = 5.5                # line of arcade / partitions between front bay and back bay

LY = dict(
    floor='01 Floor', ext='02 Brick walls - exterior', brick='03 Brick walls - interior & arches',
    part='04 Partitions - anthracite', ceil='05 Ceiling - timber beams', vault='06 Ceiling - brick vaults',
    win='07 Windows', door='08 Doors', light='09 Lighting', mep='10 Cable trays & services',
    furn='11 Furniture', sign='12 Signage', annot='13 Notes'
)

# ===================================================================== FLOOR
mb = MB('Floor - glossy brown wood')
mb.poly([(0, 0, 0), (L, 0, 0), (L, D, 0), (0, D, 0)])
add('Floor - painted plank floor (glossy)', LY['floor'], 'Floor - glossy brown wood', mb)
# skirting (black) along anthracite walls is added with partitions

# ============================================================ EXTERIOR WALLS
# Window wall (north, y = D) - segmental-arched windows
WIN_W, WIN_SILL, WIN_SPRING, WIN_RISE = 1.7, 0.85, 3.0, 0.35
WIN_X = [2.6, 7.1, 11.6, 16.1, 20.6, 27.3, 31.8, 36.6]
holes = [arch_hole(x - WIN_W / 2, x + WIN_W / 2, WIN_SPRING, WIN_RISE) for x in WIN_X]
holes = [[(p[0], p[1] + WIN_SILL if i < 2 else p[1]) for i, p in enumerate(h)] for h in holes]
wall('Window wall (north)', LY['ext'], 'Brick - exposed', (0, D, 0), (1, 0, 0), (0, -1, 0),
     rect_hole(-T_EXT, L + T_EXT, 0, H_WALL), holes, T_EXT)
# Back wall (south, y = 0)
wall_y('Back wall (south)', LY['ext'], 'Brick - exposed', 0, +1, -T_EXT, L + T_EXT, 0, H_WALL, thick=T_EXT)
# West end wall with dark arched recess behind the F.C. GURIA sign
REC = (7.3, 10.3, 2.2)
wall_x('West end wall', LY['ext'], 'Brick - exposed', 0, +1, 0, D, 0, H_WALL,
       holes=[arch_hole(REC[0], REC[1], REC[2])], thick=T_EXT)
arch_infill('Sign recess - black infill', LY['ext'], 'Paint - black recess', 'x', -0.3, REC[0], REC[1], REC[2], thick=0.1)
# East end wall with entrance door in a filled arch
ENT = (6.0, 8.6, 2.5)
wall_x('East end wall', LY['ext'], 'Brick - exposed', L, -1, 0, D, 0, H_WALL,
       holes=[arch_hole(ENT[0], ENT[1], ENT[2])], thick=T_EXT)
arch_infill('Entrance arch - anthracite infill', LY['part'], 'Paint - anthracite', 'x', L + 0.3, ENT[0], ENT[1], ENT[2], thick=0.12,
            holes=[rect_hole(6.8, 7.8, 0, 2.15)])
box('Entrance door leaf', LY['door'], 'Door - dark', L + 0.2, 6.8, 0, L + 0.25, 7.8, 2.15)
box('Entrance door handle', LY['door'], 'Metal - galvanised', L + 0.12, 7.6, 1.0, L + 0.2, 7.7, 1.04)

# brick pilasters between the windows (window wall)
for i in range(len(WIN_X) - 1):
    xm = (WIN_X[i] + WIN_X[i + 1]) / 2
    if abs(xm - (XW1 + 0.3)) < 1.5:
        continue
    box(f'Brick pilaster {i+1}', LY['brick'], 'Brick - exposed', xm - 0.35, D - 0.2, 0, xm + 0.35, D, H_WALL - 0.3)

# ======================================================= WINDOWS (8 nos.)
for i, x in enumerate(WIN_X):
    a, b = x - WIN_W / 2, x + WIN_W / 2
    yg = D + 0.35            # glass plane (inside the reveal)
    fr = MB('Wood - window frame'); f = 0.07
    box_into(fr, a, yg - 0.04, WIN_SILL, b, yg + 0.04, WIN_SILL + f)                 # sill rail
    box_into(fr, a, yg - 0.04, WIN_SPRING - f / 2, b, yg + 0.04, WIN_SPRING + f / 2)  # transom
    box_into(fr, a, yg - 0.04, WIN_SILL, a + f, yg + 0.04, WIN_SPRING)                # jambs
    box_into(fr, b - f, yg - 0.04, WIN_SILL, b, yg + 0.04, WIN_SPRING)
    for k in (1, 2):                                                                    # mullions -> 3 sashes
        xm = a + WIN_W * k / 3
        box_into(fr, xm - f / 2, yg - 0.04, WIN_SILL, xm + f / 2, yg + 0.04, WIN_SPRING)
    arc = arch_hole(a, b, WIN_SPRING, WIN_RISE)[2:]
    for p, q in zip(arc[:-1], arc[1:]):                                                 # curved head
        fr.poly([(p[0], yg - 0.04, p[1]), (q[0], yg - 0.04, q[1]), (q[0], yg - 0.04, q[1] - f), (p[0], yg - 0.04, p[1] - f)])
    add(f'Window {i+1} - frame', LY['win'], 'Wood - window frame', fr)
    gl = MB('Glass')
    gl.poly([(a, yg, WIN_SILL), (b, yg, WIN_SILL), (b, yg, WIN_SPRING), (a, yg, WIN_SPRING)])
    gl.tris([(a, yg, WIN_SPRING), (b, yg, WIN_SPRING)] + [(p[0], yg, p[1]) for p in arc],
            [(0, 1, k) for k in range(2, len(arc) + 1)], (0, 1, 0))
    add(f'Window {i+1} - glass', LY['win'], 'Glass', gl)
    bl = MB('Blinds - white')
    for k in range(3):
        sa, sb = a + WIN_W * k / 3 + 0.05, a + WIN_W * (k + 1) / 3 - 0.05
        box_into(bl, sa, yg - 0.02, WIN_SILL + 0.6 + 0.25 * (k == 1), sb, yg - 0.015, WIN_SPRING - 0.06)
    add(f'Window {i+1} - blinds', LY['win'], 'Blinds - white', bl)
    # window sill board + anthracite radiator cabinet below (as in photos)
    box(f'Window {i+1} - radiator cabinet', LY['part'], 'Paint - anthracite', a - 0.1, D - 0.3, 0, b + 0.1, D + 0.25, WIN_SILL)

# ================================================ CROSS WALL 1 (hall | entry)
A1 = (10.0, 12.6, 2.5)   # filled arch (anthracite) - dining area side
A2 = (6.2, 8.8, 2.5)     # open arch  - main route hall <-> entry
A3 = (1.7, 4.0, 2.4)     # open arch  - back corridor
wall_x('Cross wall with arches', LY['brick'], 'Brick - exposed', XW1 + 0.6, +1, 0, D, 0, H_WALL,
       holes=[arch_hole(*A1), arch_hole(*A2), arch_hole(*A3)], thick=0.6)
arch_infill('Arch A1 - anthracite infill', LY['part'], 'Paint - anthracite', 'x', XW1 + 0.36, A1[0], A1[1], A1[2], thick=0.12)

# ==================================================== HALL BACK SIDE (y=5.5)
# x 0..12 : anthracite partition with pilasters, glazed opening, brick column, door to meeting room
wall_y('Hall partition (lounge wall)', LY['part'], 'Paint - anthracite', Y_ARC, +1, 0, 12.0, 0, H_WALL,
       holes=[rect_hole(5.6, 7.6, 1.0, 2.25), rect_hole(1.9, 2.85, 0, 2.15)], thick=0.15)
box('Lounge wall - glazed opening glass', LY['win'], 'Glass', 5.6, Y_ARC - 0.08, 1.0, 7.6, Y_ARC - 0.07, 2.25)
box('Meeting room door', LY['door'], 'Wood - door orange', 1.9, Y_ARC - 0.1, 0, 2.85, Y_ARC - 0.05, 2.15)
mbx = MB('Wood - door orange')
for (a, b) in [(1.82, 1.9), (2.85, 2.93)]:
    box_into(mbx, a, Y_ARC - 0.16, 0, b, Y_ARC + 0.02, 2.23)
box_into(mbx, 1.82, Y_ARC - 0.16, 2.15, 2.93, Y_ARC + 0.02, 2.23)
add('Meeting room door frame', LY['door'], 'Wood - door orange', mbx)
for x in (0.9, 4.2, 8.4, 11.4):
    box(f'Anthracite pilaster x{x}', LY['part'], 'Paint - anthracite', x - 0.3, Y_ARC, 0, x + 0.3, Y_ARC + 0.3, H_WALL)
box('Brick column in lounge wall', LY['brick'], 'Brick - exposed', 9.4, Y_ARC - 0.2, 0, 10.2, Y_ARC + 0.4, H_WALL)
# x 12..24 : brick arcade (piers + segmental arches) to the back bay
arc_holes = [arch_hole(12.7, 15.85, 2.6, 0.9), arch_hole(16.55, 19.7, 2.6, 0.9), arch_hole(20.4, 23.55, 2.6, 0.9)]
wall_y('Brick arcade (piers + arches)', LY['brick'], 'Brick - exposed', Y_ARC + 0.35, +1, 12.0, XW1, 0, H_WALL,
       holes=arc_holes, thick=0.7)
# back bay offices x 12.7..24 behind the arcade
wall_y('Office front partition', LY['part'], 'Paint - anthracite', 3.6, +1, 12.0, XW1, 0, H_WALL,
       holes=[rect_hole(13.3, 14.2, 0, 2.15), rect_hole(17.4, 18.3, 0, 2.15), rect_hole(21.5, 22.4, 0, 2.15)], thick=0.15)
for i, x in enumerate((13.3, 17.4, 21.5)):
    box(f'Office {i+1} door', LY['door'], 'Wood - door orange', x, 3.5, 0, x + 0.9, 3.55, 2.15)
    fr = MB('Wood - door orange')
    box_into(fr, x - 0.08, 3.43, 0, x, 3.62, 2.23); box_into(fr, x + 0.9, 3.43, 0, x + 0.98, 3.62, 2.23)
    box_into(fr, x - 0.08, 3.43, 2.15, x + 0.98, 3.62, 2.23)
    add(f'Office {i+1} door frame', LY['door'], 'Wood - door orange', fr)
for x in (16.3, 20.0):
    box(f'Office divider x{x}', LY['part'], 'Paint - anthracite', x - 0.06, 0, 0, x + 0.06, 3.45, 3.1)
box('Offices - dark lowered ceiling', LY['part'], 'Paint - black recess', 12.0, 0, 3.1, XW1, 3.6, 3.15)
# built-in shelving in back corridor (video ~0:48)
sh = MB('Paint - anthracite')
x0s, x1s, y0s, y1s = 18.9, 21.3, 3.6, 3.95
for z in (0.75, 1.25, 1.75, 2.25):
    box_into(sh, x0s, y0s, z - 0.03, x1s, y1s, z)
for x in (x0s, (x0s + x1s) / 2, x1s):
    box_into(sh, x - 0.03, y0s, 0.72, x + 0.03, y1s, 2.25)
add('Back corridor - built-in shelving', LY['furn'], 'Paint - anthracite', sh)

# ============================================================ ENTRY ZONE (x 24.6..40)
# Kitchen nook (against cross wall, under window 6)
wall_x('Kitchen partition', LY['part'], 'Paint - anthracite', 30.15, +1, 9.0, D, 0, H_WALL, thick=0.15)
box('Kitchen base units', LY['furn'], 'Kitchen - dark fronts', 29.4, 9.7, 0, 30.0, D - 0.3, 0.88)
box('Kitchen worktop', LY['furn'], 'Kitchen - worktop/tile', 29.35, 9.7, 0.88, 30.0, D - 0.3, 0.92)
box('Kitchen tile splashback', LY['furn'], 'Kitchen - worktop/tile', 29.98, 9.7, 0.92, 30.0, D - 0.3, 1.55)
box('Fridge column', LY['furn'], 'Appliance - white', 29.35, 9.05, 0, 30.0, 9.68, 2.0)
box('Sink', LY['furn'], 'Metal - galvanised', 29.5, 11.5, 0.9, 29.9, 12.2, 0.93)
# dining table + chairs in front of filled arch A1
box('Dining table top', LY['furn'], 'Metal - black', 25.6, 10.5, 0.72, 27.6, 11.45, 0.75)
for (x, y) in [(25.8, 10.65), (27.4, 10.65), (25.8, 11.3), (27.4, 11.3)]:
    box('Dining table leg', LY['furn'], 'Metal - black', x - 0.02, y - 0.02, 0, x + 0.02, y + 0.02, 0.72)


def chair(name, x, y, rot, mat):
    mb = MB(mat)
    c, s = math.cos(rot), math.sin(rot)
    R = lambda px, py: (x + c * px - s * py, y + s * px + c * py)
    def bx(px0, py0, z0, px1, py1, z1):
        q = [R(px0, py0), R(px1, py0), R(px1, py1), R(px0, py1)]
        pts_b = [(p[0], p[1], z0) for p in q]; pts_t = [(p[0], p[1], z1) for p in q]
        mb.poly(pts_b[::-1]); mb.poly(pts_t)
        for k in range(4):
            mb.poly([pts_b[k], pts_b[(k + 1) % 4], pts_t[(k + 1) % 4], pts_t[k]])
    bx(-0.23, -0.23, 0.43, 0.23, 0.23, 0.48)           # seat
    bx(-0.23, 0.19, 0.48, 0.23, 0.24, 0.85)            # back
    add(name, LY['furn'], mat, mb)
    leg = MB('Metal - black')
    for px, py in [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)]:
        cx, cy = R(px, py); box_into(leg, cx - 0.012, cy - 0.012, 0, cx + 0.012, cy + 0.012, 0.43)
    add(name + ' legs', LY['furn'], 'Metal - black', leg)


chair('Dining chair 1', 26.1, 10.1, 0, 'Plastic - orange')
chair('Dining chair 2', 27.1, 10.1, 0, 'Plastic - grey')
chair('Dining chair 3', 26.1, 11.85, math.pi, 'Plastic - grey')
chair('Dining chair 4', 27.1, 11.85, math.pi, 'Plastic - orange')

# White room (office with white walls & window) - photo IMG_8534
wall_x('White room partition (west)', LY['part'], 'Paint - anthracite', 33.15, -1, 8.0, D, 0, H_WALL,
       holes=[rect_hole(9.2, 10.1, 0, 2.15)], thick=0.15, mat_back='Paint - white')
wall_y('White room partition (south)', LY['part'], 'Paint - anthracite', 8.0, -1, 33.0, L, 0, H_WALL, thick=0.15,
       mat_back='Paint - white')
box('White room door (open)', LY['door'], 'Wood - door orange', 33.3, 10.1, 0, 34.2, 10.15, 2.15)
fr = MB('Wood - door orange')
box_into(fr, 32.95, 9.12, 0, 33.2, 9.2, 2.23); box_into(fr, 32.95, 10.1, 0, 33.2, 10.18, 2.23); box_into(fr, 32.95, 9.12, 2.15, 33.2, 10.18, 2.23)
add('White room door frame', LY['door'], 'Wood - door orange', fr)
# black open-cube cabinet in front of the white-room partition (IMG_8535)
cb = MB('Metal - black')
cx0, cx1, cy0, cy1 = 32.68, 33.13, 10.6, 13.6
for z in (0.0, 0.55, 1.1):
    box_into(cb, cx0, cy0, z, cx1, cy1, z + 0.03)
for k in range(5):
    y = cy0 + (cy1 - cy0) * k / 4
    box_into(cb, cx0, y - 0.015, 0, cx1, y + 0.015, 1.13)
box_into(cb, cx1 - 0.02, cy0, 0, cx1, cy1, 1.13)
add('Black open-cube cabinet', LY['furn'], 'Metal - black', cb)
# Inner office (glazed interior window, wood door) - video 0:14-0:22
wall_y('Inner office front wall', LY['part'], 'Paint - anthracite', 5.0, +1, 27.0, 35.0, 0, H_WALL,
       holes=[rect_hole(29.8, 31.8, 1.0, 2.2), rect_hole(33.4, 34.3, 0, 2.15)], thick=0.15)
box('Inner office - interior window glass', LY['win'], 'Glass', 29.8, 4.92, 1.0, 31.8, 4.93, 2.2)
fr = MB('Metal - black')
box_into(fr, 29.75, 4.84, 0.95, 31.85, 5.01, 1.0); box_into(fr, 29.75, 4.84, 2.2, 31.85, 5.01, 2.25)
box_into(fr, 29.75, 4.84, 1.0, 29.8, 5.01, 2.2); box_into(fr, 31.8, 4.84, 1.0, 31.85, 5.01, 2.2)
add('Inner office - window frame', LY['win'], 'Metal - black', fr)
box('Inner office door', LY['door'], 'Wood - door orange', 33.4, 4.9, 0, 34.3, 4.95, 2.15)
for x in (27.0, 35.0):
    box(f'Inner office side wall x{x}', LY['part'], 'Paint - anthracite', x - 0.075, 0, 0, x + 0.075, 4.85, H_WALL)
# freestanding anthracite wall near entrance with delivery boxes (IMG_8542 / 8545)
box('Entrance partition', LY['part'], 'Paint - anthracite', 36.2, 4.85, 0, L, 5.0, H_WALL)
for i, (x, y, w, d, h) in enumerate([(37.0, 5.1, 0.6, 0.45, 0.45), (37.65, 5.1, 0.5, 0.4, 0.35), (37.1, 5.15, 0.5, 0.4, 0.3),
                                      (38.3, 5.05, 1.2, 0.08, 1.4)]):
    z0 = 0.45 if i == 2 else 0
    box(f'Cardboard box {i+1}', LY['furn'], 'Cardboard', x, y, z0, x + w, y + d, z0 + h)

# ========================================================== CEILING
# secondary timber beams spanning across (y), every 1.3 m ; brick jack-arch vaults between
xs = [c for c in np.arange(0.65, L, 1.3) if not (XW1 - 0.2 < c < XW1 + 0.8)]
for i, c in enumerate(xs):
    box(f'Timber beam {i+1:02d}', LY['ceil'], 'Timber - old beams', c - 0.1, 0, BEAM_BOT, c + 0.1, D, BEAM_TOP)
edges = sorted(set([0.0, XW1, XW1 + 0.6, L] + [c - 0.1 for c in xs] + [c + 0.1 for c in xs]))
spans = []
bnd = [0.0] + sum([[c - 0.1, c + 0.1] for c in xs], []) + [L]
for i in range(0, len(bnd) - 1, 2):
    a, b = bnd[i], bnd[i + 1]
    if b - a > 0.3:
        if a < XW1 + 0.6 and b > XW1:
            if a < XW1: spans.append((a, XW1))
            if b > XW1 + 0.6: spans.append((XW1 + 0.6, b))
        else:
            spans.append((a, b))
vm = MB('Brick - vault (aged)')
for (a, b) in spans:
    n = 8; w = b - a; rise = VAULT_CROWN - VAULT_SPRING
    r = (w * w / 4 + rise * rise) / (2 * rise); zc = VAULT_SPRING + rise - r; t0 = math.asin(w / 2 / r)
    ts = np.linspace(-t0, t0, n + 1)
    P = [((a + b) / 2 + r * math.sin(t), zc + r * math.cos(t)) for t in ts]
    s = np.concatenate([[0], np.cumsum([math.dist(P[k], P[k + 1]) for k in range(n)])])
    for k in range(n):
        (x0, z0), (x1, z1) = P[k], P[k + 1]
        v0, v1 = (a + s[k]) / 1.2, (a + s[k + 1]) / 1.2
        vm.poly([(x0, 0, z0), (x0, D, z0), (x1, D, z1), (x1, 0, z1)],
                uvs=[(0, v0), (D / 2.0, v0), (D / 2.0, v1), (0, v1)])
add('Brick jack-arch vaults', LY['vault'], 'Brick - vault (aged)', vm)
# main longitudinal girder with warm LED uplight (hall)
box('Main timber girder (hall)', LY['ceil'], 'Timber - old beams', 0, 9.5, 3.7, XW1, 9.98, BEAM_BOT)
box('LED strip on girder (north)', LY['light'], 'Light - warm LED', 0, 9.98, 3.93, XW1, 10.0, 3.95)
box('LED strip on girder (south)', LY['light'], 'Light - warm LED', 0, 9.48, 3.93, XW1, 9.5, 3.95)
# perimeter ledge beam along window wall (with LED, photos 8582-8584)
box('Wall plate beam (window wall)', LY['ceil'], 'Timber - old beams', 0, D - 0.45, 3.75, L, D, BEAM_BOT)
box('LED strip on wall plate', LY['light'], 'Light - warm LED', 0, D - 0.47, 3.93, L, D - 0.45, 3.95)

# ====================================================== CABLE TRAYS (galvanised)
def tray_rect(name, x0, y0, x1, y1, z=3.35):
    m = MB('Metal - galvanised'); w = 0.12; h = 0.05
    for (a0, b0, a1, b1) in [(x0, y0, x1, y0 + w), (x0, y1 - w, x1, y1), (x0, y0, x0 + w, y1), (x1 - w, y0, x1, y1)]:
        box_into(m, a0, b0, z, a1, b1, z + h)
    for (x, y) in [(x0 + 0.5, y0 + 0.06), (x1 - 0.5, y0 + 0.06), (x0 + 0.5, y1 - 0.06), (x1 - 0.5, y1 - 0.06)]:
        box_into(m, x - 0.004, y - 0.004, z + h, x + 0.004, y + 0.004, BEAM_BOT)
    add(name, LY['mep'], 'Metal - galvanised', m)


tray_rect('Cable tray frame 1', 3.0, 10.6, 9.6, 12.9)
tray_rect('Cable tray frame 2', 12.6, 10.6, 19.2, 12.9)
tray_rect('Cable tray frame 3', 3.0, 6.4, 9.6, 8.7)
tray_rect('Cable tray frame 4', 12.6, 6.4, 19.2, 8.7)
box('Cable tray along window wall', LY['mep'], 'Metal - galvanised', 0, D - 0.75, 3.55, L, D - 0.6, 3.6)
box('Service pipe (back wall)', LY['mep'], 'Metal - galvanised', 0, 0.15, 3.75, L, 0.25, 3.85)
# AC units
box('AC unit (hall west)', LY['mep'], 'Appliance - white', 0.6, D - 0.25, 3.05, 1.5, D - 0.05, 3.35)
box('AC unit (hall east)', LY['mep'], 'Appliance - white', 22.4, D - 0.25, 3.05, 23.3, D - 0.05, 3.35)

# ================================================================= LIGHTING
for i in range(len(WIN_X) - 1):                                 # wall lamps between windows
    xm = (WIN_X[i] + WIN_X[i + 1]) / 2
    if abs(xm - (XW1 + 0.3)) < 1.5: continue
    box(f'Wall lamp {i+1}', LY['light'], 'Metal - black', xm - 0.07, D - 0.33, 2.55, xm + 0.07, D - 0.2, 2.75)
    box(f'Wall lamp {i+1} glow', LY['light'], 'Light - lamp', xm - 0.05, D - 0.32, 2.53, xm + 0.05, D - 0.22, 2.55)


def pendant(name, x, y, z=3.05, r=0.22, mat='Metal - black'):
    m = MB(mat); n = 12; h = 0.3
    for k in range(n):
        t0, t1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda t, rr, zz: (x + rr * math.cos(t), y + rr * math.sin(t), zz)
        m.poly([p(t0, r, z), p(t1, r, z), p(t1, 0.07, z + h), p(t0, 0.07, z + h)][::-1])
    box_into(m, x - 0.005, y - 0.005, z + h, x + 0.005, y + 0.005, BEAM_BOT)
    add(name, LY['light'], mat, m)
    box(name + ' bulb', LY['light'], 'Light - lamp', x - 0.06, y - 0.06, z + 0.02, x + 0.06, y + 0.06, z + 0.1)


for i, (x, y) in enumerate([(5.0, 7.6), (10.0, 7.6), (15.0, 7.6), (20.0, 7.6), (5.0, 12.0), (15.5, 12.0), (19.5, 12.0)]):
    pendant(f'Pendant (hall) {i+1}', x, y)
for i, (x, y) in enumerate([(26.5, 7.6), (31.5, 7.2), (36.5, 6.5)]):
    pendant(f'Pendant dome (entry) {i+1}', x, y, z=3.2, r=0.25, mat='Paint - white')
for i, (x, y0, y1) in enumerate([(25.5, 2.0, 13.0), (29.0, 5.6, 8.5), (35.5, 5.6, 7.8)]):  # linear tubes
    box(f'Linear light {i+1}', LY['light'], 'Light - lamp', x - 0.04, y0, 3.4, x + 0.04, y1, 3.45)
for i, x in enumerate((13.5, 17.5, 21.5)):
    box(f'Corridor linear light {i+1}', LY['light'], 'Light - lamp', x - 1.0, 4.5, 3.5, x + 1.0, 4.56, 3.54)

# ============================================================ SIGNAGE
box('Sign plinth (black)', LY['sign'], 'Metal - black', 0.1, 7.4, 0, 1.1, 10.2, 0.14)
sg = MB('Sign - F.C. GURIA')
x = 0.55; y0, y1, z0, z1 = 7.95, 9.75, 0.14, 2.64
sg.poly([(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)],
        uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
add('F.C. GURIA sign - face', LY['sign'], 'Sign - F.C. GURIA', sg)
box('F.C. GURIA sign - body', LY['sign'], 'Paint - white', 0.45, y0, z0, 0.549, y1, z1)

# ============================================================ FURNITURE (hall)
box('Sofa base', LY['furn'], 'Fabric - beige', 5.2, 5.9, 0.0, 7.4, 6.75, 0.42)
box('Sofa back', LY['furn'], 'Fabric - beige', 5.2, 5.9, 0.42, 7.4, 6.1, 0.8)
box('Sofa arm L', LY['furn'], 'Fabric - beige', 5.2, 5.9, 0.42, 5.4, 6.75, 0.62)
box('Sofa arm R', LY['furn'], 'Fabric - beige', 7.2, 5.9, 0.42, 7.4, 6.75, 0.62)
for i, (x, y) in enumerate([(4.4, 7.2), (8.2, 7.2), (6.8, 8.0)]):
    box(f'Armchair {i+1} seat', LY['furn'], 'Fabric - beige', x - 0.38, y - 0.38, 0.12, x + 0.38, y + 0.38, 0.45)
    box(f'Armchair {i+1} back', LY['furn'], 'Fabric - beige', x - 0.38, y + 0.25, 0.45, x + 0.38, y + 0.38, 1.0)
    box(f'Armchair {i+1} base', LY['furn'], 'Metal - black', x - 0.03, y - 0.03, 0, x + 0.03, y + 0.03, 0.12)
box('Coffee table', LY['furn'], 'Metal - black', 5.8, 7.0, 0.38, 6.8, 7.6, 0.41)
box('Coffee table base', LY['furn'], 'Metal - black', 6.27, 7.27, 0, 6.33, 7.33, 0.38)
for i, (x, y, r) in enumerate([(13.6, 8.2, 0.4), (14.4, 7.9, -0.3), (15.1, 8.6, 1.2), (12.9, 8.9, 2.5), (17.0, 9.0, 0.1)]):
    chair(f'Stacking chair {i+1}', x, y, r, 'Metal - black')
# mobile whiteboard (IMG_8587)
box('Whiteboard', LY['furn'], 'Whiteboard', 10.45, 5.95, 0.9, 11.95, 5.98, 1.9)
wbf = MB('Metal - galvanised')
for x in (10.5, 11.9):
    box_into(wbf, x - 0.015, 5.94, 0.05, x + 0.015, 6.0, 1.95)
    box_into(wbf, x - 0.02, 5.75, 0.0, x + 0.02, 6.2, 0.05)
add('Whiteboard stand', LY['furn'], 'Metal - galvanised', wbf)
# skirting under anthracite partitions (black)
for (x0, y0, x1, y1) in [(0, Y_ARC, 12, Y_ARC + 0.02), (12, 3.6, XW1, 3.62), (27, 5.0, 35, 5.02), (32.98, 8.0, 33.0, D)]:
    box('Skirting (black)', LY['part'], 'Metal - black', x0, y0, 0, x1, y1, 0.08)

# =====================================================================  WRITE
if __name__ == '__main__':
    out = sys.argv[1]
    with open(out + '/scene.pkl', 'wb') as f:
        pickle.dump(dict(objs=OBJS, mats=MATS), f)
    print(len(OBJS), 'objects', sum(len(o['F']) for o in OBJS), 'faces')
