"""Making, finding, refreshing and removing effects."""
import math
import time
import bpy
import numpy as np
from mathutils import Vector
from . import engine, looks, materials, nodes, shapes

TAG = "ember_fx"
MOD = "Ember FX"
SOLID_TYPES = {"MESH", "CURVE", "SURFACE", "FONT", "META"}


class Problem(Exception):
    """Something the user can fix. The text is shown as it is."""


# ---------------------------------------------------------------- finding things
def is_effect(o):
    return o is not None and o.get(TAG) == "effect" and MOD in o.modifiers and o.modifiers[MOD].node_group is not None


def modifier(o):
    return o.modifiers[MOD]


def effects(scene):
    return sorted((o for o in scene.objects if is_effect(o)), key=lambda o: o.get("ember_order", 0))


def parts_of(effect):
    """The objects an effect belongs to."""
    solid = nodes.get(modifier(effect), "solid")
    if solid is None or not solid.modifiers or solid.modifiers[0].node_group is None:
        return []
    return [n.inputs["Object"].default_value for n in solid.modifiers[0].node_group.nodes if n.bl_idname == "GeometryNodeObjectInfo" and n.inputs["Object"].default_value]


def effects_on(scene, objects):
    want = set(objects)
    return [e for e in effects(scene) if want & set(parts_of(e))]


def usable(o):
    if o.get(TAG):
        return False
    return (o.type in SOLID_TYPES) or (o.type == "EMPTY" and o.instance_type == "COLLECTION" and o.instance_collection is not None)


def picked(context):
    """Product parts from the selection, and the object that leads them."""
    scene, sel = context.scene, [o for o in context.selected_objects if not o.get(TAG)]
    act = context.view_layer.objects.active
    found = []
    for o in sel:
        for x in [o, *o.children_recursive]:
            if usable(x) and x not in found and x.name in context.view_layer.objects and (x in sel or not x.hide_render):
                found.append(x)
    if not found:
        return [], None
    lead = act if act in sel and (act in found or act.children_recursive) else sel[0]
    if lead not in found and not any(x in lead.children_recursive for x in found):
        lead = found[0]
    return found, lead


# ---------------------------------------------------------------- measuring
def points(o):
    """Every point of an object, in its own space. Blender's own box is far too big for a curve, and for anything turned."""
    me = o.data if o.type == "MESH" else o.to_mesh()
    at = np.empty((len(me.vertices) if me else 0) * 3, np.float32)
    if len(at):
        me.vertices.foreach_get("co", at)
    if o.type != "MESH":
        o.to_mesh_clear()
    return at.reshape(-1, 3)


def corners(o):
    if o.type == "MESH" or o.type not in SOLID_TYPES:
        return [Vector(c) for c in o.bound_box]
    at = points(o)
    if not len(at):
        return []
    box = at.min(0).tolist(), at.max(0).tolist()
    return [Vector((box[a][0], box[b][1], box[c][2])) for a in (0, 1) for b in (0, 1) for c in (0, 1)]


def bounds(objects, dg):
    lo, hi, known, work = Vector((1e30,) * 3), Vector((-1e30,) * 3), {}, 0

    def take(o, m):
        nonlocal lo, hi, work
        key = o.data.as_pointer() if o.type == "MESH" else None
        at = known.get(key)
        if at is None:
            at = points(o)
            if key and len(at) < 200000:
                known[key] = at
        if not len(at):
            return
        work += len(at)
        if work > 2e7:               # a forest of copies: their boxes will do
            p = [m @ c for c in corners(o)]
        else:
            t = np.array(m, np.float64)
            at = at @ t[:3, :3].T + t[:3, 3]
            p = [Vector(at.min(0).tolist()), Vector(at.max(0).tolist())]
        for c in p:
            lo, hi = Vector(map(min, lo, c)), Vector(map(max, hi, c))
    for inst in dg.object_instances:
        o = inst.object
        owner = inst.parent if inst.is_instance else o
        if owner is None or owner.original not in objects or o.type not in SOLID_TYPES:
            continue
        take(o, inst.matrix_world)
    if lo.x > hi.x:
        for ob in objects:       # hidden in the viewport
            o = ob.evaluated_get(dg)
            if o.type in SOLID_TYPES:
                take(o, o.matrix_world)
    return lo, hi


def find_floor(scene, objects, lo, hi, dg):
    """The object the product stands on, if there is one."""
    size = max(hi - lo)
    best = None
    at = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + size * .15))
    for o in scene.objects:
        if o in objects or o.get(TAG) or o.type != "MESH" or not o.visible_get() or o.hide_render:
            continue
        e = o.evaluated_get(dg)
        if e.data is None or not len(e.data.polygons) or abs(e.matrix_world.determinant()) < 1e-18:
            continue
        inv = e.matrix_world.inverted()
        a, b = inv @ at, inv @ (at + Vector((0, 0, -size * 3)))          # also when the product floats above it
        hit, pos, _n, _i = e.ray_cast(a, (b - a).normalized(), distance=(b - a).length)
        if hit:
            z = (e.matrix_world @ pos).z
            box = [e.matrix_world @ Vector(c) for c in e.bound_box]
            wide = min(max(p[k] for p in box) - min(p[k] for p in box) for k in (0, 1))
            within = all(min(p[k] for p in box) > lo[k] - size * .005 and max(p[k] for p in box) < hi[k] + size * .005 for k in (0, 1))          # the drink in a glass is no floor
            if not within and wide > min(hi.x - lo.x, hi.y - lo.y) * 1.05 and (best is None or z > best[1]):
                best = (o, z)
    return best


# ---------------------------------------------------------------- where the product goes over time
def may_move(o):
    while o is not None:
        a = o.animation_data
        if (a and (a.action or len(a.nla_tracks) or len(a.drivers))) or len(o.constraints) or o.rigid_body or (o.parent and o.parent_type != "OBJECT"):
            return True
        o = o.parent
    return False


def bends(o):
    return any(m.type in {"ARMATURE", "LATTICE", "HOOK", "MESH_CACHE", "MESH_SEQUENCE_CACHE", "MESH_DEFORM", "NODES", "CLOTH", "SOFT_BODY"} for m in o.modifiers) or bool(getattr(o.data, "shape_keys", None))


def record(scene, objects, lead, trail):
    """Place and turn of the product for every frame, or None when it stands still."""
    watch_shape = trail and any(bends(o) for o in objects)
    if not may_move(lead) and not watch_shape:
        return None
    first, last = scene.frame_start - 1, scene.frame_end + 1
    step = max(1, math.ceil((last - first) / 4000))
    frames = list(range(first, last + step, step))
    loc, rot, mid = [], [], []

    def note(m, dg):
        a, q, _s = m.decompose()
        if rot and q.dot(rot[-1]) < 0:
            q = -q
        loc.append(a)
        rot.append(q)
        c = Vector((0, 0, 0))
        if dg is not None:
            pts = [e.matrix_world @ c for e in (o.evaluated_get(dg) for o in objects) for c in corners(e)]
            c = Vector((0, 0, 0)) if not pts else q.inverted() @ (Vector([(min(p[k] for p in pts) + max(p[k] for p in pts)) / 2 for k in range(3)]) - a)
        mid.append(c)
    chain, o = [], lead
    while o:
        chain.append(o)
        o = o.parent
    if any(x.rigid_body for x in chain) and scene.rigidbody_world:
        now = scene.frame_current
        for f in frames:
            scene.frame_set(f)
            note(lead.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy(), None)
        scene.frame_set(now)
    else:            # a small side scene with only a follower in it: the user's own scene stays untouched
        side = bpy.data.scenes.new(".ember_side")
        eye = bpy.data.objects.new(".ember_eye", None)
        try:
            side.render.fps, side.render.fps_base = scene.render.fps, scene.render.fps_base
            side.frame_start, side.frame_end = scene.frame_start, scene.frame_end
            side.collection.objects.link(eye)
            c = eye.constraints.new("COPY_TRANSFORMS")
            c.target = lead
            if watch_shape:
                for x in objects:
                    side.collection.objects.link(x)
            for f in frames:
                side.frame_set(f)
                dg = side.view_layers[0].depsgraph
                note(eye.evaluated_get(dg).matrix_world.copy(), dg if watch_shape else None)
        finally:
            bpy.data.objects.remove(eye)
            bpy.data.scenes.remove(side)
    size = max(1e-9, max((max(o.dimensions) for o in objects), default=1))
    turned = max(abs(abs(q.dot(rot[0])) - 1) for q in rot)
    if max((a - loc[0]).length for a in loc) < size * 1e-5 and turned < 1e-9 and max((c - mid[0]).length for c in mid) < size * 1e-3:
        return None
    centre = [a + q @ c for a, q, c in zip(loc, rot, mid)]
    run = [0.0]
    for a, b in zip(centre, centre[1:]):
        d = (b - a).length
        run.append(run[-1] + (d if d > size * 1e-5 else 0))
    n, when, k = len(frames), [], 0
    for j in range(n):                # the frame on which each equal part of the way is reached
        want = run[-1] * j / (n - 1)
        while k < n - 2 and (run[k + 1] < want or (run[k + 1] == want and j < n - 1)):
            k += 1                    # a trail starts when the product starts, not before
        gap = run[k + 1] - run[k]
        when.append(frames[k] + step * (min(max((want - run[k]) / gap, 0), 1) if gap > 0 else 0))
    return dict(loc=[tuple(v) for v in loc], rot=[tuple(q) for q in rot], mid=[tuple(v) for v in mid], len=run, when=when, first=first, step=step)


def mark(p):
    return "" if p is None else str(hash((p["first"], p["step"], tuple(round(x, 6) for row in p["loc"] + p["rot"] + p["mid"] for x in row))))


def heading(p):
    """The line a movement mostly follows, shorter when it goes every way."""
    step = np.diff(np.array(p["loc"], float), axis=0) if p and len(p["loc"]) > 1 else np.zeros((1, 3))
    size, line = np.linalg.eigh(step.T @ step)
    return [float(x) for x in line[:, 2] * (max(size[2] - size[1], 0) / size[2]) ** .5] if size[2] > 1e-18 else [0.0, 0.0, 0.0]


def set_path(effect, p):
    m = modifier(effect)
    shapes.fill(effect.data, effect["ember_look"], p, effect["ember_look"] == "SPARKS" and daylight(effect) > 0)
    nodes.put(m, "moving", p is not None)
    if p:
        nodes.put(m, "first", float(p["first"]))
        nodes.put(m, "step", float(p["step"]))
    effect["ember_mark"] = mark(p)
    effect["ember_run"] = p["len"][-1] if p else 0.0
    if effect["ember_look"] == "SMOKE" and effect["ember_way"] == "TRAIL":
        effect["ember_dir"] = heading(p)
        materials.head(nodes.get(m, "material"), effect)
    nodes.tell(effect)


def lead_of(effect):
    return nodes.get(modifier(effect), "product")


def refresh(scene, effect, deep=True):
    """Reads the product's movement again. True when something changed."""
    lead, objects = lead_of(effect), list(dict.fromkeys(parts_of(effect)))
    if lead is None:
        return False
    if not deep and (lead.rigid_body or (effect["ember_way"] == "TRAIL" and any(bends(o) for o in objects))):
        return False
    p = record(scene, [o for o in objects if usable(o)], lead, effect["ember_way"] == "TRAIL")
    if mark(p) == effect.get("ember_mark"):
        return False
    set_path(effect, p)
    return True


# ---------------------------------------------------------------- making
def helper(name, kind, tree):
    o = bpy.data.objects.new(name, bpy.data.meshes.new(name))
    o[TAG] = kind
    o.data[TAG] = kind
    m = o.modifiers.new(MOD, "NODES")
    m.node_group = tree
    return o


def twins(objects, lead):
    """The hidden copies of the product that effects read. Shared by all effects on the same product."""
    key = set(objects)
    for o in bpy.data.objects:
        if o.get(TAG) == "solid" and o.users and o.modifiers and o.modifiers[0].node_group:
            have = [n.inputs["Object"].default_value for n in o.modifiers[0].node_group.nodes if n.bl_idname == "GeometryNodeObjectInfo"]
            if have and set(have[:-1]) == key and have[-1] == lead:
                for h in bpy.data.objects:
                    if h.get(TAG) == "hull" and h.users and h.modifiers[0].node_group.nodes[0].inputs["Object"].default_value == o:
                        return o, h
    name = "Ember " + lead.name[:40]
    a = helper(name + " Solid", "solid", engine.product_trees(name, objects, lead))
    b = helper(name + " Outline", "hull", engine.hull_tree(name, a))
    return a, b


def frame_rate(scene):
    return scene.render.fps / scene.render.fps_base


def follow_fps(ob, mod):
    """Frame rate, and how far apart rendered frames are when the scene is stretched in time."""
    for key, over, under in (("fps", "fps", "fps_base"), ("hold", "frame_map_old", "frame_map_new")):
        p = nodes.path(mod, key)
        ob.driver_remove(p)
        d = ob.driver_add(p).driver
        d.type = "SCRIPTED"
        for name, at in (("a", over), ("b", under)):
            v = d.variables.new()
            v.name = name
            v.type = "CONTEXT_PROP"
            v.targets[0].context_property = "ACTIVE_SCENE"
            v.targets[0].data_path = "render." + at
        d.expression = "a/b"


SMOKE_TILE = "4"          # Eevee's own setting for volumes is 8, too coarse for wisps


def finer(scene):
    """Eevee draws volumes in blocks. For smoke they get smaller, unless they already are."""
    e = scene.eevee
    if int(e.volumetric_tile_size) > int(SMOKE_TILE):
        scene["ember_fx_tile"] = e.volumetric_tile_size
        e.volumetric_tile_size = SMOKE_TILE


def coarser(scene):
    """Puts that back when the last smoke is gone. A value the user picked since stays."""
    if "ember_fx_tile" in scene and not scene.library and not any(e["ember_look"] == "SMOKE" for e in effects(scene)):
        if scene.eevee.volumetric_tile_size == SMOKE_TILE:
            scene.eevee.volumetric_tile_size = scene["ember_fx_tile"]
        del scene["ember_fx_tile"]


def fit(scene, effect, objects, lo, hi):
    """Everything that depends on how big the product is."""
    m, look, way = modifier(effect), effect["ember_look"], effect["ember_way"]
    v = looks.values(look, way)
    dims = hi - lo
    unit = max(dims)
    metres = unit * (scene.unit_settings.scale_length if scene.unit_settings.system != "NONE" else 1.0)
    grow = min(metres, 6.0)          # from 6 m on they grow as fast as the product, or they are smaller than a pixel once all of it is in the picture
    piece = v["piece"] * (grow / .2) ** v["power"] * unit / grow
    piece *= 1 + looks.LARGER.get(look, 0.0) * daylight(effect)          # thin lines and specks get lost in front of a bright wall
    nodes.put(m, "unit", unit)
    nodes.put(m, "dims", tuple(max(d, unit * .02) for d in dims))
    nodes.put(m, "piece", piece)
    return unit, metres, v


def default_length(scene, way):
    whole = max((scene.frame_end - scene.frame_start + 1) / frame_rate(scene), .2)
    if way == "TRAIL":
        return whole
    if way == "CIRCLE":                # a loop that fits the scene a whole number of times
        return whole / max(1, round(whole / 8))
    return min(looks.LENGTH[way], whole) if way == "LAND_ON" else looks.LENGTH[way]


def surroundings(scene):
    """How bright the set is, taken from the world: smoke on a white set needs lifting, on a black one it must not glow."""
    w = scene.world
    if w is None:
        return 0.0
    b = next((n for n in w.node_tree.nodes if n.bl_idname == "ShaderNodeBackground"), None) if w.node_tree else None
    if b is None:
        return min(sum(w.color) / 3, 1.0) * .75
    colour, power = b.inputs["Color"], b.inputs["Strength"]
    much = .25 if colour.is_linked else sum(tuple(colour.default_value)[:3]) / 3
    return min(much * (1.0 if power.is_linked else power.default_value), 1.0) * .75


def daylight(effect):
    """0 when it was made on a dark set, 1 on a bright one. Kept with the effect, so its sizes and its material always go together."""
    return materials.daylight(effect.get("ember_bright", 0.0))


def reset(scene, effect):
    """Puts the look's own values back."""
    m, look, way = modifier(effect), effect["ember_look"], effect["ember_way"]
    objects = [o for o in dict.fromkeys(parts_of(effect)) if usable(o)]
    lo, hi = bounds(objects, bpy.context.evaluated_depsgraph_get())
    if lo.x > hi.x:
        raise Problem("The product is empty now, so there is nothing to fit to")
    unit, metres, v = fit(scene, effect, objects, lo, hi)
    many = min(max((metres / .2) ** .6, .65), 6) if v["power"] < 1 else 1
    v["amount"] = max(1, round(v["amount"] * many))
    v["amount"] = round(v["amount"] * (1 + looks.MORE.get(look, 0.0) * daylight(effect)))
    v["loop"] = way == "CIRCLE"
    v["cover"] = v["cover"] / v["amount"] ** .5          # more pieces, a thicker cover
    if look == "SPARKS":
        v["fine"] = .031 if daylight(effect) > 0 else 0.0          # half the width for each length, so about 16 times longer than wide
    if look == "EMBERS":          # the rare very large ones look like leaves there
        v["vary"] -= .04 * daylight(effect)
    if look == "GLITTER" and daylight(effect) > .5:
        v.update({f"color{n + 1}": (*c, 1.0) for n, c in enumerate(looks.DEEP_GOLD)})
    if look == "SMOKE":
        v["glow"] = surroundings(scene) * .75
        v["veil"] = min(surroundings(scene) * 2.6, .95) if way != "TRAIL" else 0.0          # on a bright set smoke in front of the product looks like a stain on it
    v["start"] = float(scene.frame_current if way == "BURST" else scene.frame_start)
    v["length"] = default_length(scene, way)
    for k in ("piece", "power"):
        v.pop(k)
    for k, x in v.items():
        nodes.put(m, k, x)
    nodes.tell(effect)


def apply(context, look, way):
    scene, vl = context.scene, context.view_layer
    if scene.library:
        raise Problem("This scene is linked from another file and cannot be changed")
    if way not in looks.LOOKS[look]["ways"]:
        raise Problem(f"{looks.LOOKS[look]['label']} does not go with {looks.WAYS[way][0]}")
    objects, lead = picked(context)
    if not objects:
        act = context.view_layer.objects.active
        if is_effect(act) and act.select_get():
            objects, lead = [o for o in dict.fromkeys(parts_of(act)) if usable(o)], lead_of(act)
        elif context.selected_objects:
            raise Problem("Select the product itself: a mesh, curve, text or linked collection")
        if not objects:
            raise Problem("Select your product first")
    for e in effects_on(scene, objects):         # one part of a known product stands for all of it
        whole = [o for o in dict.fromkeys(parts_of(e)) if usable(o)]
        if set(objects) < set(whole):
            objects, lead = whole, lead_of(e)
            break
    dg = context.evaluated_depsgraph_get()
    lo, hi = bounds(objects, dg)
    if lo.x > hi.x or max(hi - lo) < 1e-7:
        raise Problem("The selected object has no surface to work with")
    old = next((e for e in effects_on(scene, objects) if e["ember_look"] == look and e["ember_way"] == way), None)
    if old and {o for o in parts_of(old) if usable(o)} != set(objects):
        remove(old)             # the product has more parts now
        old = None
    floor = find_floor(scene, objects, lo, hi, dg)
    if old:
        fit(scene, old, objects, lo, hi)
        refresh(scene, old)
        nodes.tell(old)
        return old, False
    name = f"Ember {looks.LOOKS[look]['label']} {looks.WAYS[way][0]}"
    me = bpy.data.meshes.new(name)
    me[TAG] = "effect"
    ob = bpy.data.objects.new(name, me)
    try:
        ob[TAG], ob["ember_look"], ob["ember_way"] = "effect", look, way
        ob["ember_order"] = 1 + max((e.get("ember_order", 0) for e in effects(scene)), default=0)
        ob["ember_bright"] = surroundings(scene) / .75
        home = next((c for c in lead.users_collection if c in [scene.collection, *scene.collection.children_recursive] and not c.library), scene.collection)
        home.objects.link(ob)
        ob.lock_location = ob.lock_rotation = ob.lock_scale = (True,) * 3
        m = ob.modifiers.new(MOD, "NODES")
        m.node_group = engine.engine(way, look)
        solid, hull = twins(objects, lead)
        for k, v in (("product", lead), ("solid", solid), ("hull", hull)):
            nodes.put(m, k, v)
        nodes.put(m, "shapes", shapes.count(look))
        nodes.put(m, "fps", frame_rate(scene))
        follow_fps(ob, m)
        reset(scene, ob)
        nodes.digits(m, ("size", "speed", "spread", "length", "turb", "glow", "drop", "wind", "wind_dir"))
        nodes.put(m, "floor_z", lo.z)
        if floor:
            nodes.put(m, "floor", 2)
            nodes.put(m, "floor_ob", floor[0])
            nodes.put(m, "floor_z", floor[1])
        dress(ob)
        set_path(ob, record(scene, objects, lead, way == "TRAIL"))
        if look == "SMOKE":
            finer(scene)
    except Exception:
        remove(ob)
        raise
    return ob, True


def dress(effect):
    """Gives the effect its material."""
    m = modifier(effect)
    old = nodes.get(m, "material")
    new = materials.make(effect["ember_look"], effect["ember_way"], effect.name, effect.get("ember_bright", 0.0))
    materials.tie(new, effect, m)
    nodes.put(m, "material", new)
    if old and old.get(TAG) and _unused([old]):
        bpy.data.materials.remove(old)
    nodes.tell(effect)


# ---------------------------------------------------------------- removing
def _unused(things):
    """Those nothing in the file uses. Not by their number of users: in an open window Blender 5.2 counts too many, and then the hidden helpers stayed in the saved file."""
    things = [t for t in things if t]
    if not things:
        return []
    used = bpy.data.user_map(subset=things)
    return [t for t in things if not used.get(t) and not t.use_fake_user]


def remove(effect):
    mod = effect.modifiers.get(MOD)
    mat = nodes.get(mod, "material") if mod and mod.node_group else None
    me = effect.data
    bpy.data.objects.remove(effect)
    if _unused([me]):
        bpy.data.meshes.remove(me)
    if mat and mat.get(TAG) and _unused([mat]):
        bpy.data.materials.remove(mat)
    sweep()


def sweep():
    """Takes out everything of ours that nothing uses any more."""
    for s in bpy.data.scenes:
        coarser(s)
    for kind in ("hull", "solid"):
        for o in _unused([o for o in bpy.data.objects if o.get(TAG) == kind]):
            me, tree = o.data, o.modifiers[0].node_group if o.modifiers else None
            bpy.data.objects.remove(o)
            if _unused([me]):
                bpy.data.meshes.remove(me)
            if _unused([tree]):
                bpy.data.node_groups.remove(tree)
    for _ in range(2):          # the small shared trees are only free once the big ones are gone
        for t in _unused([t for t in bpy.data.node_groups if str(t.get(TAG, "")).startswith("engine_")]):
            bpy.data.node_groups.remove(t)


# ---------------------------------------------------------------- keeping up with edits
_wait = {"due": False, "undone": 0.0}


def follow():
    """Every effect reads its product's movement again. True when one of them changed."""
    return any([refresh(s, e, deep=False) for s in bpy.data.scenes if not s.library for e in effects(s)])


def _late():
    """Runs a moment after an edit, as a step of its own that can be undone. Never in the middle of a drag or of editing a mesh."""
    window = bpy.context.window or next(iter(bpy.context.window_manager.windows), None)
    if window is None or len(window.modal_operators) or bpy.context.mode != "OBJECT":
        return .4
    _wait["due"] = False
    try:
        with bpy.context.temp_override(window=window):
            bpy.ops.ember_fx.follow("EXEC_DEFAULT", True)
    except (ReferenceError, RuntimeError):
        pass
    return None


@bpy.app.handlers.persistent
def on_edit(scene, dg):
    """When the user changes the product's animation, the effects read it again a moment later."""
    if _wait["due"] or bpy.app.background or time.time() - _wait["undone"] < .3:
        return
    screen = bpy.context.screen
    if screen and screen.is_animation_playing:
        return
    for u in dg.updates:
        if isinstance(u.id, bpy.types.Action) or (isinstance(u.id, bpy.types.Object) and u.is_updated_transform and not u.id.get(TAG)):
            if any(o.get(TAG) == "effect" for o in scene.objects):
                _wait["due"] = True
                bpy.app.timers.register(_late, first_interval=.4)
            return


@bpy.app.handlers.persistent
def on_undo(*_):
    """Nothing may still be waiting to change an effect while Blender goes a step back or forward. The step brings the effect back too."""
    _wait["due"], _wait["undone"] = False, time.time()
    if bpy.app.timers.is_registered(_late):
        bpy.app.timers.unregister(_late)


@bpy.app.handlers.persistent
def on_load(*_):
    """Blender drops the waiting timer when it opens a file."""
    on_undo()


@bpy.app.handlers.persistent
def on_save(*_):
    """What is saved is always up to date."""
    if not bpy.app.background and _wait["due"]:
        on_undo()
        later = _late()
        if later:          # something is being dragged or edited: after that
            _wait["due"] = True
            bpy.app.timers.register(_late, first_interval=later)
