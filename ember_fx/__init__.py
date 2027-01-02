# SPDX-License-Identifier: GPL-3.0-or-later
"""Ember FX: one-click particles for product shots."""
import bpy
from . import core, ui

HANDLERS = (("depsgraph_update_post", core.on_edit), ("load_post", core.on_load), ("save_pre", core.on_save), ("undo_pre", core.on_undo), ("redo_pre", core.on_undo), ("undo_post", core.on_undo), ("redo_post", core.on_undo))


def register():
    for c in ui.CLASSES:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.ember_fx = bpy.props.PointerProperty(type=ui.EMBERFX_PG_choice)
    for name, f in HANDLERS:
        getattr(bpy.app.handlers, name).append(f)


def unregister():
    for name, f in HANDLERS:
        h = getattr(bpy.app.handlers, name)
        if f in h:
            h.remove(f)
    if bpy.app.timers.is_registered(core._late):
        bpy.app.timers.unregister(core._late)
    core._wait["due"] = False
    del bpy.types.WindowManager.ember_fx
    for c in reversed(ui.CLASSES):
        bpy.utils.unregister_class(c)
