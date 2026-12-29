"""Builds the whole island in Blender. Run:  python3 build_island.py   (needs `pip install bpy scipy`)
or open Blender > Scripting and run it there.  Writes toadstool-isle.blend + island_raw.glb"""

import sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from modelkit import *
from scipy.spatial import Voronoi, cKDTree

bpy.ops.wm.read_factory_settings(use_empty=True)
pi, sin, cos = math.pi, math.sin, math.cos

ROCK = ["#8b7d6c", "#7a6e62", "#96866f", "#6d655f", "#82725f", "#9a8a78", "#75675a", "#8a6248"]
UNDER = ["#6a5d5a", "#5b5258", "#74645a", "#4f4a55", "#7b5b49"]
WOOD = ["#8a5a35", "#9a6a3f", "#7a4d2d", "#a67748", "#6d452a"]
PALE = ["#b99a72", "#c6a880", "#a98a63", "#bfa078"]
ROOF = ["#e2873a", "#d9752c", "#ee9c4a", "#c9652a", "#f0a95a", "#d4702f"]
SAND = ["#d3b588", "#c7a878", "#dcc196", "#bd9d70", "#cfae84"]
GRASS1, GRASS2, GRASS3 = lin("#86b52e"), lin("#5b9130"), lin("#a9cf45")

# =============================================================== layout
AX, AY = 20.0, 14.0


def edge_r(x, y):
    a = math.atan2(y / AY, x / AX)
    return math.hypot(x / AX, y / AY) / (
        1 + 0.13 * nz(cos(a) * 1.8, sin(a) * 1.8, 3.0) + 0.05 * nz(cos(a) * 6, sin(a) * 6, 9.0)
    )


MOUNDS = [  # cx, cy, rx, ry, top, ruggedness
    (-4, 3.5, 8.8, 6.0, 2.2, 0.10),
    (-1.5, 5.8, 5.0, 4.3, 4.4, 0.08),
    (-13.6, 3.2, 4.4, 5.0, 3.2, 0.30),
    (-14, 4.4, 3.0, 3.3, 6.6, 0.30),
    (12.7, 4.6, 5.6, 5.4, 3.5, 0.22),
    (13, 6.2, 4.7, 4.1, 7.0, 0.30),
    (13.8, 7.6, 3.1, 2.9, 9.8, 0.30),
]
FX, WX = 10.8, 1.05  # waterfall column


def in_ell(x, y, cx, cy, rx, ry, w=0.10):
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1 + w * 2.4 * nz(x * 0.5 + cx, y * 0.5, 1.0)


def is_pool(x, y):
    return in_ell(x, y, 8.6, -4.4, 5.3, 3.9, 0.12) or (abs(x - 10.6) < 1.35 and y < -5)


POOL_Z, POOL_BED = -0.38, -1.5


def level(x, y):
    h, rug = 0.0, 0.06
    for cx, cy, rx, ry, t, r in MOUNDS:
        if t > h and in_ell(x, y, cx, cy, rx, ry):
            h, rug = t, r
    return h, rug


# =============================================================== Voronoi rock columns
class Cells:
    def __init__(s, cx, cy, ex, ey, sp, inside, hfun, dfun):
        pts = []
        ny = int(2 * ey / (sp * 0.87)) + 2
        for j in range(ny):
            for i in range(int(2 * ex / sp) + 2):
                x = cx - ex + (i + 0.5 * (j % 2)) * sp + R.uniform(-0.32, 0.32) * sp
                y = cy - ey + j * sp * 0.87 + R.uniform(-0.32, 0.32) * sp
                pts.append((x, y))
        s.P = np.array(pts)
        vor = Voronoi(s.P)
        s.vor = vor
        s.ok = np.zeros(len(s.P), bool)
        s.poly = {}
        s.ids = {}
        for i, p in enumerate(s.P):
            reg = vor.regions[vor.point_region[i]]
            if -1 in reg or not reg or not inside(*p):
                continue
            q = vor.vertices[reg]
            a = np.arctan2(q[:, 1] - p[1], q[:, 0] - p[0])
            o = np.argsort(a)
            s.ok[i] = True
            s.poly[i] = q[o]
            s.ids[i] = [reg[k] for k in o]
        s.nb = {i: [] for i in range(len(s.P))}
        for a, b in vor.ridge_points:
            s.nb[a].append(b)
            s.nb[b].append(a)
        s.top = np.full(len(s.P), -99.0)
        s.bot = np.full(len(s.P), 99.0)
        s.kind = {}
        s.lev = np.zeros(len(s.P))
        for i in s.poly:
            s.top[i], s.kind[i], s.lev[i] = hfun(s, i, *s.P[i])
            s.bot[i] = min(dfun(*s.P[i]), s.top[i] - 1.2)
        s.idx = np.array(sorted(s.poly))
        s.kd = cKDTree(s.P[s.idx])

    def cell(s, x, y):
        return s.idx[s.kd.query((x, y))[1]]

    def h(s, x, y):
        return s.top[s.cell(x, y)]

    def rocks(s, g, zmid=-1.0):
        for i, poly in s.poly.items():
            t, b = s.top[i], s.bot[i]
            nt = min([s.top[j] for j in s.nb[i]] + [t])
            nb_ = max([s.bot[j] for j in s.nb[i]] + [b])
            spans = [(max(nt - 0.5, b), t), (b, min(nb_ + 0.5, t))]
            if spans[0][0] <= spans[1][1]:
                spans = [(b, t)]
            c = poly.mean(0)
            for lo, hi in spans:
                z = hi
                first = True
                while z > lo + 0.01:
                    d = R.uniform(0.7, 2.1)
                    if z - d - lo < 0.5:
                        d = z - lo
                    k = R.uniform(0.94, 1.08)
                    off = np.array([R.uniform(-0.07, 0.07), R.uniform(-0.07, 0.07)])
                    tip = (z - d) <= b + 0.01 and b < zmid - 1
                    istop = first and hi == t
                    pal = UNDER if z < zmid - R.uniform(0, 1.5) else ROCK
                    col = vary(pick(pal), 0.13)
                    if z < zmid:
                        col = col * max(0.55, 1 + (z - zmid) * 0.03)
                    pp = c + (poly - c) * k + off
                    if s.kind[i] == "pool":
                        col = lin("#7fb6a4") * R.uniform(0.7, 1.1)
                    if tip:  # pointed hanging stones
                        q = c + (pp - c) * 0.55
                        V = [(*p, z - d) for p in q]
                        n = len(q)
                        V = [(*p, z - d - R.uniform(0, 0.5)) for p in q] + [(*p, z) for p in pp]
                        F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [
                            (a, (a + 1) % n, (a + 1) % n + n, a + n) for a in range(n)
                        ]
                        solid(g, V, F, col, 0.07, 1, 1.25, grad=0.2)
                    else:
                        chunk(
                            g,
                            pp,
                            z - d,
                            z + (0.0 if istop else 0.02),
                            col,
                            0.075,
                            tilt=0.10 if istop and s.kind[i] == "rock" else 0,
                            segs=2 if z > -4 else 1,
                        )
                    z -= d
                    first = False

    def surface(s, g, pathfun, uvw=0):
        """Continuous turf over runs of same-height 'grass' cells, with a draped rim."""
        seen = set()
        for i0 in s.poly:
            if i0 in seen or s.kind[i0] != "grass":
                continue
            comp, st = [], [i0]
            seen.add(i0)
            while st:
                i = st.pop()
                comp.append(i)
                for j in s.nb[i]:
                    if (
                        j in s.poly
                        and j not in seen
                        and s.kind[j] == "grass"
                        and abs(s.lev[j] - s.lev[i0]) < 0.01
                    ):
                        seen.add(j)
                        st.append(j)
            z0 = s.lev[i0]
            bm = bmesh.new()
            vm = {}
            for i in comp:
                f = []
                for k, p in zip(s.ids[i], s.poly[i]):
                    if k not in vm:
                        vm[k] = bm.verts.new((p[0], p[1], z0))
                    f.append(vm[k])
                bm.faces.new(f)
            bmesh.ops.poke(bm, faces=bm.faces[:])
            bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            bnd = [e for e in bm.edges if e.is_boundary]
            for _ in range(3):  # round the outline
                mv = {}
                for v in {v for e in bnd for v in e.verts}:
                    o = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                    if len(o) == 2:
                        mv[v] = v.co * 0.4 + (o[0] + o[1]) * 0.3
                for v, c in mv.items():
                    v.co = c
            out = {}
            for e in bnd:
                f = e.link_faces[0]
                m = (e.verts[0].co + e.verts[1].co) / 2
                n = m - f.calc_center_median()
                d = e.verts[1].co - e.verts[0].co
                q = Vector((d.y, -d.x, 0)).normalized()
                q = q if q.dot(n) > 0 else -q
                for v in e.verts:
                    out[v] = out.get(v, Vector()) + q
            for v in out:
                out[v].normalize()
            for v in bm.verts:
                v.co.z += 0.06 + 0.07 * nz(v.co.x, v.co.y, 5, 0.7) + 0.03 * nz(v.co.x, v.co.y, 8, 2.2)
            r1, r2 = {}, {}
            for v, o in out.items():
                p = v.co
                v.co = p + o * 0.10
                r1[v] = bm.verts.new(p + o * 0.22 + Vector((0, 0, -0.11)))
                dr = 0.22 + 0.55 * max(0, nz(p.x, p.y, 2, 1.3) + 0.25) + 0.25 * max(0, nz(p.x, p.y, 4, 4))
                r2[v] = bm.verts.new(p + o * 0.15 + Vector((0, 0, -0.11 - dr)))
            for e in bnd:
                a, b = e.verts
                bm.faces.new((a, b, r1[b], r1[a]))
                bm.faces.new((r1[a], r1[b], r2[b], r2[a]))
            low = set(r2.values())
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            bm.verts.index_update()
            bm.verts.ensure_lookup_table()
            if sum(f.normal.z for f in bm.faces) < 0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
            C = []
            for v in bm.verts:
                x, y, z = v.co
                n = nz(x, y, 0, 0.45) + 0.5 * nz(x, y, 3, 1.9)
                c = (
                    GRASS1 + (GRASS2 - GRASS1) * max(0, min(1, 0.4 - n * 1.3))
                    if n < 0.3
                    else GRASS1 + (GRASS3 - GRASS1) * min(1, (n - 0.3) * 2.5)
                )
                if v in low:
                    c = GRASS2 * 0.62
                else:
                    t = pathfun(x, y) + 0.22 * nz(x, y, 1, 1.6)
                    t = max(0, min(1, t * 2.2 + 0.5))
                    c = c + (lin("#b48f60") * (1 + 0.3 * n) - c) * t
                C.append(c)
            g.add([v.co[:] for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], C)
            bm.free()


def seg_d(x, y, L):
    best = 99
    for (ax, ay), (bx, by) in zip(L, L[1:]):
        t = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
        best = min(best, math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)))
    return best


PATHS = [
    ([(-4, -6), (-4, 0), (-1.5, -0.5), (-1.5, 3)], 0.95),
    ([(-9.5, -1.7), (-4, -1.0), (2.5, -1.6)], 0.6),
    ([(-1, -8), (3.5, -8.8), (8, -9.4)], 0.75),
    ([(12.8, -9.4), (15, -7), (16, -4.5)], 0.7),
    ([(-3, -7), (-9, -7.2), (-13.5, -4)], 0.7),
    ([(0, -6.5), (3.6, -5.2)], 0.7),
]


def path(x, y):  # >0 inside
    v = max(w - seg_d(x, y, L) for L, w in PATHS)
    v = max(v, (1 - math.sqrt(((x + 3) / 4.6) ** 2 + ((y + 7.4) / 2.7) ** 2)) * 2.4)
    v = max(v, 2.9 - math.hypot(x + 1.5, y - 5.8) if y < 4.2 else -1)
    return v


def hfun(s, i, x, y):
    if is_pool(x, y):
        return POOL_BED + R.uniform(-0.2, 0.15), "pool", -9
    l, rug = level(x, y)
    if abs(x - FX) < WX and l >= 3.4 and y < 5.2:
        return l - 0.55, "channel", l
    p = path(x, y) > 0.1
    r = edge_r(x, y)
    rimmed = r > 0.93
    n = R.random()
    if not p and (n < rug or (rimmed and n < 0.33)):
        return (
            l
            + R.choice([0.25, 0.45, 0.7, 1.1 if l > 3 else 0.5, 1.7 if l > 5 else 0.3]) * R.uniform(0.8, 1.2),
            "rock",
            l,
        )
    return l - 0.03, "grass", l


def dfun(x, y):
    r = min(1, edge_r(x, y))
    return -(2.4 + 11.5 * (1 - r**1.7) ** 1.15) + 3.2 * nz(x, y, 7, 0.33) + R.uniform(-1.1, 0.8)


CE = Cells(0, 0, 24, 18, 1.12, lambda x, y: edge_r(x, y) < 1, hfun, dfun)
H = CE.h
gR = Group("Cliffs")
CE.rocks(gR)
gT = Group("Turf")
CE.surface(gT, path)
print("terrain", gR.n)


def edge_scan(x, y, dx, dy, drop=1.0, mx=12):
    """walk until the ground falls away; returns the lip"""
    h0 = H(x, y)
    t = 0
    while t < mx:
        t += 0.05
        if H(x + dx * t, y + dy * t) < h0 - drop or edge_r(x + dx * t, y + dy * t) > 1:
            break
    return x + dx * t, y + dy * t


# paving stones
gP = Group("Paving")
pv = Cells(
    0,
    -2,
    20,
    14,
    0.74,
    lambda x, y: path(x, y) > 0.04 + 0.2 * nz(x, y, 1, 1.6) and edge_r(x, y) < 0.97,
    lambda s, i, x, y: (0, "p", 0),
    lambda x, y: -1,
)
for i, q in pv.poly.items():
    ks = [CE.cell(*p) for p in q]
    if any(CE.kind[k] != "grass" for k in ks) or len({CE.lev[k] for k in ks}) > 1 or R.random() < 0.06:
        continue
    c = q.mean(0)
    z = CE.lev[ks[0]]
    chunk(
        gP,
        c + (q - c) * R.uniform(0.82, 0.9),
        z - 0.05,
        z + 0.15 + R.uniform(0, 0.05),
        vary(pick(SAND), 0.1),
        0.05,
        tilt=0.05,
        edge=1.18,
        grad=0.05,
    )

# =============================================================== building kit
gH = Group("Village")
gG = Group("Lights")


def lamp(p, s=1.0):
    x, y, z = p
    box(gG, (x, y, z), (0.17 * s, 0.17 * s, 0.24 * s), lin("#ffc56b"), mat=3, bevel=0.02)
    box(gH, (x, y, z + 0.16 * s), (0.27 * s, 0.27 * s, 0.07 * s), lin("#4a3226"), taper=0.5)
    box(gH, (x, y, z - 0.14 * s), (0.22 * s, 0.22 * s, 0.05 * s), lin("#4a3226"))


def lamp_post(x, y, z=None, a=0.0, g=None):
    z = H(x, y) if z is None else z
    c = vary(pick(WOOD))
    tube(
        gH,
        [(x, y, z - 0.1), (x + 0.04, y, z + 0.9), (x - 0.02, y + 0.02, z + 1.75)],
        [0.09, 0.06, 0.055],
        c,
        6,
        0.08,
    )
    e = (x + 0.5 * cos(a), y + 0.5 * sin(a), z + 1.72)
    beam(gH, (x, y, z + 1.62), e, 0.07, 0.08, c)
    tube(gH, [e, (e[0], e[1], z + 1.52)], 0.012, lin("#3b2b22"), 4, n=1)
    lamp((e[0], e[1], z + 1.36))


def rail(g, P, h=0.55, sp=0.75, pal=WOOD, r=0.055):
    for a, b in zip(P, P[1:]):
        a, b = Vector(a), Vector(b)
        n = max(1, round((b - a).length / sp))
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            hh = h * R.uniform(1.02, 1.25)
            box(
                g,
                p + Vector((0, 0, hh / 2 - 0.05)),
                (r * 2, r * 2, hh + 0.1),
                vary(pick(pal)),
                rz(R.random()),
                0.012,
            )
        for f in (0.45, 0.92):
            m = a.lerp(b, 0.5) + Vector((0, 0, h * f + R.uniform(-0.03, 0.02)))
            beam(g, a + Vector((0, 0, h * f + R.uniform(-0.03, 0.03))), m, 0.05, 0.075, vary(pick(pal)))
            beam(g, m, b + Vector((0, 0, h * f + R.uniform(-0.03, 0.03))), 0.05, 0.075, vary(pick(pal)))


def deck(g, c, rx, ry, z, pal=WOOD, rot=0.0, th=0.09, shape=None):
    """plank floor; shape(x,y)->bool clips the planks"""
    M = rz(rot)
    n = max(2, round(2 * rx / 0.27))
    w = 2 * rx / n
    for i in range(n):
        x = -rx + (i + 0.5) * w
        lo, hi = -ry, ry
        if shape:
            ys = [y for y in np.linspace(-ry, ry, 41) if shape(x, y)]
            if len(ys) < 2:
                continue
            lo, hi = ys[0], ys[-1]
        lo -= R.uniform(0, 0.1)
        hi += R.uniform(0, 0.1)
        p = M @ Vector((x, (lo + hi) / 2, 0)) + Vector((c[0], c[1], z + R.uniform(-0.015, 0.015)))
        box(g, p, (w * 0.93, hi - lo, th), vary(pick(pal), 0.14), M, 0.01)


def window(g, p, a, w=0.42, h=0.6, frame="#5b3a25", arch=False, glow="#ffce7a"):
    """a = facing angle"""
    M = rz(a)
    p = Vector(p)
    L = lambda x, y, z: M @ Vector((x, y, z)) + p
    if arch:
        n = 8
        pts = [(-w / 2, -h / 2), (w / 2, -h / 2)] + [
            (w / 2 * cos(t), h / 2 - w / 2 + w * 0.75 * sin(t)) for t in np.linspace(0, pi, n)
        ]
        V = [L(0.03, y, z) for y, z in pts]
        gG.add([v[:] for v in V], [tuple(range(len(V)))], lin(glow), 3)
        for (y0, z0), (y1, z1) in zip(pts, pts[1:] + pts[:1]):
            if math.hypot(y1 - y0, z1 - z0) > 0.02:
                beam(
                    g,
                    L(0.05, y0 * 1.12, z0 * 1.08),
                    L(0.05, y1 * 1.12, z1 * 1.08),
                    0.16,
                    0.11,
                    vary(lin(frame)),
                )
    else:
        box(gG, L(0.0, 0, 0), (0.05, w, h), lin(glow), M, mat=3, bevel=0.005)
        for s in (-1, 1):
            box(g, L(0.03, s * w / 2, 0), (0.1, 0.08, h + 0.14), vary(lin(frame)), M)
            box(g, L(0.03, 0, s * h / 2), (0.12, w + 0.16, 0.08), vary(lin(frame)), M)
    box(g, L(0.05, 0, 0), (0.05, 0.045, h), vary(lin(frame)), M)
    box(g, L(0.05, 0, 0.02), (0.05, w, 0.045), vary(lin(frame)), M)


def door(g, p, a, w=0.7, h=1.25, col="#b0642c"):
    M = rz(a)
    p = Vector(p)
    L = lambda x, y, z: M @ Vector((x, y, z)) + p
    n = 4
    for i in range(n):
        y = (i + 0.5) / n * w - w / 2
        hh = h * (0.88 + 0.12 * sin((i + 0.5) / n * pi))
        box(g, L(0.04, y, hh / 2), (0.09, w / n * 0.94, hh), vary(lin(col)), M, 0.005)
    for z in (0.25, 0.78):
        box(g, L(0.1, 0, h * z), (0.04, w * 0.92, 0.08), lin("#4c3527"), M)
    for s in (-1, 1):
        box(g, L(0.05, s * (w / 2 + 0.07), h / 2), (0.16, 0.13, h + 0.05), vary(pick(WOOD)), M, 0.01)
    box(g, L(0.05, 0, h + 0.06), (0.2, w + 0.4, 0.15), vary(pick(WOOD)), M, 0.02)
    blob(g, L(0.13, w * 0.3, h * 0.5), 0.04, lin("#e0b45a"), 1, 0, mat=1)
    box(g, L(0.3, 0, 0.02), (0.45, w + 0.2, 0.14), vary(pick(ROCK)), M, 0.02, segs=2)


def shingle_roof(g, L, M, hw, hd, z0, rise, over=0.35, pal=ROOF):
    """gable roof, ridge along local X. hw=half length X, hd=half depth Y"""
    ang = math.atan2(rise, hd)
    sl = math.hypot(rise, hd) + over
    rows = max(4, round(sl / 0.33))
    X = hw + over
    for s in (-1, 1):
        Q = M @ Matrix.Rotation(-s * ang, 3, "X")
        # under-board
        mid = Vector((0, s * (sl / 2) * cos(ang), z0 + rise - (sl / 2) * sin(ang) - 0.03))
        box(g, L(*mid), (2 * X - 0.1, sl, 0.07), lin("#5c3b26"), Q)
        for r in range(rows):
            d = (r + 0.55) / rows * sl
            x = -X - R.uniform(0, 0.15)
            while x < X:
                w = R.uniform(0.26, 0.5)
                w = min(w, X + 0.08 - x)
                if w < 0.1:
                    break
                sag = -0.10 * (1 - ((x + w / 2) / X) ** 2)
                p = L(
                    x + w / 2,
                    s * d * cos(ang),
                    z0 + rise - d * sin(ang) + 0.055 + sag * 0.6 + R.uniform(-0.01, 0.02),
                )
                T = (
                    Q
                    @ Matrix.Rotation(-s * -0.10 + R.uniform(-0.03, 0.03), 3, "X")
                    @ Matrix.Rotation(R.uniform(-0.05, 0.05), 3, "Z")
                )
                c = vary(pick(pal), 0.12)
                box(g, p, (w * 0.95, sl / rows * 1.35, 0.07), c, T, 0.012)
                x += w
    beam(
        g,
        L(-X - 0.15, 0, z0 + rise + 0.10),
        L(0, 0, z0 + rise + 0.02),
        0.16,
        0.14,
        vary(lin("#a8542a")),
        segs=2,
    )
    beam(
        g,
        L(0, 0, z0 + rise + 0.02),
        L(X + 0.15, 0, z0 + rise + 0.10),
        0.16,
        0.14,
        vary(lin("#a8542a")),
        segs=2,
    )
    for sx in (-1, 1):  # barge boards
        for s in (-1, 1):
            beam(
                g,
                L(sx * (X + 0.02), 0, z0 + rise + 0.03),
                L(sx * (X + 0.02), s * (sl * cos(ang) + 0.04), z0 + rise - sl * sin(ang) - 0.02),
                0.08,
                0.16,
                vary(pick(WOOD)),
            )


def hut(x, y, a, w=2.4, d=2.0, h=1.6, z=None, rise=0.95, g=None, base=True, chimney=True, pal=PALE):
    """front faces local -Y; a rotates it"""
    g = g or gH
    z = H(x, y) + 0.02 if z is None else z
    M = rz(a)
    o = Vector((x, y, z))
    L = lambda X, Y, Z: M @ Vector((X, Y, Z)) + o
    if base:
        for sx, sy, ax in ((0, -1, 0), (0, 1, 0), (-1, 0, 1), (1, 0, 1)):
            n = max(2, round((w if ax == 0 else d) / 0.45))
            ln = w if ax == 0 else d
            for i in range(n):
                t = (i + 0.5) / n * ln - ln / 2
                p = L(t, sy * d / 2, 0.12) if ax == 0 else L(sx * w / 2, t, 0.12)
                box(
                    g,
                    p,
                    (ln / n * 0.95, 0.34, R.uniform(0.36, 0.5))
                    if ax == 0
                    else (0.34, ln / n * 0.95, R.uniform(0.36, 0.5)),
                    vary(pick(ROCK)),
                    M,
                    0.03,
                    bevel=0.05,
                    segs=2,
                )
    box(g, L(0, 0, h / 2), (w - 0.12, d - 0.12, h), lin("#6f4c33"), M)

    def wall(ax, s, ln, off):
        n = max(3, round(ln / 0.3))
        for i in range(n):
            t = (i + 0.5) / n * ln - ln / 2
            hh = h - 0.02 + (rise * max(0, 1 - abs(t) / (d / 2)) * 0.92 if ax else 0)
            p = (t, s * off, hh / 2 + 0.03) if ax == 0 else (s * off, t, hh / 2 + 0.03)
            box(
                g,
                L(*p),
                ((ln / n) * 0.93, 0.09, hh) if ax == 0 else (0.09, (ln / n) * 0.93, hh),
                vary(pick(pal), 0.13),
                M,
                0.008,
            )

    wall(0, -1, w, d / 2)
    wall(0, 1, w, d / 2)
    wall(1, -1, d, w / 2)
    wall(1, 1, d, w / 2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(
                g,
                L(sx * w / 2, sy * d / 2, h / 2 + 0.02),
                (0.17, 0.17, h + 0.12),
                vary(pick(WOOD)),
                M @ rz(R.uniform(-0.1, 0.1)),
                0.02,
                segs=2,
            )
    for sy in (-1, 1):
        beam(
            g,
            L(-w / 2 - 0.22, sy * d / 2, h - 0.02),
            L(w / 2 + 0.22, sy * d / 2, h + 0.02),
            0.15,
            0.16,
            vary(pick(WOOD)),
        )
    f = a - pi / 2
    dx = -w * 0.2 if w > 2 else 0
    door(g, L(dx, -d / 2 - 0.03, 0.05), f, 0.62, min(1.2, h - 0.2))
    if w > 2:
        window(g, L(w * 0.24, -d / 2 - 0.05, h * 0.55), f, 0.5, 0.5)
    window(g, L(w / 2 + 0.05, 0, h * 0.6), a, 0.45, 0.5)
    window(g, L(-w / 2 - 0.05, 0, h * 0.6), a + pi, 0.45, 0.5)
    shingle_roof(g, L, M, w / 2, d / 2, h, rise)
    lamp(L(dx + 0.55, -d / 2 - 0.22, h * 0.78))
    beam(
        g,
        L(dx + 0.55, -d / 2, h * 0.78 + 0.2),
        L(dx + 0.55, -d / 2 - 0.3, h * 0.78 + 0.2),
        0.04,
        0.05,
        lin("#4a3226"),
    )
    if chimney:
        for k in range(4):
            box(
                g,
                L(w * 0.28, d * 0.22, h + 0.5 + k * 0.27),
                (0.36 - k * 0.015, 0.36 - k * 0.015, 0.26),
                vary(pick(ROCK)),
                M @ rz(R.uniform(-0.12, 0.12)),
                0.02,
                segs=2,
                bevel=0.04,
            )
        CHIM.append(L(w * 0.28, d * 0.22, h + 1.6)[:])


CHIM = []


def stairs(x, y, dirx, diry, z1, z0, w, run=0.38, g=None, pal=SAND, rails=True):
    """from the lip (x,y,z1) descending along dir"""
    g = g or gP
    n = max(2, round((z1 - z0) / 0.26))
    a = math.atan2(diry, dirx)
    M = rz(a)
    for i in range(n):
        t = (i + 0.5) * run - 0.15
        z = z1 - (i + 1) * (z1 - z0) / (n + 0) + 0.13
        hh = z - z0 + 0.3
        for k in range(3):
            q = (k - 1) * w / 3
            box(
                g,
                (x + dirx * t - diry * q, y + diry * t + dirx * q, z - 0.09),
                (run * 1.25, w / 3 * 0.97, 0.2),
                vary(pick(pal), 0.1),
                M,
                0.018,
                segs=2,
                bevel=0.035,
            )
        box(
            g,
            (x + dirx * t, y + diry * t, z - 0.18 - hh / 2),
            (run * 1.02, w * 0.94, hh),
            vary(pick(ROCK)),
            M,
            0.02,
        )
    if rails:
        for s in (-1, 1):
            q = s * (w / 2 + 0.08)
            ln = n * run
            p0 = (x - dirx * 0.3 - diry * q, y - diry * 0.3 + dirx * q, z1)
            p1 = (x + dirx * (ln + 0.05) - diry * q, y + diry * (ln + 0.05) + dirx * q, z0)
            rail(gH, [p0, p1], 0.7, 0.85, r=0.075)
            lamp((p1[0], p1[1], z0 + 1.05), 1.1)


def ladder(p0, p1, w=0.5, side=(1, 0, 0)):
    p0, p1, s = Vector(p0), Vector(p1), Vector(side) * w / 2
    c = vary(pick(WOOD))
    beam(gH, p0 - s, p1 - s, 0.08, 0.08, c)
    beam(gH, p0 + s, p1 + s, 0.08, 0.08, c)
    n = int((p1 - p0).length / 0.3)
    for i in range(1, n):
        q = p0.lerp(p1, i / n)
        beam(gH, q - s * 1.12, q + s * 1.12, 0.06, 0.06, vary(pick(WOOD)))


def barrel(x, y, z=None, s=1.0):
    z = H(x, y) + 0.05 if z is None else z
    c = vary(pick(WOOD))
    m = lin("#4d4a50")
    pr = [
        (0.2, 0),
        (0.24, 0.1),
        (0.24, 0.1),
        (0.27, 0.25),
        (0.27, 0.35),
        (0.24, 0.5),
        (0.2, 0.6),
        (0.17, 0.6),
        (0.17, 0.56),
    ]
    lathe(
        gH, (x, y, z), [(r * s, h * s, c * (1.15 if i % 2 else 0.95)) for i, (r, h) in enumerate(pr)], c, 12
    )
    for h, r in ((0.14, 0.255), (0.46, 0.255)):
        lathe(
            gH,
            (x, y, z),
            [(r * s, (h - 0.03) * s), (r * 1.04 * s, h * s), (r * s, (h + 0.03) * s)],
            m,
            12,
            cap=False,
        )


def crate(x, y, z=None, s=0.45, a=0):
    z = H(x, y) + 0.05 if z is None else z
    M = rz(a)
    box(gH, (x, y, z + s / 2), (s * 0.92,) * 3, vary(lin("#a87a49")), M)
    for i in (-1, 1):
        for j in (-1, 1):
            box(
                gH,
                M @ Vector((i * s / 2, j * s / 2, s / 2)) + Vector((x, y, z)),
                (0.07, 0.07, s * 1.04),
                vary(pick(WOOD)),
                M,
            )
            for q in (0.04, 0.96):
                box(
                    gH,
                    M @ Vector((0, j * s / 2, s * q)) + Vector((x, y, z)),
                    (s, 0.07, 0.07),
                    vary(pick(WOOD)),
                    M,
                )
                box(
                    gH,
                    M @ Vector((i * s / 2, 0, s * q)) + Vector((x, y, z)),
                    (0.07, s, 0.07),
                    vary(pick(WOOD)),
                    M,
                )


# =============================================================== mushrooms
PURPLE = (lin("#6a2fa8"), lin("#a23fd0"), lin("#c765e6"))
PINK = (lin("#a8327e"), lin("#dd4fa0"), lin("#f58cc4"))
RED = (lin("#a62c2c"), lin("#e2523f"), lin("#f98a63"))


def mcap(g, c, rad, hgt, pal, spots=14, seg=48, gills=True, lip=0.16, wob=0.05, tilt=(0, 0)):
    """domed cap with painted gradient, raised white spots and pleated gills; c = rim centre"""
    c = Vector(c)
    T = Matrix.Rotation(tilt[0], 3, "X") @ Matrix.Rotation(tilt[1], 3, "Y")

    def P(t, a, off=0.0):  # t: 0 = apex .. 1 = rim
        th = t * pi * 0.56
        r = rad * sin(th) / sin(pi * 0.56) if t < 0.9 else rad * (sin(th) / sin(pi * 0.56) + 0.015)
        z = hgt * (cos(th) - cos(pi * 0.56)) / (1 - cos(pi * 0.56))
        k = 1 + wob * nz(cos(a) * 1.2 + c.x, sin(a) * 1.2 + c.y, 1.0) * t
        n = Vector((cos(a) * sin(th) * hgt, sin(a) * sin(th) * hgt, cos(th) * rad)).normalized()
        return (
            T
            @ (
                Vector(
                    (
                        r * k * cos(a),
                        r * k * sin(a),
                        z + wob * rad * 0.5 * nz(cos(a) * 2, sin(a) * 2, c.x) * t,
                    )
                )
                + n * off
            )
            + c
        )

    rows = 16 if seg > 30 else 8
    V, C, F = [], [], []
    for i in range(rows + 1):
        t = max(0.015, i / rows)
        for j in range(seg):
            a = 2 * pi * j / seg
            p = P(t, a)
            V.append(p[:])
            q = 1 - t
            cc = (
                pal[0] + (pal[1] - pal[0]) * min(1, q * 2.2)
                if q < 0.45
                else pal[1] + (pal[2] - pal[1]) * (q - 0.45) / 0.55
            )
            C.append(cc * (1 + 0.22 * nz(cos(a) * 3, sin(a) * 3, t * 1.5)))
    for i in range(rows):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            F.append((a, a + seg, b + seg, b))
    F.append(tuple(range(seg)))
    g.add(V, F, C, 1)
    # rolled lip + gills
    V, C, F = [], [], []
    gs = seg * 2 if gills else seg
    ring = [
        (1.0, 0, 0),
        (0.985, -lip * 0.75, 0),
        (0.93, -lip, 0),
        (0.90, -lip * 0.45, 0),
        (0.80, 0.02, 1),
        (0.55, 0.10, 1),
        (0.30, 0.10, 1),
        (0.16, 0.02, 1),
    ]
    cu, cg, cd = pal[0] * 0.8, lin("#c9bfd8"), lin("#7f749b")
    for rr, dz, gl in ring:
        for j in range(gs):
            a = 2 * pi * j / gs
            p = P(1, a) - c
            p = T.inverted() @ p
            up = gl * (0.075 * rad * (1 if j % 2 else -1)) * (1 if gills else 0) * min(1, (rr - 0.1) * 2)
            V.append(
                (
                    T
                    @ Vector(
                        (p.x * rr, p.y * rr, p.z * (1 if not gl else rr) + dz * (rad / 3 if gl else 1) + up)
                    )
                    + c
                )[:]
            )
            C.append((cu if not gl else (cg if j % 2 == 0 else cd) * (0.6 + 0.5 * rr)))
    for i in range(len(ring) - 1):
        for j in range(gs):
            a, b = i * gs + j, i * gs + (j + 1) % gs
            F.append((a, a + gs, b + gs, b))
    F = [f[::1] for f in F]
    g.add(V, F, C, 0)
    # spots
    done = []
    tries = 0
    while len(done) < spots and tries < 400:
        tries += 1
        t = R.uniform(0.1, 0.9)
        a = R.uniform(0, 2 * pi)
        s = R.uniform(0.045, 0.11) * (1.15 - 0.5 * t)
        q = Vector((t * cos(a), t * sin(a)))
        if any((q - d).length < s + e + 0.06 for d, e in done):
            continue
        done.append((q, s))
        V, C, F = [], [], []
        k = 12
        el = R.uniform(0.75, 1.25)
        for f, o in ((0, 0.10), (0.6, 0.085), (0.9, 0.05), (1, -0.02)):
            for j in range(k):
                b = 2 * pi * j / k
                u = q + Vector((cos(b) * el, sin(b) / el)) * s * f
                V.append(P(min(0.985, max(0.001, u.length)), math.atan2(u.y, u.x), o * min(1, rad * 0.28))[:])
                C.append(lin("#fff4f4") * (0.86 + 0.14 * (1 - f)))
        for i in range(3):
            for j in range(k):
                a_, b_ = i * k + j, i * k + (j + 1) % k
                F.append((a_, a_ + k, b_ + k, b_))
        g.add(V, F, C, 1)
    return P


def shroom(g, x, y, z, h, r, pal, lean=0.0, spots=7):
    top = Vector((x + lean * cos(x * 9), y + lean * sin(x * 9), z + h))
    tube(
        g,
        [(x, y, z - 0.15), (x + lean * 0.1, y, z + h * 0.4), (top.x, top.y, top.z + r * 0.1)],
        [r * 0.30, r * 0.17, r * 0.2],
        lin("#e6d3bd"),
        10,
        0.04,
        col2=lin("#cdb4c4"),
    )
    mcap(
        g,
        top,
        r,
        r * 0.75,
        pal,
        spots,
        24 if r > 0.5 else 14,
        r > 0.5,
        lip=r * 0.1,
        tilt=(R.uniform(-0.12, 0.12), R.uniform(-0.12, 0.12)),
    )


# ---- the great mushroom tower
gM = Group("MushroomTower")
TX, TY = -1.5, 5.8
TZ = H(TX, TY)
TH = 8.2


def trad(z):  # radius along the stalk
    t = z / TH
    return 2.45 - 1.25 * t**0.7 + 0.75 * max(0, t - 0.72) ** 1.2 * 3.2


lathe(
    gM,
    (TX, TY, TZ - 0.3),
    [(trad(z) - 0.13, z, lin("#6b5a50")) for z in np.linspace(0, TH + 0.3, 20)],
    None,
    28,
)
z = 0.0
row = 0
while z < TH - 0.1:  # courses of stone turning into timber staves
    stone = z < TH * 0.52
    hh = R.uniform(0.42, 0.6) if stone else 1.05
    r = trad(z + hh / 2)
    n = int(2 * pi * r / (0.72 if stone else 0.36))
    for i in range(n):
        a = 2 * pi * (i + 0.5 * (row % 2)) / n + R.uniform(-0.02, 0.02)
        if stone or R.random() < 0.97:
            col = vary(
                pick(
                    ["#a89680", "#978672", "#b5a48c", "#8a7b6c", "#a08e94"]
                    if stone
                    else ["#c2a57f", "#b19069", "#cdb38d", "#a5835d"]
                ),
                0.1,
            )
            lean = math.atan2(trad(z) - trad(z + hh), hh)
            box(
                gM,
                (TX + (r - 0.02) * cos(a), TY + (r - 0.02) * sin(a), TZ + z + hh / 2),
                (
                    0.26 + (R.uniform(0, 0.1) if stone else R.uniform(-0.03, 0.03)),
                    2 * pi * r / n * 0.95,
                    hh * (0.95 if stone else 1.04),
                ),
                col,
                rz(a) @ Matrix.Rotation(-lean, 3, "Y"),
                0.02,
                bevel=0.05 if stone else 0.03,
                segs=2 if stone else 1,
            )
    z += hh
    row += 1
for zz in (TH * 0.53, TH * 0.80):  # iron/wood hoops
    r = trad(zz) + 0.17
    for i in range(18):
        a0, a1 = 2 * pi * i / 18, 2 * pi * (i + 1) / 18
        beam(
            gM,
            (TX + r * cos(a0), TY + r * sin(a0), TZ + zz),
            (TX + r * cos(a1), TY + r * sin(a1), TZ + zz),
            0.13,
            0.2,
            vary(pick(WOOD)),
        )
CAPZ = TZ + TH + 0.1
mcap(gM, (TX, TY, CAPZ), 5.3, 3.5, PURPLE, 26, 72, lip=0.32, wob=0.10)


def tw(a, z, off=0.0):
    r = trad(z) + off
    return (TX + r * cos(a), TY + r * sin(a), TZ + z)


door(gM, tw(-pi / 2, 0.0, 0.12), -pi / 2, 1.0, 1.75, "#7d4aa8")
for a, zz, w, h in (
    (-pi / 2 - 0.1, 3.1, 0.75, 1.15),
    (-0.75, 3.5, 0.62, 1.0),
    (-pi + 0.55, 3.3, 0.62, 1.0),
    (-pi / 2 + 0.55, 5.6, 0.5, 0.8),
    (-pi / 2 - 0.75, 6.2, 0.5, 0.8),
    (pi / 2, 3.4, 0.7, 1.1),
    (0.4, 5.9, 0.5, 0.8),
    (pi * 0.8, 5.6, 0.5, 0.8),
):
    window(gM, tw(a, zz, 0.25), a, w, h, "#8d7c8f", True, "#ffd68a")


def balcony(a, zz, rx, ry, g=gM):
    """half-round deck braced off the stalk"""
    c = Vector(tw(a, zz, ry * 0.62))
    M = rz(a - pi / 2)
    f = lambda x, y: (x / rx) ** 2 + (max(0, y) / ry) ** 2 <= 1 and y > -ry * 0.75
    deck(g, c, rx, ry, c.z, WOOD, a - pi / 2, 0.12, f)
    P = [
        M @ Vector((rx * 0.97 * cos(t), ry * 0.95 * sin(t), 0.05)) + c
        for t in np.linspace(-0.15, pi + 0.15, 9)
    ]
    rail(g, P, 0.55, 0.8)
    for s in (-1, 0, 1):
        q = M @ Vector((s * rx * 0.6, ry * 0.6, -0.08)) + c
        b = Vector(tw(a + s * 0.3, zz - 1.4, 0.05))
        tube(g, [b, (b + q) / 2 + Vector((0, 0, -0.22)), q], [0.12, 0.1, 0.08], vary(pick(WOOD)), 7, 0.08)
    lamp(M @ Vector((0, ry * 0.95, 0.85)) + c, 1.2)
    return c


b1 = balcony(-pi + 0.55, 2.55, 1.5, 1.35)
b2 = balcony(-0.75, 2.75, 1.25, 1.15)
b3 = balcony(-pi / 2 + 0.55, 5.0, 1.0, 0.9)
# spiral stair up the stalk
for i in range(34):
    t = i / 33
    a = -pi / 2 + 0.75 + t * 4.0
    zz = 0.15 + t * 4.7
    if zz > 2.4 and abs(((a + 0.75) % (2 * pi))) < 0.5:
        continue
    p = Vector(tw(a, zz, 0.42))
    box(gM, p, (0.85, 0.32, 0.1), vary(pick(WOOD)), rz(a), 0.01)
    if i % 3 == 0:
        q = Vector(tw(a, zz, 0.8))
        beam(gM, q, q + Vector((0, 0, 0.62)), 0.06, 0.06, vary(pick(WOOD)))
        if i:
            beam(gM, prev, q + Vector((0, 0, 0.6)), 0.05, 0.05, vary(pick(WOOD)))
        prev = q + Vector((0, 0, 0.6))
# hanging ropes, pulley, lanterns & dangling charms under the cap
ROPE = lin("#8a6a45")
for a, rr, ln in (
    (-0.35, 4.2, 5.6),
    (-0.2, 4.1, 4.4),
    (-2.2, 4.0, 2.4),
    (-1.35, 4.3, 1.8),
    (-2.75, 4.2, 3.0),
    (0.6, 4.1, 3),
    (2.2, 4.1, 2.4),
    (1.4, 4.2, 3.4),
):
    x, y = TX + rr * cos(a), TY + rr * sin(a)
    z1 = CAPZ - 0.05
    tube(gM, [(x, y, z1), (x + 0.03, y, z1 - ln * 0.5), (x, y, z1 - ln)], 0.028, ROPE, 5)
    if ln > 4:
        lathe(
            gM, (x, y, z1 - ln - 0.25), [(0.05, 0), (0.2, 0.08), (0.2, 0.3), (0.05, 0.38)], lin("#8b6a4c"), 10
        )
    else:
        lamp((x, y, z1 - ln - 0.15), 1.7)
# little mushroom turrets sprouting from the stalk
for a, zz, h, r in ((-pi - 0.15, 4.2, 1.5, 1.0), (0.05, 4.4, 1.2, 0.85)):
    b = Vector(tw(a, zz, 0))
    e = Vector(tw(a, zz + 0.35, 1.5))
    tube(
        gM,
        [b, (b + e) / 2 + Vector((0, 0, -0.25)), e, e + Vector((0, 0, h))],
        [0.3, 0.26, 0.3, 0.34],
        lin("#b99a78"),
        10,
        0.08,
    )
    mcap(gM, e + Vector((0, 0, h)), r, r * 0.85, PURPLE if a < 0 and zz < 4.3 else PINK, 8, 28, lip=0.1)
    window(gM, e + Vector((0.02 * cos(-pi / 2), -0.34, h * 0.5)), -pi / 2, 0.26, 0.42, "#6b4a35", True)


# small mushroom house in the terrace corner (reference 1)
def mush_house(x, y, s, pal, face=-pi / 2):
    z = H(x, y)
    g = gM
    lathe(
        g,
        (x, y, z - 0.1),
        [
            (0.62 * s, 0, lin("#cbb296")),
            (0.55 * s, 0.5 * s, lin("#e0c9ac")),
            (0.5 * s, 1.1 * s, lin("#ead7bd")),
            (0.62 * s, 1.5 * s, lin("#cbb296")),
        ],
        None,
        18,
        wob=0.1,
    )
    for i in range(12):
        a = i / 12 * 2 * pi
        box(
            g,
            (x + 0.6 * s * cos(a), y + 0.6 * s * sin(a), z + 0.08),
            (0.24 * s, 0.3 * s, 0.3 * s),
            vary(pick(ROCK)),
            rz(a),
            0.02,
            segs=2,
        )
    mcap(
        g,
        (x, y, z + 1.4 * s),
        1.25 * s,
        1.05 * s,
        pal,
        10,
        36,
        lip=0.12 * s,
        tilt=(R.uniform(-0.08, 0.08), R.uniform(-0.08, 0.08)),
    )
    door(g, (x + 0.56 * s * cos(face), y + 0.56 * s * sin(face), z + 0.03), face, 0.46 * s, 0.85 * s)
    a = face + 0.95
    window(
        g, (x + 0.56 * s * cos(a), y + 0.56 * s * sin(a), z + 0.8 * s), a, 0.3 * s, 0.36 * s, "#6b4a35", True
    )


mush_house(-13.2, -4.2, 1.35, PURPLE, -pi / 3)
mush_house(-15.7, -2.4, 1.0, PINK, -pi / 3)
mush_house(15.9, -3.3, 1.15, RED, -pi * 0.65)
print("tower", gM.n)

# =============================================================== village
hut(2.5, 0.3, -0.12, 2.7, 2.1, 1.75, rise=1.1)
hut(-6.0, 0.5, 0.1, 2.4, 1.9, 1.6)
hut(-9.6, 0.1, 0.35, 1.9, 1.7, 1.4, chimney=False)
hut(1.6, -3.9, -0.25, 2.2, 1.8, 1.45, rise=0.9)
hut(-8.4, -4.6, 0.5, 2.2, 1.8, 1.45)
hut(14.7, 1.7, -0.35, 2.1, 1.7, 1.4)
# main stairs
sx, sy = edge_scan(-4, 0, 0, -1)
stairs(sx, sy, 0, -1, 2.2, 0, 1.9)
sx, sy = edge_scan(-1.5, 2.8, 0, -1)
stairs(sx, sy, 0, -1, 4.4, 2.2, 1.7, 0.30)


# fence along the terrace lips
def lip_fence(x0, x1, y, step=0.8, gap=()):
    P = []
    for x in np.arange(x0, x1, step):
        ex, ey = edge_scan(x, y, 0, -1)
        if any(a < x < b for a, b in gap) or CE.kind[CE.cell(ex, ey + 0.55)] != "grass":
            if len(P) > 1:
                rail(gH, P, 0.5, 0.8)
            P = []
            continue
        P.append((ex, ey + 0.42, H(ex, ey + 0.55) + 0.03))
    if len(P) > 1:
        rail(gH, P, 0.5, 0.8)


lip_fence(-10.4, 4.2, 0, gap=((-5.4, -2.7),))
lip_fence(-5.4, 2.9, 4.2, gap=((-2.8, -0.2),))
# stilted lookout on a twisted trunk (reference 2)
LX, LY = -8.3, 3.6
LZ = H(LX, LY)
g = Group("Lookout")
bark, bark2 = lin("#8d6238"), lin("#c0955f")
tube(
    g,
    [
        (LX - 0.3, LY, LZ - 0.3),
        (LX + 0.25, LY - 0.1, LZ + 1.6),
        (LX - 0.25, LY + 0.1, LZ + 3.4),
        (LX, LY, LZ + 5.4),
    ],
    [0.75, 0.5, 0.42, 0.6],
    bark,
    14,
    0.12,
    1.2,
    8,
    bark2,
)
for i in range(6):
    a = i / 6 * 2 * pi + 0.3
    tube(
        g,
        [
            (LX, LY, LZ + 0.7),
            (LX + 0.7 * cos(a), LY + 0.7 * sin(a), LZ + 0.25),
            (LX + 1.2 * cos(a), LY + 1.2 * sin(a), LZ - 0.15),
        ],
        [0.3, 0.2, 0.07],
        bark,
        7,
        0.1,
    )
    tube(
        g,
        [
            (LX, LY, LZ + 4.1),
            (LX + 0.7 * cos(a), LY + 0.7 * sin(a), LZ + 4.7),
            (LX + 1.35 * cos(a), LY + 1.35 * sin(a), LZ + 5.45),
        ],
        [0.2, 0.14, 0.1],
        bark,
        7,
        0.1,
        col2=bark2,
    )
deck(g, (LX, LY), 1.7, 1.6, LZ + 5.5, WOOD, 0.15, 0.13)
M = rz(0.15)
q = [
    M @ Vector((a * 1.62, b * 1.52, 0)) + Vector((LX, LY, LZ + 5.55))
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))
]
rail(g, q, 0.5, 0.7)
hut(LX, LY + 0.1, 0.15, 2.0, 1.7, 1.5, LZ + 5.56, 0.8, g, False, False)
ladder((LX + 0.95, LY - 1.75, LZ + 0.05), (LX + 0.75, LY - 1.62, LZ + 5.6))
for p in q[:4]:
    tube(gH, [p, p + Vector((0, 0, -R.uniform(0.6, 1.3)))], 0.02, ROPE, 4, n=1)
    lamp(p + Vector((0, 0, -1.3)), 1.1) if p.y < LY else None
# rope bridge: tower terrace -> right cliff
gB = Group("Bridges")


def rope_bridge(a, b, sag=0.7, w=0.85):
    a, b = Vector(a), Vector(b)
    n = int((b - a).length / 0.26)
    d = b - a
    s = Vector((-d.y, d.x, 0)).normalized() * w / 2
    C = lambda t: a.lerp(b, t) + Vector((0, 0, -sag * 4 * t * (1 - t)))
    for i in range(n):
        t = (i + 0.5) / n
        tan = (C(min(1, t + 0.02)) - C(max(0, t - 0.02))).to_track_quat("X", "Z").to_matrix()
        if R.random() > 0.04:
            box(
                gB,
                C(t) + Vector((0, 0, R.uniform(-0.015, 0.015))),
                (0.21, w * R.uniform(0.95, 1.12), 0.06),
                vary(pick(PALE + WOOD)),
                tan @ rz(R.uniform(-0.05, 0.05)),
                0.01,
            )
    for k in (-1, 1):
        for h, r in ((-0.03, 0.03), (0.62, 0.035)):
            tube(gB, [C(t) + s * k + Vector((0, 0, h)) for t in np.linspace(0, 1, 9)], r, ROPE, 5, n=3)
        for i in range(0, n + 1, 2):
            p = C(i / n) + s * k
            tube(gB, [p + Vector((0, 0, -0.03)), p + Vector((0, 0, 0.62))], 0.017, ROPE, 4, n=1)
        for e in (a, b):
            box(
                gB,
                e + s * k * 1.15 + Vector((0, 0, 0.35)),
                (0.16, 0.16, 1.15),
                vary(pick(WOOD)),
                None,
                0.02,
                segs=2,
            )
        lamp(a + s * k * 1.15 + Vector((0, 0, 1.06)), 1.1)
        lamp(b + s * k * 1.15 + Vector((0, 0, 1.06)), 1.1)


ax, ay = edge_scan(TX + 3.2, 5.6, 1, 0)
bx, by = edge_scan(12, 6.3, -1, 0)
rope_bridge((ax - 0.15, ay, H(ax - 0.7, ay) + 0.1), (bx + 0.25, by, H(bx + 0.8, by) + 0.1))


# stone arch bridge over the outflow
def arch_bridge(x0, x1, y, z, rise=0.75, w=1.5):
    n = 13
    for i in range(n):
        t = (i + 0.5) / n
        x = x0 + (x1 - x0) * t
        zz = z + rise * sin(pi * t)
        sl = math.atan2(rise * pi * cos(pi * t), x1 - x0)
        M = Matrix.Rotation(-sl, 3, "Y")
        for k in range(3):
            box(
                gB,
                (x, y + (k - 1) * w / 3, zz),
                ((x1 - x0) / n * 1.06, w / 3 * 0.96, 0.2),
                vary(pick(SAND), 0.1),
                M,
                0.02,
                segs=2,
                bevel=0.035,
            )
        for s in (-1, 1):
            box(
                gB,
                (x, y + s * (w / 2 + 0.02), zz - 0.2),
                ((x1 - x0) / n * 1.05, 0.3, 0.42),
                vary(pick(ROCK)),
                M,
                0.03,
                segs=2,
                bevel=0.05,
            )
            if i % 2 == 0:
                box(
                    gB,
                    (x, y + s * (w / 2 + 0.04), zz + 0.28),
                    (0.24, 0.24, 0.5),
                    vary(pick(ROCK)),
                    None,
                    0.03,
                    segs=2,
                )
        if i % 2 == 0 and i < n - 1:
            t2 = (i + 2.5) / n
            x2 = x0 + (x1 - x0) * t2
            z2 = z + rise * sin(pi * t2)
            for s in (-1, 1):
                beam(
                    gB,
                    (x, y + s * (w / 2 + 0.04), zz + 0.52),
                    (x2, y + s * (w / 2 + 0.04), z2 + 0.52),
                    0.24,
                    0.13,
                    vary(pick(SAND)),
                    segs=2,
                )


arch_bridge(8.5, 12.8, -9.5, 0.1)
for p in ((8.3, -10.5), (8.3, -8.5), (13.0, -10.4), (13.1, -8.5)):
    lamp((p[0], p[1], 0.85), 1.2)
    box(gB, (p[0], p[1], 0.35), (0.3, 0.3, 0.8), vary(pick(ROCK)), None, 0.03, segs=2)
# dock + rowboat
g = gB
deck(g, (4.7, -5.0), 1.45, 0.55, 0.06, WOOD, 0.0, 0.1)
for x in (4.0, 4.9, 5.9):
    for s in (-1, 1):
        tube(
            g,
            [(x, -5 + s * 0.6, -1.6), (x, -5 + s * 0.6, 0.45)],
            [0.09, 0.08],
            vary(pick(WOOD)),
            7,
            0.06,
            n=2,
        )
lamp((6.05, -5.62, 0.75), 1.2)
beam(g, (6.05, -5.62, 0), (6.05, -5.62, 0.6), 0.09, 0.09, vary(pick(WOOD)))
bo = Group("Boat")
V, F, C = [], [], []
N = 11
for i in range(N):
    t = i / (N - 1) * 2 - 1
    w = 0.42 * (1 - abs(t) ** 2.6) + 0.02
    up = 0.18 * t * t
    for yy, zz, cc in (
        (w, 0.32 + up, "#e8c48a"),
        (w * 0.92, 0.1 + up * 0.6, "#c4503a"),
        (w * 0.45, -0.1 + up * 0.5, "#a33d2d"),
        (-w * 0.45, -0.1 + up * 0.5, "#a33d2d"),
        (-w * 0.92, 0.1 + up * 0.6, "#c4503a"),
        (-w, 0.32 + up, "#e8c48a"),
        (-w * 0.82, 0.3 + up, "#d9b27a"),
        (-w * 0.4, 0.0 + up * 0.5, "#8d6540"),
        (w * 0.4, 0.0 + up * 0.5, "#8d6540"),
        (w * 0.82, 0.3 + up, "#d9b27a"),
    ):
        V.append((t * 1.05, yy, zz))
        C.append(lin(cc) * (0.9 + 0.15 * (i % 2)))
for i in range(N - 1):
    for j in range(10):
        a, b = i * 10 + j, i * 10 + (j + 1) % 10
        F.append((a, a + 10, b + 10, b))
F += [tuple(range(10)), tuple(range((N - 1) * 10, N * 10))[::-1]]
bo.add(V, F, C)
box(bo, (0.1, 0, 0.22), (0.2, 0.7, 0.05), vary(pick(WOOD)))
box(bo, (-0.45, 0, 0.24), (0.2, 0.6, 0.05), vary(pick(WOOD)))
beam(bo, (-0.5, -0.5, 0.42), (0.6, 0.15, 0.36), 0.05, 0.04, vary(pick(PALE)))
# ladder on right cliff, props
lx, ly = edge_scan(14.6, 5.6, 0, -1, 2)
ladder((lx, ly - 0.75, H(lx, ly - 0.8) + 0.05), (lx, ly - 0.05, H(lx, ly + 0.6) + 0.5))
for x, y in (
    (-3.9 + 2, -3.4),
    (-1.6, -3.7),
    (4.2, -1.0),
    (-10.7, -4.2),
    (3.6, -4.2),
    (-3.0, 3.2),
    (13.3, 1.0),
    (-7.6, 0.1),
):
    barrel(x, y, s=R.uniform(0.9, 1.2))
for x, y in ((-2.1, -2.9), (3.7, -5.9), (-4.4, 4.3), (-7.2, -3.6), (0.2, 1.2), (16.2, 1.5)):
    crate(x, y, s=R.uniform(0.4, 0.6), a=R.random())
for x, y, a in (
    (-6.4, -6.6, 0),
    (0.8, -6.8, pi),
    (-1.0, -9.4, pi / 2),
    (-11.2, -6.6, 0),
    (5.7, -9.8, pi / 2),
    (15.8, -6.4, pi),
    (-3.2, 0.9, pi),
    (1.4, 3.9, 0),
):
    lamp_post(x, y, a=a)
rail(
    gH, [(-8.2, -9.2, 0.05), (-6.6, -10.4, 0.05), (-4.4, -11.0, 0.05), (-2.0, -11.1, 0.05)], 0.5, 0.8
) if all(edge_r(x, y) < 0.95 for x, y in ((-8.2, -9.2), (-6.6, -10.4), (-4.4, -11), (-2, -11.1))) else None
# well on the plaza
wx, wy = -4.6, -7.9
for k in range(3):
    for i in range(11):
        a = (i + 0.5 * k) / 11 * 2 * pi
        box(
            gH,
            (wx + 0.62 * cos(a), wy + 0.62 * sin(a), 0.2 + k * 0.24),
            (0.24, 0.36, 0.24),
            vary(pick(ROCK)),
            rz(a),
            0.02,
            segs=2,
            bevel=0.04,
        )
lathe(gH, (wx, wy, 0.35), [(0.55, 0), (0.02, 0.001)], lin("#2f8fa8"), 14, 1, False)
for s in (-1, 1):
    beam(gH, (wx + s * 0.66, wy, 0.6), (wx + s * 0.66, wy, 1.95), 0.11, 0.11, vary(pick(WOOD)))
beam(gH, (wx - 0.8, wy, 1.5), (wx + 0.8, wy, 1.5), 0.1, 0.1, vary(pick(WOOD)))
tube(gH, [(wx, wy, 1.5), (wx, wy, 1.0)], 0.02, ROPE, 4, n=1)
lathe(gH, (wx, wy, 0.8), [(0.1, 0), (0.14, 0.22), (0.11, 0.22), (0.1, 0.1)], vary(pick(WOOD)), 10)
shingle_roof(gH, lambda x, y, z: Vector((wx + x, wy + y, z)), Matrix.Identity(3), 0.7, 0.5, 1.85, 0.45, 0.2)
# market stall
stx, sty = -0.2, -8.6 + 0.9
for sx in (-1, 1):
    for sy in (-1, 1):
        beam(
            gH,
            (stx + sx * 0.85, sty + sy * 0.45, 0.1),
            (stx + sx * 0.85, sty + sy * 0.45, 1.75 - 0.25 * (sy < 0)),
            0.09,
            0.09,
            vary(pick(WOOD)),
        )
box(gH, (stx, sty - 0.25, 0.7), (1.8, 0.6, 0.1), vary(pick(WOOD)))
for i in range(8):
    x = stx - 1 + (i + 0.5) * 0.25
    box(
        gH,
        (x, sty - 0.1, 1.72),
        (0.255, 1.35, 0.05),
        lin("#f4ead8") if i % 2 else lin("#d8513c"),
        Matrix.Rotation(0.22, 3, "X"),
        0.0,
    )
for i in range(16):
    blob(
        gH,
        (stx - 0.75 + (i % 8) * 0.21, sty - 0.4 + 0.2 * (i // 8), 0.81),
        0.085,
        pick(["#e8622f", "#f2b233", "#b8433f", "#7fae3a"]),
        1,
        0.05,
    )


# bunting between posts
def bunting(a, b, n=9, sag=0.45):
    a, b = Vector(a), Vector(b)
    C = lambda t: a.lerp(b, t) + Vector((0, 0, -4 * sag * t * (1 - t)))
    tube(gH, [C(t) for t in np.linspace(0, 1, 7)], 0.014, ROPE, 4, n=3)
    d = (b - a).normalized()
    for i in range(n):
        p = C((i + 0.5) / n)
        c = pick(["#e2523f", "#f2b233", "#a23fd0", "#3fa7c9", "#f4ead8"])
        gH.add(
            [
                (p - d * 0.1)[:],
                (p + d * 0.1)[:],
                (p + Vector((0, 0, -0.27)))[:],
                (p - d * 0.1 + Vector((0.004, 0.004, 0)))[:],
                (p + d * 0.1 + Vector((0.004, 0.004, 0)))[:],
                (p + Vector((0.004, 0.004, -0.27)))[:],
            ],
            [(0, 1, 2), (5, 4, 3)],
            c,
        )


bunting((-6.4, -6.6, 1.7), (-1.0, -9.4, 1.7), 13)
bunting((-6.4, -6.6, 1.7), (-5.0, -3.0, 3.0), 9)
bunting((0.8, -6.8, 1.7), (-3.0, -3.0, 3.0), 10)

# =============================================================== people
gF = Group("Folk")


def person(x, y, a, coat, scarf, hat, s=1.0, pack=True, z=None):
    z = H(x, y) + 0.16 if z is None else z
    M = rz(a)
    L = lambda X, Y, Z: M @ Vector((X * s, Y * s, Z * s)) + Vector((x, y, z))
    sk = lin("#f0b48c")
    for k in (-1, 1):
        tube(gF, [L(k * 0.075, 0, 0.06), L(k * 0.08, 0, 0.34)], 0.052 * s, lin("#4a5a78"), 8, n=2)
        blob(gF, L(k * 0.08, -0.03, 0.05), 0.075 * s, lin("#5a3522"), 1, 0, (1, 1.4, 0.75))
        tube(
            gF,
            [L(k * 0.14, 0, 0.62), L(k * 0.22, -0.02, 0.5), L(k * 0.2, -0.09, 0.38)],
            0.042 * s,
            lin(coat) * 0.85,
            7,
            n=3,
        )
        blob(gF, L(k * 0.2, -0.1, 0.36), 0.045 * s, sk, 1, 0)
    lathe(
        gF,
        L(0, 0, 0.3),
        [(0.17 * s, 0), (0.16 * s, 0.12 * s), (0.13 * s, 0.3 * s), (0.08 * s, 0.4 * s)],
        lin(coat),
        12,
    )
    lathe(gF, L(0, 0, 0.4), [(0.166 * s, 0), (0.166 * s, 0.05 * s)], lin("#4b2f1f"), 12, cap=False)
    lathe(gF, L(0, 0, 0.64), [(0.1 * s, 0), (0.125 * s, 0.04 * s), (0.1 * s, 0.09 * s)], lin(scarf), 10)
    beam(gF, L(0.04, 0.1, 0.68), L(0.07, 0.24, 0.5), 0.06, 0.03, lin(scarf))
    blob(gF, L(0, 0, 0.83), 0.15 * s, sk, 2, 0, (1, 1, 1.05), shade=0.1)
    blob(gF, L(0, 0.035, 0.87), 0.155 * s, lin("#5b3420"), 2, 0.05)
    for k in (-1, 1):
        blob(gF, L(k * 0.055, -0.142, 0.83), 0.018 * s, lin("#22181a"), 1, 0)
    lathe(
        gF,
        L(0, 0, 0.9),
        [
            (0.23 * s, 0),
            (0.24 * s, 0.025 * s),
            (0.13 * s, 0.05 * s),
            (0.12 * s, 0.15 * s),
            (0.05 * s, 0.2 * s),
        ],
        lin(hat),
        14,
    )
    if pack:
        box(gF, L(0, 0.17, 0.52), (0.22 * s, 0.13 * s, 0.26 * s), lin("#9a6236"), M, 0.01, segs=2)
        tube(gF, [L(-0.13, 0.17, 0.68), L(0.13, 0.17, 0.68)], 0.05 * s, lin("#d9c08c"), 8, n=1)


person(-3.0, -10.1, 2.8, "#2f6fb5", "#e2432f", "#f3efe6", 1.05)
person(0.2, -6.9 + 0.15, 0.4, "#6d9a3c", "#f2b233", "#a8542a", 0.95, False)
person(-1.3, -8.7, -1.2, "#c4503a", "#f4ead8", "#6b4a8a", 0.9, False)
person(10.6, -9.5, -0.4, "#8a4fb0", "#f2b233", "#d9b45c", 0.95, True, 0.95)
person(-9.0, -1.4, 0.2, "#d18a35", "#2f6fb5", "#5b3a25", 0.95, False)
person(b1.x - 0.3, b1.y - 0.4, -0.7, "#3f8f86", "#f4ead8", "#c4503a", 0.9, False, b1.z + 0.06)
print("village", gH.n)

# =============================================================== trees & plants
gW = Group("TreeTrunks")
gL = Group("Foliage", uv=True)
GREEN = ("#3f7a2c", "#6fae3c", "#a5d356")
DEEP = ("#2c6335", "#4c9142", "#83bf55")
ORANGE = ("#c44a1c", "#f07a26", "#ffb43a")
GOLD = ("#d18a1e", "#f5b52e", "#ffe064")
PINKT = ("#b03a86", "#e764ae", "#ffb0d6")


def crown(c, rad, pal, n, br, sub=2, sway=0.6):
    """cauliflower crown made of many lumpy puffs, flecked with loose leaves"""
    c = np.array(c)
    rad = np.array(rad)
    a, b, d = [lin(p) for p in pal]
    B = []
    for i in range(n):
        zf = 1 - 1.55 * (i + 0.5) / n
        rr = math.sqrt(max(0, 1 - zf * zf))
        an = i * 2.39996 + R.uniform(-0.25, 0.25)
        v = np.array([rr * cos(an), rr * sin(an), zf]) * R.uniform(0.72, 0.95)
        B.append((v, br * R.uniform(0.8, 1.25)))
    B += [
        (np.array([R.uniform(-0.4, 0.4), R.uniform(-0.4, 0.4), R.uniform(-0.2, 0.5)]), br * 1.5)
        for _ in range(max(2, n // 7))
    ]
    for v, r in B:
        t = v[2] * 0.5 + 0.5 + R.uniform(-0.13, 0.13)
        k = a + (b - a) * min(1, t * 1.7) if t < 0.6 else b + (d - b) * min(1, (t - 0.6) * 1.8)
        p = c + v * rad
        blob(gL, p, r, k * 0.8, sub, 0.22, (1, 1, 0.88), 2, 2.0, np.clip(k * 1.25, 0, 1), sway)
        m = int(46 * (r / 0.8) ** 1.6) + 6  # leaf flecks roughen the silhouette
        V, F, C, U = [], [], [], []
        for _ in range(m):
            u = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0.35, 1))).normalized()
            e = u.orthogonal().normalized()
            e = Matrix.Rotation(R.uniform(0, 6.3), 3, u) @ e
            f = u.cross(e)
            s = R.uniform(0.05, 0.11) * min(1.2, 0.6 + r * 0.5)
            q = Vector(p) + Vector((u.x, u.y, u.z * 0.88)) * r * R.uniform(0.98, 1.05)
            q0 = len(V)
            V += [
                (q - e * s)[:],
                (q + f * s * 0.45 + u * s * 0.5)[:],
                (q + e * s + u * s * 0.7)[:],
                (q - f * s * 0.45 + u * s * 0.5)[:],
            ]
            F.append((q0, q0 + 1, q0 + 2, q0 + 3))
            cc = np.clip(k * R.uniform(1.0, 1.6) * (0.75 + 0.35 * max(0, u.z)), 0, 1)
            C += [cc] * 4
            U += [(sway * 1.3, R.random())] * 4
        gL.add(V, F, C, 2, U)


def tree(
    x, y, z, h, rad, pal, n=26, br=0.75, trunk=0.35, lean=(0, 0), wood=("#7a4a2a", "#b98450"), roots=5, sub=2
):
    w0, w1 = lin(wood[0]), lin(wood[1])
    top = Vector((x + lean[0], y + lean[1], z + h))
    j = lambda s: R.uniform(-s, s)
    P = [
        (x, y, z - 0.3),
        (x + lean[0] * 0.1 + j(0.25) * trunk * 3, y + j(0.2) * trunk * 3, z + h * 0.3),
        (x + lean[0] * 0.6 - j(0.2) * trunk * 3, y + lean[1] * 0.5, z + h * 0.65),
        top,
    ]
    tube(
        gW,
        P,
        [trunk * 1.35, trunk * 0.85, trunk * 0.7, trunk * 0.5],
        w0,
        12 if trunk > 0.25 else 7,
        0.13,
        1.5,
        7,
        w1,
    )
    for i in range(roots):
        a = i / roots * 2 * pi + j(0.3)
        l = trunk * R.uniform(2.2, 3.4)
        tube(
            gW,
            [
                (x, y, z + trunk * 1.4),
                (x + l * 0.5 * cos(a), y + l * 0.5 * sin(a), z + trunk * 0.35),
                (x + l * cos(a), y + l * sin(a), z - 0.2),
            ],
            [trunk * 0.6, trunk * 0.4, trunk * 0.12],
            w0,
            7,
            0.1,
        )
    c = top + Vector((0, 0, rad[2] * 0.55))
    m = 7 if trunk > 0.3 else 4
    for i in range(m):
        a = i / m * 2 * pi + j(0.3)
        e = c + Vector((cos(a) * rad[0] * 0.62, sin(a) * rad[1] * 0.62, j(0.2) * rad[2]))
        s = Vector(P[2]).lerp(top, R.uniform(0.35, 1))
        tube(
            gW,
            [s, s.lerp(e, 0.5) + Vector((0, 0, -rad[2] * 0.12)), e],
            [trunk * 0.4, trunk * 0.25, trunk * 0.12],
            w0,
            7,
            0.1,
            col2=w1,
        )
    crown(c, rad, pal, n, br, sub)


def vine(p, ln, g=None):
    x, y, z = p
    pts = [(x, y, z)] + [
        (x + R.uniform(-0.09, 0.09), y + R.uniform(-0.09, 0.09), z - ln * t) for t in (0.35, 0.7, 1)
    ]
    S = tube(gL, pts, [0.025, 0.02, 0.012], lin("#4c7a2c"), 4, n=4, mat=2, sway=1.0)
    for i, q in enumerate(S[1:]):
        for s in (-1, 1):
            k = 0.1 * (1.2 - i / len(S))
            gL.add(
                [
                    q[:],
                    (q + Vector((s * k, 0.03, -0.02)))[:],
                    (q + Vector((s * k * 1.3, 0, -k * 1.2)))[:],
                    (q + Vector((s * 0.02, 0, -k)))[:],
                ],
                [(0, 1, 2, 3)],
                pick(["#6fae3c", "#8cc44a", "#4c8a33"]),
                2,
                [(i / len(S), 0.3)] * 4,
            )


# the giant double-crowned tree, left cliff
gx, gy = -14.0, 4.2
gz = CE.lev[CE.cell(gx, gy)]
tree(gx, gy, gz, 5.2, (4.0, 3.7, 2.5), GREEN, 62, 1.05, 0.78, (0.5, -0.2), roots=8, sub=3)
tree(-15.6, 0.6, H(-15.6, 0.6), 2.9, (2.7, 2.5, 1.7), DEEP, 36, 0.84, 0.5, (-0.7, -0.4), roots=6, sub=3)
tube(
    gW,
    [(gx + 0.3, gy, gz + 2.6), (gx + 1.7, gy - 0.9, gz + 2.8), (gx + 2.7, gy - 1.3, gz + 3.8)],
    [0.35, 0.22, 0.15],
    lin("#7a4a2a"),
    9,
    0.12,
    col2=lin("#b98450"),
)
crown((gx + 2.7, gy - 1.3, gz + 4.05), (0.9, 0.85, 0.45), GREEN, 11, 0.42)
lamp((gx + 2.0, gy - 1.1, gz + 1.9), 1.5)
tube(gH, [(gx + 2.0, gy - 1.1, gz + 3.0), (gx + 2.0, gy - 1.1, gz + 2.1)], 0.02, ROPE, 4, n=1)
for _ in range(12):
    a = R.uniform(0, 6.3)
    vine((gx + 0.5 + 3.3 * cos(a), gy - 0.2 + 3.0 * sin(a), gz + 5.7), R.uniform(1, 2.6))
# autumn trees, right cliff
tree(
    13.9,
    7.4,
    CE.lev[CE.cell(13.9, 7.4)],
    3.6,
    (3.4, 3.2, 2.3),
    ORANGE,
    50,
    1.0,
    0.6,
    (0.3, -0.2),
    ("#5d3a28", "#94663f"),
    7,
    3,
)
tree(9.4, 7.4, H(9.4, 7.4), 2.5, (1.9, 1.8, 1.6), ORANGE, 28, 0.72, 0.33, (-0.3, 0), ("#5d3a28", "#94663f"))
tree(16.6, 5.2, H(16.6, 5.2), 1.9, (1.5, 1.4, 1.2), GOLD, 20, 0.62, 0.28, (0.3, 0))
SM = [
    (4.2, 2.4, 1.6, 1.15, ORANGE),
    (-10.8, 3.0, 1.5, 1.0, GOLD),
    (-4.6, 7.6, 1.5, 1.1, DEEP),
    (-11.3, -1.2, 1.4, 0.95, ORANGE),
    (5.0, -1.4, 1.3, 0.9, GREEN),
    (4.6, -7.5, 1.3, 0.85, ORANGE),
    (-10.4, -10.1, 1.4, 0.9, GREEN),
    (15.0, -8.2, 1.5, 1.1, PINKT),
    (17.4, -1.3, 1.6, 1.15, GREEN),
    (-16.6, -5.2, 1.7, 1.2, GREEN),
    (-11.6, -8.0, 1.5, 1.1, GOLD),
    (7.4, 1.0, 1.3, 0.85, PINKT),
    (2.6, 9.2, 1.6, 1.2, ORANGE),
    (-7.2, 9.0, 1.7, 1.25, GREEN),
    (17.0, 2.6, 1.3, 0.9, ORANGE),
    (8.6, 10.0, 1.4, 1.0, DEEP),
    (-0.2, 11.0, 1.4, 1.0, GOLD),
    (4.3, -11.2, 1.2, 0.8, PINKT),
    (-12.0, 7.8, 1.6, 1.1, DEEP),
    (6.2, 4.6, 1.5, 1.05, GREEN),
]


def okay(x, y, m=0.95):
    return edge_r(x, y) < m and CE.kind[CE.cell(x, y)] == "grass"


for x, y, h, r, p in SM:
    if edge_r(x, y) < 0.97 and CE.kind[CE.cell(x, y)] != "pool":
        tree(
            x,
            y,
            H(x, y),
            h,
            (r, r, r * 0.8),
            p,
            15,
            r * 0.5,
            0.15,
            (R.uniform(-0.2, 0.2), R.uniform(-0.2, 0.2)),
            roots=4,
        )
print("trees", gL.n)

free = lambda x, y, m=0.95: okay(x, y, m) and path(x, y) < -0.12 and math.hypot(x - TX, y - TY) > 2.9
HUTS = [
    (2.5, 0.3),
    (-6, 0.5),
    (-9.6, 0.1),
    (1.6, -3.9),
    (-8.4, -4.6),
    (14.7, 1.7),
    (-13.2, -4.2),
    (-15.7, -2.4),
    (15.9, -3.3),
]
clear = lambda x, y: all(math.hypot(x - a, y - b) > 1.55 for a, b in HUTS)


def spot(m=0.95):
    while True:
        x, y = R.uniform(-20, 20), R.uniform(-14, 14)
        if free(x, y, m) and clear(x, y):
            return x, y, CE.lev[CE.cell(x, y)] + 0.07


gK = Group("Plants", uv=True)
# grass tufts
for _ in range(3000):
    x, y, z = spot(0.985)
    V, F, C, U = [], [], [], []
    big = R.random() < 0.22
    c = GRASS1 * R.uniform(0.7, 1.25) + (GRASS3 - GRASS1) * R.random() * 0.6
    for k in range(5 if big else 4):
        a = R.uniform(0, 6.3)
        h = R.uniform(0.28, 0.5) if big else R.uniform(0.12, 0.26)
        w = 0.03 + h * 0.05
        l = h * R.uniform(0.2, 0.6)
        s = Vector((-sin(a), cos(a), 0)) * w
        d = Vector((cos(a), sin(a), 0))
        b = Vector((x, y, z - 0.03)) + d * R.uniform(0, 0.06)
        q = len(V)
        V += [
            (b - s)[:],
            (b + s)[:],
            (b + d * l * 0.4 + s * 0.7 + Vector((0, 0, h * 0.6)))[:],
            (b + d * l * 0.4 - s * 0.7 + Vector((0, 0, h * 0.6)))[:],
            (b + d * l + Vector((0, 0, h)))[:],
        ]
        F += [(q, q + 1, q + 2, q + 3), (q + 3, q + 2, q + 4)]
        C += [c * 0.5, c * 0.5, c, c, np.clip(c * 1.45, 0, 1)]
        U += [(0, 0), (0, 0), (0.5, 0.2), (0.5, 0.2), (1, 0.2)]
    gK.add(V, F, C, 2, U)


def leaf(p, a, ln, w, up, c, g=gK):
    p = Vector(p)
    d = Vector((cos(a), sin(a), 0))
    s = Vector((-sin(a), cos(a), 0))
    V, C, U, F = [], [], [], []
    for i, t in enumerate((0, 0.3, 0.65, 1)):
        q = p + d * ln * t + Vector((0, 0, up * (t * 1.6 - t * t * 1.05)))
        ww = w * sin(pi * (0.15 + 0.85 * t)) * (1 if i < 3 else 0.05)
        V += [(q - s * ww)[:], (q + Vector((0, 0, -w * 0.35)))[:], (q + s * ww)[:]]
        C += [c * (1.1 + 0.3 * t), c * (0.65 + 0.3 * t), c * (1.1 + 0.3 * t)]
        U += [(t * 0.7, 0.4)] * 3
    for i in range(3):
        F += [(3 * i, 3 * i + 1, 3 * i + 4, 3 * i + 3), (3 * i + 1, 3 * i + 2, 3 * i + 5, 3 * i + 4)]
    g.add(V, F, C, 2, U)


def flower(x, y, z, s, col, kind):
    h = s * R.uniform(0.5, 0.95)
    tube(
        gK,
        [(x, y, z - 0.05), (x + R.uniform(-0.05, 0.05), y, z + h)],
        0.022 * s + 0.006,
        lin("#4f8a34"),
        4,
        n=2,
        mat=2,
        sway=0.6,
    )
    a0 = R.uniform(0, 6)
    for k in range(3):
        leaf((x, y, z), a0 + k * 2.1, s * 0.4, s * 0.06, s * 0.28, lin("#5f9e38") * R.uniform(0.8, 1.2))
    c = lin(col)
    if kind == 0:  # open bloom, two rings of petals
        for rr, n, up in ((0.42, 7, 0.10), (0.28, 5, 0.22)):
            for k in range(n):
                leaf(
                    (x, y, z + h),
                    a0 + k * 2 * pi / n + rr,
                    s * rr,
                    s * 0.13,
                    s * up,
                    c * (1.15 if rr < 0.3 else 0.9),
                )
        blob(gK, (x, y, z + h + s * 0.07), s * 0.08, lin("#ffd24a"), 1, 0.05, mat=2, sway=0.6)
    elif kind == 1:  # tulip cup
        for k in range(5):
            leaf(
                (x, y, z + h - s * 0.03),
                a0 + k * 2 * pi / 5,
                s * 0.17,
                s * 0.12,
                s * 0.42,
                c * R.uniform(0.85, 1.2),
            )
    else:  # lavender-like spire
        for k in range(9):
            blob(
                gK,
                (x + R.uniform(-0.03, 0.03) * s, y + R.uniform(-0.03, 0.03) * s, z + h * 0.5 + k * s * 0.075),
                s * 0.075 * (1.25 - k * 0.09),
                c * (1 + k * 0.05),
                1,
                0.1,
                mat=2,
                sway=0.6,
            )


FL = ["#f2672a", "#ff9a2e", "#e8386a", "#c93fc0", "#8a55d8", "#ffd040", "#ff7fb0", "#f4f0ff"]
for _ in range(75):
    x, y, z = spot(0.94)
    c = R.choice(FL)
    kd = R.choice((0, 0, 1, 2))
    for _ in range(R.randint(2, 5)):
        X, Y = x + R.gauss(0, 0.3), y + R.gauss(0, 0.3)
        if free(X, Y):
            flower(X, Y, z, R.uniform(0.4, 0.75), c, kd)
for x, y, c in (
    (-8.8, -8.6, "#f2672a"),
    (-7.7, -9.2, "#e8386a"),
    (3.4, -10.4, "#ff9a2e"),
    (6.3, -10.2, "#c93fc0"),
    (-12.6, -6.5, "#8a55d8"),
    (14, -8.9, "#f2672a"),
    (16.5, -5.6, "#ffd040"),
    (0.6, -11.2, "#8a55d8"),
    (-5.9, -10.6, "#ff9a2e"),
):
    if okay(x, y, 0.97):
        flower(x, y, 0.05, 1.35, c, 0)
        flower(x + 0.45, y + 0.2, 0.05, 1.0, c, 0)
for _ in range(26):  # agave / broad-leaf clumps
    x, y, z = spot(0.93)
    n = 11
    c = pick(["#4f9a3a", "#7ab53c", "#3f8a55"])
    s = R.uniform(0.5, 0.95)
    for k in range(n):
        leaf(
            (x, y, z),
            k * 2.4,
            s * R.uniform(0.7, 1),
            s * 0.13,
            s * R.uniform(0.4, 1.0),
            c * R.uniform(0.8, 1.2),
        )
for _ in range(46):
    x, y, z = spot(0.94)
    p = R.choice((PURPLE, PINK, RED, RED))
    for k in range(R.randint(1, 3)):
        shroom(
            gM,
            x + R.uniform(-0.35, 0.35) * (k > 0),
            y + R.uniform(-0.35, 0.35) * (k > 0),
            z,
            R.uniform(0.22, 0.55),
            R.uniform(0.13, 0.3),
            p,
            0.05,
            5,
        )
for x, y, h, r, p in (
    (-17.2, -0.9, 2.2, 0.95, PURPLE),
    (-10.2, -9.2, 1.5, 0.75, PINK),
    (17.5, -4.9, 1.9, 0.85, PURPLE),
    (3.2, 8.0, 1.9, 0.9, PINK),
    (-6.6, 6.7, 2.0, 0.9, PURPLE),
    (6.7, -11.4, 1.1, 0.6, RED),
    (11.8, 9.6, 1.6, 0.7, PURPLE),
    (-17.6, 2.6, 1.7, 0.8, RED),
):
    if edge_r(x, y) < 0.97 and CE.kind[CE.cell(x, y)] != "pool":
        shroom(gM, x, y, H(x, y), h, r, p, 0.18, 9)
# bushes, boulders
for _ in range(34):
    x, y, z = spot(0.94)
    p = R.choice((GREEN, DEEP, ORANGE, PINKT, GOLD, GREEN))
    s = R.uniform(0.35, 0.65)
    crown((x, y, z + s * 0.35), (s, s, s * 0.6), p, 7, s * 0.5, 2, 0.25)
for _ in range(70):
    x, y, z = spot(0.96)
    rock(gR, (x, y, z), R.uniform(0.12, 0.42), vary(pick(ROCK)), 0.8)
n = 0
while n < 62:  # shoreline boulders
    a = R.uniform(0, 6.3)
    rr = R.uniform(0.9, 1.1)
    x, y = 8.6 + 5.3 * rr * cos(a), -4.4 + 3.9 * rr * sin(a)
    if abs(x - 10.6) < 1.7 and (y < -6.5 or y > -2.2) or abs(y + 5) < 1.1 and x < 5 or edge_r(x, y) > 0.94:
        continue
    rock(gR, (x, y, R.uniform(-0.45, 0.0)), R.uniform(0.25, 0.62), vary(pick(ROCK)), 0.8)
    n += 1
for _ in range(9):
    a = R.uniform(0, 6.3)
    r = R.uniform(0, 0.7)
    lx_, ly_ = 7.6 + 3.5 * r * cos(a), -3.6 + 2.4 * r * sin(a)
    lathe(
        gK,
        (lx_, ly_, POOL_Z + 0.03),
        [(0.02, 0.015, lin("#9ccc55")), (0.2, 0.01, lin("#6fae3c")), (0.26, 0.03, lin("#4c8a33"))],
        None,
        12,
        2,
        False,
    )
    flower(lx_, ly_, POOL_Z - 0.05, 0.3, "#ff9fd0", 0) if _ % 2 else None
# vines over the island's rim and cliffs
k = 0
while k < 95:
    a = R.uniform(0, 6.283)
    r = 1.0
    x, y = cos(a) * AX, sin(a) * AY
    while edge_r(x, y) > 0.985:
        x *= 0.99
        y *= 0.99
    if CE.kind[CE.cell(x, y)] == "pool":
        k += 1
        continue
    vine((x * 1.012, y * 1.012, H(x, y) - 0.05), R.uniform(0.8, 3.2))
    k += 1
for _ in range(26):  # exposed roots under the island
    a = R.uniform(0, 6.283)
    r = R.uniform(0.35, 0.85)
    x, y = r * AX * cos(a), r * AY * sin(a)
    z = CE.bot[CE.cell(x, y)] + 0.4
    ln = R.uniform(1, 2.6)
    tube(
        gW,
        [
            (x, y, z),
            (x + R.uniform(-0.4, 0.4), y + R.uniform(-0.4, 0.4), z - ln * 0.5),
            (x + R.uniform(-0.5, 0.5), y + R.uniform(-0.5, 0.5), z - ln),
        ],
        [0.12, 0.06, 0.015],
        lin("#6b4a35"),
        6,
        0.1,
    )

# =============================================================== water
gQ = Group("WaterPool", uv=True)
st = 0.22
xs = np.arange(2.2, 15.4, st)
ys = np.arange(-14, 0.6, st)
pool = np.array([i for i in CE.poly if CE.kind[i] == "pool"])
land = np.array([i for i in range(len(CE.P)) if i not in set(pool)])
kp, kl = cKDTree(CE.P[pool]), cKDTree(CE.P[land])
ix = {}
V, U, F = [], [], []


def shore(x, y):
    d1, a = kp.query((x, y))
    d2, b = kl.query((x, y))
    return (d2**2 - d1**2) / (2 * np.linalg.norm(CE.P[pool[a]] - CE.P[land[b]]))


for i, x in enumerate(xs):
    for j, y in enumerate(ys):
        s = shore(x, y)
        if s > -0.45 and edge_r(x, y) < 1.0 - (0 if s > 0.1 else 0.02):
            ix[i, j] = len(V)
            V.append((x, y, POOL_Z))
            U.append((max(-1, min(3, s)) * 0.25 + 0.25, 0))
for i, j in ix:
    q = [ix.get(k) for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
    if None not in q:
        F.append(tuple(q))
gQ.add(V, F, lin("#27c5dd"), 4, U)
gY = Group("Waterfalls", uv=True)


def fall(x, y, z, vy, width, zend, ground=None, spread=1.0):
    """simulate a sheet of water: run along the ledge, go ballistic at the lip"""
    P = [Vector((x, y, z))]
    v = Vector((0, vy, 0))
    p = P[0].copy()
    air = False
    hits = []
    for _ in range(2000):
        dt = 0.02
        gz_ = (
            max(ground(p.x + o, p.y + v.y * dt - q) for o in (-0.6, 0, 0.6) for q in (0, 0.12)) + 0.32
            if ground
            else -99
        )
        if p.z > gz_ + 0.05:
            v.z -= 9 * dt * 1.0
            air = True
        p = p + v * dt
        if p.z <= gz_:
            if air and abs(v.z) > 3:
                hits.append(p[:])
            p.z = gz_
            v.z = 0
            air = False
        if (p - P[-1]).length > 0.16:
            P.append(p.copy())
        if p.z < zend:
            break
    V, U, F, d, K = [], [], [], 0.0, 9
    N = len(P)
    for i, p in enumerate(P):
        if i:
            d += (p - P[i - 1]).length
        t = (P[min(i + 1, N - 1)] - P[max(0, i - 1)]).normalized()
        nrm = Vector((0, -t.z, t.y)) if t.y else Vector((0, 1, 0))
        nrm = Vector((0, t.z, -t.y))
        for k in range(K):
            u = k / (K - 1)
            w = width * (1 + (spread - 1) * i / N)
            bow = 0.16 * (1 - (2 * u - 1) ** 2) + 0.07 * nz(u * 5, d * 0.35, 2)
            V.append((p + Vector(((u - 0.5) * w, 0, 0)) - nrm * bow)[:])
            U.append((u, d * 0.1))
    for i in range(N - 1):
        for k in range(K - 1):
            a = i * K + k
            F.append((a, a + 1, a + K + 1, a + K))
    gY.add(V, F, lin("#8fe6f2"), 5, U)
    return hits + [P[-1][:]]


ground = lambda x, y: H(x, y) if CE.kind[CE.cell(x, y)] != "pool" else -9
splash = fall(FX, 5.0, 6.9, -1.25, 1.5, POOL_Z, ground, 1.25)
yy = -8.0
while edge_r(10.6, yy) < 1:
    yy -= 0.05
fall(
    10.6, yy + 1.1, POOL_Z + 0.03, -2.7, 2.5, -19, lambda x, y: POOL_Z - 0.16 if y > yy + 0.15 else -99, 1.45
)


# =============================================================== satellites
def islet(name, r, loc, deco):
    g = Group(name, uv=True)
    global gW, gL, gM, H
    er = lambda x, y: math.hypot(x, y) / r / (1 + 0.25 * nz(x / r * 1.3 + loc[0], y / r * 1.3, 2))
    c = Cells(
        0,
        0,
        r * 1.9,
        r * 1.9,
        0.85,
        lambda x, y: er(x, y) < 1,
        lambda s, i, x, y: (0.5, "rock", 0) if R.random() < 0.12 and er(x, y) > 0.6 else (-0.03, "grass", 0),
        lambda x, y: -(1.2 + 1.7 * r * (1 - er(x, y) ** 1.5)) + R.uniform(-0.7, 0.4),
    )
    c.rocks(g)
    c.surface(g, lambda x, y: -1)
    sv = gW, gL, gM
    gW = gL = gM = g
    deco(g)
    gW, gL, gM = sv
    for _ in range(14):
        a = R.uniform(0, 6.3)
        vine_at(g, r * 0.97 * cos(a), r * 0.97 * sin(a))
    LOC[name] = loc


def vine_at(g, x, y):
    global gL
    s = gL
    gL = g
    vine((x, y, 0), R.uniform(0.6, 1.6))
    gL = s


LOC = {}
islet(
    "Islet_A",
    2.3,
    (-25, -5, 4.5),
    lambda g: (
        tree(0.2, 0.3, 0, 1.9, (1.6, 1.5, 1.2), PINKT, 22, 0.62, 0.26),
        shroom(g, -1.2, -0.6, 0, 0.7, 0.42, PURPLE),
        shroom(g, 1.2, -0.9, 0, 0.5, 0.3, RED),
    ),
)
islet(
    "Islet_B",
    1.9,
    (24.5, -8, 6.5),
    lambda g: (
        shroom(g, 0, 0, 0, 2.6, 1.6, PURPLE, 0.3, 14),
        shroom(g, 0.9, -0.9, 0, 0.8, 0.45, PINK),
        rock(g, (-1, -0.6, 0.1), 0.35, vary(pick(ROCK))),
    ),
)
islet("Islet_C", 1.4, (22.5, 8, -4), lambda g: tree(0, 0, 0, 1.4, (1.1, 1.0, 0.9), GOLD, 15, 0.5, 0.17))
islet("Islet_D", 1.2, (-22, 6, -5), lambda g: tree(0, 0, 0, 1.2, (0.95, 0.9, 0.8), ORANGE, 14, 0.45, 0.15))


# =============================================================== hot-air balloons, clouds, spires
def balloon(name, cols, loc):
    g = Group(name)
    LOC[name] = loc
    G, S = 12, 4
    c = [lin(k) for k in cols]
    pr = [
        (0.30, 0),
        (0.42, 0.25),
        (0.80, 0.80),
        (1.12, 1.35),
        (1.28, 1.85),
        (1.25, 2.3),
        (1.02, 2.72),
        (0.62, 3.0),
        (0.2, 3.12),
        (0.01, 3.13),
    ]
    zz = np.linspace(0, len(pr) - 1, 22)
    rs = np.interp(zz, range(len(pr)), [p[0] for p in pr])
    hs = np.interp(zz, range(len(pr)), [p[1] for p in pr])
    for i in range(G):
        V, C, F = [], [], []
        for r, h in zip(rs, hs):
            for s in range(S + 1):
                a = (i + s / S) / G * 2 * pi
                k = r * (1 + 0.055 * sin(pi * s / S))
                V.append((k * cos(a), k * sin(a), h + 0.9))
                cc = c[i % 2]
                cc = c[2] if 1.52 < h < 1.98 else cc
                C.append(cc)
        for a in range(21):
            for s in range(S):
                b = a * (S + 1) + s
                F.append((b, b + 1, b + S + 2, b + S + 1))
        g.add(V, F, C, 1)
    lathe(g, (0, 0, 0.86), [(0.29, 0), (0.33, 0.04), (0.31, 0.1)], lin("#8a5a35"), 24, cap=False)
    for k in range(5):
        lathe(
            g,
            (0, 0, k * 0.085),
            [(0.2 + 0.008 * k, 0), (0.235 + 0.008 * k, 0.042), (0.2 + 0.008 * k, 0.085)],
            vary(lin("#a8743f"), 0.1),
            14,
            cap=k == 0,
        )
    lathe(g, (0, 0, 0.42), [(0.22, 0), (0.28, 0.03), (0.22, 0.06)], lin("#6d452a"), 14, cap=False)
    for i in range(6):
        a = i / 6 * 2 * pi
        tube(
            g, [(0.24 * cos(a), 0.24 * sin(a), 0.44), (0.3 * cos(a), 0.3 * sin(a), 0.92)], 0.011, ROPE, 4, n=1
        )
        blob(g, (0.27 * cos(a + 0.5), 0.27 * sin(a + 0.5), 0.2), 0.06, lin("#d9c08c"), 1, 0.1, (1, 1, 1.5))
    blob(g, (0, 0, 0.72), 0.05, lin("#ffb347"), 1, 0, (1, 1, 1.8), 3)


balloon("Balloon_A", ("#e8503f", "#f98a63", "#ffd9a0"), (60, 0, 0))
balloon("Balloon_B", ("#e0569c", "#f79ac4", "#fff0e4"), (66, 0, 0))
balloon("Balloon_C", ("#f08a24", "#ffc04a", "#8d4bc4"), (72, 0, 0))
for i, nm in enumerate("ABC"):
    g = Group("Cloud_" + nm)
    LOC[g.name] = (60 + i * 12, 20, 0)
    n = 13
    for k in range(n):
        t = k / (n - 1) * 2 - 1
        r = (1.5 * (1 - t * t) + 0.45) * R.uniform(0.75, 1.1)
        blob(
            g,
            (
                t * 3.8 + R.uniform(-0.3, 0.3),
                R.uniform(-0.8, 0.8),
                r * 0.55 + R.uniform(0, 0.4) * (1 - abs(t)),
            ),
            r,
            lin("#ffffff"),
            3,
            0.16,
            (1, 0.85, 0.8),
            6,
            1.4,
            shade=0.0,
        )
g = Group("Spires")
LOC["Spires"] = (0, 0, 0)
for k in range(46):
    a = R.uniform(0, 6.283)
    d = R.uniform(62, 150)
    x, y = d * cos(a), d * sin(a)
    h = R.uniform(14, 44) * (0.6 + d / 190)
    r = R.uniform(3, 6.5) * (0.6 + d / 190)
    zb = -34
    for q in range(R.randint(3, 6)):
        rr = r * R.uniform(0.45, 1)
        ox, oy = (R.gauss(0, r * 0.75), R.gauss(0, r * 0.75)) if q else (0, 0)
        hh = h * (1 if q == 0 else R.uniform(0.35, 0.85))
        m = R.randint(5, 7)
        a0 = R.random()
        P = [
            (x + ox + rr * cos(a0 + 2 * pi * i / m), y + oy + rr * sin(a0 + 2 * pi * i / m)) for i in range(m)
        ]
        z = zb
        while z < zb + hh + 8:
            s = R.uniform(7, 15)
            t = 1 - 0.4 * (z - zb) / (hh + 8)
            cc = np.array([x + ox, y + oy])
            chunk(
                g,
                [cc + (np.array(p) - cc) * t * R.uniform(0.94, 1.04) for p in P],
                z,
                z + s,
                vary(lin("#8495a8"), 0.1),
                0.45,
                0.25,
                0.9,
            )
            z += s
    if R.random() < 0.3 and d > 85:
        mcap(
            g,
            (x, y, zb + h + 11),
            r * 1.15,
            r * 0.8,
            (lin("#7f7fb8"), lin("#9a8fce"), lin("#b9a9e2")),
            0,
            20,
            False,
            0.5,
        )
print("built")

# =============================================================== materials
mats = []
for i, n in enumerate(MATS):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "Col"
    nt.links.new(ca.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = {1: 0.38, 4: 0.06, 5: 0.2}.get(i, 0.85)
    if i == 3:
        nt.links.new(ca.outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 2.2
    m.use_backface_culling = i not in (2, 4, 5)
    mats.append(m)
objs = {}
for n, g in Group.all.items():
    objs[n] = g.build(mats, LOC.get(n, (0, 0, 0)))
objs["Boat"].location = (6.9, -6.2, POOL_Z)
objs["Boat"].rotation_euler[2] = 0.5
for i, p in enumerate(CHIM + [splash[0], splash[-1]]):
    e = bpy.data.objects.new(("Smoke_%d" if i < len(CHIM) else "Splash_%d") % i, None)
    e.location = p
    bpy.context.scene.collection.objects.link(e)

# weighted normals: flat faces, soft worn edges
for n, o in objs.items():
    if n in ("WaterPool", "Waterfalls"):
        continue
    md = o.modifiers.new("wn", "WEIGHTED_NORMAL")
    md.keep_sharp = False
    md.weight = 60
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.modifier_apply(modifier="wn")
    o.select_set(False)

# =============================================================== bake ambient occlusion into the vertex paint
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 40
sc.cycles.device = "CPU"
sc.world = bpy.data.worlds.new("World")
sc.world.light_settings.distance = 3.2
for n in ("WaterPool", "Waterfalls", "Lights"):
    objs[n].hide_render = True
sh = np.array([0.20, 0.17, 0.30])
for n, o in objs.items():
    if n in ("WaterPool", "Waterfalls", "Lights") or n.startswith("Cloud"):
        continue
    me = o.data
    a = me.color_attributes.new("AO", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = a
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
    m = len(me.vertices)
    ao = np.zeros(m * 4, "f")
    a.data.foreach_get("color", ao)
    ao = ao.reshape(-1, 4)[:, :1]
    c = me.color_attributes["Col"]
    col = np.zeros(m * 4, "f")
    c.data.foreach_get("color", col)
    col = col.reshape(-1, 4)
    ao = np.clip(ao * 1.12, 0, 1) ** (1.1 if n != "Foliage" else 0.8)
    if me.uv_layers:  # thin leaves and petals keep their colour
        sw = np.concatenate(Group.all[n].U)[:, :1]
        ao = np.maximum(ao, np.where(sw > 0.7, 0.82, np.where(sw > 0.15, 0.6, 0.0)))
    if n == "Plants":
        ao = np.maximum(ao, 0.62)
    col[:, :3] *= sh + (1 - sh) * ao
    c.data.foreach_set("color", col.ravel())
    print(n, m, "ao", ao.mean().round(2))
    me.color_attributes.remove(me.color_attributes["AO"])
    me.color_attributes.active_color = me.color_attributes["Col"]
for n in ("WaterPool", "Waterfalls", "Lights"):
    objs[n].hide_render = False
print("tris", sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs.values()))

bpy.ops.export_scene.gltf(
    filepath=HERE + "/island_raw.glb",
    export_format="GLB",
    export_vertex_color="ACTIVE",
    export_yup=True,
    export_apply=False,
    export_animations=False,
)

# =============================================================== a lit camera so the .blend renders out of the box
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 4.2
sun.data.color = (1, 0.9, 0.74)
sun.data.angle = 0.03
sun.rotation_euler = (0.85, 0.1, -0.65)
sc.collection.objects.link(sun)
w = sc.world
w.use_nodes = True
bg = next((x for x in w.node_tree.nodes if x.type == "BACKGROUND"), None) or w.node_tree.nodes.new(
    "ShaderNodeBackground"
)
bg.inputs[0].default_value = (0.32, 0.58, 0.9, 1)
bg.inputs[1].default_value = 0.9
if not any(x.type == "OUTPUT_WORLD" for x in w.node_tree.nodes):
    ow = w.node_tree.nodes.new("ShaderNodeOutputWorld")
    w.node_tree.links.new(bg.outputs[0], ow.inputs[0])
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
cam.data.lens = 38
cam.location = (3, -47, 17)
cam.rotation_euler = (Vector((0, 0, 3.2)) - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(cam)
sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
sc.cycles.samples = 48
sc.view_settings.view_transform = "Standard"
for i, (n, p) in enumerate(
    (
        ("Balloon_A", (-13, 6, 15)),
        ("Balloon_B", (9, 12, 17)),
        ("Balloon_C", (20, 2, 12)),
        ("Cloud_A", (-24, 25, 6)),
        ("Cloud_B", (24, 28, 10)),
        ("Cloud_C", (2, 40, 14)),
    )
):
    objs[n].location = p
bpy.ops.wm.save_as_mainfile(filepath=HERE + "/toadstool-isle.blend", compress=True)
print("saved")
