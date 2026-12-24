"""One material per effect, so it can be changed by hand without touching the others."""
import bpy
from .nodes import Tree, path


class Mat:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m["ember_fx"] = "material"
        if not self.m.node_tree:
            self.m.use_nodes = True
        self.m.node_tree.nodes.clear()
        self.g = Tree(self.m.node_tree)

    def piece(self, name, out="Fac", where="INSTANCER"):
        n = self.g.node("ShaderNodeAttribute", attribute_type=where, attribute_name=name)
        return self.g.out(n, {"Fac": 2, "Vector": 1, "Color": 0}[out])

    def cmix(self, f, a, b, how="MIX"):
        return self.g.one("ShaderNodeMix", {"Factor_Float": f, "A_Color": a, "B_Color": b}, "Result_Color", data_type="RGBA", blend_type=how)

    def noise(self, at, scale, detail=2.0, w=None):
        d = {"Vector": at, "Scale": scale, "Detail": detail}
        if w is not None:
            d["W"] = w
        return self.g.one("ShaderNodeTexNoise", d, 0, noise_dimensions="3D" if w is None else "4D")

    def solid(self, **v):
        return self.g.one("ShaderNodeBsdfPrincipled", {k.replace("_", " "): x for k, x in v.items()})

    def blend(self, f, a, b): return self.g.one("ShaderNodeMixShader", {0: f, 1: a, 2: b})
    def through(self, colour): return self.g.one("ShaderNodeBsdfTranslucent", {0: colour})

    def end(self, surface=None, volume=None):
        n = self.g.node("ShaderNodeOutputMaterial")
        if surface is not None:
            self.g.put(n.inputs["Surface"], surface)
        if volume is not None:
            self.g.put(n.inputs["Volume"], volume)
        return self.m


def daylight(bright):
    """0 on a dark set, 1 on a bright one. Never a value a hair above 0: sparks took their thin shape there with a width of almost nothing."""
    day = min((bright * 2 - .1) / .9, 1.0)
    return day if day > .001 else 0.0


def petals(k):
    g, c, uv = k.g, k.piece("ember_color", "Color"), k.piece("ember_uv", "Vector", "GEOMETRY")
    along, across = uv.y, g.math("ABSOLUTE", uv.x - .5) * 2
    c = k.cmix((1 - g.smooth(0.0, .45, along)) * .55, c, (1, .93, .80, 1))
    c = k.cmix(g.smooth(.55, 1.0, g.max(along, across)) * .3, c, (1, .82, .84, 1), "MULTIPLY")
    vein = g.sin((uv.x - .5) * 95 * (1.25 - along * .5)) * .5 + .5
    c = k.cmix(vein * .10, c, (.35, .05, .08, 1), "MULTIPLY")
    s = k.solid(Base_Color=c, Roughness=.46, Specular_IOR_Level=.35, Sheen_Weight=.15)
    return k.end(k.blend(.38, s, k.through(c)))


def confetti(k):
    g, c, r = k.g, k.piece("ember_color", "Color"), k.piece("ember_seed")
    foil = g.math("FRACT", r * 7.31) > .62
    s = k.solid(Base_Color=c, Metallic=foil, Roughness=g.mix(foil, .42, .2))
    return k.end(k.blend(.16 * (1 - foil), s, k.through(c)))


def snow(k):
    """Light goes round inside snow, so flakes are lit as one soft layer and never have a black side of their own."""
    g, c = k.g, k.piece("ember_color", "Color")
    fine = g.one("ShaderNodeTexNoise", {"Vector": k.piece("ember_uv", "Vector", "GEOMETRY") + k.piece("ember_seed") * 60, "Scale": 3.0, "Detail": 4.0}, "Color", noise_dimensions="3D")
    normal = g.norm(g.out(g.node("ShaderNodeNewGeometry"), "Normal") * .38 + (0.0, 0.0, .62) + (fine - (.5, .5, .5)) * .16)
    s = k.solid(Base_Color=c, Roughness=1.0, Specular_IOR_Level=0.0, Normal=normal, Emission_Color=c, Emission_Strength=.14)
    rim = 1 - g.one("ShaderNodeLayerWeight", {"Blend": .5}, "Facing")
    at = k.piece("ember_uv", "Vector", "GEOMETRY")
    edge = g.length(g.vec(at.x, at.y, 0.0)) + (fine.x - .5) * .4          # lying ones thin out from their middle, so together they are one layer, falling ones are blurred all around
    see = g.mix(k.piece("ember_heat"), 1 - g.smooth(.45, .98, edge), g.pow(rim, 1.6))
    flake = k.blend(see, g.one("ShaderNodeBsdfTransparent"), k.blend(.12, s, k.through(c)))
    # the sheet that has gathered: real shade, a fine grain, and where it is thin it runs out into powder
    full, lying = k.piece("ember_cover", where="GEOMETRY"), (1.0, 1.0, 1.0, 1)
    grain = k.noise(at, 260.0, 3.0)
    bump = g.one("ShaderNodeBump", {"Strength": .35, "Distance": .004, "Height": grain + k.noise(at, 40.0, 3.0) * 1.5})
    sheet = k.solid(Base_Color=k.cmix(g.smooth(.1, 1.0, full), (.82, .85, .90, 1), (.93, .95, .98, 1)), Roughness=1.0, Specular_IOR_Level=.15, Subsurface_Weight=.35, Subsurface_Radius=(.9, 1.0, 1.1), Subsurface_Scale=.004, Normal=bump, Emission_Color=lying, Emission_Strength=.03)
    there = 0.0
    for size, late in ((75.0, .0), (120.0, .12), (190.0, .2)):          # single flakes of three sizes that grow until they touch. Never holes in a sheet
        cell = g.node("ShaderNodeTexVoronoi", {"Vector": at + (k.noise(at, size * 1.4, 1.0) - .5) * (.7 / size), "Scale": size})
        turn = g.sep(g.vmath("ADD", g.out(cell, "Color"), (0.0, 0.0, 0.0)))[0]
        much = g.clamp((full - late - turn * .45) / .42)
        there = g.max(there, g.smooth(0.0, .16, much * 1.05 - g.out(cell, "Distance")))
    sheet = k.blend(there, g.one("ShaderNodeBsdfTransparent"), sheet)
    return k.end(k.blend(full > 0.0, flake, sheet))


def glitter(k, bright=0.0):
    """Metal foil that is never quite flat: most of it is dark gold, the few flakes that throw the light right back flash, and which ones changes as they turn."""
    g, c, r = k.g, k.piece("ember_color", "Color"), k.piece("ember_seed")
    n = g.node("ShaderNodeNewGeometry")
    lean = g.vec(*(g.math("FRACT", r * m) - .5 for m in (713.3, 391.7, 547.1)))
    crease = k.noise(k.piece("ember_uv", "Vector", "GEOMETRY") + r * 30, 1.3, 1.0) - .5
    normal = g.norm(g.out(n, "Normal") + lean * .7 + crease * .5)
    face, turn = g.math("ABSOLUTE", g.dot(normal, g.out(n, "Incoming"))), k.piece("ember_heat")
    flash = g.max(g.smooth(.985, .999, face), g.smooth(.93, .985, turn))          # and lying ones light up in turn
    at = k.piece("ember_uv", "Vector", "GEOMETRY")
    glint = 1 - g.smooth(.08, .55, g.math("ABSOLUTE", at.x + at.y * (r - .5) + (g.math("FRACT", r * 127.3) - .5) * .9))          # a bright line across the flake, never the whole of it
    mine = own(k, c, **GOLD)
    warm = lambda much, by, how="MIX", else_=.5: k.cmix(mine, k.cmix(much, c, by, how), pale(k, c, else_) if how == "MIX" else k.cmix(much, c, (sum(by[:3]) / 3,) * 3 + (1,), how))          # gold is warmed up, silver and blue are not
    dark = warm(.75, (.62, .50, .40, 1), "MULTIPLY")
    foil = k.solid(Base_Color=dark, Metallic=1.0, Roughness=.10 + .16 * g.math("FRACT", r * 51.7), Normal=normal, Emission_Color=k.cmix(flash * glint * .6, c, k.cmix(mine, (1, .90, .66, 1), pale(k, c, .8))), Emission_Strength=.05 + flash * (.9 + 15.0 * glint * glint))
    foil = k.blend(.27, foil, k.solid(Base_Color=c, Roughness=.45))          # and never black, whatever it mirrors
    # lying still, or in front of a bright wall, there is no dark set to flash against. There it shows what foil in a studio mirrors: lamps with soft edges and dark between them
    bent = g.vec(at.x * (g.math("FRACT", r * 211.9) - .5), at.y * (g.math("FRACT", r * 331.3) - .5), at.x * (g.math("FRACT", r * 97.7) - .5))
    tilt = g.norm(g.out(n, "Normal") + lean * .8 + bent * .7 + crease * .35)
    mirror = g.vmath("REFLECT", g.out(n, "Incoming") * -1.0, tilt)
    lamp = g.sin(g.dot(mirror, (2.3, 1.7, 2.9)) + r * 6.3) * .5 + .5
    lamp = lamp * lamp
    tone = k.cmix(g.smooth(.45, 1.0, lamp), k.cmix(g.smooth(0.0, .5, lamp), warm(1.0, (.30, .24, .16, 1), "MULTIPLY"), c), warm(.45, (1, .88, .52, 1), else_=.4))
    hit = g.smooth(.80, .93, turn) * g.smooth(.25, .85, lamp)
    lit = k.blend(.6, k.solid(Base_Color=tone, Metallic=1.0, Roughness=.22, Normal=tilt), k.solid(Base_Color=tone, Roughness=.35, Emission_Color=k.cmix(hit * .7, c, k.cmix(mine, (1, .86, .52, 1), pale(k, c, .7))), Emission_Strength=.02 + hit * 7.0))
    return k.end(k.blend(g.max(k.piece("ember_lies"), daylight(bright)), foil, lit))


def dust(k, bright=0.0):
    """Motes one can look through, blurred all around. The larger, the fainter, as if out of focus. On a bright set they are a soft warm grey, a little darker than it."""
    g, c, big = k.g, k.piece("ember_color", "Color"), k.piece("ember_big")
    c = k.cmix(min(bright * 2, 1.0), c, k.cmix(.75, c, (.95, .92, .88, 1)))
    c = k.cmix(min(bright * 2, 1.0), c, (.32, .305, .29, 1), "MULTIPLY")
    s = k.blend(.5, k.solid(Base_Color=c, Roughness=1.0, Specular_IOR_Level=0.0, Emission_Color=c, Emission_Strength=.7 * (1 - min(bright * 2, 1.0))), k.through(c))
    rim = 1 - g.one("ShaderNodeLayerWeight", {"Blend": .5}, "Facing")
    soft = g.smooth(.5, 1.5, big)          # only the smallest are sharp, the large ones have no core at all
    see = g.pow(rim, .8 + .4 * min(bright * 2, 1.0) + (5.0 - 2.5 * min(bright * 2, 1.0)) * soft) * g.mix(g.smooth(.6, 3.0, big), 1.0, .16 + .34 * min(bright * 2, 1.0))
    few = .55 + .3 * min(bright * 2, 1.0)
    see = see * (few + (1 - few) * g.math("FRACT", k.piece("ember_seed") * 83.1))          # some near, some far
    return k.end(k.blend(see, g.one("ShaderNodeBsdfTransparent"), s))


def own(k, c, blue, green):
    """0 for the colours of fire and gold, whose tones are set by hand, 1 for every other one. That one gets its tones out of itself, so blue stays blue."""
    g = k.g
    red, more, less = g.sep(c)
    red = g.max(red, .001)
    return g.max(g.smooth(*blue, less / red), g.smooth(*green, more / red))


def pale(k, c, much):
    return k.cmix(much, c, (1, 1, 1, 1))


def deep(k, c, much):
    """Darker and richer, never another colour."""
    return k.cmix(1.0, k.g.one("ShaderNodeGamma", {"Color": c, "Gamma": 1.5}), (much, much, much, 1), "MULTIPLY")


FIRE = dict(blue=(.17, .32), green=(.70, .95))
GOLD = dict(blue=(.90, 1.05), green=(.98, 1.2))


def embers(k, bright=0.0):
    """It lights itself: a hot spot away from the middle, falling off through orange and dark red to a black edge. Nothing of the set's light shows on it."""
    g, c, heat, r = k.g, k.piece("ember_color", "Color"), k.piece("ember_heat"), k.piece("ember_seed")
    at = k.piece("ember_uv", "Vector", "GEOMETRY")
    spot = g.vec(*((g.math("FRACT", r * m) - .5) * w for m, w in ((371.3, 1.0), (513.7, .7), (217.9, .2))))
    rough = k.noise(at + r * 40, 2.2, 3.0) - .5
    far = g.length(at - spot) + rough * .9
    light = daylight(bright)
    day = light * (g.math("FRACT", r * 91.7) > .10)          # by daylight a cooled one is only a black crumb, so most stay lit
    lit = k.piece("ember_lit")
    heat = g.max(heat, day * .72 * g.min(lit, 1.0))
    warm = (1 - g.smooth(.05, 1.25 + day * .1, far)) * g.min(heat * 1.4, 1.0)
    mine = own(k, c, **FIRE)
    red, mid, core = (k.cmix(mine, a, b) for a, b in ((k.cmix(.7, c, (.55, .012, 0.0, 1)), deep(k, c, .6)), (k.cmix(.5, c, (1, .10, .002, 1)), c), ((1, .50, .12, 1), pale(k, c, .3))))
    glow = k.cmix(g.smooth(.62, .95, warm), k.cmix(g.smooth(.10, .50, warm), red, mid), core)
    power = .015 + g.smooth(.03, .30, warm) * .9 + g.smooth(.25, .65, warm) * 2.4 + g.smooth(.66, .98, warm) * 9.0
    power = power * g.max(heat, .3)
    if light:          # in front of a bright wall the picture is exposed for the wall, and strong light turns pale. Colour carries it there, not power
        round_ = 1 - g.one("ShaderNodeLayerWeight", {"Blend": .5}, "Facing")          # so it glows by contrast: charred at the rim, deep red, orange, a small yellow heart
        warm = (1 - g.smooth(0.0, 1.05, g.length(at - spot * .7) + rough * 1.1)) * g.smooth(.08, .55, round_) * g.min(heat * 1.4, 1.0)
        heart = g.smooth(.50, .92, warm) * (.45 + .55 * g.math("FRACT", r * 43.3))
        rim, body, core = (k.cmix(mine, a, b) for a, b in (((1, .03, 0.0, 1), deep(k, c, .9)), (k.cmix(.8, c, (1, .13, 0.0, 1)), c), (k.cmix(.15, (1, .46, .015, 1), c), pale(k, c, .2))))
        sun = k.cmix(heart, k.cmix(g.smooth(.12, .50, warm), rim, body), core)
        strong = .006 + g.smooth(.04, .24, warm) * .24 + g.smooth(.20, .55, warm) * .5 + heart * 1.7
        strong = strong * g.pow(g.max(lit, 1.0), .7)
        glow, power = k.cmix(light, glow, sun), g.mix(light, power, strong)
    return k.end(g.one("ShaderNodeEmission", {0: glow, 1: power}))


def sparks(k, bright=0.0):
    """Yellow-white at the head, through the spark's own colour, to deep orange at the thin end. Dim enough to keep its colour."""
    g, c, heat = k.g, k.piece("ember_color", "Color"), k.piece("ember_heat")
    day = daylight(bright)
    t = 1 + k.piece("ember_uv", "Vector", "GEOMETRY").z
    mine = own(k, c, **FIRE)
    body = k.cmix(g.smooth(0.0, .6, t), k.cmix(mine, k.cmix(.75, c, (1, .10, .005, 1)), deep(k, c, .8)), c)
    hot = g.smooth(.45, .95, t) * g.smooth(.15, .9, heat)
    glow, power = k.cmix(hot, body, k.cmix(mine, (1, .66, .26, 1), pale(k, c, .5))), 1.2 + heat * (2.0 + 16.0 * t * t)
    if day:          # strong light turns pale in a picture exposed for a bright wall, so there the colour carries it and only one small point is brighter than the wall
        far = t - .895
        hot = g.exp(far * far * -340.0) * (.6 + .4 * g.min(heat, 1.0))
        rich = lambda p: g.one("ShaderNodeGamma", {"Color": c, "Gamma": p})
        yellow = k.cmix(1.0, rich(.85), (.05, .05, .05, 1), "SUBTRACT")
        sun = k.cmix(g.smooth(.60, .88, t), k.cmix(g.smooth(.08, .42, t), rich(3.6), rich(2.0)), yellow)
        sun = k.cmix(hot, sun, k.cmix(mine, k.cmix(.7, yellow, (1, .74, .32, 1)), pale(k, c, .55)))
        glow = k.cmix(day, glow, sun)
        strong = (.50 + .25 * g.smooth(.1, .55, t) + .25 * g.smooth(.60, .88, t) + hot * (2.6 + 3.0 * g.min(heat, 1.5))) * (.25 + .75 * g.pow(k.piece("ember_lit"), .7))
        power = g.mix(day, power, strong)
        # one that flies towards the camera is seen from its end, as a drop. So it is narrowed as much as it is shortened, and its sides are soft
        view, at = g.out(g.node("ShaderNodeNewGeometry"), "Incoming"), k.piece("ember_uv", "Vector", "GEOMETRY")
        turn = lambda v, a, b: g.one("ShaderNodeVectorTransform", {0: v}, vector_type="VECTOR", convert_from=a, convert_to=b)
        side = g.length(g.vmath("CROSS_PRODUCT", g.norm(turn((0.0, 0.0, 1.0), "OBJECT", "WORLD")), view))
        eye = turn(view, "WORLD", "OBJECT")
        across = g.math("ABSOLUTE", g.dot(g.norm(g.vec(eye.y * -1.0, eye.x, 0.0)), at))          # how far from its middle line as the camera sees it, 1 is half its width
        round_ = g.length(g.vec(at.x, at.y, 0.0))
        see = g.smooth(0.0, .30, t) * (1 - g.smooth(side * .65, g.max(side, .05), across / g.max(round_, .001)))
        see = g.mix(day, 1.0, see)
        return k.end(k.blend(see, g.one("ShaderNodeBsdfTransparent"), g.one("ShaderNodeEmission", {0: glow, 1: power})))
    return k.end(g.one("ShaderNodeEmission", {0: glow, 1: power}))


PULL = {"CIRCLE": (-.38, 1.0), "BURST": (.12, .85), "TRAIL": (0.0, 1.0, .33, 5.6)}          # wisps along the ring, wisps away from the product, wisps along the way


def smoke_volume(k, a_=0.0, b_=1.0, low=.40, fine=4.1, bright=0.0):
    """The body comes from the effect, the wisps from here. They drift with the air in two layers that take turns, so nothing ever jumps."""
    g = k.g
    size, flow, col = g.node("ShaderNodeValue"), g.node("ShaderNodeCombineXYZ"), g.node("ShaderNodeCombineColor")
    size.name, flow.name, col.name = "Ember Size", "Ember Flow", "Ember Colour"
    s, flow = g.out(size), g.out(flow)
    at = g.one("ShaderNodeTexCoord", out="Object") / s
    first = flow.x
    way = g.node("ShaderNodeCombineXYZ")
    way.name = "Ember Way"
    way = g.out(way)
    at = at - way * (g.dot(at, way) * .68)
    out = g.length(g.vec(at.x, at.y, 0.0))
    pull = g.max(a_ + b_ * out, .06) / g.max(out, .02)          # draws the wisps out along the way the smoke moves

    def wisps(phase, salt):
        p = phase - .5
        a = p * flow.y * -1.0
        c, d = g.cos(a), g.sin(a)
        q = g.vec((at.x * c - at.y * d) * pull, (at.x * d + at.y * c) * pull, at.z - p * flow.z) + (salt, salt * 1.7, -salt)
        bend = g.one("ShaderNodeTexNoise", {"Vector": q, "Scale": 1.7, "Detail": 1.0}, "Color", noise_dimensions="3D")
        return k.noise(q + (bend - (.5, .5, .5)) * .6, fine, 5.0)
    share = 1 - g.math("ABSOLUTE", first * 2 - 1)
    n = g.mix(share, wisps(g.math("FRACT", first + .5), 5.3), wisps(first, 0.0))
    n = (n - .5) / g.math("SQRT", share * share + (1 - share) * (1 - share)) + .5
    body = g.one("ShaderNodeAttribute", {}, 2, attribute_name="density")
    dens = g.smooth(low + .05 * min(bright * 2, 1.0), .72, n) * body * (13.0 * (1 + bright * 2.4)) / s          # on a bright set it takes more to be seen
    look = {"Color": g.out(col), "Absorption Color": (1.0, 1.0, 1.0, 1.0), "Density Attribute": "", "Density": dens, "Anisotropy": .2}
    lit = g.node("ShaderNodeValue")
    lit.name = "Ember Glow"
    # Cycles leaves out the light that walls and smoke throw into smoke, so a bright set would make it dirty grey
    k.end(volume=g.one("ShaderNodeVolumePrincipled", dict(look, **{"Emission Color": g.out(col), "Emission Strength": dens * g.out(lit)}))).node_tree.nodes[-1].target = "CYCLES"
    k.end(volume=g.one("ShaderNodeVolumePrincipled", look)).node_tree.nodes[-1].target = "EEVEE"
    return k.m


def make(look, way, name, bright=0.0):
    """bright: how light the set is, 0 to 1. Dust and smoke must stand out from it."""
    f = {"PETALS": petals, "CONFETTI": confetti, "SNOW": snow, "GLITTER": glitter, "DUST": dust, "EMBERS": embers, "SPARKS": sparks, "SMOKE": smoke_volume}[look]
    if look == "SMOKE":
        return f(Mat(name), *PULL.get(way, ()), bright=bright)
    return f(Mat(name), bright) if look in ("DUST", "EMBERS", "SPARKS", "GLITTER") else f(Mat(name))


def head(mat, ob):
    """A trail's wisps lie along the way the product moves."""
    n = mat.node_tree.nodes.get("Ember Way") if mat and mat.node_tree else None
    if n:
        for s, x in zip(n.inputs, ob.get("ember_dir", (0.0, 0.0, 0.0))):
            s.default_value = x


def tie(mat, ob, mod):
    """The cloud has no pieces to read values from, so it follows the effect with drivers."""
    nodes = mat.node_tree.nodes
    if "Ember Size" not in nodes:
        return
    head(mat, ob)

    def follow(sock, expr, **var):
        sock.driver_remove("default_value")
        d = sock.driver_add("default_value").driver
        d.type = "SCRIPTED"
        for key, p in var.items():
            v = d.variables.new()
            v.name = key
            v.targets[0].id_type = "OBJECT"
            v.targets[0].id = ob
            v.targets[0].data_path = p
        d.expression = expr
    follow(nodes["Ember Size"].outputs[0], "u", u=path(mod, "unit"))
    follow(nodes["Ember Glow"].outputs[0], "g", g=path(mod, "glow"))
    for n in range(3):
        follow(nodes["Ember Colour"].inputs[n], "c", c=f'{path(mod, "color1")}[{n}]')
    beat = "l/max(1,round(l/2.6))"           # seconds one layer takes. A whole number of them fits the Length, so a loop closes
    v = dict(s=path(mod, "start"), l=path(mod, "length"), f=path(mod, "fps"))
    follow(nodes["Ember Flow"].inputs[0], f"fmod(fmod((frame-s)/f/({beat}),1)+1,1)", **v)
    follow(nodes["Ember Flow"].inputs[1], f"o*p*{beat}" if ob["ember_way"] == "CIRCLE" else "0", **dict(l=v["l"], o=path(mod, "orbit"), p=path(mod, "speed")))
    follow(nodes["Ember Flow"].inputs[2], f".1*p*{beat}", **dict(l=v["l"], p=path(mod, "speed")))
