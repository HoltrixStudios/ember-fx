"""Small helper to write node trees as plain formulas."""
import bpy

SOCKET = {"f": "NodeSocketFloat", "i": "NodeSocketInt", "b": "NodeSocketBool", "v": "NodeSocketVector", "c": "NodeSocketColor",
          "g": "NodeSocketGeometry", "r": "NodeSocketRotation", "x": "NodeSocketMatrix", "o": "NodeSocketObject", "m": "NodeSocketMaterial"}
CAPTURE = {"VALUE": "FLOAT", "VECTOR": "VECTOR", "INT": "INT", "BOOLEAN": "BOOLEAN", "ROTATION": "ROTATION", "RGBA": "RGBA"}
SWITCH = {"VALUE": "FLOAT", "VECTOR": "VECTOR", "INT": "INT", "BOOLEAN": "BOOLEAN", "ROTATION": "ROTATION", "RGBA": "RGBA", "GEOMETRY": "GEOMETRY"}


class V:
    """One output socket that can be used in formulas."""
    __slots__ = ("g", "s")

    def __init__(self, g, s):
        self.g, self.s = g, s

    @property
    def vec(self):
        return self.s.type == "VECTOR"

    def __add__(self, o): return self.g.bi("ADD", self, o)
    def __radd__(self, o): return self.g.bi("ADD", o, self)
    def __sub__(self, o): return self.g.bi("SUBTRACT", self, o)
    def __rsub__(self, o): return self.g.bi("SUBTRACT", o, self)
    def __mul__(self, o): return self.g.mul(self, o)
    def __rmul__(self, o): return self.g.mul(o, self)
    def __truediv__(self, o): return self.g.bi("DIVIDE", self, o)
    def __rtruediv__(self, o): return self.g.bi("DIVIDE", o, self)
    def __neg__(self): return self.g.mul(self, -1.0)
    def __lt__(self, o): return self.g.math("LESS_THAN", self, o)
    def __gt__(self, o): return self.g.math("GREATER_THAN", self, o)
    @property
    def x(self): return self.g.sep(self)[0]
    @property
    def y(self): return self.g.sep(self)[1]
    @property
    def z(self): return self.g.sep(self)[2]


def is_vec(a):
    return a.vec if isinstance(a, V) else isinstance(a, (tuple, list))


class Tree:
    def __init__(self, tree):
        self.t, self.k, self.cache = tree, 0, {}

    # ---- basics
    def node(self, kind, inputs=None, **props):
        n = self.t.nodes.new(kind)
        n.location = (self.k // 14 * 190, -(self.k % 14) * 170)
        n.hide = True
        self.k += 1
        for p, v in props.items():
            if getattr(n, p) != v:
                setattr(n, p, v)
        for name, v in (inputs or {}).items():
            self.put(self.find(n.inputs, name), v)
        return n

    @staticmethod
    def find(sockets, name):
        if isinstance(name, int):
            return sockets[name]
        for s in sockets:
            if s.identifier == name and s.enabled:
                return s
        for s in sockets:
            if s.name == name and s.enabled:
                return s
        raise KeyError(name)

    def put(self, sock, v):
        if isinstance(v, V):
            self.t.links.new(v.s, sock)
        elif v is not None:
            if sock.type in ("VECTOR", "RGBA") and not hasattr(v, "__len__"):
                v = (v,) * len(sock.default_value)
            now = getattr(sock, "default_value", None)
            if (tuple(now) if hasattr(now, "__len__") and not isinstance(now, str) else now) != (tuple(v) if isinstance(v, (tuple, list)) else v):
                sock.default_value = v          # each change makes Blender check the whole tree, so only real ones

    def out(self, n, name=0):
        if isinstance(name, int) and n.bl_idname != "ShaderNodeAttribute":          # Blender 5.0 also lists the outputs a node does not use
            return V(self, [s for s in n.outputs if s.enabled][name])
        return V(self, self.find(n.outputs, name))

    def one(self, kind, inputs=None, out=0, **props):
        """The same step with the same inputs is only made once."""
        def token(v):
            return (v.s.node.name, v.s.identifier) if isinstance(v, V) else (tuple(v) if isinstance(v, (tuple, list)) else (v.name if hasattr(v, "name") else v))
        key = (kind, tuple((k, type(v).__name__, token(v)) for k, v in (inputs or {}).items()), tuple(props.items()))
        if key not in self.cache:
            self.cache[key] = self.node(kind, inputs, **props)
        return self.out(self.cache[key], out)

    # ---- numbers
    def math(self, op, a, b=None, c=None, clamp=False):
        return self.one("ShaderNodeMath", {i: x for i, x in enumerate((a, b, c)) if x is not None}, operation=op, use_clamp=clamp)

    def vmath(self, op, a, b=None, out=0):
        return self.one("ShaderNodeVectorMath", {i: x for i, x in enumerate((a, b)) if x is not None}, out, operation=op)

    def bi(self, op, a, b):
        return self.vmath(op, a, b) if is_vec(a) or is_vec(b) else self.math(op, a, b)

    def mul(self, a, b):
        if is_vec(a) and is_vec(b):
            return self.vmath("MULTIPLY", a, b)
        if is_vec(a) or is_vec(b):
            v, f = (a, b) if is_vec(a) else (b, a)
            return self.one("ShaderNodeVectorMath", {0: v, "Scale": f}, operation="SCALE")
        return self.math("MULTIPLY", a, b)

    def sep(self, v):
        key = ("sep", v.s.node.name, v.s.identifier)
        if key not in self.cache:
            n = self.node("ShaderNodeSeparateXYZ", {0: v})
            self.cache[key] = tuple(self.out(n, i) for i in range(3))
        return self.cache[key]

    def vec(self, x=0.0, y=0.0, z=0.0): return self.one("ShaderNodeCombineXYZ", {0: x, 1: y, 2: z})
    def min(self, a, b): return self.math("MINIMUM", a, b)
    def max(self, a, b): return self.math("MAXIMUM", a, b)
    def sin(self, a): return self.math("SINE", a)
    def cos(self, a): return self.math("COSINE", a)
    def exp(self, a): return self.math("EXPONENT", a)
    def floor(self, a): return self.math("FLOOR", a)
    def pow(self, a, b): return self.math("POWER", a, b)
    def clamp(self, a, lo=0.0, hi=1.0): return self.one("ShaderNodeClamp", {0: a, 1: lo, 2: hi})
    def length(self, v): return self.vmath("LENGTH", v, out="Value")
    def norm(self, v): return self.vmath("NORMALIZE", v)
    def dot(self, a, b): return self.vmath("DOT_PRODUCT", a, b, out="Value")
    def mix(self, f, a, b): return a + (b - a) * f

    def smooth(self, a, b, x):
        """0 below a, 1 above b, soft in between."""
        return self.one("ShaderNodeMapRange", {"Value": x, "From Min": a, "From Max": b, "To Min": 0.0, "To Max": 1.0}, interpolation_type="SMOOTHSTEP", clamp=True)

    def switch(self, cond, a, b):
        """a when off, b when on."""
        ref = a if isinstance(a, V) else b
        kind = SWITCH[ref.s.type] if isinstance(ref, V) else ("VECTOR" if is_vec(a) else "FLOAT")
        return self.one("GeometryNodeSwitch", {"Switch": cond, "False": a, "True": b}, input_type=kind)

    # ---- rotations
    def spin(self, axis, angle): return self.one("FunctionNodeAxisAngleToRotation", {0: axis, 1: angle})
    def then(self, rot, by): return self.one("FunctionNodeRotateRotation", {0: rot, 1: by}, rotation_space="GLOBAL")
    def turn(self, v, rot): return self.one("FunctionNodeRotateVector", {0: v, 1: rot})
    def unrot(self, rot): return self.one("FunctionNodeInvertRotation", {0: rot})
    def rmix(self, f, a, b): return self.one("ShaderNodeMix", {"Factor_Float": f, "A_Rotation": a, "B_Rotation": b}, "Result_Rotation", data_type="ROTATION")

    # ---- geometry
    def attr(self, name, kind="FLOAT"): return self.one("GeometryNodeInputNamedAttribute", {0: name}, data_type=kind)
    def store(self, geo, name, val, kind="FLOAT", domain="POINT"): return self.one("GeometryNodeStoreNamedAttribute", {"Geometry": geo, "Name": name, "Value": val}, data_type=kind, domain=domain)

    def capture(self, geo, **vals):
        """Work every value out once and hand it on."""
        n = self.node("GeometryNodeCaptureAttribute", domain="POINT")
        for k, v in vals.items():
            n.capture_items.new(CAPTURE[v.s.type], k)
        self.put(n.inputs[0], geo)
        out = {}
        for k, v in vals.items():
            self.put(next(s for s in n.inputs if s.name == k), v)
            out[k] = V(self, next(s for s in n.outputs if s.name == k))
        return V(self, n.outputs[0]), out

    def join(self, *geos):
        n = self.node("GeometryNodeJoinGeometry")
        for x in reversed(geos):
            self.t.links.new(x.s, n.inputs[0])
        return self.out(n)


def shared(name, version, ins, outs, steps):
    """A small tree of its own for steps that are needed many times. Blender checks a whole tree for every link, so big trees are slow to build.
    ins and outs: (name, kind). steps(tree, inputs) returns the outputs in order."""
    tag = "engine_part_" + name
    for t in bpy.data.node_groups:
        if t.get("ember_fx") == tag and t.get("ember_version") == version and not t.library:
            return t
    t = bpy.data.node_groups.new("Ember FX " + name.title(), "GeometryNodeTree")
    t["ember_fx"], t["ember_version"] = tag, version
    for way, rows in (("INPUT", ins), ("OUTPUT", outs)):
        for label, kind in rows:
            t.interface.new_socket(label, in_out=way, socket_type=SOCKET[kind])
    g = Tree(t)
    n = g.node("NodeGroupInput")
    done = steps(g, {row[0]: V(g, n.outputs[k]) for k, row in enumerate(ins)})
    n = g.node("NodeGroupOutput")
    for k, v in enumerate(done):
        g.put(n.inputs[k], v)
    return t


def new_tree(name, items, version, tag):
    """A geometry tree with the given inputs. items: (key, label, kind, default, low, high, tip, hidden)."""
    t = bpy.data.node_groups.new(name, "GeometryNodeTree")
    t["ember_fx"] = tag
    t["ember_version"] = version
    t.is_modifier = True
    t.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ids = {}
    for key, label, kind, default, low, high, tip, hidden in items:
        s = t.interface.new_socket(label, in_out="INPUT", socket_type=SOCKET[kind], description=tip)
        if kind in "fivcb" and default is not None:
            s.default_value = default
        if low is not None:
            s.min_value, s.max_value = low, high
        if key == "wind_dir":
            s.subtype = "ANGLE"          # shown and typed in degrees
        if hidden:
            s.hide_in_modifier = True
        ids[key] = s.identifier
    t["ember_ids"] = ids
    return t


# ---- modifier values: Blender 5.2 has its own properties for them, older versions keep them on the modifier
def _slot(mod, ident):
    p = getattr(mod, "properties", None)
    return getattr(p.inputs, ident) if p is not None and hasattr(p, "inputs") else None


def ident(mod, key):
    return mod.node_group["ember_ids"][key]


def get(mod, key):
    s = _slot(mod, ident(mod, key))
    return s.value if s is not None else mod[ident(mod, key)]


def put(mod, key, value):
    i = ident(mod, key)
    s = _slot(mod, i)
    if s is not None:
        s.value = int(value) if type(s.value) is int else value
    else:
        if isinstance(mod.get(i), float):
            value = float(value)
        elif type(mod.get(i)) is int and isinstance(value, float):
            value = int(value)
        mod[i] = value


def tell(ob):
    """A value was changed from here: the shape is made again and the 3D views show it at once. Blender does not redraw them by itself, only with the next frame."""
    ob.update_tag(refresh={"OBJECT", "DATA"})
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "VIEW_3D":
                a.tag_redraw()


def digits(mod, keys, n=2):
    """How many decimals the fields show. Blender 5.2 has fields of its own, which always show three."""
    for k in keys:
        i = ident(mod, k)
        if _slot(mod, i) is None:
            mod.id_properties_ui(i).update(precision=n)


def where(mod, key):
    """(owner, property) to draw the value in a panel."""
    i = ident(mod, key)
    s = _slot(mod, i)
    return (s, "value") if s is not None else (mod, f'["{i}"]')


def path(mod, key):
    i = ident(mod, key)
    return f'modifiers["{mod.name}"].properties.inputs.{i}.value' if _slot(mod, i) is not None else f'modifiers["{mod.name}"]["{i}"]'
