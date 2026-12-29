"""Builds the whole island in Blender. Run:  python3 build_island.py   (needs `pip install bpy scipy`)
or open Blender > Scripting and run it there.  Writes island.blend + island_raw.glb"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import *
from scipy.spatial import Voronoi, cKDTree

bpy.ops.wm.read_factory_settings(use_empty=True)
pi, sin, cos = math.pi, math.sin, math.cos

ROCK = ['#8b7d6c', '#7a6e62', '#96866f', '#6d655f', '#82725f', '#9a8a78', '#75675a', '#8a6248']
UNDER = ['#6a5d5a', '#5b5258', '#74645a', '#4f4a55', '#7b5b49']
WOOD = ['#8a5a35', '#9a6a3f', '#7a4d2d', '#a67748', '#6d452a']
PALE = ['#b99a72', '#c6a880', '#a98a63', '#bfa078']
ROOF = ['#e2873a', '#d9752c', '#ee9c4a', '#c9652a', '#f0a95a', '#d4702f']
SAND = ['#d3b588', '#c7a878', '#dcc196', '#bd9d70', '#cfae84']
GRASS1, GRASS2, GRASS3 = lin('#86b52e'), lin('#5b9130'), lin('#a9cf45')

# =============================================================== layout
AX, AY = 20., 14.
def edge_r(x, y):
    a = math.atan2(y / AY, x / AX)
    return math.hypot(x / AX, y / AY) / (1 + .13 * nz(cos(a) * 1.8, sin(a) * 1.8, 3.) + .05 * nz(cos(a) * 6, sin(a) * 6, 9.))

MOUNDS = [  # cx, cy, rx, ry, top, ruggedness
    (-4, 3.5, 8.8, 6.0, 2.2, .10), (-1.5, 5.8, 5.0, 4.3, 4.4, .08),
    (-13.6, 3.2, 4.4, 5.0, 3.2, .30), (-14, 4.4, 3.0, 3.3, 6.6, .30),
    (12.7, 4.6, 5.6, 5.4, 3.5, .22), (13, 6.2, 4.7, 4.1, 7.0, .30), (13.8, 7.6, 3.1, 2.9, 9.8, .30)]
FX, WX = 10.8, 1.05                   # waterfall column
def in_ell(x, y, cx, cy, rx, ry, w=.10):
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1 + w * 2.4 * nz(x * .5 + cx, y * .5, 1.)
def is_pool(x, y):
    return in_ell(x, y, 8.6, -4.4, 5.3, 3.9, .12) or (abs(x - 10.6) < 1.35 and y < -5)
POOL_Z, POOL_BED = -.38, -1.5

def level(x, y):
    h, rug = 0., .06
    for cx, cy, rx, ry, t, r in MOUNDS:
        if t > h and in_ell(x, y, cx, cy, rx, ry): h, rug = t, r
    return h, rug

# =============================================================== Voronoi rock columns
class Cells:
    def __init__(s, cx, cy, ex, ey, sp, inside, hfun, dfun):
        pts = []
        ny = int(2 * ey / (sp * .87)) + 2
        for j in range(ny):
            for i in range(int(2 * ex / sp) + 2):
                x = cx - ex + (i + .5 * (j % 2)) * sp + R.uniform(-.32, .32) * sp
                y = cy - ey + j * sp * .87 + R.uniform(-.32, .32) * sp
                pts.append((x, y))
        s.P = np.array(pts); vor = Voronoi(s.P); s.vor = vor
        s.ok = np.zeros(len(s.P), bool); s.poly = {}; s.ids = {}
        for i, p in enumerate(s.P):
            reg = vor.regions[vor.point_region[i]]
            if -1 in reg or not reg or not inside(*p): continue
            q = vor.vertices[reg]
            a = np.arctan2(q[:, 1] - p[1], q[:, 0] - p[0]); o = np.argsort(a)
            s.ok[i] = True; s.poly[i] = q[o]; s.ids[i] = [reg[k] for k in o]
        s.nb = {i: [] for i in range(len(s.P))}
        for a, b in vor.ridge_points: s.nb[a].append(b); s.nb[b].append(a)
        s.top = np.full(len(s.P), -99.); s.bot = np.full(len(s.P), 99.); s.kind = {}; s.lev = np.zeros(len(s.P))
        for i in s.poly:
            s.top[i], s.kind[i], s.lev[i] = hfun(s, i, *s.P[i]); s.bot[i] = min(dfun(*s.P[i]), s.top[i] - 1.2)
        s.idx = np.array(sorted(s.poly)); s.kd = cKDTree(s.P[s.idx])

    def cell(s, x, y): return s.idx[s.kd.query((x, y))[1]]
    def h(s, x, y): return s.top[s.cell(x, y)]

    def rocks(s, g, zmid=-1.):
        for i, poly in s.poly.items():
            t, b = s.top[i], s.bot[i]
            nt = min([s.top[j] for j in s.nb[i]] + [t]); nb_ = max([s.bot[j] for j in s.nb[i]] + [b])
            spans = [(max(nt - .5, b), t), (b, min(nb_ + .5, t))]
            if spans[0][0] <= spans[1][1]: spans = [(b, t)]
            c = poly.mean(0)
            for lo, hi in spans:
                z = hi; first = True
                while z > lo + .01:
                    d = R.uniform(.7, 2.1);
                    if z - d - lo < .5: d = z - lo
                    k = R.uniform(.94, 1.08); off = np.array([R.uniform(-.07, .07), R.uniform(-.07, .07)])
                    tip = (z - d) <= b + .01 and b < zmid - 1
                    istop = first and hi == t
                    pal = UNDER if z < zmid - R.uniform(0, 1.5) else ROCK
                    col = vary(pick(pal), .13)
                    if z < zmid: col = col * max(.55, 1 + (z - zmid) * .03)
                    pp = c + (poly - c) * k + off
                    if s.kind[i] == 'pool': col = lin('#7fb6a4') * R.uniform(.7, 1.1)
                    if tip:   # pointed hanging stones
                        q = c + (pp - c) * .55
                        V = [(*p, z - d) for p in q]; n = len(q)
                        V = [(*p, z - d - R.uniform(0, .5)) for p in q] + [(*p, z) for p in pp]
                        F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(a, (a + 1) % n, (a + 1) % n + n, a + n) for a in range(n)]
                        solid(g, V, F, col, .07, 1, 1.25, grad=.2)
                    else:
                        chunk(g, pp, z - d, z + (.0 if istop else .02), col, .075, tilt=.10 if istop and s.kind[i] == 'rock' else 0, segs=2 if z > -4 else 1)
                    z -= d; first = False

    def surface(s, g, pathfun, uvw=0):
        """Continuous turf over runs of same-height 'grass' cells, with a draped rim."""
        seen = set()
        for i0 in s.poly:
            if i0 in seen or s.kind[i0] != 'grass': continue
            comp, st = [], [i0]; seen.add(i0)
            while st:
                i = st.pop(); comp.append(i)
                for j in s.nb[i]:
                    if j in s.poly and j not in seen and s.kind[j] == 'grass' and abs(s.lev[j] - s.lev[i0]) < .01: seen.add(j); st.append(j)
            z0 = s.lev[i0]
            bm = bmesh.new(); vm = {}
            for i in comp:
                f = []
                for k, p in zip(s.ids[i], s.poly[i]):
                    if k not in vm: vm[k] = bm.verts.new((p[0], p[1], z0))
                    f.append(vm[k])
                bm.faces.new(f)
            bmesh.ops.poke(bm, faces=bm.faces[:])
            bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            bnd = [e for e in bm.edges if e.is_boundary]
            for _ in range(3):   # round the outline
                mv = {}
                for v in {v for e in bnd for v in e.verts}:
                    o = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                    if len(o) == 2: mv[v] = v.co * .4 + (o[0] + o[1]) * .3
                for v, c in mv.items(): v.co = c
            out = {}
            for e in bnd:
                f = e.link_faces[0]; m = (e.verts[0].co + e.verts[1].co) / 2
                n = (m - f.calc_center_median()); d = e.verts[1].co - e.verts[0].co
                q = Vector((d.y, -d.x, 0)).normalized(); q = q if q.dot(n) > 0 else -q
                for v in e.verts: out[v] = out.get(v, Vector()) + q
            for v in out: out[v].normalize()
            bv = set(out)
            for v in bm.verts:
                v.co.z += .06 + .07 * nz(v.co.x, v.co.y, 5, .7) + .03 * nz(v.co.x, v.co.y, 8, 2.2)
            r1, r2 = {}, {}
            for v, o in out.items():
                p = v.co
                v.co = p + o * .10
                r1[v] = bm.verts.new(p + o * .22 + Vector((0, 0, -.11)))
                dr = .22 + .55 * max(0, nz(p.x, p.y, 2, 1.3) + .25) + .25 * max(0, nz(p.x, p.y, 4, 4))
                r2[v] = bm.verts.new(p + o * .15 + Vector((0, 0, -.11 - dr)))
            for e in bnd:
                a, b = e.verts
                bm.faces.new((a, b, r1[b], r1[a])); bm.faces.new((r1[a], r1[b], r2[b], r2[a]))
            low = set(r2.values())
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            bm.verts.index_update(); bm.verts.ensure_lookup_table()
            if sum(f.normal.z for f in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
            C = []
            for v in bm.verts:
                x, y, z = v.co
                n = nz(x, y, 0, .45) + .5 * nz(x, y, 3, 1.9)
                c = GRASS1 + (GRASS2 - GRASS1) * max(0, min(1, .4 - n * 1.3)) if n < .3 else GRASS1 + (GRASS3 - GRASS1) * min(1, (n - .3) * 2.5)
                if v in low: c = GRASS2 * .62
                else:
                    t = pathfun(x, y) + .22 * nz(x, y, 1, 1.6)
                    t = max(0, min(1, t * 2.2 + .5))
                    c = c + (lin('#b48f60') * (1 + .3 * n) - c) * t
                C.append(c)
            g.add([v.co[:] for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], C)
            bm.free()

def seg_d(x, y, L):
    best = 99
    for (ax, ay), (bx, by) in zip(L, L[1:]):
        t = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
        best = min(best, math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)))
    return best
PATHS = [([(-4, -6), (-4, 0), (-1.5, -.5), (-1.5, 3)], .95), ([(-9.5, -1.7), (-4, -1.0), (2.5, -1.6)], .6), ([(-1, -8), (3.5, -8.8), (8, -9.4)], .75),
         ([(12.8, -9.4), (15, -7), (16, -4.5)], .7), ([(-3, -7), (-9, -7.2), (-13.5, -4)], .7), ([(0, -6.5), (3.6, -5.2)], .7)]
def path(x, y):   # >0 inside
    v = max(w - seg_d(x, y, L) for L, w in PATHS)
    v = max(v, (1 - math.sqrt(((x + 3) / 4.6) ** 2 + ((y + 7.4) / 2.7) ** 2)) * 2.4)
    v = max(v, 2.9 - math.hypot(x + 1.5, y - 5.8) if y < 4.2 else -1)
    return v

def hfun(s, i, x, y):
    if is_pool(x, y): return POOL_BED + R.uniform(-.2, .15), 'pool', -9
    l, rug = level(x, y)
    if abs(x - FX) < WX and l >= 3.4 and y < 5.2: return l - .55, 'channel', l
    p = path(x, y) > .1
    r = edge_r(x, y)
    rimmed = r > .93
    n = R.random()
    if not p and (n < rug or (rimmed and n < .33)):
        return l + R.choice([.25, .45, .7, 1.1 if l > 3 else .5, 1.7 if l > 5 else .3]) * R.uniform(.8, 1.2), 'rock', l
    return l - .03, 'grass', l
def dfun(x, y):
    r = min(1, edge_r(x, y))
    return -(2.4 + 11.5 * (1 - r ** 1.7) ** 1.15) + 3.2 * nz(x, y, 7, .33) + R.uniform(-1.1, .8)

CE = Cells(0, 0, 24, 18, 1.12, lambda x, y: edge_r(x, y) < 1, hfun, dfun)
H = CE.h
gR = Group('Cliffs'); CE.rocks(gR)
gT = Group('Turf'); CE.surface(gT, path)
print('terrain', gR.n)

def edge_scan(x, y, dx, dy, drop=1., mx=12):
    """walk until the ground falls away; returns the lip"""
    h0 = H(x, y); t = 0
    while t < mx:
        t += .05
        if H(x + dx * t, y + dy * t) < h0 - drop or edge_r(x + dx * t, y + dy * t) > 1: break
    return x + dx * t, y + dy * t

# paving stones
gP = Group('Paving')
pv = Cells(0, -2, 20, 14, .74, lambda x, y: path(x, y) > .04 + .2 * nz(x, y, 1, 1.6) and edge_r(x, y) < .97, lambda s, i, x, y: (0, 'p', 0), lambda x, y: -1)
for i, q in pv.poly.items():
    ks = [CE.cell(*p) for p in q]
    if any(CE.kind[k] != 'grass' for k in ks) or len({CE.lev[k] for k in ks}) > 1 or R.random() < .06: continue
    c = q.mean(0); z = CE.lev[ks[0]]
    chunk(gP, c + (q - c) * R.uniform(.82, .9), z - .05, z + .15 + R.uniform(0, .05), vary(pick(SAND), .1), .05, tilt=.05, edge=1.18, grad=.05)

# =============================================================== building kit
gH = Group('Village'); gG = Group('Lights')
def lamp(p, s=1.):
    x, y, z = p
    box(gG, (x, y, z), (.17 * s, .17 * s, .24 * s), lin('#ffc56b'), mat=3, bevel=.02)
    box(gH, (x, y, z + .16 * s), (.27 * s, .27 * s, .07 * s), lin('#4a3226'), taper=.5)
    box(gH, (x, y, z - .14 * s), (.22 * s, .22 * s, .05 * s), lin('#4a3226'))
def lamp_post(x, y, z=None, a=0., g=None):
    z = H(x, y) if z is None else z
    c = vary(pick(WOOD))
    tube(gH, [(x, y, z - .1), (x + .04, y, z + .9), (x - .02, y + .02, z + 1.75)], [.09, .06, .055], c, 6, .08)
    e = (x + .5 * cos(a), y + .5 * sin(a), z + 1.72)
    beam(gH, (x, y, z + 1.62), e, .07, .08, c); tube(gH, [e, (e[0], e[1], z + 1.52)], .012, lin('#3b2b22'), 4, n=1)
    lamp((e[0], e[1], z + 1.36))
def rail(g, P, h=.55, sp=.75, pal=WOOD, r=.055):
    for a, b in zip(P, P[1:]):
        a, b = Vector(a), Vector(b); n = max(1, round((b - a).length / sp))
        for i in range(n + 1):
            p = a.lerp(b, i / n); hh = h * R.uniform(1.02, 1.25)
            box(g, p + Vector((0, 0, hh / 2 - .05)), (r * 2, r * 2, hh + .1), vary(pick(pal)), rz(R.random()), .012)
        for f in (.45, .92):
            m = a.lerp(b, .5) + Vector((0, 0, h * f + R.uniform(-.03, .02)))
            beam(g, a + Vector((0, 0, h * f + R.uniform(-.03, .03))), m, .05, .075, vary(pick(pal)))
            beam(g, m, b + Vector((0, 0, h * f + R.uniform(-.03, .03))), .05, .075, vary(pick(pal)))
def deck(g, c, rx, ry, z, pal=WOOD, rot=0., th=.09, shape=None):
    """plank floor; shape(x,y)->bool clips the planks"""
    M = rz(rot); n = max(2, round(2 * rx / .27)); w = 2 * rx / n
    for i in range(n):
        x = -rx + (i + .5) * w; lo, hi = -ry, ry
        if shape:
            ys = [y for y in np.linspace(-ry, ry, 41) if shape(x, y)]
            if len(ys) < 2: continue
            lo, hi = ys[0], ys[-1]
        lo -= R.uniform(0, .1); hi += R.uniform(0, .1)
        p = M @ Vector((x, (lo + hi) / 2, 0)) + Vector((c[0], c[1], z + R.uniform(-.015, .015)))
        box(g, p, (w * .93, hi - lo, th), vary(pick(pal), .14), M, .01)
def window(g, p, a, w=.42, h=.6, frame='#5b3a25', arch=False, glow='#ffce7a'):
    """a = facing angle"""
    M = rz(a); p = Vector(p); L = lambda x, y, z: M @ Vector((x, y, z)) + p
    if arch:
        n = 8; pts = [(-w / 2, -h / 2), (w / 2, -h / 2)] + [(w / 2 * cos(t), h / 2 - w / 2 + w * .75 * sin(t)) for t in np.linspace(0, pi, n)]
        V = [L(.03, y, z) for y, z in pts]
        gG.add([v[:] for v in V], [tuple(range(len(V)))], lin(glow), 3)
        for (y0, z0), (y1, z1) in zip(pts, pts[1:] + pts[:1]):
            if math.hypot(y1 - y0, z1 - z0) > .02: beam(g, L(.05, y0 * 1.12, z0 * 1.08), L(.05, y1 * 1.12, z1 * 1.08), .16, .11, vary(lin(frame)))
    else:
        box(gG, L(.0, 0, 0), (.05, w, h), lin(glow), M, mat=3, bevel=.005)
        for s in (-1, 1):
            box(g, L(.03, s * w / 2, 0), (.1, .08, h + .14), vary(lin(frame)), M); box(g, L(.03, 0, s * h / 2), (.12, w + .16, .08), vary(lin(frame)), M)
    box(g, L(.05, 0, 0), (.05, .045, h), vary(lin(frame)), M); box(g, L(.05, 0, .02), (.05, w, .045), vary(lin(frame)), M)
def door(g, p, a, w=.7, h=1.25, col='#b0642c'):
    M = rz(a); p = Vector(p); L = lambda x, y, z: M @ Vector((x, y, z)) + p
    n = 4
    for i in range(n):
        y = (i + .5) / n * w - w / 2; hh = h * (.88 + .12 * sin((i + .5) / n * pi))
        box(g, L(.04, y, hh / 2), (.09, w / n * .94, hh), vary(lin(col)), M, .005)
    for z in (.25, .78): box(g, L(.1, 0, h * z), (.04, w * .92, .08), lin('#4c3527'), M)
    for s in (-1, 1): box(g, L(.05, s * (w / 2 + .07), h / 2), (.16, .13, h + .05), vary(pick(WOOD)), M, .01)
    box(g, L(.05, 0, h + .06), (.2, w + .4, .15), vary(pick(WOOD)), M, .02)
    blob(g, L(.13, w * .3, h * .5), .04, lin('#e0b45a'), 1, 0, mat=1)
    box(g, L(.3, 0, .02), (.45, w + .2, .14), vary(pick(ROCK)), M, .02, segs=2)

def shingle_roof(g, L, M, hw, hd, z0, rise, over=.35, pal=ROOF):
    """gable roof, ridge along local X. hw=half length X, hd=half depth Y"""
    ang = math.atan2(rise, hd); sl = math.hypot(rise, hd) + over; rows = max(4, round(sl / .33)); X = hw + over
    for s in (-1, 1):
        Q = M @ Matrix.Rotation(-s * ang, 3, 'X')
        # under-board
        mid = Vector((0, s * (sl / 2) * cos(ang), z0 + rise - (sl / 2) * sin(ang) - .03))
        box(g, L(*mid), (2 * X - .1, sl, .07), lin('#5c3b26'), Q)
        for r in range(rows):
            d = (r + .55) / rows * sl; x = -X - R.uniform(0, .15)
            while x < X:
                w = R.uniform(.26, .5); w = min(w, X + .08 - x)
                if w < .1: break
                sag = -.10 * (1 - ((x + w / 2) / X) ** 2)
                p = L(x + w / 2, s * d * cos(ang), z0 + rise - d * sin(ang) + .055 + sag * .6 + R.uniform(-.01, .02))
                T = Q @ Matrix.Rotation(-s * -.10 + R.uniform(-.03, .03), 3, 'X') @ Matrix.Rotation(R.uniform(-.05, .05), 3, 'Z')
                c = vary(pick(pal), .12)
                box(g, p, (w * .95, sl / rows * 1.35, .07), c, T, .012)
                x += w
    beam(g, L(-X - .15, 0, z0 + rise + .10), L(0, 0, z0 + rise + .02), .16, .14, vary(lin('#a8542a')), segs=2)
    beam(g, L(0, 0, z0 + rise + .02), L(X + .15, 0, z0 + rise + .10), .16, .14, vary(lin('#a8542a')), segs=2)
    for sx in (-1, 1):       # barge boards
        for s in (-1, 1):
            beam(g, L(sx * (X + .02), 0, z0 + rise + .03), L(sx * (X + .02), s * (sl * cos(ang) + .04), z0 + rise - sl * sin(ang) - .02), .08, .16, vary(pick(WOOD)))

def hut(x, y, a, w=2.4, d=2., h=1.6, z=None, rise=.95, g=None, base=True, chimney=True, pal=PALE):
    """front faces local -Y; a rotates it"""
    g = g or gH; z = H(x, y) + .02 if z is None else z
    M = rz(a); o = Vector((x, y, z)); L = lambda X, Y, Z: M @ Vector((X, Y, Z)) + o
    if base:
        for sx, sy, ax in ((0, -1, 0), (0, 1, 0), (-1, 0, 1), (1, 0, 1)):
            n = max(2, round((w if ax == 0 else d) / .45)); ln = (w if ax == 0 else d)
            for i in range(n):
                t = (i + .5) / n * ln - ln / 2
                p = L(t, sy * d / 2, .12) if ax == 0 else L(sx * w / 2, t, .12)
                box(g, p, (ln / n * .95, .34, R.uniform(.36, .5)) if ax == 0 else (.34, ln / n * .95, R.uniform(.36, .5)), vary(pick(ROCK)), M, .03, bevel=.05, segs=2)
    box(g, L(0, 0, h / 2), (w - .12, d - .12, h), lin('#6f4c33'), M)
    def wall(ax, s, ln, off):
        n = max(3, round(ln / .3))
        for i in range(n):
            t = (i + .5) / n * ln - ln / 2
            hh = h - .02 + (rise * max(0, 1 - abs(t) / (d / 2)) * .92 if ax else 0)
            p = (t, s * off, hh / 2 + .03) if ax == 0 else (s * off, t, hh / 2 + .03)
            box(g, L(*p), ((ln / n) * .93, .09, hh) if ax == 0 else (.09, (ln / n) * .93, hh), vary(pick(pal), .13), M, .008)
    wall(0, -1, w, d / 2); wall(0, 1, w, d / 2); wall(1, -1, d, w / 2); wall(1, 1, d, w / 2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(g, L(sx * w / 2, sy * d / 2, h / 2 + .02), (.17, .17, h + .12), vary(pick(WOOD)), M @ rz(R.uniform(-.1, .1)), .02, segs=2)
    for sy in (-1, 1): beam(g, L(-w / 2 - .22, sy * d / 2, h - .02), L(w / 2 + .22, sy * d / 2, h + .02), .15, .16, vary(pick(WOOD)))
    f = a - pi / 2
    dx = -w * .2 if w > 2 else 0
    door(g, L(dx, -d / 2 - .03, .05), f, .62, min(1.2, h - .2))
    if w > 2: window(g, L(w * .24, -d / 2 - .05, h * .55), f, .5, .5)
    window(g, L(w / 2 + .05, 0, h * .6), a, .45, .5); window(g, L(-w / 2 - .05, 0, h * .6), a + pi, .45, .5)
    shingle_roof(g, L, M, w / 2, d / 2, h, rise)
    lamp(L(dx + .55, -d / 2 - .22, h * .78)); beam(g, L(dx + .55, -d / 2, h * .78 + .2), L(dx + .55, -d / 2 - .3, h * .78 + .2), .04, .05, lin('#4a3226'))
    if chimney:
        for k in range(4): box(g, L(w * .28, d * .22, h + .5 + k * .27), (.36 - k * .015, .36 - k * .015, .26), vary(pick(ROCK)), M @ rz(R.uniform(-.12, .12)), .02, segs=2, bevel=.04)
        CHIM.append(L(w * .28, d * .22, h + 1.6)[:])
CHIM = []

def stairs(x, y, dirx, diry, z1, z0, w, run=.38, g=None, pal=SAND, rails=True):
    """from the lip (x,y,z1) descending along dir"""
    g = g or gP; n = max(2, round((z1 - z0) / .26)); a = math.atan2(diry, dirx); M = rz(a)
    for i in range(n):
        t = (i + .5) * run - .15; z = z1 - (i + 1) * (z1 - z0) / (n + 0) + .13
        hh = z - z0 + .3
        for k in range(3):
            q = (k - 1) * w / 3
            box(g, (x + dirx * t - diry * q, y + diry * t + dirx * q, z - .09), (run * 1.25, w / 3 * .97, .2), vary(pick(pal), .1), M, .018, segs=2, bevel=.035)
        box(g, (x + dirx * t, y + diry * t, z - .18 - hh / 2), (run * 1.02, w * .94, hh), vary(pick(ROCK)), M, .02)
    if rails:
        for s in (-1, 1):
            q = s * (w / 2 + .08); ln = n * run
            p0 = (x - dirx * .3 - diry * q, y - diry * .3 + dirx * q, z1); p1 = (x + dirx * (ln + .05) - diry * q, y + diry * (ln + .05) + dirx * q, z0)
            rail(gH, [p0, p1], .7, .85, r=.075)
            lamp((p1[0], p1[1], z0 + 1.05), 1.1)
def ladder(p0, p1, w=.5, side=(1, 0, 0)):
    p0, p1, s = Vector(p0), Vector(p1), Vector(side) * w / 2; c = vary(pick(WOOD))
    beam(gH, p0 - s, p1 - s, .08, .08, c); beam(gH, p0 + s, p1 + s, .08, .08, c)
    n = int((p1 - p0).length / .3)
    for i in range(1, n): q = p0.lerp(p1, i / n); beam(gH, q - s * 1.12, q + s * 1.12, .06, .06, vary(pick(WOOD)))
def barrel(x, y, z=None, s=1.):
    z = H(x, y) + .05 if z is None else z
    c = vary(pick(WOOD)); m = lin('#4d4a50')
    pr = [(.2, 0), (.24, .1), (.24, .1), (.27, .25), (.27, .35), (.24, .5), (.2, .6), (.17, .6), (.17, .56)]
    lathe(gH, (x, y, z), [(r * s, h * s, c * (1.15 if i % 2 else .95)) for i, (r, h) in enumerate(pr)], c, 12)
    for h, r in ((.14, .255), (.46, .255)): lathe(gH, (x, y, z), [(r * s, (h - .03) * s), (r * 1.04 * s, h * s), (r * s, (h + .03) * s)], m, 12, cap=False)
def crate(x, y, z=None, s=.45, a=0):
    z = H(x, y) + .05 if z is None else z; M = rz(a)
    box(gH, (x, y, z + s / 2), (s * .92,) * 3, vary(lin('#a87a49')), M)
    for i in (-1, 1):
        for j in (-1, 1):
            box(gH, M @ Vector((i * s / 2, j * s / 2, s / 2)) + Vector((x, y, z)), (.07, .07, s * 1.04), vary(pick(WOOD)), M)
            for q in (.04, .96):
                box(gH, M @ Vector((0, j * s / 2, s * q)) + Vector((x, y, z)), (s, .07, .07), vary(pick(WOOD)), M); box(gH, M @ Vector((i * s / 2, 0, s * q)) + Vector((x, y, z)), (.07, s, .07), vary(pick(WOOD)), M)

# =============================================================== mushrooms
PURPLE = (lin('#6a2fa8'), lin('#a23fd0'), lin('#c765e6'))
PINK = (lin('#a8327e'), lin('#dd4fa0'), lin('#f58cc4'))
RED = (lin('#a62c2c'), lin('#e2523f'), lin('#f98a63'))
def mcap(g, c, rad, hgt, pal, spots=14, seg=48, gills=True, lip=.16, wob=.05, tilt=(0, 0)):
    """domed cap with painted gradient, raised white spots and pleated gills; c = rim centre"""
    c = Vector(c); T = Matrix.Rotation(tilt[0], 3, 'X') @ Matrix.Rotation(tilt[1], 3, 'Y')
    def P(t, a, off=0.):    # t: 0 = apex .. 1 = rim
        th = t * pi * .56
        r = rad * sin(th) / sin(pi * .56) if t < .9 else rad * (sin(th) / sin(pi * .56) + .015)
        z = hgt * (cos(th) - cos(pi * .56)) / (1 - cos(pi * .56))
        k = 1 + wob * nz(cos(a) * 1.2 + c.x, sin(a) * 1.2 + c.y, 1.) * t
        n = Vector((cos(a) * sin(th) * hgt, sin(a) * sin(th) * hgt, cos(th) * rad)).normalized()
        return T @ (Vector((r * k * cos(a), r * k * sin(a), z + wob * rad * .5 * nz(cos(a) * 2, sin(a) * 2, c.x) * t)) + n * off) + c
    rows = 16 if seg > 30 else 8; V, C, F = [], [], []
    for i in range(rows + 1):
        t = max(.015, i / rows)
        for j in range(seg):
            a = 2 * pi * j / seg; p = P(t, a); V.append(p[:])
            q = 1 - t; cc = pal[0] + (pal[1] - pal[0]) * min(1, q * 2.2) if q < .45 else pal[1] + (pal[2] - pal[1]) * (q - .45) / .55
            C.append(cc * (1 + .22 * nz(cos(a) * 3, sin(a) * 3, t * 1.5)))
    for i in range(rows):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg; F.append((a, a + seg, b + seg, b))
    F.append(tuple(range(seg)))
    g.add(V, F, C, 1)
    # rolled lip + gills
    V, C, F = [], [], []; gs = seg * 2 if gills else seg
    ring = [(1., 0, 0), (.985, -lip * .75, 0), (.93, -lip, 0), (.90, -lip * .45, 0), (.80, .02, 1), (.55, .10, 1), (.30, .10, 1), (.16, .02, 1)]
    cu, cg, cd = pal[0] * .8, lin('#c9bfd8'), lin('#7f749b')
    for (rr, dz, gl) in ring:
        for j in range(gs):
            a = 2 * pi * j / gs; p = P(1, a) - c; p = T.inverted() @ p
            up = gl * (.075 * rad * (1 if j % 2 else -1)) * (1 if gills else 0) * min(1, (rr - .1) * 2)
            V.append((T @ Vector((p.x * rr, p.y * rr, p.z * (1 if not gl else rr) + dz * (rad / 3 if gl else 1) + up)) + c)[:])
            C.append((cu if not gl else (cg if j % 2 == 0 else cd) * (.6 + .5 * rr)))
    for i in range(len(ring) - 1):
        for j in range(gs):
            a, b = i * gs + j, i * gs + (j + 1) % gs; F.append((a, a + gs, b + gs, b))
    F = [f[::1] for f in F]
    g.add(V, F, C, 0)
    # spots
    done = []
    tries = 0
    while len(done) < spots and tries < 400:
        tries += 1
        t = R.uniform(.1, .9); a = R.uniform(0, 2 * pi); s = R.uniform(.045, .11) * (1.15 - .5 * t)
        q = Vector((t * cos(a), t * sin(a)));
        if any((q - d).length < s + e + .06 for d, e in done): continue
        done.append((q, s)); V, C, F = [], [], []; k = 12; el = R.uniform(.75, 1.25)
        for f, o in ((0, .10), (.6, .085), (.9, .05), (1, -.02)):
            for j in range(k):
                b = 2 * pi * j / k; u = q + Vector((cos(b) * el, sin(b) / el)) * s * f
                V.append(P(min(.985, max(.001, u.length)), math.atan2(u.y, u.x), o * min(1, rad * .28))[:]); C.append(lin('#fff4f4') * (.86 + .14 * (1 - f)))
        for i in range(3):
            for j in range(k): a_, b_ = i * k + j, i * k + (j + 1) % k; F.append((a_, a_ + k, b_ + k, b_))
        g.add(V, F, C, 1)
    return P
def shroom(g, x, y, z, h, r, pal, lean=0., spots=7):
    top = Vector((x + lean * cos(x * 9), y + lean * sin(x * 9), z + h))
    tube(g, [(x, y, z - .15), (x + lean * .1, y, z + h * .4), (top.x, top.y, top.z + r * .1)], [r * .30, r * .17, r * .2], lin('#e6d3bd'), 10, .04, col2=lin('#cdb4c4'))
    mcap(g, top, r, r * .75, pal, spots, 24 if r > .5 else 14, r > .5, lip=r * .1, tilt=(R.uniform(-.12, .12), R.uniform(-.12, .12)))

# ---- the great mushroom tower
gM = Group('MushroomTower'); TX, TY = -1.5, 5.8; TZ = H(TX, TY); TH = 8.2
def trad(z):   # radius along the stalk
    t = z / TH; return 2.45 - 1.25 * t ** .7 + .75 * max(0, t - .72) ** 1.2 * 3.2
lathe(gM, (TX, TY, TZ - .3), [(trad(z) - .13, z, lin('#6b5a50')) for z in np.linspace(0, TH + .3, 20)], None, 28)
z = 0.; row = 0
while z < TH - .1:        # courses of stone turning into timber staves
    stone = z < TH * .52; hh = R.uniform(.42, .6) if stone else 1.05
    r = trad(z + hh / 2); n = int(2 * pi * r / (.72 if stone else .36))
    for i in range(n):
        a = 2 * pi * (i + .5 * (row % 2)) / n + R.uniform(-.02, .02)
        if stone or R.random() < .97:
            col = vary(pick(['#a89680', '#978672', '#b5a48c', '#8a7b6c', '#a08e94'] if stone else ['#c2a57f', '#b19069', '#cdb38d', '#a5835d']), .1)
            lean = math.atan2(trad(z) - trad(z + hh), hh)
            box(gM, (TX + (r - .02) * cos(a), TY + (r - .02) * sin(a), TZ + z + hh / 2), (.26 + (R.uniform(0, .1) if stone else R.uniform(-.03, .03)), 2 * pi * r / n * .95, hh * (.95 if stone else 1.04)), col,
                rz(a) @ Matrix.Rotation(-lean, 3, 'Y'), .02, bevel=.05 if stone else .03, segs=2 if stone else 1)
    z += hh; row += 1
for zz in (TH * .53, TH * .80):   # iron/wood hoops
    r = trad(zz) + .17
    for i in range(18):
        a0, a1 = 2 * pi * i / 18, 2 * pi * (i + 1) / 18
        beam(gM, (TX + r * cos(a0), TY + r * sin(a0), TZ + zz), (TX + r * cos(a1), TY + r * sin(a1), TZ + zz), .13, .2, vary(pick(WOOD)))
CAPZ = TZ + TH + .1
mcap(gM, (TX, TY, CAPZ), 5.3, 3.5, PURPLE, 26, 72, lip=.32, wob=.10)
def tw(a, z, off=.0): r = trad(z) + off; return (TX + r * cos(a), TY + r * sin(a), TZ + z)
door(gM, tw(-pi / 2, .0, .12), -pi / 2, 1.0, 1.75, '#7d4aa8')
for a, zz, w, h in ((-pi / 2 - .1, 3.1, .75, 1.15), (-.75, 3.5, .62, 1.0), (-pi + .55, 3.3, .62, 1.), (-pi / 2 + .55, 5.6, .5, .8), (-pi / 2 - .75, 6.2, .5, .8), (pi / 2, 3.4, .7, 1.1), (.4, 5.9, .5, .8), (pi * .8, 5.6, .5, .8)):
    window(gM, tw(a, zz, .25), a, w, h, '#8d7c8f', True, '#ffd68a')
def balcony(a, zz, rx, ry, g=gM):
    """half-round deck braced off the stalk"""
    c = Vector(tw(a, zz, ry * .62)); M = rz(a - pi / 2)
    f = lambda x, y: (x / rx) ** 2 + (max(0, y) / ry) ** 2 <= 1 and y > -ry * .75
    deck(g, c, rx, ry, c.z, WOOD, a - pi / 2, .12, f)
    P = [M @ Vector((rx * .97 * cos(t), ry * .95 * sin(t), .05)) + c for t in np.linspace(-.15, pi + .15, 9)]
    rail(g, P, .55, .8)
    for s in (-1, 0, 1):
        q = M @ Vector((s * rx * .6, ry * .6, -.08)) + c; b = Vector(tw(a + s * .3, zz - 1.4, .05))
        tube(g, [b, (b + q) / 2 + Vector((0, 0, -.22)), q], [.12, .1, .08], vary(pick(WOOD)), 7, .08)
    lamp(M @ Vector((0, ry * .95, .85)) + c, 1.2)
    return c
b1 = balcony(-pi + .55, 2.55, 1.5, 1.35); b2 = balcony(-.75, 2.75, 1.25, 1.15); b3 = balcony(-pi / 2 + .55, 5.0, 1.0, .9)
# spiral stair up the stalk
for i in range(34):
    t = i / 33; a = -pi / 2 + .75 + t * 4.0; zz = .15 + t * 4.7
    if zz > 2.4 and abs(((a + .75) % (2 * pi))) < .5: continue
    p = Vector(tw(a, zz, .42)); box(gM, p, (.85, .32, .1), vary(pick(WOOD)), rz(a), .01)
    if i % 3 == 0:
        q = Vector(tw(a, zz, .8)); beam(gM, q, q + Vector((0, 0, .62)), .06, .06, vary(pick(WOOD)))
        if i: beam(gM, prev, q + Vector((0, 0, .6)), .05, .05, vary(pick(WOOD)))
        prev = q + Vector((0, 0, .6))
# hanging ropes, pulley, lanterns & dangling charms under the cap
ROPE = lin('#8a6a45')
for a, rr, ln in ((-.35, 4.2, 5.6), (-.2, 4.1, 4.4), (-2.2, 4.0, 2.4), (-1.35, 4.3, 1.8), (-2.75, 4.2, 3.0), (.6, 4.1, 3), (2.2, 4.1, 2.4), (1.4, 4.2, 3.4)):
    x, y = TX + rr * cos(a), TY + rr * sin(a); z1 = CAPZ - .05
    tube(gM, [(x, y, z1), (x + .03, y, z1 - ln * .5), (x, y, z1 - ln)], .028, ROPE, 5)
    if ln > 4: lathe(gM, (x, y, z1 - ln - .25), [(.05, 0), (.2, .08), (.2, .3), (.05, .38)], lin('#8b6a4c'), 10)
    else: lamp((x, y, z1 - ln - .15), 1.7)
# little mushroom turrets sprouting from the stalk
for a, zz, h, r in ((-pi - .15, 4.2, 1.5, 1.0), (.05, 4.4, 1.2, .85)):
    b = Vector(tw(a, zz, 0)); e = Vector(tw(a, zz + .35, 1.5));
    tube(gM, [b, (b + e) / 2 + Vector((0, 0, -.25)), e, e + Vector((0, 0, h))], [.3, .26, .3, .34], lin('#b99a78'), 10, .08)
    mcap(gM, e + Vector((0, 0, h)), r, r * .85, PURPLE if a < 0 and zz < 4.3 else PINK, 8, 28, lip=.1)
    window(gM, e + Vector((.02 * cos(-pi / 2), -.34, h * .5)), -pi / 2, .26, .42, '#6b4a35', True)
# small mushroom house in the terrace corner (reference 1)
def mush_house(x, y, s, pal, face=-pi / 2):
    z = H(x, y); g = gM
    lathe(g, (x, y, z - .1), [(.62 * s, 0, lin('#cbb296')), (.55 * s, .5 * s, lin('#e0c9ac')), (.5 * s, 1.1 * s, lin('#ead7bd')), (.62 * s, 1.5 * s, lin('#cbb296'))], None, 18, wob=.1)
    for i in range(12):
        a = i / 12 * 2 * pi; box(g, (x + .6 * s * cos(a), y + .6 * s * sin(a), z + .08), (.24 * s, .3 * s, .3 * s), vary(pick(ROCK)), rz(a), .02, segs=2)
    mcap(g, (x, y, z + 1.4 * s), 1.25 * s, 1.05 * s, pal, 10, 36, lip=.12 * s, tilt=(R.uniform(-.08, .08), R.uniform(-.08, .08)))
    door(g, (x + .56 * s * cos(face), y + .56 * s * sin(face), z + .03), face, .46 * s, .85 * s)
    a = face + .95; window(g, (x + .56 * s * cos(a), y + .56 * s * sin(a), z + .8 * s), a, .3 * s, .36 * s, '#6b4a35', True)
mush_house(-13.2, -4.2, 1.35, PURPLE, -pi / 3); mush_house(-15.7, -2.4, 1.0, PINK, -pi / 3); mush_house(15.9, -3.3, 1.15, RED, -pi * .65)
print('tower', gM.n)

# =============================================================== village
hut(2.5, .3, -.12, 2.7, 2.1, 1.75, rise=1.1); hut(-6.0, .5, .1, 2.4, 1.9, 1.6); hut(-9.6, .1, .35, 1.9, 1.7, 1.4, chimney=False)
hut(1.6, -3.9, -.25, 2.2, 1.8, 1.45, rise=.9); hut(-8.4, -4.6, .5, 2.2, 1.8, 1.45); hut(14.7, 1.7, -.35, 2.1, 1.7, 1.4)
# main stairs
sx, sy = edge_scan(-4, 0, 0, -1); stairs(sx, sy, 0, -1, 2.2, 0, 1.9)
sx, sy = edge_scan(-1.5, 2.8, 0, -1); stairs(sx, sy, 0, -1, 4.4, 2.2, 1.7, .30)
# fence along the terrace lips
def lip_fence(x0, x1, y, step=.8, gap=()):
    P = []
    for x in np.arange(x0, x1, step):
        ex, ey = edge_scan(x, y, 0, -1)
        if any(a < x < b for a, b in gap) or CE.kind[CE.cell(ex, ey + .55)] != 'grass':
            if len(P) > 1: rail(gH, P, .5, .8)
            P = []; continue
        P.append((ex, ey + .42, H(ex, ey + .55) + .03))
    if len(P) > 1: rail(gH, P, .5, .8)
lip_fence(-10.4, 4.2, 0, gap=((-5.4, -2.7),)); lip_fence(-5.4, 2.9, 4.2, gap=((-2.8, -.2),))
# stilted lookout on a twisted trunk (reference 2)
LX, LY = -8.3, 3.6; LZ = H(LX, LY); g = Group('Lookout')
bark, bark2 = lin('#8d6238'), lin('#c0955f')
tube(g, [(LX - .3, LY, LZ - .3), (LX + .25, LY - .1, LZ + 1.6), (LX - .25, LY + .1, LZ + 3.4), (LX, LY, LZ + 5.4)], [.75, .5, .42, .6], bark, 14, .12, 1.2, 8, bark2)
for i in range(6):
    a = i / 6 * 2 * pi + .3; tube(g, [(LX, LY, LZ + .7), (LX + .7 * cos(a), LY + .7 * sin(a), LZ + .25), (LX + 1.2 * cos(a), LY + 1.2 * sin(a), LZ - .15)], [.3, .2, .07], bark, 7, .1)
    tube(g, [(LX, LY, LZ + 4.1), (LX + .7 * cos(a), LY + .7 * sin(a), LZ + 4.7), (LX + 1.35 * cos(a), LY + 1.35 * sin(a), LZ + 5.45)], [.2, .14, .1], bark, 7, .1, col2=bark2)
deck(g, (LX, LY), 1.7, 1.6, LZ + 5.5, WOOD, .15, .13)
M = rz(.15); q = [M @ Vector((a * 1.62, b * 1.52, 0)) + Vector((LX, LY, LZ + 5.55)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
rail(g, q, .5, .7)
hut(LX, LY + .1, .15, 2.0, 1.7, 1.5, LZ + 5.56, .8, g, False, False)
ladder((LX + .95, LY - 1.75, LZ + .05), (LX + .75, LY - 1.62, LZ + 5.6))
for p in q[:4]: tube(gH, [p, p + Vector((0, 0, -R.uniform(.6, 1.3)))], .02, ROPE, 4, n=1); lamp(p + Vector((0, 0, -1.3)), 1.1) if p.y < LY else None
# rope bridge: tower terrace -> right cliff
gB = Group('Bridges')
def rope_bridge(a, b, sag=.7, w=.85):
    a, b = Vector(a), Vector(b); n = int((b - a).length / .26); d = (b - a); s = Vector((-d.y, d.x, 0)).normalized() * w / 2
    C = lambda t: a.lerp(b, t) + Vector((0, 0, -sag * 4 * t * (1 - t)))
    for i in range(n):
        t = (i + .5) / n; tan = (C(min(1, t + .02)) - C(max(0, t - .02))).to_track_quat('X', 'Z').to_matrix()
        if R.random() > .04: box(gB, C(t) + Vector((0, 0, R.uniform(-.015, .015))), (.21, w * R.uniform(.95, 1.12), .06), vary(pick(PALE + WOOD)), tan @ rz(R.uniform(-.05, .05)), .01)
    for k in (-1, 1):
        for h, r in ((-.03, .03), (.62, .035)): tube(gB, [C(t) + s * k + Vector((0, 0, h)) for t in np.linspace(0, 1, 9)], r, ROPE, 5, n=3)
        for i in range(0, n + 1, 2): p = C(i / n) + s * k; tube(gB, [p + Vector((0, 0, -.03)), p + Vector((0, 0, .62))], .017, ROPE, 4, n=1)
        for e in (a, b): box(gB, e + s * k * 1.15 + Vector((0, 0, .35)), (.16, .16, 1.15), vary(pick(WOOD)), None, .02, segs=2)
        lamp(a + s * k * 1.15 + Vector((0, 0, 1.06)), 1.1); lamp(b + s * k * 1.15 + Vector((0, 0, 1.06)), 1.1)
ax, ay = edge_scan(TX + 3.2, 5.6, 1, 0);
bx, by = edge_scan(12, 6.3, -1, 0)
rope_bridge((ax - .15, ay, H(ax - .7, ay) + .1), (bx + .25, by, H(bx + .8, by) + .1))
# stone arch bridge over the outflow
def arch_bridge(x0, x1, y, z, rise=.75, w=1.5):
    n = 13
    for i in range(n):
        t = (i + .5) / n; x = x0 + (x1 - x0) * t; zz = z + rise * sin(pi * t); sl = math.atan2(rise * pi * cos(pi * t), x1 - x0)
        M = Matrix.Rotation(-sl, 3, 'Y')
        for k in range(3): box(gB, (x, y + (k - 1) * w / 3, zz), ((x1 - x0) / n * 1.06, w / 3 * .96, .2), vary(pick(SAND), .1), M, .02, segs=2, bevel=.035)
        for s in (-1, 1):
            box(gB, (x, y + s * (w / 2 + .02), zz - .2), ((x1 - x0) / n * 1.05, .3, .42), vary(pick(ROCK)), M, .03, segs=2, bevel=.05)
            if i % 2 == 0: box(gB, (x, y + s * (w / 2 + .04), zz + .28), (.24, .24, .5), vary(pick(ROCK)), None, .03, segs=2)
        if i % 2 == 0 and i < n - 1:
            t2 = (i + 2.5) / n; x2 = x0 + (x1 - x0) * t2; z2 = z + rise * sin(pi * t2)
            for s in (-1, 1): beam(gB, (x, y + s * (w / 2 + .04), zz + .52), (x2, y + s * (w / 2 + .04), z2 + .52), .24, .13, vary(pick(SAND)), segs=2)
arch_bridge(8.5, 12.8, -9.5, .1)
for p in ((8.3, -10.5), (8.3, -8.5), (13.0, -10.4), (13.1, -8.5)): lamp((p[0], p[1], .85), 1.2); box(gB, (p[0], p[1], .35), (.3, .3, .8), vary(pick(ROCK)), None, .03, segs=2)
# dock + rowboat
g = gB
deck(g, (4.7, -5.0), 1.45, .55, .06, WOOD, 0.0, .1)
for x in (4.0, 4.9, 5.9):
    for s in (-1, 1): tube(g, [(x, -5 + s * .6, -1.6), (x, -5 + s * .6, .45)], [.09, .08], vary(pick(WOOD)), 7, .06, n=2)
lamp((6.05, -5.62, .75), 1.2); beam(g, (6.05, -5.62, 0), (6.05, -5.62, .6), .09, .09, vary(pick(WOOD)))
bo = Group('Boat'); V, F, C = [], [], []; N = 11
for i in range(N):
    t = i / (N - 1) * 2 - 1; w = .42 * (1 - abs(t) ** 2.6) + .02; up = .18 * t * t
    for (yy, zz, cc) in ((w, .32 + up, '#e8c48a'), (w * .92, .1 + up * .6, '#c4503a'), (w * .45, -.1 + up * .5, '#a33d2d'), (-w * .45, -.1 + up * .5, '#a33d2d'), (-w * .92, .1 + up * .6, '#c4503a'), (-w, .32 + up, '#e8c48a'), (-w * .82, .3 + up, '#d9b27a'), (-w * .4, .0 + up * .5, '#8d6540'), (w * .4, .0 + up * .5, '#8d6540'), (w * .82, .3 + up, '#d9b27a')):
        V.append((t * 1.05, yy, zz)); C.append(lin(cc) * (.9 + .15 * (i % 2)))
for i in range(N - 1):
    for j in range(10): a, b = i * 10 + j, i * 10 + (j + 1) % 10; F.append((a, a + 10, b + 10, b))
F += [tuple(range(10)), tuple(range((N - 1) * 10, N * 10))[::-1]]
bo.add(V, F, C); box(bo, (.1, 0, .22), (.2, .7, .05), vary(pick(WOOD))); box(bo, (-.45, 0, .24), (.2, .6, .05), vary(pick(WOOD)))
beam(bo, (-.5, -.5, .42), (.6, .15, .36), .05, .04, vary(pick(PALE)));
# ladder on right cliff, props
lx, ly = edge_scan(14.6, 5.6, 0, -1, 2); ladder((lx, ly - .75, H(lx, ly - .8) + .05), (lx, ly - .05, H(lx, ly + .6) + .5))
for x, y in ((-3.9 + 2, -3.4), (-1.6, -3.7), (4.2, -1.0), (-10.7, -4.2), (3.6, -4.2), (-3.0, 3.2), (13.3, 1.0), (-7.6, .1)): barrel(x, y, s=R.uniform(.9, 1.2))
for x, y in ((-2.1, -2.9), (3.7, -5.9), (-4.4, 4.3), (-7.2, -3.6), (.2, 1.2), (16.2, 1.5)): crate(x, y, s=R.uniform(.4, .6), a=R.random())
for x, y, a in ((-6.4, -6.6, 0), (.8, -6.8, pi), (-1.0, -9.4, pi / 2), (-11.2, -6.6, 0), (5.7, -9.8, pi / 2), (15.8, -6.4, pi), (-3.2, .9, pi), (1.4, 3.9, 0)): lamp_post(x, y, a=a)
rail(gH, [(-8.2, -9.2, .05), (-6.6, -10.4, .05), (-4.4, -11.0, .05), (-2.0, -11.1, .05)], .5, .8) if all(edge_r(x, y) < .95 for x, y in ((-8.2, -9.2), (-6.6, -10.4), (-4.4, -11), (-2, -11.1))) else None
# well on the plaza
wx, wy = -4.6, -7.9
for k in range(3):
    for i in range(11): a = (i + .5 * k) / 11 * 2 * pi; box(gH, (wx + .62 * cos(a), wy + .62 * sin(a), .2 + k * .24), (.24, .36, .24), vary(pick(ROCK)), rz(a), .02, segs=2, bevel=.04)
lathe(gH, (wx, wy, .35), [(.55, 0), (.02, .001)], lin('#2f8fa8'), 14, 1, False)
for s in (-1, 1): beam(gH, (wx + s * .66, wy, .6), (wx + s * .66, wy, 1.95), .11, .11, vary(pick(WOOD)))
beam(gH, (wx - .8, wy, 1.5), (wx + .8, wy, 1.5), .1, .1, vary(pick(WOOD))); tube(gH, [(wx, wy, 1.5), (wx, wy, 1.0)], .02, ROPE, 4, n=1); lathe(gH, (wx, wy, .8), [(.1, 0), (.14, .22), (.11, .22), (.1, .1)], vary(pick(WOOD)), 10)
shingle_roof(gH, lambda x, y, z: Vector((wx + x, wy + y, z)), Matrix.Identity(3), .7, .5, 1.85, .45, .2)
# market stall
stx, sty = -.2, -8.6 + .9
for sx in (-1, 1):
    for sy in (-1, 1): beam(gH, (stx + sx * .85, sty + sy * .45, .1), (stx + sx * .85, sty + sy * .45, 1.75 - .25 * (sy < 0)), .09, .09, vary(pick(WOOD)))
box(gH, (stx, sty - .25, .7), (1.8, .6, .1), vary(pick(WOOD)))
for i in range(8):
    x = stx - 1 + (i + .5) * .25; box(gH, (x, sty - .1, 1.72), (.255, 1.35, .05), lin('#f4ead8') if i % 2 else lin('#d8513c'), Matrix.Rotation(.22, 3, 'X'), .0)
for i in range(16): blob(gH, (stx - .75 + (i % 8) * .21, sty - .4 + .2 * (i // 8), .81), .085, pick(['#e8622f', '#f2b233', '#b8433f', '#7fae3a']), 1, .05)
# bunting between posts
def bunting(a, b, n=9, sag=.45):
    a, b = Vector(a), Vector(b); C = lambda t: a.lerp(b, t) + Vector((0, 0, -4 * sag * t * (1 - t)))
    tube(gH, [C(t) for t in np.linspace(0, 1, 7)], .014, ROPE, 4, n=3)
    d = (b - a).normalized()
    for i in range(n):
        p = C((i + .5) / n); c = pick(['#e2523f', '#f2b233', '#a23fd0', '#3fa7c9', '#f4ead8'])
        gH.add([(p - d * .1)[:], (p + d * .1)[:], (p + Vector((0, 0, -.27)))[:], (p - d * .1 + Vector((.004, .004, 0)))[:], (p + d * .1 + Vector((.004, .004, 0)))[:], (p + Vector((.004, .004, -.27)))[:]], [(0, 1, 2), (5, 4, 3)], c)
bunting((-6.4, -6.6, 1.7), (-1.0, -9.4, 1.7), 13); bunting((-6.4, -6.6, 1.7), (-5.0, -3.0, 3.0), 9); bunting((.8, -6.8, 1.7), (-3.0, -3.0, 3.0), 10)

# =============================================================== people
gF = Group('Folk')
def person(x, y, a, coat, scarf, hat, s=1., pack=True, z=None):
    z = H(x, y) + .16 if z is None else z; M = rz(a); L = lambda X, Y, Z: M @ Vector((X * s, Y * s, Z * s)) + Vector((x, y, z)); sk = lin('#f0b48c')
    for k in (-1, 1):
        tube(gF, [L(k * .075, 0, .06), L(k * .08, 0, .34)], .052 * s, lin('#4a5a78'), 8, n=2); blob(gF, L(k * .08, -.03, .05), .075 * s, lin('#5a3522'), 1, 0, (1, 1.4, .75))
        tube(gF, [L(k * .14, 0, .62), L(k * .22, -.02, .5), L(k * .2, -.09, .38)], .042 * s, lin(coat) * .85, 7, n=3); blob(gF, L(k * .2, -.1, .36), .045 * s, sk, 1, 0)
    lathe(gF, L(0, 0, .3), [(.17 * s, 0), (.16 * s, .12 * s), (.13 * s, .3 * s), (.08 * s, .4 * s)], lin(coat), 12)
    lathe(gF, L(0, 0, .4), [(.166 * s, 0), (.166 * s, .05 * s)], lin('#4b2f1f'), 12, cap=False)
    lathe(gF, L(0, 0, .64), [(.1 * s, 0), (.125 * s, .04 * s), (.1 * s, .09 * s)], lin(scarf), 10); beam(gF, L(.04, .1, .68), L(.07, .24, .5), .06, .03, lin(scarf))
    blob(gF, L(0, 0, .83), .15 * s, sk, 2, 0, (1, 1, 1.05), shade=.1); blob(gF, L(0, .035, .87), .155 * s, lin('#5b3420'), 2, .05)
    for k in (-1, 1): blob(gF, L(k * .055, -.142, .83), .018 * s, lin('#22181a'), 1, 0)
    lathe(gF, L(0, 0, .9), [(.23 * s, 0), (.24 * s, .025 * s), (.13 * s, .05 * s), (.12 * s, .15 * s), (.05 * s, .2 * s)], lin(hat), 14)
    if pack: box(gF, L(0, .17, .52), (.22 * s, .13 * s, .26 * s), lin('#9a6236'), M, .01, segs=2); tube(gF, [L(-.13, .17, .68), L(.13, .17, .68)], .05 * s, lin('#d9c08c'), 8, n=1)
person(-3.0, -10.1, 2.8, '#2f6fb5', '#e2432f', '#f3efe6', 1.05); person(.2, -6.9 + .15, .4, '#6d9a3c', '#f2b233', '#a8542a', .95, False); person(-1.3, -8.7, -1.2, '#c4503a', '#f4ead8', '#6b4a8a', .9, False)
person(10.6, -9.5, -.4, '#8a4fb0', '#f2b233', '#d9b45c', .95, True, .95); person(-9.0, -1.4, .2, '#d18a35', '#2f6fb5', '#5b3a25', .95, False)
person(b1.x - .3, b1.y - .4, -.7, '#3f8f86', '#f4ead8', '#c4503a', .9, False, b1.z + .06)
print('village', gH.n)

# =============================================================== trees & plants
gW = Group('TreeTrunks'); gL = Group('Foliage', uv=True)
GREEN = ('#3f7a2c', '#6fae3c', '#a5d356'); DEEP = ('#2c6335', '#4c9142', '#83bf55'); ORANGE = ('#c44a1c', '#f07a26', '#ffb43a'); GOLD = ('#d18a1e', '#f5b52e', '#ffe064'); PINKT = ('#b03a86', '#e764ae', '#ffb0d6')
def crown(c, rad, pal, n, br, sub=2, sway=.6):
    """cauliflower crown made of many lumpy puffs, flecked with loose leaves"""
    c = np.array(c); rad = np.array(rad); a, b, d = [lin(p) for p in pal]; B = []
    for i in range(n):
        zf = 1 - 1.55 * (i + .5) / n; rr = math.sqrt(max(0, 1 - zf * zf)); an = i * 2.39996 + R.uniform(-.25, .25)
        v = np.array([rr * cos(an), rr * sin(an), zf]) * R.uniform(.72, .95); B.append((v, br * R.uniform(.8, 1.25)))
    B += [(np.array([R.uniform(-.4, .4), R.uniform(-.4, .4), R.uniform(-.2, .5)]), br * 1.5) for _ in range(max(2, n // 7))]
    for v, r in B:
        t = v[2] * .5 + .5 + R.uniform(-.13, .13); k = a + (b - a) * min(1, t * 1.7) if t < .6 else b + (d - b) * min(1, (t - .6) * 1.8)
        p = c + v * rad; blob(gL, p, r, k * .8, sub, .22, (1, 1, .88), 2, 2.0, np.clip(k * 1.25, 0, 1), sway)
        m = int(46 * (r / .8) ** 1.6) + 6          # leaf flecks roughen the silhouette
        V, F, C, U = [], [], [], []
        for _ in range(m):
            u = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(.35, 1))).normalized(); e = u.orthogonal().normalized(); e = Matrix.Rotation(R.uniform(0, 6.3), 3, u) @ e; f = u.cross(e); s = R.uniform(.05, .11) * min(1.2, .6 + r * .5)
            q = Vector(p) + Vector((u.x, u.y, u.z * .88)) * r * R.uniform(.98, 1.05); q0 = len(V)
            V += [(q - e * s)[:], (q + f * s * .45 + u * s * .5)[:], (q + e * s + u * s * .7)[:], (q - f * s * .45 + u * s * .5)[:]]; F.append((q0, q0 + 1, q0 + 2, q0 + 3))
            cc = np.clip(k * R.uniform(1.0, 1.6) * (.75 + .35 * max(0, u.z)), 0, 1); C += [cc] * 4; U += [(sway * 1.3, R.random())] * 4
        gL.add(V, F, C, 2, U)
def tree(x, y, z, h, rad, pal, n=26, br=.75, trunk=.35, lean=(0, 0), wood=('#7a4a2a', '#b98450'), roots=5, sub=2):
    w0, w1 = lin(wood[0]), lin(wood[1]); top = Vector((x + lean[0], y + lean[1], z + h)); j = lambda s: R.uniform(-s, s)
    P = [(x, y, z - .3), (x + lean[0] * .1 + j(.25) * trunk * 3, y + j(.2) * trunk * 3, z + h * .3), (x + lean[0] * .6 - j(.2) * trunk * 3, y + lean[1] * .5, z + h * .65), top]
    tube(gW, P, [trunk * 1.35, trunk * .85, trunk * .7, trunk * .5], w0, 12 if trunk > .25 else 7, .13, 1.5, 7, w1)
    for i in range(roots):
        a = i / roots * 2 * pi + j(.3); l = trunk * R.uniform(2.2, 3.4)
        tube(gW, [(x, y, z + trunk * 1.4), (x + l * .5 * cos(a), y + l * .5 * sin(a), z + trunk * .35), (x + l * cos(a), y + l * sin(a), z - .2)], [trunk * .6, trunk * .4, trunk * .12], w0, 7, .1)
    c = top + Vector((0, 0, rad[2] * .55)); m = 7 if trunk > .3 else 4
    for i in range(m):
        a = i / m * 2 * pi + j(.3); e = c + Vector((cos(a) * rad[0] * .62, sin(a) * rad[1] * .62, j(.2) * rad[2])); s = Vector(P[2]).lerp(top, R.uniform(.35, 1))
        tube(gW, [s, s.lerp(e, .5) + Vector((0, 0, -rad[2] * .12)), e], [trunk * .4, trunk * .25, trunk * .12], w0, 7, .1, col2=w1)
    crown(c, rad, pal, n, br, sub)
def vine(p, ln, g=None):
    x, y, z = p; pts = [(x, y, z)] + [(x + R.uniform(-.09, .09), y + R.uniform(-.09, .09), z - ln * t) for t in (.35, .7, 1)]
    S = tube(gL, pts, [.025, .02, .012], lin('#4c7a2c'), 4, n=4, mat=2, sway=1.)
    for i, q in enumerate(S[1:]):
        for s in (-1, 1):
            k = .1 * (1.2 - i / len(S)); gL.add([q[:], (q + Vector((s * k, .03, -.02)))[:], (q + Vector((s * k * 1.3, 0, -k * 1.2)))[:], (q + Vector((s * .02, 0, -k)))[:]], [(0, 1, 2, 3)], pick(['#6fae3c', '#8cc44a', '#4c8a33']), 2, [(i / len(S), .3)] * 4)
# the giant double-crowned tree, left cliff
gx, gy = -14.0, 4.2; gz = CE.lev[CE.cell(gx, gy)]
tree(gx, gy, gz, 5.2, (4.0, 3.7, 2.5), GREEN, 62, 1.05, .78, (.5, -.2), roots=8, sub=3)
tree(-15.6, .6, H(-15.6, .6), 2.9, (2.7, 2.5, 1.7), DEEP, 36, .84, .5, (-.7, -.4), roots=6, sub=3)
tube(gW, [(gx + .3, gy, gz + 2.6), (gx + 1.7, gy - .9, gz + 2.8), (gx + 2.7, gy - 1.3, gz + 3.8)], [.35, .22, .15], lin('#7a4a2a'), 9, .12, col2=lin('#b98450')); crown((gx + 2.7, gy - 1.3, gz + 4.05), (.9, .85, .45), GREEN, 11, .42)
lamp((gx + 2.0, gy - 1.1, gz + 1.9), 1.5); tube(gH, [(gx + 2.0, gy - 1.1, gz + 3.0), (gx + 2.0, gy - 1.1, gz + 2.1)], .02, ROPE, 4, n=1)
for _ in range(12): a = R.uniform(0, 6.3); vine((gx + .5 + 3.3 * cos(a), gy - .2 + 3.0 * sin(a), gz + 5.7), R.uniform(1, 2.6))
# autumn trees, right cliff
tree(13.9, 7.4, CE.lev[CE.cell(13.9, 7.4)], 3.6, (3.4, 3.2, 2.3), ORANGE, 50, 1.0, .6, (.3, -.2), ('#5d3a28', '#94663f'), 7, 3)
tree(9.4, 7.4, H(9.4, 7.4), 2.5, (1.9, 1.8, 1.6), ORANGE, 28, .72, .33, (-.3, 0), ('#5d3a28', '#94663f'))
tree(16.6, 5.2, H(16.6, 5.2), 1.9, (1.5, 1.4, 1.2), GOLD, 20, .62, .28, (.3, 0))
SM = [(4.2, 2.4, 1.6, 1.15, ORANGE), (-10.8, 3.0, 1.5, 1.0, GOLD), (-4.6, 7.6, 1.5, 1.1, DEEP), (-11.3, -1.2, 1.4, .95, ORANGE), (5.0, -1.4, 1.3, .9, GREEN), (4.6, -7.5, 1.3, .85, ORANGE), (-10.4, -10.1, 1.4, .9, GREEN),
      (15.0, -8.2, 1.5, 1.1, PINKT), (17.4, -1.3, 1.6, 1.15, GREEN), (-16.6, -5.2, 1.7, 1.2, GREEN), (-11.6, -8.0, 1.5, 1.1, GOLD), (7.4, 1.0, 1.3, .85, PINKT), (2.6, 9.2, 1.6, 1.2, ORANGE), (-7.2, 9.0, 1.7, 1.25, GREEN),
      (17.0, 2.6, 1.3, .9, ORANGE), (8.6, 10.0, 1.4, 1.0, DEEP), (-.2, 11.0, 1.4, 1.0, GOLD), (4.3, -11.2, 1.2, .8, PINKT), (-12.0, 7.8, 1.6, 1.1, DEEP), (6.2, 4.6, 1.5, 1.05, GREEN)]
def okay(x, y, m=.95): return edge_r(x, y) < m and CE.kind[CE.cell(x, y)] == 'grass'
for x, y, h, r, p in SM:
    if edge_r(x, y) < .97 and CE.kind[CE.cell(x, y)] != 'pool': tree(x, y, H(x, y), h, (r, r, r * .8), p, 15, r * .5, .15, (R.uniform(-.2, .2), R.uniform(-.2, .2)), roots=4)
print('trees', gL.n)

free = lambda x, y, m=.95: okay(x, y, m) and path(x, y) < -.12 and math.hypot(x - TX, y - TY) > 2.9
HUTS = [(2.5, .3), (-6, .5), (-9.6, .1), (1.6, -3.9), (-8.4, -4.6), (14.7, 1.7), (-13.2, -4.2), (-15.7, -2.4), (15.9, -3.3)]
clear = lambda x, y: all(math.hypot(x - a, y - b) > 1.55 for a, b in HUTS)
def spot(m=.95):
    while True:
        x, y = R.uniform(-20, 20), R.uniform(-14, 14)
        if free(x, y, m) and clear(x, y): return x, y, CE.lev[CE.cell(x, y)] + .07
gK = Group('Plants', uv=True)
# grass tufts
for _ in range(3000):
    x, y, z = spot(.985); V, F, C, U = [], [], [], []; big = R.random() < .22; c = GRASS1 * R.uniform(.7, 1.25) + (GRASS3 - GRASS1) * R.random() * .6
    for k in range(5 if big else 4):
        a = R.uniform(0, 6.3); h = R.uniform(.28, .5) if big else R.uniform(.12, .26); w = .03 + h * .05; l = h * R.uniform(.2, .6); s = Vector((-sin(a), cos(a), 0)) * w; d = Vector((cos(a), sin(a), 0)); b = Vector((x, y, z - .03)) + d * R.uniform(0, .06); q = len(V)
        V += [(b - s)[:], (b + s)[:], (b + d * l * .4 + s * .7 + Vector((0, 0, h * .6)))[:], (b + d * l * .4 - s * .7 + Vector((0, 0, h * .6)))[:], (b + d * l + Vector((0, 0, h)))[:]]
        F += [(q, q + 1, q + 2, q + 3), (q + 3, q + 2, q + 4)]; C += [c * .5, c * .5, c, c, np.clip(c * 1.45, 0, 1)]; U += [(0, 0), (0, 0), (.5, .2), (.5, .2), (1, .2)]
    gK.add(V, F, C, 2, U)
def leaf(p, a, ln, w, up, c, g=gK):
    p = Vector(p); d = Vector((cos(a), sin(a), 0)); s = Vector((-sin(a), cos(a), 0)); V, C, U, F = [], [], [], []
    for i, t in enumerate((0, .3, .65, 1)):
        q = p + d * ln * t + Vector((0, 0, up * (t * 1.6 - t * t * 1.05))); ww = w * sin(pi * (.15 + .85 * t)) * (1 if i < 3 else .05)
        V += [(q - s * ww)[:], (q + Vector((0, 0, -w * .35)))[:], (q + s * ww)[:]]; C += [c * (1.1 + .3 * t), c * (.65 + .3 * t), c * (1.1 + .3 * t)]; U += [(t * .7, .4)] * 3
    for i in range(3): F += [(3 * i, 3 * i + 1, 3 * i + 4, 3 * i + 3), (3 * i + 1, 3 * i + 2, 3 * i + 5, 3 * i + 4)]
    g.add(V, F, C, 2, U)
def flower(x, y, z, s, col, kind):
    h = s * R.uniform(.5, .95); tube(gK, [(x, y, z - .05), (x + R.uniform(-.05, .05), y, z + h)], .022 * s + .006, lin('#4f8a34'), 4, n=2, mat=2, sway=.6); a0 = R.uniform(0, 6)
    for k in range(3): leaf((x, y, z), a0 + k * 2.1, s * .4, s * .06, s * .28, lin('#5f9e38') * R.uniform(.8, 1.2))
    c = lin(col)
    if kind == 0:     # open bloom, two rings of petals
        for rr, n, up in ((.42, 7, .10), (.28, 5, .22)):
            for k in range(n): leaf((x, y, z + h), a0 + k * 2 * pi / n + rr, s * rr, s * .13, s * up, c * (1.15 if rr < .3 else .9))
        blob(gK, (x, y, z + h + s * .07), s * .08, lin('#ffd24a'), 1, .05, mat=2, sway=.6)
    elif kind == 1:   # tulip cup
        for k in range(5): leaf((x, y, z + h - s * .03), a0 + k * 2 * pi / 5, s * .17, s * .12, s * .42, c * R.uniform(.85, 1.2))
    else:             # lavender-like spire
        for k in range(9): blob(gK, (x + R.uniform(-.03, .03) * s, y + R.uniform(-.03, .03) * s, z + h * .5 + k * s * .075), s * .075 * (1.25 - k * .09), c * (1 + k * .05), 1, .1, mat=2, sway=.6)
FL = ['#f2672a', '#ff9a2e', '#e8386a', '#c93fc0', '#8a55d8', '#ffd040', '#ff7fb0', '#f4f0ff']
for _ in range(75):
    x, y, z = spot(.94); c = R.choice(FL); kd = R.choice((0, 0, 1, 2));
    for _ in range(R.randint(2, 5)):
        X, Y = x + R.gauss(0, .3), y + R.gauss(0, .3)
        if free(X, Y): flower(X, Y, z, R.uniform(.4, .75), c, kd)
for x, y, c in ((-8.8, -8.6, '#f2672a'), (-7.7, -9.2, '#e8386a'), (3.4, -10.4, '#ff9a2e'), (6.3, -10.2, '#c93fc0'), (-12.6, -6.5, '#8a55d8'), (14, -8.9, '#f2672a'), (16.5, -5.6, '#ffd040'), (.6, -11.2, '#8a55d8'), (-5.9, -10.6, '#ff9a2e')):
    if okay(x, y, .97): flower(x, y, .05, 1.35, c, 0); flower(x + .45, y + .2, .05, 1.0, c, 0)
for _ in range(26):  # agave / broad-leaf clumps
    x, y, z = spot(.93); n = 11; c = pick(['#4f9a3a', '#7ab53c', '#3f8a55']); s = R.uniform(.5, .95)
    for k in range(n): leaf((x, y, z), k * 2.4, s * R.uniform(.7, 1), s * .13, s * R.uniform(.4, 1.0), c * R.uniform(.8, 1.2))
for _ in range(46):
    x, y, z = spot(.94); p = R.choice((PURPLE, PINK, RED, RED))
    for k in range(R.randint(1, 3)): shroom(gM, x + R.uniform(-.35, .35) * (k > 0), y + R.uniform(-.35, .35) * (k > 0), z, R.uniform(.22, .55), R.uniform(.13, .3), p, .05, 5)
for x, y, h, r, p in ((-17.2, -.9, 2.2, .95, PURPLE), (-10.2, -9.2, 1.5, .75, PINK), (17.5, -4.9, 1.9, .85, PURPLE), (3.2, 8.0, 1.9, .9, PINK), (-6.6, 6.7, 2.0, .9, PURPLE), (6.7, -11.4, 1.1, .6, RED), (11.8, 9.6, 1.6, .7, PURPLE), (-17.6, 2.6, 1.7, .8, RED)):
    if edge_r(x, y) < .97 and CE.kind[CE.cell(x, y)] != 'pool': shroom(gM, x, y, H(x, y), h, r, p, .18, 9)
# bushes, boulders
for _ in range(34):
    x, y, z = spot(.94); p = R.choice((GREEN, DEEP, ORANGE, PINKT, GOLD, GREEN)); s = R.uniform(.35, .65); crown((x, y, z + s * .35), (s, s, s * .6), p, 7, s * .5, 2, .25)
for _ in range(70): x, y, z = spot(.96); rock(gR, (x, y, z), R.uniform(.12, .42), vary(pick(ROCK)), .8)
n = 0
while n < 62:       # shoreline boulders
    a = R.uniform(0, 6.3); rr = R.uniform(.9, 1.1); x, y = 8.6 + 5.3 * rr * cos(a), -4.4 + 3.9 * rr * sin(a)
    if abs(x - 10.6) < 1.7 and (y < -6.5 or y > -2.2) or abs(y + 5) < 1.1 and x < 5 or edge_r(x, y) > .94: continue
    rock(gR, (x, y, R.uniform(-.45, .0)), R.uniform(.25, .62), vary(pick(ROCK)), .8); n += 1
for _ in range(9): a = R.uniform(0, 6.3); r = R.uniform(0, .7); lx_, ly_ = 7.6 + 3.5 * r * cos(a), -3.6 + 2.4 * r * sin(a); lathe(gK, (lx_, ly_, POOL_Z + .03), [(.02, .015, lin('#9ccc55')), (.2, .01, lin('#6fae3c')), (.26, .03, lin('#4c8a33'))], None, 12, 2, False); flower(lx_, ly_, POOL_Z - .05, .3, '#ff9fd0', 0) if _ % 2 else None
# vines over the island's rim and cliffs
k = 0
while k < 95:
    a = R.uniform(0, 6.283); r = 1.
    x, y = cos(a) * AX, sin(a) * AY
    while edge_r(x, y) > .985: x *= .99; y *= .99
    if CE.kind[CE.cell(x, y)] == 'pool': k += 1; continue
    vine((x * 1.012, y * 1.012, H(x, y) - .05), R.uniform(.8, 3.2)); k += 1
for _ in range(26):       # exposed roots under the island
    a = R.uniform(0, 6.283); r = R.uniform(.35, .85); x, y = r * AX * cos(a), r * AY * sin(a); z = CE.bot[CE.cell(x, y)] + .4; ln = R.uniform(1, 2.6)
    tube(gW, [(x, y, z), (x + R.uniform(-.4, .4), y + R.uniform(-.4, .4), z - ln * .5), (x + R.uniform(-.5, .5), y + R.uniform(-.5, .5), z - ln)], [.12, .06, .015], lin('#6b4a35'), 6, .1)

# =============================================================== water
gQ = Group('WaterPool', uv=True); st = .22; xs = np.arange(2.2, 15.4, st); ys = np.arange(-14, .6, st)
pool = np.array([i for i in CE.poly if CE.kind[i] == 'pool']); land = np.array([i for i in range(len(CE.P)) if i not in set(pool)])
kp, kl = cKDTree(CE.P[pool]), cKDTree(CE.P[land]); ix = {}; V, U, F = [], [], []
def shore(x, y):
    d1, a = kp.query((x, y)); d2, b = kl.query((x, y)); return (d2 ** 2 - d1 ** 2) / (2 * np.linalg.norm(CE.P[pool[a]] - CE.P[land[b]]))
for i, x in enumerate(xs):
    for j, y in enumerate(ys):
        s = shore(x, y)
        if s > -.45 and edge_r(x, y) < 1.0 - (0 if s > .1 else .02): ix[i, j] = len(V); V.append((x, y, POOL_Z)); U.append((max(-1, min(3, s)) * .25 + .25, 0))
for (i, j) in ix:
    q = [ix.get(k) for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
    if None not in q: F.append(tuple(q))
gQ.add(V, F, lin('#27c5dd'), 4, U)
gY = Group('Waterfalls', uv=True)
def fall(x, y, z, vy, width, zend, ground=None, spread=1.):
    """simulate a sheet of water: run along the ledge, go ballistic at the lip"""
    P = [Vector((x, y, z))]; v = Vector((0, vy, 0)); p = P[0].copy(); air = False; hits = []
    for _ in range(2000):
        dt = .02; gz_ = max(ground(p.x + o, p.y + v.y * dt - q) for o in (-.6, 0, .6) for q in (0, .12)) + .32 if ground else -99
        if p.z > gz_ + .05: v.z -= 9 * dt * 1.0; air = True
        p = p + v * dt
        if p.z <= gz_:
            if air and abs(v.z) > 3: hits.append(p[:])
            p.z = gz_; v.z = 0; air = False
        if (p - P[-1]).length > .16: P.append(p.copy())
        if p.z < zend: break
    V, U, F, d, K = [], [], [], 0., 9; N = len(P)
    for i, p in enumerate(P):
        if i: d += (p - P[i - 1]).length
        t = (P[min(i + 1, N - 1)] - P[max(0, i - 1)]).normalized(); nrm = Vector((0, -t.z, t.y)) if t.y else Vector((0, 1, 0)); nrm = Vector((0, t.z, -t.y))
        for k in range(K):
            u = k / (K - 1); w = width * (1 + (spread - 1) * i / N); bow = .16 * (1 - (2 * u - 1) ** 2) + .07 * nz(u * 5, d * .35, 2)
            V.append((p + Vector(((u - .5) * w, 0, 0)) - nrm * bow)[:]); U.append((u, d * .1))
    for i in range(N - 1):
        for k in range(K - 1): a = i * K + k; F.append((a, a + 1, a + K + 1, a + K))
    gY.add(V, F, lin('#8fe6f2'), 5, U); return hits + [P[-1][:]]
ground = lambda x, y: H(x, y) if CE.kind[CE.cell(x, y)] != 'pool' else -9
splash = fall(FX, 5.0, 6.9, -1.25, 1.5, POOL_Z, ground, 1.25)
yy = -8.
while edge_r(10.6, yy) < 1: yy -= .05
fall(10.6, yy + 1.1, POOL_Z + .03, -2.7, 2.5, -19, lambda x, y: POOL_Z - .16 if y > yy + .15 else -99, 1.45)

# =============================================================== satellites
def islet(name, r, loc, deco):
    g = Group(name, uv=True); global gW, gL, gM, H
    er = lambda x, y: math.hypot(x, y) / r / (1 + .25 * nz(x / r * 1.3 + loc[0], y / r * 1.3, 2))
    c = Cells(0, 0, r * 1.9, r * 1.9, .85, lambda x, y: er(x, y) < 1, lambda s, i, x, y: (.5, 'rock', 0) if R.random() < .12 and er(x, y) > .6 else (-.03, 'grass', 0), lambda x, y: -(1.2 + 1.7 * r * (1 - er(x, y) ** 1.5)) + R.uniform(-.7, .4))
    c.rocks(g); c.surface(g, lambda x, y: -1); sv = gW, gL, gM; gW = gL = gM = g; deco(g); gW, gL, gM = sv
    for _ in range(14): a = R.uniform(0, 6.3); vine_at(g, r * .97 * cos(a), r * .97 * sin(a))
    LOC[name] = loc
def vine_at(g, x, y):
    global gL; s = gL; gL = g; vine((x, y, 0), R.uniform(.6, 1.6)); gL = s
LOC = {}
islet('Islet_A', 2.3, (-25, -5, 4.5), lambda g: (tree(.2, .3, 0, 1.9, (1.6, 1.5, 1.2), PINKT, 22, .62, .26), shroom(g, -1.2, -.6, 0, .7, .42, PURPLE), shroom(g, 1.2, -.9, 0, .5, .3, RED)))
islet('Islet_B', 1.9, (24.5, -8, 6.5), lambda g: (shroom(g, 0, 0, 0, 2.6, 1.6, PURPLE, .3, 14), shroom(g, .9, -.9, 0, .8, .45, PINK), rock(g, (-1, -.6, .1), .35, vary(pick(ROCK)))))
islet('Islet_C', 1.4, (22.5, 8, -4), lambda g: tree(0, 0, 0, 1.4, (1.1, 1., .9), GOLD, 15, .5, .17))
islet('Islet_D', 1.2, (-22, 6, -5), lambda g: tree(0, 0, 0, 1.2, (.95, .9, .8), ORANGE, 14, .45, .15))

# =============================================================== hot-air balloons, clouds, spires
def balloon(name, cols, loc):
    g = Group(name); LOC[name] = loc; G, S = 12, 4; c = [lin(k) for k in cols]
    pr = [(.30, 0), (.42, .25), (.80, .80), (1.12, 1.35), (1.28, 1.85), (1.25, 2.3), (1.02, 2.72), (.62, 3.0), (.2, 3.12), (.01, 3.13)]
    zz = np.linspace(0, len(pr) - 1, 22); rs = np.interp(zz, range(len(pr)), [p[0] for p in pr]); hs = np.interp(zz, range(len(pr)), [p[1] for p in pr])
    for i in range(G):
        V, C, F = [], [], []
        for r, h in zip(rs, hs):
            for s in range(S + 1):
                a = (i + s / S) / G * 2 * pi; k = r * (1 + .055 * sin(pi * s / S)); V.append((k * cos(a), k * sin(a), h + .9)); cc = c[i % 2]; cc = c[2] if 1.52 < h < 1.98 else cc; C.append(cc)
        for a in range(21):
            for s in range(S): b = a * (S + 1) + s; F.append((b, b + 1, b + S + 2, b + S + 1))
        g.add(V, F, C, 1)
    lathe(g, (0, 0, .86), [(.29, 0), (.33, .04), (.31, .1)], lin('#8a5a35'), 24, cap=False)
    for k in range(5): lathe(g, (0, 0, k * .085), [(.2 + .008 * k, 0), (.235 + .008 * k, .042), (.2 + .008 * k, .085)], vary(lin('#a8743f'), .1), 14, cap=k == 0)
    lathe(g, (0, 0, .42), [(.22, 0), (.28, .03), (.22, .06)], lin('#6d452a'), 14, cap=False)
    for i in range(6): a = i / 6 * 2 * pi; tube(g, [(.24 * cos(a), .24 * sin(a), .44), (.3 * cos(a), .3 * sin(a), .92)], .011, ROPE, 4, n=1); blob(g, (.27 * cos(a + .5), .27 * sin(a + .5), .2), .06, lin('#d9c08c'), 1, .1, (1, 1, 1.5))
    blob(g, (0, 0, .72), .05, lin('#ffb347'), 1, 0, (1, 1, 1.8), 3)
balloon('Balloon_A', ('#e8503f', '#f98a63', '#ffd9a0'), (60, 0, 0)); balloon('Balloon_B', ('#e0569c', '#f79ac4', '#fff0e4'), (66, 0, 0)); balloon('Balloon_C', ('#f08a24', '#ffc04a', '#8d4bc4'), (72, 0, 0))
for i, nm in enumerate('ABC'):
    g = Group('Cloud_' + nm); LOC[g.name] = (60 + i * 12, 20, 0); n = 13
    for k in range(n): t = k / (n - 1) * 2 - 1; r = (1.5 * (1 - t * t) + .45) * R.uniform(.75, 1.1); blob(g, (t * 3.8 + R.uniform(-.3, .3), R.uniform(-.8, .8), r * .55 + R.uniform(0, .4) * (1 - abs(t))), r, lin('#ffffff'), 3, .16, (1, .85, .8), 6, 1.4, shade=.0)
g = Group('Spires'); LOC['Spires'] = (0, 0, 0)
for k in range(46):
    a = R.uniform(0, 6.283); d = R.uniform(62, 150); x, y = d * cos(a), d * sin(a); h = R.uniform(14, 44) * (.6 + d / 190); r = R.uniform(3, 6.5) * (.6 + d / 190); zb = -34
    for q in range(R.randint(3, 6)):
        rr = r * R.uniform(.45, 1); ox, oy = (R.gauss(0, r * .75), R.gauss(0, r * .75)) if q else (0, 0); hh = h * (1 if q == 0 else R.uniform(.35, .85)); m = R.randint(5, 7); a0 = R.random()
        P = [(x + ox + rr * cos(a0 + 2 * pi * i / m), y + oy + rr * sin(a0 + 2 * pi * i / m)) for i in range(m)]; z = zb
        while z < zb + hh + 8: s = R.uniform(7, 15); t = 1 - .4 * (z - zb) / (hh + 8); cc = np.array([x + ox, y + oy]); chunk(g, [cc + (np.array(p) - cc) * t * R.uniform(.94, 1.04) for p in P], z, z + s, vary(lin('#8495a8'), .1), .45, .25, .9); z += s
    if R.random() < .3 and d > 85: mcap(g, (x, y, zb + h + 11), r * 1.15, r * .8, (lin('#7f7fb8'), lin('#9a8fce'), lin('#b9a9e2')), 0, 20, False, .5)
print('built')

# =============================================================== materials
mats = []
for i, n in enumerate(MATS):
    m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED')
    ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Col'; nt.links.new(ca.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = {1: .38, 4: .06, 5: .2}.get(i, .85)
    if i == 3: nt.links.new(ca.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 2.2
    m.use_backface_culling = i not in (2, 4, 5); mats.append(m)
objs = {}
for n, g in Group.all.items():
    objs[n] = g.build(mats, LOC.get(n, (0, 0, 0)))
objs['Boat'].location = (6.9, -6.2, POOL_Z); objs['Boat'].rotation_euler[2] = .5
for i, p in enumerate(CHIM + [splash[0], splash[-1]]):
    e = bpy.data.objects.new(('Smoke_%d' if i < len(CHIM) else 'Splash_%d') % i, None); e.location = p; bpy.context.scene.collection.objects.link(e)

# weighted normals: flat faces, soft worn edges
for n, o in objs.items():
    if n in ('WaterPool', 'Waterfalls'): continue
    md = o.modifiers.new('wn', 'WEIGHTED_NORMAL'); md.keep_sharp = False; md.weight = 60
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.modifier_apply(modifier='wn'); o.select_set(False)

# =============================================================== bake ambient occlusion into the vertex paint
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 40; sc.cycles.device = 'CPU'
sc.world = bpy.data.worlds.new('World'); sc.world.light_settings.distance = 3.2
for n in ('WaterPool', 'Waterfalls', 'Lights'): objs[n].hide_render = True
sh = np.array([.20, .17, .30])
for n, o in objs.items():
    if n in ('WaterPool', 'Waterfalls', 'Lights') or n.startswith('Cloud'): continue
    me = o.data; a = me.color_attributes.new('AO', 'FLOAT_COLOR', 'POINT'); me.color_attributes.active_color = a
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
    m = len(me.vertices); ao = np.zeros(m * 4, 'f'); a.data.foreach_get('color', ao); ao = ao.reshape(-1, 4)[:, :1]
    c = me.color_attributes['Col']; col = np.zeros(m * 4, 'f'); c.data.foreach_get('color', col); col = col.reshape(-1, 4)
    ao = np.clip(ao * 1.12, 0, 1) ** (1.1 if n != 'Foliage' else .8)
    if me.uv_layers:      # thin leaves and petals keep their colour
        sw = np.concatenate(Group.all[n].U)[:, :1]; ao = np.maximum(ao, np.where(sw > .7, .82, np.where(sw > .15, .6, .0)))
    if n == 'Plants': ao = np.maximum(ao, .62)
    col[:, :3] *= sh + (1 - sh) * ao; c.data.foreach_set('color', col.ravel())
    print(n, m, 'ao', ao.mean().round(2)); me.color_attributes.remove(me.color_attributes['AO']); me.color_attributes.active_color = me.color_attributes['Col']
for n in ('WaterPool', 'Waterfalls', 'Lights'): objs[n].hide_render = False
print('tris', sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs.values()))

bpy.ops.export_scene.gltf(filepath=HERE + '/island_raw.glb', export_format='GLB', export_vertex_color='ACTIVE', export_yup=True, export_apply=False, export_animations=False)

# =============================================================== a lit camera so the .blend renders out of the box
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); sun.data.energy = 4.2; sun.data.color = (1, .9, .74); sun.data.angle = .03; sun.rotation_euler = (.85, .1, -.65); sc.collection.objects.link(sun)
w = sc.world; w.use_nodes = True; bg = next((x for x in w.node_tree.nodes if x.type == 'BACKGROUND'), None) or w.node_tree.nodes.new('ShaderNodeBackground')
bg.inputs[0].default_value = (.32, .58, .9, 1); bg.inputs[1].default_value = .9
if not any(x.type == 'OUTPUT_WORLD' for x in w.node_tree.nodes): ow = w.node_tree.nodes.new('ShaderNodeOutputWorld'); w.node_tree.links.new(bg.outputs[0], ow.inputs[0])
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera')); cam.data.lens = 38; cam.location = (3, -47, 17); cam.rotation_euler = (Vector((0, 0, 3.2)) - cam.location).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(cam); sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000; sc.cycles.samples = 48; sc.view_settings.view_transform = 'Standard'
for i, (n, p) in enumerate((('Balloon_A', (-13, 6, 15)), ('Balloon_B', (9, 12, 17)), ('Balloon_C', (20, 2, 12)), ('Cloud_A', (-24, 25, 6)), ('Cloud_B', (24, 28, 10)), ('Cloud_C', (2, 40, 14)))): objs[n].location = p
bpy.ops.wm.save_as_mainfile(filepath=HERE + '/island.blend', compress=True)
print('saved')
