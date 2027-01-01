"""The particle movement. Every position is worked out directly from the frame, so any frame can be
opened on its own and always looks the same. Distances are in product sizes, times in seconds."""
import bpy
import math
from math import pi
from .nodes import Tree, V, new_tree, shared

VERSION = 1
STRAND = 24          # smoke: every piece is a strand of this many soft points along its own way
LAYERS = 8           # and strands of one layer keep apart, so the layers can simply be added up
GOLDEN = 2.39996323
TAU = 2 * pi
UP = (0.0, 0.0, 1.0)

# key, label, kind, default, low, high, tooltip, hidden
INPUTS = (
    ("geo", "Geometry", "g", None, None, None, "", True),
    ("amount", "Amount", "i", 100, 0, 50000, "How many pieces there are in total", False),
    ("size", "Size", "f", 1, .01, 20, "How big the pieces are. 1 fits the product", False),
    ("speed", "Speed", "f", 1, .01, 10, "How fast the pieces move. 1 is the look's own speed", False),
    ("spread", "Spread", "f", 1, 0, 10, "How far from the product the pieces go", False),
    ("start", "Start", "i", 1, -100000, 100000, "The frame it starts on", False),
    ("length", "Length", "f", 5, .1, 600, "How long it lasts, in seconds", False),
    ("loop", "Loop", "b", False, None, None, "The last frame runs into the first one without a jump. Render exactly one Length", False),
    ("color1", "Color", "c", (1, 1, 1, 1), None, None, "Main color", False),
    ("color2", "Color 2", "c", (1, 1, 1, 1), None, None, "Second color, mixed in between the pieces", False),
    ("color3", "Color 3", "c", (1, 1, 1, 1), None, None, "Third color, mixed in between the pieces", False),
    ("glow", "Brightness", "f", 1, 0, 100, "How brightly the pieces glow", False),
    ("seed", "Seed", "i", 0, 0, 100000, "Another number gives another arrangement", False),
    ("turb", "Turbulence", "f", 1, 0, 20, "How much the air pushes the pieces around", False),
    ("wind", "Wind", "f", 0, 0, 10, "A steady wind that carries the pieces sideways", False),
    ("wind_dir", "Wind Direction", "f", 0, -100, 100, "Where the wind blows to, seen from above", False),
    ("drop", "Drop Height", "f", 1.2, .05, 20, "How far above the product the pieces come from, in product heights", False),
    ("avoid", "Avoid Product", "b", True, None, None, "Pieces go around the product and not through it", False),
    ("stay", "Stay After Landing", "b", True, None, None, "Landed pieces stay where they are after the end. Off: they shrink away", False),
    ("floor", "Floor", "i", 0, 0, 2, "0 no floor, 1 flat floor, 2 floor object", True),
    ("floor_z", "Floor Height", "f", 0, -1e6, 1e6, "Height of the flat floor", False),
    ("floor_ob", "Floor Object", "o", None, None, None, "The object the pieces land on", False),
    # filled in by the add-on
    ("fps", "FPS", "f", 24, .01, 1e5, "", True),
    ("unit", "Unit", "f", 1, 1e-9, 1e9, "", True),
    ("dims", "Dims", "v", (1, 1, 1), None, None, "", True),
    ("piece", "Piece", "f", .05, 0, 1e9, "", True),
    ("vary", "Vary", "f", .4, 0, 1, "", True),
    ("life", "Life", "f", 100, .01, 1e6, "", True),
    ("fade_in", "Fade In", "f", .3, .001, 60, "", True),
    ("fade_out", "Fade Out", "f", .5, .001, 60, "", True),
    ("drag", "Drag", "f", 2, .01, 100, "", True),
    ("grav", "Fall", "f", 1, -100, 100, "", True),
    ("launch", "Launch", "f", 3, 0, 100, "", True),
    ("lift", "Lift", "f", .4, -10, 10, "", True),
    ("span", "Burst Time", "f", .12, 0, 60, "", True),
    ("sink", "Sink", "f", .4, .001, 100, "", True),
    ("sway", "Sway", "f", .1, 0, 10, "", True),
    ("sway_rate", "Sway Rate", "f", 3, 0, 100, "", True),
    ("air", "Air", "f", .05, 0, 10, "", True),
    ("air_rate", "Air Rate", "f", .4, 0, 100, "", True),
    ("tumble", "Tumble", "f", 2, 0, 100, "", True),
    ("orbit", "Orbit", "f", 1, -100, 100, "", True),
    ("rise", "Rise", "f", 0, -10, 10, "", True),
    ("band", "Band", "f", .6, 0, 10, "", True),
    ("streak", "Streak", "f", 0, 0, 10, "", True),
    ("bounce", "Bounce", "f", 0, 0, 1, "", True),
    ("settle", "Settle", "b", False, None, None, "", True),
    ("thin", "Thin", "f", .05, 0, 1, "", True),
    ("mixing", "Mixing", "b", False, None, None, "", True),
    ("grow", "Grow", "f", 0, 0, 10, "", True),
    ("soft", "Soft", "b", False, None, None, "", True),
    ("melt", "Melt", "f", 0, 0, .9, "", True),
    ("veil", "Veil", "f", 0, 0, 1, "", True),
    ("fine", "Fine", "f", 0, 0, 1, "", True),
    ("cover", "Cover", "f", 0, 0, 100, "", True),
    ("shapes", "Shapes", "i", 1, 1, 64, "", True),
    ("material", "Material", "m", None, None, None, "", True),
    ("product", "Product", "o", None, None, None, "", True),
    ("solid", "Solid", "o", None, None, None, "", True),
    ("hull", "Hull", "o", None, None, None, "", True),
    ("moving", "Moving", "b", False, None, None, "", True),
    ("first", "First", "f", 0, -1e6, 1e6, "", True),
    ("step", "Step", "f", 1, .001, 1e6, "", True),
    ("hold", "Hold", "f", 1, .001, 1000, "", True),
)


def sample(g, path, name, at, kind):
    lo = g.floor(at)
    a, b = (g.one("GeometryNodeSampleIndex", {"Geometry": path, "Value": g.attr(name, kind) if name else g.one("GeometryNodeInputPosition"), "Index": k}, data_type=kind, domain="POINT", clamp=True) for k in (lo, lo + 1))
    f = at - lo
    return g.rmix(f, a, b) if kind == "QUATERNION" else g.mix(f, a, b)


def path_steps(g, i):
    """Where the product was on a frame."""
    at = g.clamp((i["Frame"] - i["First"]) / i["Step"], 0.0, g.max(i["Count"] - 1, 0.0))
    rot = sample(g, i["Path"], "ember_rot", at, "QUATERNION")
    c = i["Centre"] + sample(g, i["Path"], "ember_c", at, "FLOAT_VECTOR") - i["Now"]
    return sample(g, i["Path"], "", at, "FLOAT_VECTOR") + g.turn(c, rot), rot


def room_steps(g, i):
    """How near the product comes to a flat round piece: twelve round spaces just above it, eight along its edge and four further in."""
    near = None
    for n in range(12):
        a, out = (n * pi / 4, .8) if n < 8 else (n * pi / 2 + .4, .38)
        p = i["Middle"] + i["Side"] * (math.cos(a) * out) + i["Front"] * (math.sin(a) * out)
        d = g.one("GeometryNodeProximity", {"Geometry": i["Product"], "Sample Position": p}, "Distance", target_element="FACES")
        near = d if near is None else g.min(near, d)
    return (near,)


def bumps(g, at, scale, detail=1.0):
    return g.one("ShaderNodeTexNoise", {"Vector": at, "Scale": scale, "Detail": detail}, 0, noise_dimensions="3D")


def grid(g, size, most):
    """A flat grid with square cells. Returns it and the size of a cell."""
    cell = g.max(size.x, size.y) / most
    return g.one("GeometryNodeMeshGrid", {"Size X": size.x, "Size Y": size.y, "Vertices X": g.floor(size.x / cell) + 2, "Vertices Y": g.floor(size.y / cell) + 2}), cell


def highest(g, geo, v, island, most):
    """The highest v of each island. most: no v is above it."""
    if hasattr(bpy.types, "GeometryNodeFieldMinAndMax"):
        return g.out(g.node("GeometryNodeFieldMinAndMax", {"Value": v, "Group ID": island}, data_type="FLOAT", domain="POINT"), "Max")
    # Blender 4.2: each island becomes a line of points, as high up as their v. The one nearest to the top of the line is the highest
    line = island * (most * 2.0)
    pts = g.one("GeometryNodeMeshToPoints", {"Mesh": geo, "Position": g.vec(line, v, 0.0)}, mode="VERTICES")
    near = g.one("GeometryNodeSampleNearest", {"Geometry": pts, "Sample Position": g.vec(line, most, 0.0)}, domain="POINT")
    return g.one("GeometryNodeSampleIndex", {"Geometry": pts, "Value": g.one("GeometryNodeInputPosition"), "Index": near}, data_type="FLOAT_VECTOR", domain="POINT").y


def dressed(g, geo, uv, full):
    # edges left without a face at the ends of the sheet: no render shows them, but the viewport draws them as black dashes
    for domain, of in (("EDGE", "GeometryNodeInputMeshEdgeNeighbors"), ("POINT", "GeometryNodeInputMeshVertexNeighbors")):
        geo = g.one("GeometryNodeDeleteGeometry", {"Geometry": geo, "Selection": g.one(of, out="Face Count") < .5}, domain=domain)
    geo = g.one("GeometryNodeSetShadeSmooth", {"Geometry": geo})
    for name, v, kind in (("ember_uv", uv, "FLOAT_VECTOR"), ("ember_cover", full, "FLOAT")):
        geo = g.store(geo, name, v, kind)
    return geo


def top_steps(g, i):
    """Snow lying on the product: one closed soft sheet, seen from above. Worked out where the product stands at the start, z is up."""
    D, T, up = i["Unit"], i["Thick"], g.vec(0.0, 0.0, 1.0)
    geo, cell = grid(g, i["Dims"] + D * .02, 170.0)
    p = g.one("GeometryNodeInputPosition")
    geo = g.one("GeometryNodeSetPosition", {"Geometry": geo, "Position": g.turn(p, g.spin(up, .0173)) + g.vec(cell * .1371, cell * .2913, 0.0)})          # never exactly on the edges of a symmetric product, where rounding would decide anew on every frame
    high = i["Dims"].z * .5 + D * .05
    ray = g.node("GeometryNodeRaycast", {"Target Geometry": i["Product"], "Source Position": i["Middle"] + g.turn(p + up * high, i["Turn"]), "Ray Direction": g.turn(up * -1.0, i["Turn"]), "Ray Length": high * 2 + D})
    hit, dist, nor = g.out(ray, "Is Hit"), g.out(ray, "Hit Distance"), g.turn(g.out(ray, "Hit Normal"), g.unrot(i["Turn"]))
    raw = high - g.switch(hit, high * 2, dist)
    beside = g.one("GeometryNodeBlurAttribute", {"Value": raw, "Iterations": 3}, data_type="FLOAT") - raw          # more than nothing where the product goes on upwards, like at the foot of a neck
    geo, c = g.capture(geo, ok=hit * (g.math("ABSOLUTE", nor.z) > .5), spot=p + up * raw, wall=g.smooth(cell * .25, cell * .5, beside))
    wall = c["wall"]
    geo = g.one("GeometryNodeSetPosition", {"Geometry": geo, "Position": c["spot"]})
    geo = g.one("GeometryNodeDeleteGeometry", {"Geometry": geo, "Selection": c["ok"] < .5}, domain="POINT")
    ends = g.node("GeometryNodeInputMeshEdgeVertices")
    step = g.out(ends, "Position 1") - g.out(ends, "Position 2")          # where one part ends high above the next
    geo = g.one("GeometryNodeDeleteGeometry", {"Geometry": geo, "Selection": g.math("ABSOLUTE", step.z) > cell * 2.2}, domain="EDGE")
    geo = g.one("GeometryNodeDeleteGeometry", {"Geometry": geo, "Selection": g.one("GeometryNodeInputMeshVertexNeighbors", out="Face Count") < .5}, domain="POINT")
    # its rim: the grid cuts it in steps, so every point of it moves onto one smooth line, and the rows behind follow evenly
    lone = g.math("COMPARE", g.one("GeometryNodeInputMeshEdgeNeighbors", out="Face Count"), 1.0, .1)
    geo, c = g.capture(geo, lone=lone > .5, line=g.one("GeometryNodeFieldOnDomain", {"Value": lone}, data_type="FLOAT", domain="EDGE"))          # line: every point of the border, also the inner corners of its steps
    rim = g.one("GeometryNodeDeleteGeometry", {"Geometry": geo, "Selection": g.max(lone < .5, wall > .5)}, domain="EDGE")
    rim = g.one("GeometryNodeSetPosition", {"Geometry": rim, "Position": g.one("GeometryNodeBlurAttribute", {"Value": p, "Iterations": 30}, data_type="FLOAT_VECTOR")})
    near = g.node("GeometryNodeProximity", {"Geometry": rim, "Sample Position": p}, target_element="EDGES")
    d, border = g.switch(g.out(near, "Is Valid"), D, g.out(near, "Distance")), g.switch(g.out(near, "Is Valid"), p, g.out(near, "Position"))
    leans = c["lone"] * (wall > .5)          # there the snow lies against the product, and its border goes a little way into it
    into = p - g.one("GeometryNodeBlurAttribute", {"Value": p, "Iterations": 6}, data_type="FLOAT_VECTOR")
    into = g.norm(into * g.vec(1.0, 1.0, 0.0))
    border = g.switch(leans, border, p + into * (cell * 1.2))
    geo, c = g.capture(geo, edge=c["lone"], lean=leans, rests=(c["line"] > .001) * (wall > .5), into=into, foot=p, d=d, z=p.z, island=g.one("GeometryNodeInputMeshIsland", out="Island Index"))
    geo = g.one("GeometryNodeSetPosition", {"Geometry": geo, "Position": g.switch(c["edge"] > .001, p, border)})
    even = g.one("GeometryNodeBlurAttribute", {"Value": p, "Iterations": 12, "Weight": (c["edge"] < .001) * (1 - g.smooth(cell * 3, cell * 9, c["d"]))}, data_type="FLOAT_VECTOR")
    geo = g.one("GeometryNodeSetPosition", {"Geometry": geo, "Position": even})
    near = g.node("GeometryNodeProximity", {"Geometry": rim, "Sample Position": p}, target_element="EDGES")
    d = g.switch(g.out(near, "Is Valid"), D, g.switch((c["edge"] > .001) * (c["lean"] < .5), g.out(near, "Distance"), 0.0))
    away = (g.out(near, "Position") - p) * g.vec(1.0, 1.0, 0.0)
    away = g.switch(d > cell * .3, g.vec(0.0, 0.0, 0.0), g.norm(away))
    away = g.norm(g.one("GeometryNodeBlurAttribute", {"Value": away, "Iterations": 14}, data_type="FLOAT_VECTOR"))
    half = highest(g, geo, g.min(d, D * .5), c["island"], D * .5)
    held = highest(g, geo, c["lean"] * 1.0, c["island"], 1.0)
    geo, more = g.capture(geo, d=d, out=away, half=half, held=held)
    c = dict(c, **more)
    d, q = c["d"], p / D + i["Seed"] * 3.7
    high_ = g.min(T * 1.7, c["half"] * .36)          # a narrow ledge holds less
    wave = g.smooth(.30, .70, bumps(g, q, 2.4, 0.0))          # a few slow waves around: here it stops short of the rim, there it leans out over it
    moved = p - c["out"] * (high_ * (.05 + .5 * wave) + cell * .5) * (1 - g.smooth(0.0, 1.0, d / (high_ * 5 + cell)))
    ray = g.node("GeometryNodeRaycast", {"Target Geometry": i["Product"], "Source Position": i["Middle"] + g.turn(g.vec(moved.x, moved.y, high), i["Turn"]), "Ray Direction": g.turn(up * -1.0, i["Turn"]), "Ray Length": high * 2 + D})
    z = high - g.out(ray, "Hit Distance")
    z = g.switch(g.out(ray, "Is Hit") * (g.math("ABSOLUTE", z - c["z"]) < cell * 4 + high_), c["z"], z)
    geo, more = g.capture(geo, at=g.vec(moved.x, moved.y, z), q=q, high=high_, wave=wave)
    c = dict(c, **more)
    q, late = c["q"], i["Grown"]
    soft = bumps(g, q, 4.5, 1.0) - .5
    crown = .78 + .22 * g.smooth(0.0, .9, d / g.max(c["half"], cell))          # highest in the middle
    tall = c["high"] * late * late
    roll = .75 - .35 * c["wave"]          # how far the lip turns under before it meets the product
    lip = 1 - .62 * c["held"]          # around a neck it is thin outside and climbs up to it
    R = tall * lip / (1 + g.sin(roll))
    a = g.min(d / g.max(R, D * 1e-6), roll + math.pi / 2) - roll          # along the round lip from where it touches the product up to its top
    inward = R * (g.cos(roll) - g.cos(a))
    past = g.max(d - R * (roll + math.pi / 2), 0.0)
    want = g.mix(g.smooth(0.0, 1.0, past / g.max(c["half"] * .4, cell)), inward + past, d)
    rise = R * (g.sin(roll) + g.sin(a)) * (crown + soft * .7 * g.smooth(0.0, 1.0, d / g.max(tall * 2, cell)))
    slope = g.clamp(d / g.max(c["half"], cell))
    rise = rise + tall * (1 - lip) * slope * (.45 + .75 * slope)
    geo = g.one("GeometryNodeSetPosition", {"Geometry": geo, "Position": c["at"] + c["out"] * (d - want) + up * (rise - R * .09)})
    # against a wall the border ends equally deep in it all around, at the height of the snow. Left in the steps of the grid it shows as teeth through glass
    foot = c["foot"] + up * (rise - R * .09)
    ray = g.node("GeometryNodeRaycast", {"Target Geometry": i["Product"], "Source Position": i["Middle"] + g.turn(foot, i["Turn"]), "Ray Direction": g.turn(c["into"], i["Turn"]), "Ray Length": cell * 4 + c["high"]})
    geo = g.one("GeometryNodeSetPosition", {"Geometry": geo, "Selection": c["rests"], "Position": g.switch(g.out(ray, "Is Hit"), p, foot + c["into"] * (g.out(ray, "Hit Distance") + cell * .5))})
    return dressed(g, geo, q, 1 - g.pow(1 - late, 2.5)),          # flakes first, closed long before it is high


def floor_steps(g, i):
    """Snow lying on the floor around the product: a wide sheet that thins out unevenly and lies a little higher against the product."""
    D, T, up = i["Unit"], i["Thick"], g.vec(0.0, 0.0, 1.0)
    e = object.__new__(Engine)
    e.g, e.i, e.D = g, {"floor_z": i["Height"]}, D
    e.floor_geo, e.floor_m, e.is_flat = i["Floor"], i["Place"], i["Flat"]
    e.floor_inv = g.one("FunctionNodeInvertMatrix", {0: e.floor_m})
    e.floor_nm = g.one("FunctionNodeTransposeMatrix", {0: e.floor_inv})
    wide = D * i["Reach"]
    geo, cell = grid(g, i["Dims"] + wide * 2, 210.0)
    p = g.one("GeometryNodeInputPosition")
    src = i["Centre"] + g.vec(p.x, p.y, 0.0)
    f = e.floor_ray(src, g.vec(0.0, 0.0, -1.0))
    spot = src - up * f["dist"]
    local = i["Middle"] + g.turn(spot - i["Centre"] + up * (D * .0005), i["Turn"])
    free = g.one("GeometryNodeProximity", {"Geometry": i["Product"], "Sample Position": local}, "Distance", target_element="FACES")
    ray = g.node("GeometryNodeRaycast", {"Target Geometry": i["Product"], "Source Position": local, "Ray Direction": g.turn(up, i["Turn"]), "Ray Length": D * 4})
    under, room = g.out(ray, "Is Hit"), g.out(ray, "Hit Distance")
    inside = under * (g.dot(g.out(ray, "Hit Normal"), g.turn(up, i["Turn"])) > 0.0)          # the point is in the foot itself, not under something that hangs over
    flat = g.length(g.vec(p.x, p.y, 0.0)) - i["Radius"]          # a turning product needs its whole circle
    free, under, room = g.switch(i["Turning"], free, g.max(flat, 0.0)), g.switch(i["Turning"], under, flat < 0.0), g.switch(i["Turning"], room, 0.0)
    inside = g.switch(i["Turning"], inside, under)
    geo, c = g.capture(geo, spot=spot, on=f["hit"] * (f["nor"].z > .6), free=free, under=under, inside=inside, room=room)          # the slow part, worked out once
    spot, free, under, inside, room = (c[k] for k in ("spot", "free", "under", "inside", "room"))
    q = g.vec(p.x, p.y, 0.0) / D + i["Seed"] * 2.3
    big, mid = bumps(g, q, 2.2, 1.0), bumps(g, q, 7.0, 3.0)
    level = 1.08 - free / wide * 1.25 + (big - .5) * 1.1 + (mid - .5) * .9
    full = g.smooth(-.10, 1.0, level) * c["on"]
    # snow drifts in under a product that hangs over and runs out there unevenly. It ends a little way inside the foot, never beside it
    rim = (under < .5) * (g.one("GeometryNodeBlurAttribute", {"Value": under * 1.0, "Iterations": 1}, data_type="FLOAT") > 0.0)          # the last open points around it
    sky = g.node("GeometryNodeProximity", {"Geometry": g.one("GeometryNodeMeshToPoints", {"Mesh": geo, "Selection": rim}, mode="VERTICES"), "Sample Position": p}, target_element="POINTS")
    deep = g.switch(g.out(sky, "Is Valid"), 0.0, g.out(sky, "Distance")) / D
    drift = 1 - g.smooth(.07, .17, deep + (mid - .5) * .2)
    foot = drift * (1 - g.smooth(.6, .95, g.one("GeometryNodeBlurAttribute", {"Value": inside, "Iterations": 3}, data_type="FLOAT")))
    foot = g.max(foot, 1 - g.smooth(T * 1.5, T * 3.0, room))
    full = full * g.switch(under > .5, 1.0, g.switch(inside > .5, drift, foot))
    bank = g.exp(free / (D * -.09))
    thick = T * full * full * (.22 + .35 * mid + .75 * bank)
    thick = g.switch(under > .5, thick, g.min(thick, room * .97 + cell))
    edge = 1 - g.smooth(.86, 1.0, g.max(g.math("ABSOLUTE", p.x) / (i["Dims"].x * .5 + wide), g.math("ABSOLUTE", p.y) / (i["Dims"].y * .5 + wide)))
    geo, c = g.capture(geo, spot=spot, thick=thick * edge, full=full * edge, q=q)
    geo = g.one("GeometryNodeDeleteGeometry", {"Geometry": geo, "Selection": c["thick"] < T * .004}, domain="POINT")
    late = i["Grown"]
    geo = g.one("GeometryNodeSetPosition", {"Geometry": geo, "Position": c["spot"] + up * (c["thick"] * late * late + D * .0002)})
    return dressed(g, geo, c["q"], c["full"] * late),


class Engine:
    """kind: "piece" for things with a shape, "spark" for streaks, "smoke" for soft ones. Each gets only the steps it needs."""
    def __init__(self, way, kind):
        self.way, self.kind = way, kind
        self.tree = new_tree(f"Ember FX {way.title().replace('_', ' ')} {kind.title()}", INPUTS, VERSION, f"engine_{way}_{kind}")
        g = self.g = Tree(self.tree)
        n = g.node("NodeGroupInput")
        self.i = {row[0]: V(g, n.outputs[k]) for k, row in enumerate(INPUTS)}
        self.setup()
        self.floor_setup()
        getattr(self, "way_" + way.lower())()
        self.finish()

    # ------------------------------------------------------------ shared pieces
    def rand(self, salt, lo=0.0, hi=1.0):
        g = self.g
        return g.one("FunctionNodeRandomValue", {"Min": lo, "Max": hi, "ID": self.index, "Seed": self.i["seed"] * 131 + salt}, data_type="FLOAT")

    def rand_dir(self, salt):
        g = self.g
        z, a = self.rand(salt, -1.0, 1.0), self.rand(salt + 1, 0.0, TAU)
        r = g.math("SQRT", g.max(1 - z * z, 0.0))
        return g.vec(r * g.cos(a), r * g.sin(a), z)

    def noise(self, salt, w):
        """Smooth wandering between -1 and 1 on every axis."""
        g = self.g
        at = g.vec(self.rand(salt, -500.0, 500.0), self.rand(salt + 1, -500.0, 500.0), self.rand(salt + 2, -500.0, 500.0))
        c = g.one("ShaderNodeTexNoise", {"Vector": at, "W": w, "Scale": 1.0, "Detail": 1.0}, "Color", noise_dimensions="4D")
        return g.one("ShaderNodeVectorMath", {0: c, 1: (2.0, 2.0, 2.0), 2: (-1.0, -1.0, -1.0)}, operation="MULTIPLY_ADD")

    def setup(self):
        g, i = self.g, self.i
        self.index = g.one("GeometryNodeInputIndex")
        if self.kind == "smoke":
            each = self.index
            self.index = g.floor((each + .5) / float(STRAND))
            self.sub = each - self.index * STRAND
            self.along = (self.sub + .5) / STRAND
            self.slot = g.floor((self.index + .5) / float(LAYERS))
            self.layer = self.index - self.slot * LAYERS
            self.slots = g.max(g.math("CEIL", i["amount"] / float(LAYERS)), 1.0)
        self.frame = g.one("GeometryNodeInputSceneTime", out="Frame")
        if self.kind == "spark":           # a streak already is the blur, so it holds still while the shutter is open. Blurred again in one step it would break into stripes
            self.frame = g.floor(self.frame / i["hold"] + .5) * i["hold"]
        self.t = (self.frame - i["start"]) / i["fps"]
        self.L = g.switch(i["loop"], i["length"], g.max(g.math("ROUND", i["length"] * i["fps"]), 1.0) / i["fps"])
        kind = g.attr("ember_kind", "INT")
        n = g.node("GeometryNodeSeparateGeometry", {"Geometry": i["geo"], "Selection": kind > .5}, domain="POINT")
        self.shape_geo, self.path_geo = g.out(n, 0), g.out(n, 1)
        self.path_n = g.one("GeometryNodeAttributeDomainSize", {0: self.path_geo}, "Point Count")
        o = g.node("GeometryNodeObjectInfo", {"Object": i["product"]}, transform_space="RELATIVE")
        self.live = g.out(o, "Location"), g.out(o, "Rotation")
        self.solid = g.one("GeometryNodeObjectInfo", {"Object": i["solid"]}, "Geometry", transform_space="ORIGINAL")
        self.hull = g.one("GeometryNodeObjectInfo", {"Object": i["hull"]}, "Geometry", transform_space="ORIGINAL")
        b = g.node("GeometryNodeBoundBox", {0: self.hull})
        self.c_loc = (g.out(b, "Min") + g.out(b, "Max")) * .5
        self.c_now = self.sample("ember_c", self.path_at(self.frame), "FLOAT_VECTOR")
        self.D = i["unit"]
        self.half = i["dims"] * .5
        self.C, self.R = self.place(self.frame, live=True)
        self.points = g.one("GeometryNodePoints", {"Count": i["amount"] * STRAND if self.kind == "smoke" else i["amount"]})
        big = self.rand(1)
        self.r = i["piece"] * i["size"] * (1 - i["vary"] * .7 + i["vary"] * 1.6 * big * big * big + g.max(i["vary"] - .9, 0.0) * 18 * g.pow(big, 10.0))          # the last part: a rare big one, only in looks with a wide mix
        self.air = i["turb"] * i["air"] * self.D
        a = i["wind_dir"]
        self.wind = g.vec(g.cos(a), g.sin(a), 0.0) * (i["wind"] * self.D)
        self.even = g.math("FRACT", self.index * .61803399 + self.rand(2, 0.0, .15) + i["seed"] * .137)

    # ---- where the product is on any frame
    def path_at(self, frame):
        g, i = self.g, self.i
        return g.clamp((frame - i["first"]) / i["step"], 0.0, g.max(self.path_n - 1, 0.0))

    def sample(self, name, at, kind):
        return sample(self.g, self.path_geo, name, at, kind)

    def place(self, frame, live=False):
        """Centre and rotation of the product on a frame."""
        g, i = self.g, self.i
        still = self.live[0] + g.turn(self.c_loc, self.live[1])
        if live:
            at = self.path_at(frame)
            rot = self.sample("ember_rot", at, "QUATERNION")
            moved = self.sample("", at, "FLOAT_VECTOR") + g.turn(self.c_loc, rot)
        else:
            tree = shared("path", VERSION, (("Path", "g"), ("Frame", "f"), ("First", "f"), ("Step", "f"), ("Count", "f"), ("Centre", "v"), ("Now", "v")), (("Place", "v"), ("Rotation", "r")), path_steps)
            n = g.node("GeometryNodeGroup", {"Path": self.path_geo, "Frame": frame, "First": i["first"], "Step": i["step"], "Count": self.path_n, "Centre": self.c_loc, "Now": self.c_now}, node_tree=tree)
            moved, rot = g.out(n, "Place"), g.out(n, "Rotation")
        return g.switch(i["moving"], still, moved), g.switch(i["moving"], self.live[1], rot)

    # ---- going around the product
    def shell(self):
        """Closed outline of the product with a point above and below, so pieces slide off and never jump."""
        g = self.g
        h = g.one("GeometryNodeTransform", {"Geometry": self.hull, "Translation": self.C - g.turn(self.c_loc, self.R), "Rotation": self.R})
        b = g.node("GeometryNodeBoundBox", {0: h})
        lo, hi = g.out(b, "Min"), g.out(b, "Max")
        size = hi - lo
        cone = g.max(g.max(size.x, size.y) * .6, self.D * .04)
        tips = g.join(*(g.one("GeometryNodePoints", {"Count": 1, "Position": g.vec(self.C.x, self.C.y, z)}) for z in (hi.z + cone, lo.z - cone)))
        return g.one("GeometryNodeConvexHull", {0: g.join(h, tips)})

    def ray(self, geo, at, way, length):
        g = self.g
        n = g.node("GeometryNodeRaycast", {"Target Geometry": geo, "Source Position": at, "Ray Direction": way, "Ray Length": length})
        return {k: g.out(n, v) for k, v in (("hit", "Is Hit"), ("pos", "Hit Position"), ("nor", "Hit Normal"), ("dist", "Hit Distance"))}

    def around(self, p, r):
        """Pushes a point sideways until it is clear of the product."""
        g = self.g
        q = p - self.C
        flat = g.vec(q.x, q.y, 0.0)
        far = g.length(flat)
        a = self.rand(90, 0.0, TAU)
        way = g.switch(far > self.D * 1e-5, g.vec(g.cos(a), g.sin(a), 0.0), g.norm(flat))
        h = self.ray(self.E, g.vec(self.C.x, self.C.y, p.z), way, self.D * 100)
        edge = h["dist"] * h["hit"]
        need = (edge + g.min(edge, r)) * self.i["avoid"]
        return g.vec(self.C.x, self.C.y, p.z) + way * g.max(far, need)

    # ---- the floor
    def floor_setup(self):
        g, i = self.g, self.i
        o = g.node("GeometryNodeObjectInfo", {"Object": i["floor_ob"]}, transform_space="RELATIVE")
        raw = g.one("GeometryNodeObjectInfo", {"Object": i["floor_ob"]}, "Geometry", transform_space="ORIGINAL")
        geo = g.one("GeometryNodeRealizeInstances", {0: raw})
        self.floor_geo = g.switch(g.math("COMPARE", i["floor"], 2.0, .1), g.one("GeometryNodeJoinGeometry"), geo)
        self.floor_m = g.out(o, "Transform")
        self.floor_inv = g.one("FunctionNodeInvertMatrix", {0: self.floor_m})
        self.floor_nm = g.one("FunctionNodeTransposeMatrix", {0: self.floor_inv})
        self.is_flat = g.math("COMPARE", i["floor"], 1.0, .1)

    def floor_ray(self, at, way):
        """First floor hit along a unit direction. dist is measured in the scene."""
        g, i = self.g, self.i
        a = g.one("FunctionNodeTransformPoint", {0: at, 1: self.floor_inv})
        d = g.one("FunctionNodeTransformDirection", {0: way, 1: self.floor_inv})
        h = self.ray(self.floor_geo, a, d, g.length(d) * self.D * 1000)
        pos = g.one("FunctionNodeTransformPoint", {0: h["pos"], 1: self.floor_m})
        nor = g.norm(g.one("FunctionNodeTransformDirection", {0: h["nor"], 1: self.floor_nm}))
        nor = nor * (g.math("SIGN", g.dot(nor, way)) * -1.0)
        flat_d = (i["floor_z"] - at.z) / g.min(way.z, -1e-6)
        ok = self.is_flat * (way.z < -1e-5) * (flat_d > 0.0)
        return {"hit": g.max(h["hit"], ok), "dist": g.switch(self.is_flat, g.length(pos - at), flat_d), "nor": g.switch(self.is_flat, nor, UP)}

    def floor_below(self, p):
        """Is there a floor under a point, and how high is it."""
        g = self.g
        top = g.max(p.z, self.C.z)
        h = self.floor_ray(g.vec(p.x, p.y, top), g.vec(0.0, 0.0, -1.0))
        return h["hit"], top - h["dist"]

    def indoors(self, p, r):
        """Keeps a point on the product's side of a curved backdrop or a wall."""
        g = self.g
        q = p - self.C
        far = g.length(q)
        h = self.floor_ray(self.C, g.norm(q))
        lim = g.max(h["dist"] - r * 2.0, 0.0)
        q = g.switch(h["hit"] * (1 - self.is_flat) * (far > lim), p, self.C + g.norm(q) * lim)
        ok, z = self.floor_below(q)
        return g.vec(q.x, q.y, g.switch(ok, q.z, g.max(q.z, z + r)))

    # ---- births
    def born(self, birth, life):
        """Age now, with every piece starting over in a loop."""
        g, i = self.g, self.i
        turn = g.floor((self.t - birth) / self.L) * i["loop"]
        self.cycle = turn
        self.age = self.t - birth - turn * self.L
        self.life = life
        self.on = (self.age > 0.0) * (self.age < life)

    def flutter(self, age):
        g, i = self.g, self.i
        w = i["sway_rate"] * i["speed"]
        a = self.rand(20, 0.0, TAU) + age * w * self.rand(21, .8, 1.25)
        b = self.rand(22, 0.0, TAU) + age * w * self.rand(23, .5, .8)
        self.beat = a
        return g.vec(g.sin(a), g.sin(b), 0.0) * (i["sway"] * self.D * self.rand(24, .6, 1.2))

    def drift(self, age):
        g, i = self.g, self.i
        return self.noise(30, age * i["speed"] * i["air_rate"] + self.rand(33, 0.0, 50.0)) * self.air

    # ------------------------------------------------------------ the four ways to move
    def way_circle(self):
        g, i = self.g, self.i
        life = g.switch(i["loop"], self.L * self.rand(3, .5, .7), self.L)
        self.born(g.switch(i["loop"], self.even * (self.L - life), self.even * self.L), life)
        h = g.one("GeometryNodeTransform", {"Geometry": self.hull, "Rotation": self.R})
        mid = g.turn(self.c_loc, self.R)
        q = g.one("GeometryNodeInputPosition") - mid
        flat = g.vec(q.x, q.y, 0.0)

        def top(v):
            return g.one("GeometryNodeAttributeStatistic", {"Geometry": h, "Attribute": v}, "Max", data_type="FLOAT", domain="POINT")
        ax, ay = g.max(top(g.math("ABSOLUTE", q.x)), self.D * .01), g.max(top(g.math("ABSOLUTE", q.y)), self.D * .01)
        k = top(g.length(g.vec(q.x / ax, q.y / ay, 0.0)))
        reach = top(g.length(flat))
        rx, ry = g.switch(i["moving"], ax * k, reach), g.switch(i["moving"], ay * k, reach)
        narrow = g.math("SQRT", rx * ry) * 2.0 / (rx + ry)
        tall = top(g.math("ABSOLUTE", q.z))
        a0, far, high = self.rand(4, 0.0, TAU), self.rand(5), self.rand(6, -1.0, 1.0)
        loose = self.rand(15)
        crowd = g.min(g.max(i["vary"] - .9, 0.0) * 10, 1.0)
        a0 = a0 + crowd * (.42 * g.sin(a0 * 2 + i["seed"]) + .22 * g.sin(a0 * 5 + i["seed"] * 2.1))          # denser here, thinner there
        far = g.max(far, g.min(g.max(i["vary"] - .9, 0.0) * 10, 1.0) * g.pow(self.rand(1), 8.0))          # the rare big ones go around further out, where some pass close to the camera
        far, high = far * (.75 + .6 * loose), high * (.72 + .75 * loose * loose)          # fewer and fewer outwards, never a hard edge
        rate = i["orbit"] * i["speed"] * self.rand(7, .7, 1.3) / (1 + .4 * far * far)          # the outer ones take longer around
        tilt = 0.0
        if self.kind == "smoke":           # bands that lie around the product, three or four to a ring, each ring at its own height
            arc = g.clamp(TAU * 1.25 / self.slots, .9, 2.6)
            a0 = TAU * self.slot / self.slots + self.layer * GOLDEN + self.rand(4, -.25, .25) + (self.along - .5) * arc
            far = self.rand(5, 0.0, .55)
            high = (self.layer + .5) / (LAYERS * .5) - 1 + self.rand(6, -.2, .2)
            tilt = (self.along - .5) * self.rand(8, -.35, .35) * self.D
            rate = i["orbit"] * i["speed"] * self.rand(7, .85, 1.15)
        gap = (self.r + self.air * 1.5) / narrow + self.D * .03
        out = gap + self.D * i["spread"] * (.05 + .5 * far * far)
        ok, zf = self.floor_below(self.C)

        def at(age):
            a = a0 + rate * age
            z = self.C.z + high * tall * i["band"] * g.math("SQRT", g.max(i["spread"], 0.0)) + self.D * .12 * g.sin(a + self.i["seed"]) * (1 - g.clamp(i["band"]))
            z = z + i["rise"] * self.D * i["speed"] * (age - life * .5)
            z = z + tilt
            low = zf + (self.r * .5 if self.kind == "smoke" else self.r + self.air)
            z = g.switch(ok, z, g.math("SMOOTH_MAX", z, low + self.D * .05 * far, self.D * .1))
            p = g.vec(self.C.x + (rx + out) * g.cos(a), self.C.y + (ry + out) * g.sin(a), z) + self.drift(age)
            return self.indoors(p, self.r)
        self.at = at
        self.landed = None

    def launch(self, p0, v, zf, on_floor):
        """Flight with air drag, then the floor."""
        g, i = self.g, self.i
        k, fall = i["drag"], i["grav"] * self.D
        clear = i["thin"] * self.r
        vz = v.z + fall / k
        drop = p0.z - (zf + clear)
        hit = g.max((g.max(drop, 0.0) + g.max(vz, 0.0) / k) * k / g.max(fall, self.D * 1e-4), 1e-4)
        for _ in range(6):                   # runs down to the exact moment it touches the floor
            e = g.exp(hit * k * -1.0)
            z = drop + vz * (1 - e) / k - fall * hit / k
            dz = vz * e - fall / k
            hit = g.max(hit - z / g.min(dz, self.D * -1e-5), 0.0)
        hit = g.switch(on_floor * (i["grav"] > .02), 1e6, hit)
        # does the floor reach that far
        e = g.exp(hit * k * -1.0)
        spot = p0 + g.vec(v.x, v.y, 0.0) * ((1 - e) / k)
        there, _z = self.floor_below(spot)
        return g.switch(there, 1e6, hit)

    def flight(self, p0, v, hit, zf, age):
        g, i = self.g, self.i
        k, fall = i["drag"], i["grav"] * self.D
        s = age * i["speed"]
        tau = g.min(s, hit)
        e = g.exp(tau * k * -1.0)
        go = (1 - e) / k
        z = p0.z + (v.z + fall / k) * go - fall * tau / k
        late = g.max(s - hit, 0.0)
        vh = g.vec(v.x, v.y, 0.0) * g.exp(g.min(hit, 50.0) * k * -1.0)
        slide, hop = (1 - g.exp(late * -8.0)) / 8.0, 0.0
        if self.kind == "spark":
            slide, hop = (1 - g.exp(late * -1.6)) / 2.4, self.hops(v, hit, late)
        calm = g.smooth(0.0, .6, s) * g.smooth(0.0, .5, g.max(hit - s, 0.0))
        sway = self.drift(age) + self.flutter(age) if self.kind == "piece" else self.drift(age)
        push = self.wind * (tau - go)
        p = p0 + g.vec(v.x, v.y, 0.0) * go + vh * slide + push
        p = g.vec(p.x, p.y, z + hop) + sway * calm
        p = self.around(p, self.r)
        lie = g.switch(hit < 1e5, 0.0, 1.0)
        clear = i["thin"] * self.r
        above = g.max(p.z, zf + clear)
        p = g.vec(p.x, p.y, g.switch(lie, p.z, above))
        self.height = g.switch(lie, self.D * 10, p.z - zf - clear)
        return self.indoors(p, clear)

    def hops(self, v, hit, late):
        """Three smaller and smaller hops after touching the floor."""
        g, i = self.g, self.i
        k, fall = i["drag"], i["grav"] * self.D
        speed = g.max(fall / k - (v.z + fall / k) * g.exp(g.min(hit, 50.0) * k * -1.0), 0.0) * i["bounce"]
        gg = g.max(fall, self.D * .01)
        hop, wait = 0.0, late
        for _ in range(3):
            air = 2 * speed / gg
            hop = hop + g.max(speed * wait - gg * .5 * wait * wait, 0.0) * (wait > 0.0) * (wait < air)
            wait, speed = wait - air, speed * i["bounce"]
        return hop

    def fly(self, geo, p0, v, birth):
        """Shared by Burst and Trail once the start and the speed are known."""
        g, i = self.g, self.i
        geo, c = g.capture(geo, p0=p0, v=v, birth=birth)
        p0, v, birth = c["p0"], c["v"], c["birth"]
        ok, zf = self.floor_below(p0)
        geo, c = g.capture(geo, zf=zf, hit=self.launch(p0, v, zf, ok))
        zf, hit = c["zf"], c["hit"]
        short = g.min(i["life"], self.L * .95 - i["span"]) if self.way == "BURST" else i["life"]
        lands = i["settle"] * (hit < 1e5)
        rest = g.switch(i["loop"], g.switch(i["stay"], g.max(self.L - birth, hit / i["speed"] + i["fade_out"]), 1e6), self.L - birth - .02)
        self.born(birth, g.switch(lands, short * self.rand(9, .6, 1.0), rest))
        self.points = geo
        self.at = lambda age: self.flight(p0, v, hit, zf, age)
        self.landed = g.min(g.max(hit / i["speed"], 0.0), 1e6)
        self.nor = g.vec(0.0, 0.0, 1.0)

    def surface(self, way, frame, up=None):
        """Point on the outline of the product in a direction, on a frame. up: how far above the middle to look from."""
        g = self.g
        c, rot = self.place(frame)
        inv = g.unrot(rot)
        at = g.vec(0.0, 0.0, 0.0 if up is None else up)
        h = self.ray(self.hull, self.c_loc + g.turn(at, inv), g.turn(way, inv), self.D * 100)
        return c + at + way * (h["dist"] * h["hit"] + self.r)

    def pace(self):
        """How fast each one leaves. Sparks: many slow, a few very fast."""
        if self.kind != "spark":
            return self.rand(12, .3, 1.0)
        u = self.rand(12)
        return .14 + 1.05 * u * u

    def way_burst(self):
        g, i = self.g, self.i
        self.E = self.shell()
        birth = self.rand(8) * g.min(i["span"], self.L * .3)
        d = self.rand_dir(10)
        way = g.norm(g.vec(d.x, d.y, g.math("ABSOLUTE", d.z) * .9 - .15) * (i["dims"] + self.D * .15))
        low = self.rand(13) < .6           # these leave from the sides, all the way down, the others from the upper part
        way = g.switch(low, way, g.norm(g.vec(d.x, d.y, 0.0)))
        up = self.rand(14, -.44, .40) * i["dims"].z * low
        turn = g.floor((self.t - birth) / self.L) * i["loop"]
        p0 = self.surface(way, i["start"] + (birth + turn * self.L) * i["fps"], up)
        go = g.norm(g.norm(g.vec(d.x, d.y, 0.0)) + g.vec(0.0, 0.0, i["lift"] * self.rand(15, .4, 1.3) + d.z * .5))
        v = go * (i["launch"] * self.D * i["spread"] * self.pace())
        if self.kind == "smoke":           # plumes that reach from the product to their own front, spread evenly around it
            a = self.index * (TAU * .5698403) + self.rand(4, -.3, .3)
            side = g.vec(g.cos(a), g.sin(a), 0.0)
            level = g.math("FRACT", (self.index + .5) * .7548777)
            top = level > .72
            open_ = g.math("SQRT", g.clamp((level - .72) / .28)) * 1.2          # the top ones open like a fan until they meet the ones from the sides
            way = g.switch(top, side, side * g.sin(open_) + g.vec(0.0, 0.0, g.cos(open_)))
            p0 = self.surface(way, i["start"] + turn * self.L * i["fps"], (level / .72 * .84 - .43) * i["dims"].z * (1 - top))
            go = g.norm(way + g.vec(0.0, 0.0, i["lift"] + (1 - top) * .7 * g.pow(level / .72, 3.0)))
            birth = self.rand(8) * g.min(i["span"], self.L * .3)
            v = go * (i["launch"] * self.D * i["spread"] * self.rand(12, .7, 1.1) * (1 - .3 * g.max(go.z, 0.0)) * (.04 + .96 * g.pow(self.along, .8)))
        self.fly(self.points, p0, v, birth)

    def way_trail(self):
        g, i = self.g, self.i
        self.E = self.shell()
        dist = g.attr("ember_len")

        def run(frame):
            at = self.path_at(frame)
            return self.sample("ember_len", at, "FLOAT")
        a, b = run(i["start"]), run(i["start"] + self.L * i["fps"])
        whole = g.one("GeometryNodeAttributeStatistic", {"Geometry": self.path_geo, "Attribute": dist}, "Max", data_type="FLOAT", domain="POINT")
        even = self.even
        if self.kind == "smoke":           # in every layer the strands follow each other end to end, and the layers are staggered
            even = g.clamp((self.index + (self.along - .5) * (LAYERS * 1.2) + .5) / g.max(i["amount"], 1.0))
        u = g.mix(even, a, b) / g.max(whole, 1e-9)
        frame = self.sample("ember_when", u * g.max(self.path_n - 1, 0.0), "FLOAT")
        moves = (b - a) > self.D * .02
        birth = (frame - i["start"]) / i["fps"]
        c0, _ = self.place(frame - .5)
        c1, _ = self.place(frame + .5)
        vel = (c1 - c0) * i["fps"]
        d = self.rand_dir(10)
        way = g.norm(d * (g.mix(self.rand(33), .25, 1.25) if self.kind == "smoke" else 1.0) - g.norm(vel) * .9)          # smoke starts all around the back half, so its front follows the outline
        p0 = self.surface(way, frame)
        v = vel * .22 + d * (i["launch"] * .14 * self.D * i["spread"] * self.pace()) + g.vec(0.0, 0.0, i["lift"] * self.D * .25)
        self.i = dict(i, loop=g.one("FunctionNodeInputBool"))
        self.fly(self.points, p0, v, birth)
        self.on = self.on * moves * i["moving"]

    def way_land_on(self):
        g, i = self.g, self.i
        H = i["dims"].z
        soft = i["melt"] > 0.0          # snow: a few are seen all the way down, the others are what has gathered, and grow where they lie
        seen = g.max(1 - soft, self.rand(16) < .1)
        sink = i["sink"] * self.D * i["speed"] * g.switch(soft, self.rand(3, .8, 1.25), self.rand(3, .65, 1.5))
        fall = i["drop"] * g.max(H, self.D * .3) + H
        quick = fall / (self.L * .7)
        sink = g.max(sink, quick)
        longest = fall / sink
        birth = g.switch(i["loop"], self.even * g.max(self.L - longest, self.L * .05), self.even * self.L)
        turn = g.floor((self.t - birth) / self.L) * i["loop"]
        # where it comes down
        on_top = self.rand(4) < g.switch(soft, .35, .02)          # what lies on the product is one sheet, see blanket
        a, far = self.rand(5, 0.0, TAU), g.math("SQRT", self.rand(6))
        wide = self.half + self.D * .02
        loose = self.rand(7)
        reach = self.D * .5 * i["spread"] * far * (.55 + 1.1 * loose * loose)          # fewer and fewer outwards, never a hard edge
        near = g.pow(self.rand(6), 1.5)
        reach = g.switch(soft, reach, self.D * .62 * i["spread"] * near * (.45 + .75 * loose))          # snow lies closed near the product and runs out to single fine flakes
        self.r = self.r * g.switch(soft * seen, 1 - soft * (1 - on_top) * .72 * g.smooth(.15, .85, near), .4)
        ring = g.vec(g.cos(a) * (wide.x + reach), g.sin(a) * (wide.y + reach), 0.0)
        disc = g.vec(g.cos(a) * wide.x * far, g.sin(a) * wide.y * far, 0.0)
        broad = g.max(wide.x, wide.y) * (1 + 2.2 * i["spread"]) * far * (.85 + .3 * loose)          # falling snow is just as loose everywhere, far wider than the product
        side = g.switch(soft * seen, g.switch(on_top, ring, disc), g.vec(g.cos(a) * broad, g.sin(a) * broad, 0.0))
        down = g.norm(self.wind + g.vec(0.0, 0.0, sink * -1.0))
        slant = sink / g.max(down.z * -1.0, 1e-3)          # speed along the way down
        born = i["start"] + (birth + turn * self.L) * i["fps"]
        meet = born + (longest - H * .5 / sink) * i["fps"]
        c, rot = self.place(meet)
        inv = g.unrot(rot)
        lift = (fall - H * .5) / g.max(down.z * -1.0, 1e-3)
        src = c + side - down * lift

        def drop(at):
            local = self.c_loc + g.turn(at - c, inv)
            return self.ray(self.solid, local, g.turn(down, inv), lift * 4)
        # a product with gaps, or with parts standing far apart: most of the ones that would miss it come down over a part instead
        faces = g.one("GeometryNodeAttributeDomainSize", {0: self.solid}, "Face Count")
        part = g.one("GeometryNodeSampleIndex", {"Geometry": self.solid, "Value": g.one("GeometryNodeInputPosition"), "Index": g.floor(self.rand(17) * faces * .99999)}, data_type="FLOAT_VECTOR", domain="FACE")
        aside = g.vec(self.rand(18, -1.0, 1.0), self.rand(19, -1.0, 1.0), 0.0) * (self.r * 1.5)
        miss = on_top * (1 - soft * seen) * (1 - drop(src)["hit"]) * (self.rand(25) < .7)
        src = g.switch(miss, src, c + g.turn(part - self.c_loc, rot) + aside - down * lift)
        h, fl = drop(src), self.floor_ray(src, down)
        close = soft * (1 - seen) * (1 - on_top) * (1 - i["moving"]) * (1 - h["hit"]) * fl["hit"]
        spot = src + down * fl["dist"]
        q = c - spot
        inward = g.norm(g.vec(q.x, q.y, 0.0))
        wall = self.ray(self.solid, self.c_loc + g.turn(spot + g.vec(0.0, 0.0, self.r * .3) - c, inv), g.turn(inward, inv), self.D)
        close = close * wall["hit"] * (near < .45)
        src = g.switch(soft, src, src + inward * (close * (wall["dist"] - self.r * .3) * (1 - g.smooth(.02, .45, near))))
        close = g.switch(soft, 0.0, close)
        geo, k = g.capture(self.points, close=close, src=src, down=down, pd=h["dist"], ph=h["hit"], pn=h["nor"], pp=h["pos"], fd=fl["dist"], fh=fl["hit"], fn=fl["nor"], inv=inv)
        src, down, inv, close = k["src"], k["down"], k["inv"], k["close"]
        on = k["ph"] * (1 - k["fh"] * (k["fd"] < k["pd"]))
        pn = g.turn(k["pn"], g.unrot(inv))
        pn = pn * (g.math("SIGN", g.dot(pn, down)) * -1.0)
        end = fall * 1.35 / g.max(down.z * -1.0, 1e-3)
        dist = g.switch(on, g.switch(k["fh"], end, k["fd"]), k["pd"])
        nor = g.switch(on, g.switch(k["fh"], UP, k["fn"]), pn)          # with no floor the ones that miss fall past the product and fade
        # too steep to lie on, or something beside it that reaches higher than the piece. In a shallow hollow it rests on its rim
        flat = g.smooth(.7, .86, nor.z)
        edge, rims = 1.0, []
        for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            off = g.vec(x * self.r, y * self.r, 0.0)
            s = drop(src + off)
            higher = g.switch(s["hit"], -1.0, g.dot(off + down * (s["dist"] - dist), nor) / self.r)
            edge = edge * (1 - g.smooth(.3, .45, higher))
            rims.append(g.clamp(higher, 0.0, .45))
        # it leans with what is higher on one side, and the highest spot under it carries it
        lx, ly = (rims[0] - rims[1]) * .5, (rims[2] - rims[3]) * .5
        up = g.max((rims[0] + rims[1]) * .5, (rims[2] + rims[3]) * .5)
        over = 0.0
        for x, y in ((.5, .5), (-.5, .5), (.5, -.5), (-.5, -.5)):
            off = g.vec(x * self.r, y * self.r, 0.0)
            s = drop(src + off)
            here = g.switch(s["hit"], -9.0, g.dot(off + down * (s["dist"] - dist), nor) / self.r - lx * x - ly * y)
            up = g.max(up, here)
            over = g.max(over, here < -.45)
        edge = edge * (1 - g.smooth(.25, .4, up))
        rule = i["avoid"] * (1 - close)          # what is drawn in under an overhang lies on the floor, not on what is above it
        lift_up = up * self.r * rule
        lean = g.norm(nor - g.vec(lx, ly, 0.0) * rule)
        # a thin wall standing right beside it, which rays from above pass by: nothing may be nearer than the piece is wide
        beside = g.one("GeometryNodeProximity", {"Geometry": self.solid, "Sample Position": self.c_loc + g.turn(src + down * dist + nor * self.r - c, inv)}, "Distance", target_element="FACES")
        edge = edge * g.switch((1 - on) * i["moving"], g.smooth(.8, .98, beside / self.r), 1.0)
        # thin rays miss what stands between them. So nothing may reach into the round spaces just above the piece, eight along its edge and four further in
        tx = g.norm(g.vmath("CROSS_PRODUCT", (0.0, 1.0, 0.0), lean))
        ty = g.vmath("CROSS_PRODUCT", lean, tx)
        tree = shared("room", VERSION, (("Product", "g"), ("Middle", "v"), ("Side", "v"), ("Front", "v")), (("Distance", "f"),), room_steps)
        middle = self.c_loc + g.turn(src + down * dist + nor * lift_up + lean * (self.r * .45) - c, inv)
        n = g.node("GeometryNodeGroup", {"Product": self.solid, "Middle": middle, "Side": g.turn(tx * self.r, inv), "Front": g.turn(ty * self.r, inv)}, node_tree=tree)
        room = g.out(n, "Distance") / self.r
        edge = edge * g.switch(soft, g.switch((1 - on) * i["moving"], room > .36, 1.0), 1.0)          # snow sinks into itself, so for it none of this is worked out
        # a product that turns must not sweep through a piece on its way down, or through one on the floor beside it
        turning = g.switch(i["moving"] * i["avoid"], g.one("GeometryNodeJoinGeometry"), self.solid)
        for n in range(6):
            early = H * (n + .4) / 6 / slant
            c2, rot2 = self.place(born + (dist / slant - early) * i["fps"])
            inv2 = g.unrot(rot2)
            s = self.ray(turning, self.c_loc + g.turn(src - c2, inv2), g.turn(down, inv2), lift * 4)
            edge = edge * (1 - s["hit"] * (s["dist"] < dist - early * slant + self.r))
        around = g.one("GeometryNodeInputPosition") - self.c_loc
        far_out = g.one("GeometryNodeAttributeStatistic", {"Geometry": self.hull, "Attribute": g.length(g.vmath("CROSS_PRODUCT", around, g.turn(UP, g.unrot(self.R))))}, "Max", data_type="FLOAT", domain="POINT")
        out = src + down * dist - c
        clear = g.smooth(0.0, self.r, g.length(g.vec(out.x, out.y, 0.0)) - far_out - self.r)
        edge = edge * g.switch((1 - on) * i["moving"], 1.0, clear)
        edge = g.switch(close, edge * (1 - over * on * soft), 1.0)          # snow does not hang over a rim, and it may touch the foot of the product
        keep = (flat * g.switch(i["avoid"], 1.0, edge)) > .7          # it fits or it is not there. A smaller one would lie where the full size was measured
        spot = src + down * dist
        stick = self.c_loc + g.turn(spot - c, inv)
        lands = g.max(on, k["fh"])
        time = dist / slant
        geo, k = g.capture(geo, dist=dist, nor=lean, keep=keep, spot=spot, stick=stick, on=on, lands=lands, time=time, down=down, slant=slant, born=born, birth=birth, up=lift_up)
        dist, down, time = k["dist"], k["down"], k["time"]
        # the product may have turned since: follow it
        lc, lrot = self.place(k["born"] + time * i["fps"])
        landed = lc + g.turn(k["stick"] - self.c_loc, lrot)
        now = self.C + g.turn(k["stick"] - self.c_loc, self.R)
        nloc = g.turn(k["nor"], g.unrot(self.place(meet)[1]))
        rest = g.switch(i["loop"], g.switch(i["stay"], g.max(self.L - k["birth"], time + i["fade_out"]), 1e6), g.max(self.L - .02, .05))
        self.born(k["birth"], g.switch(k["lands"], time, rest))
        self.points = geo
        down_now = self.age > time
        self.nor = g.switch(k["on"], k["nor"], g.turn(nloc, g.switch(down_now, lrot, self.R)))
        base = g.switch(k["on"], k["spot"], g.switch(down_now, landed, now)) + self.nor * (i["thin"] * self.r + k["up"])
        inv_now = g.unrot(self.R)
        ease = .12 / g.max(i["speed"], .2)

        def at(age):
            left = time - age
            soft = g.max(left, 0.0)
            way = g.switch(left > ease, soft * soft / (2 * ease), left - ease * .5) * k["slant"]
            p = base - down * way
            s = self.flutter(age) + self.drift(age)
            near = g.one("GeometryNodeProximity", {"Geometry": self.solid, "Sample Position": self.c_loc + g.turn(p - self.C, inv_now)}, "Distance", target_element="FACES")
            free = g.min(g.switch(i["avoid"], 1e9, g.max(near - self.r * 1.02, 0.0)), way * .6)
            free = g.max(free, 0.0)
            size = g.length(s)
            self.height = way * g.math("ABSOLUTE", g.dot(down, self.nor))
            p = p + s * (free / g.max(free + size, 1e-12))
            floor_ok, z = self.floor_below(p)
            return g.vec(p.x, p.y, g.switch(floor_ok, p.z, g.max(p.z, z + i["thin"] * self.r)))
        self.at = at
        self.landed = time
        self.keep = k["keep"]
        self.sinks = k["on"] * (i["cover"] > 0.0) * i["stay"]          # what fell on the product becomes part of the sheet there
        self.blanket(fall / g.max(i["sink"] * self.D * i["speed"], quick))
        self.seen, self.slim = seen, g.switch(seen, i["melt"], i["melt"] * .3)

    def blanket(self, falls):
        """The snow that has gathered, on the product and on the floor."""
        g, i = self.g, self.i
        c, rot = self.place(i["start"])
        end, _ = self.place(i["start"] + self.L * i["fps"])
        inv = g.unrot(rot)
        t = self.t - g.floor(self.t / self.L) * self.L * i["loop"]
        grown = g.clamp((t - falls * .75) / g.max(self.L - falls * .75, .05))
        grown = grown * g.switch(i["loop"], 1.0, 1 - g.smooth(self.L * .86, self.L * .98, t))
        thick = i["cover"] * g.math("SQRT", i["amount"]) * i["piece"] * i["size"]
        some = (thick > 0.0) * (grown > 0.0) * i["stay"]
        top = g.node("GeometryNodeGroup", {"Product": self.solid, "Middle": self.c_loc, "Turn": inv, "Dims": i["dims"], "Unit": self.D, "Thick": thick, "Grown": grown, "Seed": i["seed"]},
                     node_tree=shared("cover", VERSION, (("Product", "g"), ("Middle", "v"), ("Turn", "r"), ("Dims", "v"), ("Unit", "f"), ("Thick", "f"), ("Grown", "f"), ("Seed", "f")), (("Snow", "g"),), top_steps))
        p = g.one("GeometryNodeInputPosition")
        top = g.one("GeometryNodeSetPosition", {"Geometry": g.out(top), "Position": self.C + g.turn(g.turn(p, inv), self.R)})
        around = p - self.c_loc
        far = g.one("GeometryNodeAttributeStatistic", {"Geometry": self.hull, "Attribute": g.length(g.vmath("CROSS_PRODUCT", around, g.turn(UP, inv)))}, "Max", data_type="FLOAT", domain="POINT")
        low = g.node("GeometryNodeGroup", {"Product": self.solid, "Middle": self.c_loc, "Centre": c, "Turn": inv, "Dims": i["dims"], "Unit": self.D, "Thick": thick, "Grown": grown, "Seed": i["seed"], "Reach": g.min(i["spread"], 4.0) * 1.35, "Turning": i["moving"], "Radius": far,
                                           "Floor": self.floor_geo, "Place": self.floor_m, "Flat": self.is_flat, "Height": i["floor_z"]},
                     node_tree=shared("floor", VERSION, (("Product", "g"), ("Middle", "v"), ("Centre", "v"), ("Turn", "r"), ("Dims", "v"), ("Unit", "f"), ("Thick", "f"), ("Grown", "f"), ("Seed", "f"), ("Reach", "f"), ("Turning", "f"), ("Radius", "f"), ("Floor", "g"), ("Place", "x"), ("Flat", "f"), ("Height", "f")), (("Snow", "g"),), floor_steps))
        stays = g.length(end - c) < self.D * .05          # a product that travels would plough through it
        both = g.join(top, g.switch(stays, g.one("GeometryNodeJoinGeometry"), g.out(low)))
        both = g.one("GeometryNodeSetMaterial", {"Geometry": both, "Material": i["material"]})
        self.lying = g.switch(some, g.one("GeometryNodeJoinGeometry"), both)

    # ------------------------------------------------------------ turning positions into pieces
    def finish(self):
        g, i = self.g, self.i
        geo, c = g.capture(self.points, age=self.age, life=self.life, on=self.on, cycle=self.cycle)
        age, life = c["age"], c["life"]
        pos = self.at(g.max(age, 0.0))
        if self.kind == "smoke":
            pos = self.curl(pos, age)
        height = getattr(self, "height", None)
        extra = dict(p=pos)
        if self.kind == "smoke":
            extra.update(along=self.along, layer=self.layer, thin=g.pow(1 + i["grow"] * g.clamp(age / g.max(g.min(life, 1e5), 1e-4)), -1.4))
        if height is not None:
            extra["h"] = height
        if self.kind == "spark":
            u = self.rand(40)          # a few long ones, many short ones
            short = g.switch(i["fine"] > 0.0, .25, 1.1)          # thin ones need some length to be seen at all
            extra["old"] = self.at(g.max(age - i["streak"] * (short + (1.95 - short) * u * u * u) - .35 / i["fps"], 0.0))
        geo, k = g.capture(geo, **extra)
        pos = k["p"]
        fin = g.smooth(0.0, g.min(i["fade_in"], life * .4), age)
        fout = 1 - g.smooth(life - g.min(i["fade_out"], life * .5), life, age)
        show = fin * fout * c["on"]
        if hasattr(self, "keep"):
            show = show * self.keep * g.switch(self.seen, g.smooth(0.0, .9, age - self.landed), 1.0)
        part = g.clamp(age / g.max(g.min(life, 1e5), 1e-4))
        # turning
        if self.kind == "spark":
            tail = pos - k["old"]
            long = g.length(tail)
            rot = g.one("FunctionNodeAlignRotationToVector", {"Vector": g.switch(long > self.D * 1e-6, UP, tail)}, axis="Z")
        else:
            rot = g.spin(self.rand_dir(50), self.rand(52, 0.0, TAU) + age * i["speed"] * i["tumble"] * self.rand(53, .5, 1.4))
        in_air = 1.0
        if self.kind == "piece":
            w = self.rand(20, 0.0, TAU) + age * i["sway_rate"] * i["speed"] * self.rand(21, .8, 1.25)
            rot = g.then(rot, g.spin(self.rand_dir(54), g.sin(w) * g.min(i["sway"] * 8, .9)))
            if height is not None:
                yaw = g.spin(UP, self.rand(55, 0.0, TAU))
                lie = g.one("FunctionNodeAlignRotationToVector", {"Rotation": yaw, "Vector": self.nor}, axis="Z")
                f = g.clamp(k["h"] / g.max(self.r * 1.6, 1e-12))
                rot = g.switch(i["settle"], rot, g.rmix(f * f, lie, rot))
                in_air = g.switch(i["settle"], 1.0, f)
        grown = self.r * (1 + i["grow"] * part)
        if self.kind == "smoke" and self.way == "TRAIL":           # thin threads at the product, that open up and fade in behind it
            u = self.rand(34, .04, .22)
            show = show * g.smooth(0.0, u, age)
            grown = grown * (.55 + .45 * g.smooth(0.0, .4, age))
        if hasattr(self, "sinks"):
            show = show * (1 - self.sinks * g.smooth(.1, .7, age - self.landed))
        wide = grown * show
        if self.kind == "spark":          # on a bright set the width follows the length, so a short one is a thin line too and never a drop
            wide = g.switch(i["fine"] > 0.0, wide, g.min(wide, long * i["fine"] * i["size"]))
        scale = g.vec(wide, wide, g.max(long, wide * 2)) if self.kind == "spark" else g.vec(1.0, 1.0, 1.0) * wide
        if self.kind == "piece":          # soft ones are small and round in the air and spread out where they land
            slim = wide * (1 - getattr(self, "slim", i["melt"]) * in_air)
            scale = g.vec(slim, slim, g.switch(in_air > .3, wide, slim))
        # colour and heat for the material
        pick = self.rand(60)
        c1, c2, c3 = i["color1"], i["color2"], i["color3"]

        def cmix(f, a, b):
            return g.one("ShaderNodeMix", {"Factor_Float": f, "A_Color": a, "B_Color": b}, "Result_Color", data_type="RGBA")
        hard = g.switch(pick < .4, g.switch(pick < .7, c3, c2), c1)
        blend = cmix(g.smooth(.55, 1.0, pick), cmix(g.smooth(0.0, .6, pick), c1, c2), c3)
        colour = g.switch(i["mixing"], blend, hard)
        flick = .6 + .4 * g.sin(age * self.rand(61, 9.0, 23.0) + self.rand(62, 0.0, TAU)) * g.sin(age * self.rand(63, 3.0, 8.0))
        heat = i["glow"] * show * flick * g.switch(i["settle"], g.pow(1 - part * .85, 1.5), 1.0)
        if self.kind == "piece":
            heat = g.switch(i["melt"] > 0.0, heat, in_air)          # snow has no heat. Its edges are soft while it falls
            heat = heat * (1 + g.max(i["vary"] - .9, 0.0) * 8 * g.pow(self.rand(1), 6.0))
        if self.kind == "spark":
            u = self.rand(65)
            heat = heat * (.35 + 1.5 * u * u)
        geo = g.one("GeometryNodeSetPosition", {"Geometry": geo, "Position": pos})
        geo, a = g.capture(geo, rot=rot, scale=scale, colour=colour, heat=heat, show=show, part=part, seed=pick, big=self.r / g.max(i["piece"] * i["size"], 1e-12), shape=g.floor(self.rand(64) * g.switch(i["melt"] > 0.0, i["shapes"], i["shapes"] * .5) * .9999) + g.switch((i["melt"] > 0.0) * (in_air > .3), 0.0, i["shapes"] * .5), idn=(self.index * STRAND + self.sub if self.kind == "smoke" else self.index) + c["cycle"] * 100003, grown=grown, **({} if height is None or self.kind != "piece" else {"lies": 1 - in_air}))
        geo = g.one("GeometryNodeDeleteGeometry", {"Geometry": geo, "Selection": a["show"] < .002}, domain="POINT")
        geo = g.one("GeometryNodeSetID", {"Geometry": geo, "ID": a["idn"]})
        for name, val, kind in (("ember_color", a["colour"], "FLOAT_COLOR"), ("ember_heat", a["heat"], "FLOAT"), ("ember_show", a["show"], "FLOAT"), ("ember_age", a["part"], "FLOAT"), ("ember_seed", a["seed"], "FLOAT"), ("ember_big", a["big"], "FLOAT")):
            geo = g.store(geo, name, val, kind)
        if self.kind != "smoke":
            geo = g.store(geo, "ember_lit", i["glow"], "FLOAT")          # Brightness as it is set, for a bright set, where the heat alone does not show it
        if "lies" in a:
            geo = g.store(geo, "ember_lies", a["lies"], "FLOAT")
        shapes = g.one("GeometryNodeSetMaterial", {"Geometry": self.shape_geo, "Material": i["material"]})
        shapes = g.one("GeometryNodeSplitToInstances", {"Geometry": shapes, "Group ID": g.attr("ember_kind", "INT")}, domain="POINT")
        inst = g.one("GeometryNodeInstanceOnPoints", {"Points": geo, "Instance": shapes, "Pick Instance": True, "Instance Index": a["shape"], "Rotation": a["rot"], "Scale": a["scale"]})
        if self.kind == "smoke":
            inst = g.switch(i["soft"], inst, self.cloud(geo, k["p"], a["grown"], a["show"], k["along"], k["layer"], k["thin"]))
        if hasattr(self, "lying"):
            inst = g.join(inst, self.lying)
        out = g.node("NodeGroupOutput")
        g.put(out.inputs[0], inst)

    def curl(self, pos, age):
        """The same air for neighbours, so strands bend together and stay smooth. Then clear of the product again."""
        g, i = self.g, self.i
        if not hasattr(self, "E"):
            self.E = self.shell()
        at = (pos - self.C) / self.D + g.vec(i["seed"] * 7.3, 0.0, age * i["speed"] * -.12)

        def swirl(scale):
            c = g.one("ShaderNodeTexNoise", {"Vector": at, "Scale": scale, "Detail": 0.0}, "Color", noise_dimensions="3D")
            return g.one("ShaderNodeVectorMath", {0: c, 1: (2.0, 2.0, 2.0), 2: (-1.0, -1.0, -1.0)}, operation="MULTIPLY_ADD")
        push = swirl(1.7) * .26 + swirl(4.6) * .09
        p = pos + push * (self.D * g.min(i["turb"], 4.0) * g.smooth(0.0, 1.2, age * i["speed"]))
        return self.indoors(self.around(p, self.r * .55), self.r * .3)

    def cloud(self, geo, pos, r, show, along, layer, thin):
        """One soft body out of all strands: thick in the middle of each, thinning out to nothing at its edge.
        It is handed on as one piece that stands where the product is, so the wisps in the material travel with it."""
        g, i = self.g, self.i
        home = self.C if self.way == "CIRCLE" else self.place(i["start"])[0]
        body = g.sin(along * pi)
        full, wide = g.pow(body, .8), .55 + .45 * body
        if self.way == "BURST":            # thick all the way from the product to the front
            full, wide = 1 - g.smooth(.72, 1.0, along), .7 + .5 * along
        if self.way == "TRAIL":
            full, wide = g.smooth(0.0, .3, along) * (1 - g.smooth(.7, 1.0, along)), .8 + .2 * body
        eye = g.one("GeometryNodeObjectInfo", {"Object": g.one("GeometryNodeInputActiveCamera")}, "Location", transform_space="RELATIVE")
        front = g.dot(g.norm((pos - self.C) * g.vec(1.0, 1.0, 0.0)), g.norm((eye - self.C) * g.vec(1.0, 1.0, 0.0)))
        thin = thin * (1 - i["veil"] * g.smooth(.25, .85, front))
        geo, c = g.capture(geo, r=r * wide, w=show * thin * full, layer=layer)
        geo = g.one("GeometryNodeSetPosition", {"Geometry": geo, "Position": pos - home})
        b = g.node("GeometryNodeBoundBox", {0: geo})
        wide = g.one("GeometryNodeAttributeStatistic", {"Geometry": geo, "Attribute": c["r"]}, "Max", data_type="FLOAT", domain="POINT")
        lo, hi = g.out(b, "Min") - g.vec(1.0, 1.0, 1.0) * wide, g.out(b, "Max") + g.vec(1.0, 1.0, 1.0) * wide
        box = hi - lo
        cell = g.max(wide / 6.5, g.pow(g.max(box.x * box.y * box.z, 0.0) / 500000.0, 1 / 3))
        at = g.one("GeometryNodeInputPosition")
        thick = 0.0
        for n in range(LAYERS):            # strands lie over each other in layers, and the layers add up
            some = g.out(g.node("GeometryNodeSeparateGeometry", {"Geometry": geo, "Selection": g.math("COMPARE", c["layer"], float(n), .1)}, domain="POINT"))
            near = g.one("GeometryNodeSampleNearest", {"Geometry": some, "Sample Position": at}, domain="POINT")

            def read(v, kind):
                return g.one("GeometryNodeSampleIndex", {"Geometry": some, "Value": v, "Index": near}, data_type=kind, domain="POINT")
            far = g.length(at - read(at, "FLOAT_VECTOR")) / g.max(read(c["r"], "FLOAT"), self.D * 1e-5)
            soft = g.max(1 - far * far, 0.0)
            thick = thick + soft * soft * read(c["w"], "FLOAT")
        cube = {"Density": thick, "Background": 0.0, "Min": lo, "Max": hi}
        cube.update({f"Resolution {k}": g.max(g.math("CEIL", v / g.max(cell, self.D * 1e-5)), 2.0) for k, v in (("X", box.x), ("Y", box.y), ("Z", box.z))})
        vol = g.one("GeometryNodeSetMaterial", {"Geometry": g.one("GeometryNodeVolumeCube", cube), "Material": i["material"]})
        vol = g.one("GeometryNodeTranslateInstances", {0: g.one("GeometryNodeGeometryToInstance", {0: vol}), "Translation": home, "Local Space": False})
        some = g.one("GeometryNodeAttributeDomainSize", {0: geo}, "Point Count", component="POINTCLOUD") > .5
        return g.switch(some, g.one("GeometryNodeJoinGeometry"), vol)


def engine(way, look):
    kind = {"SPARKS": "spark", "SMOKE": "smoke"}.get(look, "piece")
    for t in bpy.data.node_groups:
        if t.get("ember_fx") == f"engine_{way}_{kind}" and t.get("ember_version") == VERSION and not t.library:
            return t
    return Engine(way, kind).tree


# ---------------------------------------------------------------- the product as the effect sees it
def still_steps(g, i):
    """The place of a part relative to the product, without the last digits. They are different on every frame while the product moves, and would make things flip between here and there."""
    n = g.node("FunctionNodeSeparateMatrix", {0: g.one("FunctionNodeMatrixMultiply", {0: g.one("FunctionNodeInvertMatrix", {0: i["Product"]}), 1: i["Part"]})})
    done = g.node("FunctionNodeCombineMatrix")
    for k in range(16):
        if k % 4 < 3:
            step = i["Fine"] if k < 12 else i["Near"]
            g.put(done.inputs[k], g.floor(V(g, n.outputs[k]) / step + .5) * step)
    return V(g, done.outputs[0]),


def product_trees(name, objects, primary):
    """Two small trees: the product itself in its own space, and its closed outline."""
    a = new_tree(name + " Solid", (), VERSION, "solid")
    g = Tree(a)
    parts = []
    tidy = lambda x: 2.0 ** (math.floor(math.log2(max(x, 1e-9))) - 14)
    near = tidy(max(max(o.dimensions) for o in objects) or 1.0)
    for o in objects:
        if o.type == "EMPTY":
            c = g.one("GeometryNodeCollectionInfo", {"Collection": o.instance_collection}, transform_space="ORIGINAL")
            geo = g.one("GeometryNodeTransform", {"Geometry": c, "Translation": tuple(-x for x in o.instance_collection.instance_offset)})
        else:
            geo = g.one("GeometryNodeObjectInfo", {"Object": o}, "Geometry", transform_space="ORIGINAL")
        parts.append((geo, g.one("GeometryNodeObjectInfo", {"Object": o}, "Transform", transform_space="RELATIVE"), tidy(max(abs(x) for row in o.matrix_world.to_3x3() for x in row))))
    n = g.node("GeometryNodeObjectInfo", {"Object": primary}, transform_space="RELATIVE")
    own = g.one("FunctionNodeCombineTransform", {"Translation": g.out(n, "Location"), "Rotation": g.out(n, "Rotation")})
    tree = shared("still", VERSION, (("Product", "x"), ("Part", "x"), ("Fine", "f"), ("Near", "f")), (("Place", "x"),), still_steps)
    done, old = [], "mode" in bpy.types.GeometryNodeTransform.bl_rna.properties          # before Blender 5.0 the mode is no input
    for geo, place, fine in parts:
        t = g.node("GeometryNodeTransform", {"Geometry": geo}, mode="MATRIX") if old else g.node("GeometryNodeTransform", {"Geometry": geo, "Mode": "Matrix"})
        g.put(g.find(t.inputs, "Transform"), g.one("GeometryNodeGroup", {"Product": own, "Part": place, "Fine": fine, "Near": near}, node_tree=tree))
        done.append(g.one("GeometryNodeRealizeInstances", {0: g.out(t)}))
    geo = g.one("GeometryNodeSeparateComponents", {0: g.join(*done)}, "Mesh")
    g.put(g.node("NodeGroupOutput").inputs[0], geo)
    return a


def hull_tree(name, solid):
    b = new_tree(name + " Outline", (), VERSION, "hull")
    g = Tree(b)
    geo = g.one("GeometryNodeObjectInfo", {"Object": solid}, "Geometry", transform_space="ORIGINAL")
    n = g.node("GeometryNodeBoundBox", {0: geo})
    size = g.length(g.out(n, "Max") - g.out(n, "Min"))
    here = g.one("GeometryNodeInputPosition")
    count = g.one("GeometryNodeAttributeDomainSize", {0: geo}, "Point Count")
    spot = g.one("GeometryNodeSampleIndex", {"Geometry": geo, "Value": here, "Index": g.one("GeometryNodeInputIndex")}, data_type="FLOAT_VECTOR", domain="POINT")
    pts = g.one("GeometryNodePoints", {"Count": count, "Position": spot})          # only the places: UV maps and the like cost more than the outline itself
    heavy = count > 250000.0
    q = g.vmath("FLOOR", (here - g.out(n, "Min")) / (size * .004))
    again = g.one("GeometryNodeAccumulateField", {"Value": 1, "Group ID": q.x + q.y * 256.0 + q.z * 65536.0}, "Trailing", data_type="INT", domain="POINT") > .5
    thin = g.one("GeometryNodeDeleteGeometry", {"Geometry": pts, "Selection": again}, domain="POINT")          # one point in each small box is enough
    pts = g.one("GeometryNodeMergeByDistance", {"Geometry": g.switch(heavy, pts, thin), "Distance": size * .012})
    first = g.one("GeometryNodeConvexHull", {0: pts})
    m = size * g.switch(heavy, .009, .012)
    around = [g.one("GeometryNodeTransform", {"Geometry": first, "Translation": g.vec(*(m * v for v in d))}) for d in ((1.0, 0, 0), (-1.0, 0, 0), (0, 1.0, 0), (0, -1.0, 0), (0, 0, 1.0), (0, 0, -1.0))]
    g.put(g.node("NodeGroupOutput").inputs[0], g.one("GeometryNodeConvexHull", {0: g.join(*around)}))
    return b
