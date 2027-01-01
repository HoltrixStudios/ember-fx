"""Panel and buttons."""
import bpy
from . import core, looks, nodes

_keep = {}


def way_items(self, context):
    look = self.look if self else "SPARKS"
    if look not in _keep:
        ways = looks.LOOKS[look]["ways"]
        _keep[look] = [(w, looks.WAYS[w][0], looks.WAYS[w][1], looks.ORDER.index(w)) for w in looks.ORDER if w in ways]
    return _keep[look]


def look_changed(self, context):
    """Every look starts with the way that suits it best."""
    self.way = looks.LOOKS[self.look]["ways"][0]


class EMBERFX_PG_choice(bpy.types.PropertyGroup):
    look: bpy.props.EnumProperty(name="Look", description="What the pieces are", update=look_changed, default="PETALS",
                                 items=[(k, v["label"], v["tip"], v["icon"], n) for n, (k, v) in enumerate(looks.LOOKS.items())])
    way: bpy.props.EnumProperty(name="Movement", description="How the pieces move", items=way_items)
    current: bpy.props.StringProperty(name="Effect", description="The effect whose sliders are shown")


def choice(context):
    return context.window_manager.ember_fx


def shown(context):
    """Effects on the selected product and the one whose sliders are shown."""
    ob, sel = context.view_layer.objects.active, list(context.selected_objects)
    c = choice(context)
    if core.is_effect(ob):
        mates = core.effects_on(context.scene, core.parts_of(ob))
        return (mates or [ob]), ob
    around = list(sel)
    if ob:
        around.append(ob)
    around += [x for o in list(around) for x in o.children_recursive]
    found = core.effects_on(context.scene, around)
    return found, next((e for e in found if e.name == c.current), found[-1] if found else None)


class Base:
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def say(self, err):
        self.report({"WARNING"}, str(err))
        return {"CANCELLED"}

    def target(self, context):
        o = context.scene.objects.get(self.effect) if self.effect else shown(context)[1]
        return o if core.is_effect(o) else None


class EMBERFX_OT_apply(Base, bpy.types.Operator):
    """Puts the chosen look on the selected product. Doing it again fits it to the product anew and keeps your sliders"""
    bl_idname = "ember_fx.apply"
    bl_label = "Apply"

    def execute(self, context):
        c = choice(context)
        try:
            ob, new = core.apply(context, c.look, c.way)
        except core.Problem as e:
            return self.say(e)
        c.current = ob.name
        if ob["ember_way"] == "TRAIL" and not ob.get("ember_run"):
            self.report({"WARNING"}, "Trail needs a moving product. Animate it and the pieces appear")
        elif not new:
            self.report({"INFO"}, "Fitted to the product again")
        return {"FINISHED"}


class EMBERFX_OT_remove(Base, bpy.types.Operator):
    """Takes this effect out and leaves nothing behind"""
    bl_idname = "ember_fx.remove"
    bl_label = "Remove"
    effect: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def execute(self, context):
        o = self.target(context)
        if not o:
            return self.say("There is no effect to remove")
        core.remove(o)
        choice(context).current = ""
        return {"FINISHED"}


class EMBERFX_OT_remove_all(Base, bpy.types.Operator):
    """Takes out every Ember FX effect in this scene"""
    bl_idname = "ember_fx.remove_all"
    bl_label = "Remove All in Scene"

    def execute(self, context):
        for o in core.effects(context.scene):
            core.remove(o)
        choice(context).current = ""
        return {"FINISHED"}


class EMBERFX_OT_show(Base, bpy.types.Operator):
    """Shows the sliders of this effect"""
    bl_idname = "ember_fx.show"
    bl_label = "Show Effect"
    bl_options = {"INTERNAL"}
    effect: bpy.props.StringProperty()

    def execute(self, context):
        c, act = choice(context), context.view_layer.objects.active
        c.current = self.effect
        if core.is_effect(act) and self.effect in context.view_layer.objects:
            o = context.view_layer.objects[self.effect]
            act.select_set(False)
            o.select_set(True)
            context.view_layer.objects.active = o
        return {"FINISHED"}


class EMBERFX_OT_reset(Base, bpy.types.Operator):
    """Puts all sliders of this effect back to the look's own values"""
    bl_idname = "ember_fx.reset"
    bl_label = "Reset Sliders"
    effect: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def execute(self, context):
        o = self.target(context)
        if not o:
            return self.say("There is no effect to reset")
        try:
            core.reset(context.scene, o)
        except core.Problem as e:
            return self.say(e)
        return {"FINISHED"}


class EMBERFX_OT_refresh(Base, bpy.types.Operator):
    """Reads the product's movement again. Only needed when the pieces do not follow a new animation by themselves"""
    bl_idname = "ember_fx.refresh"
    bl_label = "Read Movement Again"
    effect: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def execute(self, context):
        o = self.target(context)
        if not o:
            return self.say("There is no effect to refresh")
        core.refresh(context.scene, o)
        return {"FINISHED"}


class EMBERFX_OT_follow(bpy.types.Operator):
    """Reads the product's movement again after its animation was changed"""
    bl_idname = "ember_fx.follow"
    bl_label = "Ember FX Follows the Product"
    bl_options = {"UNDO", "INTERNAL"}

    def execute(self, context):
        return {"FINISHED"} if core.follow() else {"CANCELLED"}


class EMBERFX_OT_floor(Base, bpy.types.Operator):
    """What the pieces land on besides the product"""
    bl_idname = "ember_fx.floor"
    bl_label = "Floor"
    effect: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    kind: bpy.props.IntProperty(min=0, max=2)

    def execute(self, context):
        o = self.target(context)
        if not o:
            return self.say("There is no effect to change")
        nodes.put(core.modifier(o), "floor", self.kind)
        nodes.tell(o)
        return {"FINISHED"}


class Side:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Polyember"


def slider(col, mod, key, text=None, **kw):
    owner, prop = nodes.where(mod, key)
    col.prop(owner, prop, text=key.title() if text is None else text, **kw)


class EMBERFX_PT_main(Side, bpy.types.Panel):
    bl_label = "Ember FX"
    bl_idname = "EMBERFX_PT_main"

    def draw(self, context):
        lay, c = self.layout, choice(context)
        if context.mode != "OBJECT":
            lay.label(text="Go to Object Mode to use Ember FX", icon="INFO")
            return
        found, now = shown(context)
        grid = lay.grid_flow(row_major=True, columns=2, even_columns=True, even_rows=True, align=True)
        grid.prop(c, "look", expand=True)
        lay.row(align=True).prop(c, "way", expand=True)
        objects, lead = core.picked(context)
        ready = bool(objects) or core.is_effect(context.view_layer.objects.active)
        row = lay.row()
        row.scale_y = 1.5
        row.enabled = ready
        row.operator("ember_fx.apply", icon="ADD" if found else "PLAY", text="Add to Product" if found and not any(e["ember_look"] == c.look and e["ember_way"] == c.way for e in found) else ("Fit Again" if found else "Apply"))
        if not ready:
            lay.label(text="Select your product first", icon="INFO")
        if not found or now is None:
            return
        box = lay.column(align=True)
        for e in found:
            r = box.row(align=True)
            r.operator("ember_fx.show", text=f"{looks.LOOKS[e['ember_look']]['label']}, {looks.WAYS[e['ember_way']][0]}", depress=e == now, icon=looks.LOOKS[e["ember_look"]]["icon"]).effect = e.name
            r.prop(e, "hide_viewport", text="", emboss=True)
            r.prop(e, "hide_render", text="", emboss=True)
            r.operator("ember_fx.remove", text="", icon="X").effect = e.name
        m, way = core.modifier(now), now["ember_way"]
        if any(o.name not in context.scene.objects for o in core.parts_of(now)):
            lay.label(text="Part of the product was deleted", icon="ERROR")
        if way == "TRAIL" and not now.get("ember_run"):
            lay.label(text="Animate the product first", icon="INFO")
        col = lay.column(align=True)
        for k in ("amount", "size", "speed", "spread"):
            slider(col, m, k)
        col = lay.column(align=True)
        slider(col, m, "start", "Start Frame")
        slider(col, m, "length", "Length (sec)")
        if way != "TRAIL":
            row = lay.row()
            slider(row, m, "loop", "Loop")
            if nodes.get(m, "loop"):
                row.label(text=f"every {max(1, round(nodes.get(m, 'length') * core.frame_rate(context.scene)))} frames")
        if now["ember_look"] == "SMOKE" and "ember_fx_tile" in context.scene and context.scene.render.engine.startswith("BLENDER_EEVEE"):
            lay.label(text="Finer smoke in Eevee", icon="INFO")
        keys = ("color1", "color2", "color3")[:1 if now["ember_look"] == "SMOKE" else 3]
        row = lay.split(factor=.3, align=True)
        row.label(text="Colors" if len(keys) > 1 else "Color")
        row = row.row(align=True)
        for k in keys:
            slider(row, m, k, "")


class EMBERFX_PT_more(Side, bpy.types.Panel):
    bl_label = "More"
    bl_parent_id = "EMBERFX_PT_main"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and shown(context)[1] is not None

    def draw(self, context):
        lay, now = self.layout, shown(context)[1]
        m, way, look = core.modifier(now), now["ember_way"], now["ember_look"]
        col = lay.column(align=True)
        slider(col, m, "seed")
        slider(col, m, "turb", "Turbulence")
        if look in looks.GLOWS:
            slider(col, m, "glow", "Brightness")
        if way == "LAND_ON":
            slider(col, m, "drop", "Drop Height")
        if way != "CIRCLE":
            col = lay.column(align=True)
            slider(col, m, "wind")
            slider(col, m, "wind_dir", "Direction")
            slider(lay, m, "avoid", "Avoid Product")
            if looks.LOOKS[look].get("settle"):
                slider(lay, m, "stay", "Stay After Landing")
        col = lay.column(align=True)
        col.label(text="Floor")
        row, kind = col.row(align=True), nodes.get(m, "floor")
        for n, t in enumerate(("None", "Flat", "Object")):
            o = row.operator("ember_fx.floor", text=t, depress=kind == n)
            o.kind, o.effect = n, now.name
        if kind == 1:
            slider(col, m, "floor_z", "Height")
        elif kind == 2:
            slider(col, m, "floor_ob", "")
        col = lay.column(align=True)
        if way != "CIRCLE" or nodes.get(m, "moving"):
            col.operator("ember_fx.refresh", icon="FILE_REFRESH").effect = now.name
        col.operator("ember_fx.reset", icon="LOOP_BACK").effect = now.name
        col.operator("ember_fx.remove_all", icon="TRASH")


class EMBERFX_PT_end(Side, bpy.types.Panel):
    bl_label = ""
    bl_parent_id = "EMBERFX_PT_main"
    bl_options = {"HIDE_HEADER"}

    def draw(self, context):
        self.layout.operator("wm.url_open", text="More add-ons", icon="URL").url = "https://polyember.com/?s=addon-ember_fx-site#addons"


CLASSES = (EMBERFX_PG_choice, EMBERFX_OT_apply, EMBERFX_OT_remove, EMBERFX_OT_remove_all, EMBERFX_OT_show, EMBERFX_OT_reset, EMBERFX_OT_refresh, EMBERFX_OT_follow, EMBERFX_OT_floor, EMBERFX_PT_main, EMBERFX_PT_more, EMBERFX_PT_end)
