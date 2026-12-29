"""Small procedural-modelling toolkit on top of Blender's bmesh."""

import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector, Matrix, noise

R = random.Random(7)
MATS = ["Matte", "Gloss", "Foliage", "Glow", "Water", "Falls", "Cloud"]


def lin(h):
    h = h.lstrip("#")
    c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return np.array([x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c])


def pick(pal):
    return lin(R.choice(pal))


def vary(c, a=0.12):
    return np.clip(
        c * (1 + R.uniform(-a, a)) * np.array([1 + R.uniform(-a, a) * 0.3, 1, 1 + R.uniform(-a, a) * 0.3]),
        0,
        1,
    )


def nz(x, y, z=0.0, s=1.0):
    return noise.noise((x * s, y * s, z * s))


class Group:
    """Accumulates geometry + vertex colours, then becomes one Blender object."""

    all = {}

    def __init__(self, name, uv=False):
        self.name, self.uv = name, uv
        self.V, self.C, self.U, self.F, self.M, self.n = [], [], [], [], [], 0
        Group.all[name] = self

    def add(self, V, F, C, mat=0, U=None):
        V = np.asarray(V, float).reshape(-1, 3)
        C = np.asarray(C, float)
        if C.ndim == 1:
            C = np.tile(C, (len(V), 1))
        self.V.append(V)
        self.C.append(C)
        self.U.append(np.zeros((len(V), 2)) if U is None else np.asarray(U, float))
        n = self.n
        self.F.extend([tuple(i + n for i in f) for f in F])
        self.M.extend([mat] * len(F))
        self.n += len(V)

    def build(self, mats, loc=(0, 0, 0)):
        V = np.concatenate(self.V)
        C = np.clip(np.concatenate(self.C), 0, 1)
        U = np.concatenate(self.U)
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(V.tolist(), [], self.F)
        used = sorted(set(self.M))
        for m in used:
            me.materials.append(mats[m])
        remap = {m: i for i, m in enumerate(used)}
        me.polygons.foreach_set("material_index", [remap[m] for m in self.M])
        me.polygons.foreach_set("use_smooth", [True] * len(self.F))
        a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.c_[C, np.ones(len(C))].ravel())
        if self.uv:
            l = me.uv_layers.new(name="UVMap")
            idx = np.zeros(len(me.loops), int)
            me.loops.foreach_get("vertex_index", idx)
            l.data.foreach_set("uv", U[idx].ravel())
        me.update()
        o = bpy.data.objects.new(self.name, me)
        o.location = loc
        bpy.context.scene.collection.objects.link(o)
        return o


# ---------- solids ----------
def solid(g, V, F, col, bevel=0.05, segs=2, edge=1.35, mat=0, grad=0.0, mottled=0.08):
    """Bevelled convex solid whose worn edges are painted lighter."""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V]
    for f in F:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    r = bmesh.ops.bevel(
        bm, geom=bm.edges[:], offset=bevel, segments=segs, profile=0.5, affect="EDGES", clamp_overlap=True
    )
    bf = set(r["faces"])
    bm.verts.index_update()
    P = np.array([v.co[:] for v in bm.verts])
    C = np.tile(col, (len(P), 1))
    if segs > 1:
        for v in bm.verts:
            if all(f in bf for f in v.link_faces):
                C[v.index] *= edge
    if grad:
        z = P[:, 2]
        t = (z - z.min()) / (np.ptp(z) + 1e-6)
        C *= (1 - grad + 1.6 * grad * t)[:, None]
    if mottled:
        for i, p in enumerate(P):
            C[i] *= 1 + mottled * nz(*p, s=1.7) * 2
    g.add(P, [[v.index for v in f.verts] for f in bm.faces], C, mat)
    bm.free()


BOXF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def box(g, c, size, col, rot=None, jit=0.0, bevel=None, segs=1, mat=0, taper=1.0, edge=1.35):
    sx, sy, sz = [s / 2 for s in size]
    V = []
    for z, t in ((-sz, 1), (sz, taper)):
        for x, y in ((-sx, -sy), (sx, -sy), (sx, sy), (-sx, sy)):
            V.append(
                Vector((x * t + R.uniform(-jit, jit), y * t + R.uniform(-jit, jit), z + R.uniform(-jit, jit)))
            )
    M = rot if rot is not None else Matrix.Identity(3)
    c = Vector(c)
    V = [M @ v + c for v in V]
    b = bevel if bevel is not None else min(size) * 0.16
    solid(g, V, BOXF, col, b, segs, mat=mat, edge=edge, mottled=0.06)


def rz(a):
    return Matrix.Rotation(a, 3, "Z")


def beam(g, a, b, w, h, col, jit=0.012, roll=0, segs=1):
    a, b = Vector(a), Vector(b)
    d = b - a
    q = d.to_track_quat("X", "Z").to_matrix() @ Matrix.Rotation(roll, 3, "X")
    box(g, (a + b) / 2, (d.length, w, h), col, q, jit, segs=segs)


def smooth_path(P, n=6):
    P = [Vector(p) for p in P]
    Q = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1 : i + 3]
        for k in range(n):
            t = k / n
            out.append(
                0.5
                * (
                    (2 * p1)
                    + (p2 - p0) * t
                    + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                    + (3 * p1 - p0 - 3 * p2 + p3) * t**3
                )
            )
    return out + [P[-1]]


def tube(g, P, rad, col, sides=8, ridge=0.0, twist=0.0, n=5, col2=None, mat=0, sway=None):
    """Swept tube: trunks, branches, ropes, vines."""
    S = smooth_path(P, n) if len(P) > 2 or n > 1 else [Vector(p) for p in P]
    if callable(rad):
        rr = [rad(i / (len(S) - 1)) for i in range(len(S))]
    elif isinstance(rad, (list, tuple)):
        rr = list(np.interp(np.linspace(0, len(rad) - 1, len(S)), range(len(rad)), rad))
    else:
        rr = [rad] * len(S)
    V, C, F, U = [], [], [], []
    t0 = (S[1] - S[0]).normalized()
    u = t0.orthogonal().normalized()
    for i, p in enumerate(S):
        t = (S[min(i + 1, len(S) - 1)] - S[max(i - 1, 0)]).normalized()
        u = (u - t * u.dot(t)).normalized()
        w = t.cross(u)
        for j in range(sides):
            a = 2 * math.pi * j / sides + twist * i / len(S)
            rd = ridge * (1 if j % 2 else -1)
            q = rr[i] * (1 + rd + (ridge * 0.6 * nz(*p, s=2.1) if ridge else 0))
            v = p + (u * math.cos(a) + w * math.sin(a)) * q
            V.append(v)
            c = col if col2 is None else col + (col2 - col) * (i / len(S))
            C.append(c * (1 + rd * 1.8) * (1 + 0.15 * nz(*v, s=2.5)))
            U.append((0 if sway is None else sway * i / len(S), 0))
    for i in range(len(S) - 1):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            F.append((a, b, b + sides, a + sides))
    F.append(tuple(range(sides))[::-1])
    F.append(tuple(range((len(S) - 1) * sides, len(S) * sides)))
    g.add(V, F, C, mat, U)
    return S


def lathe(g, c, prof, col, sides=32, mat=0, cap=True, squash=(1, 1), wob=0.0):
    """prof: [(r,z,colour or None)]"""
    V, C, F = [], [], []
    for r, z, *cc in prof:
        for j in range(sides):
            a = 2 * math.pi * j / sides
            k = 1 + wob * nz(math.cos(a) * 1.3 + c[0], math.sin(a) * 1.3 + c[1], z)
            V.append(
                (c[0] + r * k * math.cos(a) * squash[0], c[1] + r * k * math.sin(a) * squash[1], c[2] + z)
            )
            C.append(cc[0] if cc else col)
    for i in range(len(prof) - 1):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            F.append((a, b, b + sides, a + sides))
    if cap:
        F.append(tuple(range(sides))[::-1])
        F.append(tuple(range((len(prof) - 1) * sides, len(prof) * sides)))
    g.add(V, F, C, mat)


_ico = {}


def ico(sub):
    if sub not in _ico:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
        bm.verts.index_update()
        _ico[sub] = (np.array([v.co[:] for v in bm.verts]), [[v.index for v in f.verts] for f in bm.faces])
        bm.free()
    return _ico[sub]


def blob(g, c, r, col, sub=2, rough=0.18, scale=(1, 1, 1), mat=0, freq=1.6, top=None, sway=0.0, shade=0.35):
    V, F = ico(sub)
    s = R.uniform(0, 99)
    P = np.empty_like(V)
    C = np.empty_like(V)
    for i, v in enumerate(V):
        k = (
            1
            + rough * nz(v[0] + s, v[1], v[2], freq)
            + rough * 0.5 * nz(v[0], v[1] + s, v[2], freq * 2.7)
            + (0.07 * nz(v[0] + s, v[1], v[2], 7.5) if sub > 2 and mat == 2 else 0)
        )
        P[i] = v * k * r * np.array(scale)
        t = max(0, min(1, v[2] * 0.5 + 0.5))
        cc = col if top is None else col + (top - col) * t**1.4
        C[i] = cc * (1 - shade + shade * 1.4 * t) * (1 + 0.5 * (k - 1))
    g.add(P + np.array(c), F, C, mat, np.tile([sway, R.random()], (len(P), 1)))


def rock(g, c, r, col, flat=1.0, bevel=0.12, n=11):
    """Chunky faceted boulder (bevelled convex hull)."""
    bm = bmesh.new()
    for i in range(n):
        v = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized() * R.uniform(0.85, 1.1)
        bm.verts.new((v.x * r, v.y * r, v.z * r * flat))
    h = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(
        bm, geom=[e for e in h["geom_interior"] if isinstance(e, bmesh.types.BMVert)], context="VERTS"
    )
    bmesh.ops.dissolve_limit(bm, angle_limit=0.5, verts=bm.verts[:], edges=bm.edges[:])
    bm.verts.index_update()
    V = [v.co + Vector(c) for v in bm.verts]
    F = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    solid(g, V, F, col, r * bevel, 2, 1.3, grad=0.22)


def chunk(g, poly, z0, z1, col, bevel=0.08, tilt=0.0, taper=1.0, edge=1.3, segs=2, grad=0.15):
    """Prism over a 2-D polygon."""
    P = [np.array(p, float) for p in poly]
    Q = []
    for i, p in enumerate(P):
        if np.linalg.norm(p - P[i - 1]) > bevel * 2.2:
            Q.append(p)
    if len(Q) < 3:
        return
    n = len(Q)
    c = sum(Q) / n
    tx, ty = R.uniform(-tilt, tilt), R.uniform(-tilt, tilt)
    V = [(*p, z0) for p in Q] + [(*(c + (p - c) * taper), z1 + (p - c)[0] * tx + (p - c)[1] * ty) for p in Q]
    F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [
        (i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)
    ]
    solid(g, V, F, col, bevel, segs, edge, grad=grad, mottled=0.1)
