"""The pieces themselves, small meshes that reach exactly 1 from their middle."""
import math
import numpy as np


def _grid(nx, ny):
    q = []
    for y in range(ny - 1):
        for x in range(nx - 1):
            a = y * nx + x
            q.append((a, a + 1, a + nx + 1, a + nx))
    return q


def _unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v, axis=1).max()


def petal(k):
    """Cupped petal: narrow at the stem, wide and softly notched at the tip."""
    r = np.random.default_rng(100 + k)
    wide, cup, curl, twist, notch = r.uniform(.62, .82), r.uniform(.22, .42), r.uniform(.1, .32), r.uniform(-.25, .25), r.uniform(.03, .13)
    nx, ny, v, uv = 11, 15, [], []
    for j in range(ny):
        t = j / (ny - 1)
        w = wide * math.sin(math.pi * (.035 + .93 * t ** .72)) ** .62
        for i in range(nx):
            s = i / (nx - 1) * 2 - 1
            y = -1 + 2 * t - notch * t ** 6 * math.exp(-(s * 3) ** 2) * 2 - .16 * t ** 4 * s * s
            x = s * w
            z = cup * (s * s) * w + curl * (2 * t - 1) ** 2 + twist * s * t * .4 + .025 * math.sin(7 * s + 5 * t + k) * t
            v.append((x, y, z))
            uv.append((s * .5 + .5, t, 0))
    v = np.array(v)
    v[:, 2] -= v[:, 2].min()
    return _unit(v), _grid(nx, ny), uv, True


def paper(k):
    """Confetti: bent rectangle, disc or curled ribbon."""
    if k == 1:
        n, v, f = 20, [(0, 0, 0)], []
        for ring in (.55, 1):
            v += [(ring * math.cos(a), ring * math.sin(a), 0) for a in (2 * math.pi * i / n for i in range(n))]
        f += [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
        f += [(1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
        v = np.array(v, float) * .62
        v[:, 2] = .16 * v[:, 0] ** 2
        v = np.vstack([v])
        v[:, 2] -= v[:, 2].min()
        return v, f, [(p[0] * .5 + .5, p[1] * .5 + .5, 0) for p in v], True
    nx, ny = 5, 9 if k == 0 else 25
    v, uv = [], []
    for j in range(ny):
        t = j / (ny - 1) * 2 - 1
        for i in range(nx):
            s = i / (nx - 1) * 2 - 1
            if k == 0:
                v.append((s * .48, t * .85, .15 * t * t + .05 * s * t))
            else:
                a = t * 2.4
                v.append((s * .17 + .12 * t, math.sin(a) * .42 + t * .45, .3 - math.cos(a) * .3))
            uv.append((s * .5 + .5, t * .5 + .5, 0))
    v = np.array(v)
    v[:, 2] -= v[:, 2].min()
    return _unit(v), _grid(nx, ny), uv, True


def _ball(level):
    p = (1 + 5 ** .5) / 2
    v = [(-1, p, 0), (1, p, 0), (-1, -p, 0), (1, -p, 0), (0, -1, p), (0, 1, p), (0, -1, -p), (0, 1, -p), (p, 0, -1), (p, 0, 1), (-p, 0, -1), (-p, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    v = [np.array(x, float) / np.linalg.norm(x) for x in v]
    for _ in range(level):
        mid, g = {}, []

        def half(a, b):
            k = (min(a, b), max(a, b))
            if k not in mid:
                m = v[a] + v[b]
                v.append(m / np.linalg.norm(m))
                mid[k] = len(v) - 1
            return mid[k]
        for a, b, c in f:
            x, y, z = half(a, b), half(b, c), half(c, a)
            g += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        f = g
    return np.array(v), f


def _lumps(v, seed, amount, freq):
    r = np.random.default_rng(seed)
    d = np.zeros(len(v))
    for _ in range(7):
        w = r.normal(size=3) * freq
        d += np.sin(v @ w + r.uniform(0, 6.28))
    return v * (1 + amount * d / 3)[:, None]


def flake(k):
    """Snow. 0 to 3 lie: a low soft mound that runs out to nothing at its edge, so flakes on each other become one layer. 4 to 7 fall: a loose round clump."""
    r = np.random.default_rng(40 + k)
    if k > 3:
        v, f = _ball(2)
        v = _lumps(v, 40 + k, .24, 2.9) * np.array([1, r.uniform(.7, 1), r.uniform(.65, .95)])
        return _unit(v), f, None, True
    n, v, f = 20, [(0, 0, 1)], []
    rings = (.18, .35, .5, .64, .77, .89, 1)
    p, q, w = r.uniform(0, 6.28, 3)
    for t in rings:
        for j in range(n):
            a = 2 * math.pi * j / n
            wide = 1 + t * (.16 * math.sin(2 * a + p) + .13 * math.sin(3 * a + q) + .08 * math.sin(5 * a + w))
            v.append((t * wide * math.cos(a), t * wide * math.sin(a), (1 - t * t) ** .8 * (1 + .22 * math.sin(a + q) * t)))
    m = len(v)
    v.append((0, 0, 0))
    f += [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)]
    for i in range(len(rings) - 1):
        f += [(1 + i * n + j, 1 + (i + 1) * n + j, 1 + (i + 1) * n + (j + 1) % n, 1 + i * n + (j + 1) % n) for j in range(n)]
    f += [(m, m - n + (j + 1) % n, m - n + j) for j in range(n)]
    v = np.array(v)          # gently uneven, neither a peak nor a smooth drop
    for _ in range(3):
        a = r.uniform(0, 6.28)
        v[:, 2] *= 1 + .11 * np.sin(v[:, :2] @ (3.2 * math.cos(a), 3.2 * math.sin(a)) + r.uniform(0, 6.28))
    return _unit(v * (1, 1, .36 + .06 * k)), f, None, True


def glint(k):
    """Glitter: flat six-sided or four-sided foil."""
    n = 6 if k == 0 else 4
    v = [(math.cos(2 * math.pi * i / n) * (1 if k == 0 else (1, .5)[i % 2]), math.sin(2 * math.pi * i / n) * (1 if k == 0 else (1, .5)[i % 2]), z) for z in (0, .012) for i in range(n)]
    f = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return _unit(v), f, None, False


def mote(k):
    """Dust: a soft speck, never quite round."""
    v, f = _ball(2)
    return _unit(_lumps(v, 70 + k, .06, 2.0) * np.array([1, .9 - .06 * k, .8])), f, None, True


def cinder(k):
    """Ember: a thin ragged flake of ash."""
    v, f = _ball(2)
    return _unit(_lumps(v, 90 + k, .42, 2.8) * np.array([1, .74, .26])), f, None, True


def streak(k):
    """Spark: drop shape. The head is at 0, the tail runs down to -1."""
    n, v, f = 6, [(0, 0, 0)], []
    rings = ((-.03, .75), (-.1, 1), (-.35, .8), (-.7, .45))
    for z, r in rings:
        v += [(r * math.cos(a), r * math.sin(a), z) for a in (2 * math.pi * i / n for i in range(n))]
    v.append((0, 0, -1))
    f += [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for j in range(len(rings) - 1):
        f += [(1 + j * n + i, 1 + (j + 1) * n + i, 1 + (j + 1) * n + (i + 1) % n, 1 + j * n + (i + 1) % n) for i in range(n)]
    e = len(v) - 1
    f += [(e, e - n + (i + 1) % n, e - n + i) for i in range(n)]
    return np.array(v, float), f, None, True


def needle(k):
    """Spark for a bright set, where its outline shows: fine at both ends, widest a little behind the tip."""
    n, v, f = 8, [(0, 0, 0)], []
    rings = ((-.04, .32), (-.10, .64), (-.18, .89), (-.28, 1), (-.42, .95), (-.58, .80), (-.75, .54), (-.90, .24))
    for z, r in rings:
        v += [(r * math.cos(a), r * math.sin(a), z) for a in (2 * math.pi * i / n for i in range(n))]
    v.append((0, 0, -1))
    f += [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for j in range(len(rings) - 1):
        f += [(1 + j * n + i, 1 + (j + 1) * n + i, 1 + (j + 1) * n + (i + 1) % n, 1 + j * n + (i + 1) % n) for i in range(n)]
    e = len(v) - 1
    f += [(e, e - n + (i + 1) % n, e - n + i) for i in range(n)]
    return np.array(v, float), f, None, True


def puff(k):
    v, f = _ball(3)
    return v, f, None, True


SETS = {"PETALS": (petal, 5), "CONFETTI": (paper, 3), "SNOW": (flake, 8), "GLITTER": (glint, 2), "DUST": (mote, 4), "EMBERS": (cinder, 3), "SPARKS": (streak, 1), "SMOKE": (puff, 1)}


def count(look):
    return SETS[look][1]


def fill(me, look, path=None, fine=False):
    """Writes the pieces and the product's path into the effect's own mesh."""
    make, n = (needle, 1) if fine else SETS[look]
    verts, faces, kinds, uvs, smooth = [], [], [], [], []
    for k in range(n):
        v, f, uv, soft = make(k)
        base = sum(len(x) for x in verts)
        verts.append(np.asarray(v, float))
        faces += [tuple(base + i for i in q) for q in f]
        smooth += [soft] * len(f)
        kinds += [k + 1] * len(v)
        uvs.append(np.asarray(uv if uv is not None else v, float))
    m = sum(len(x) for x in verts)
    rows = path["loc"] if path else np.zeros((0, 3))
    p = len(rows)
    me.clear_geometry()
    me.from_pydata(np.vstack(verts + [rows]).tolist(), [], faces)
    me.polygons.foreach_set("use_smooth", smooth)

    def put(name, kind, field, width, head, tail):
        a = me.attributes.get(name) or me.attributes.new(name, kind, "POINT")
        data = np.zeros((m + p, width))
        if head is not None:
            data[:m] = np.asarray(head).reshape(m, width)
        if p and tail is not None:
            data[m:] = np.asarray(tail).reshape(p, width)
        a.data.foreach_set(field, data.ravel().astype(int if kind == "INT" else np.float32))
    put("ember_kind", "INT", "value", 1, kinds, None)
    put("ember_uv", "FLOAT_VECTOR", "vector", 3, np.vstack(uvs), None)
    if p:
        put("ember_rot", "QUATERNION", "value", 4, np.tile((1, 0, 0, 0), (m, 1)), path["rot"])
        put("ember_c", "FLOAT_VECTOR", "vector", 3, None, path["mid"])
        put("ember_len", "FLOAT", "value", 1, None, path["len"])
        put("ember_when", "FLOAT", "value", 1, None, path["when"])
    me.update()
