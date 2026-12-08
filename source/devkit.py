"""Helpers for building Bitwig device documents (.bwdevice) with Nitro cores: document objects, atoms,
panel items, the compiler and codec paths. Used by build_device.py.

The Bitwig document format is read through the bitwig-devices-blueprint project (compiler_profiles,
document_graph, panel_helpers) and its document codec; BLUEPRINT (default ~/Patchbay/bitwig-devices-blueprint, or
the MONSTER_LEMON_BLUEPRINT environment variable) is where it is checked out and built.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

BLUEPRINT = Path(os.environ.get("MONSTER_LEMON_BLUEPRINT", Path.home() / "Patchbay" / "bitwig-devices-blueprint"))
sys.path[:0] = [str(BLUEPRINT), str(BLUEPRINT / "scripts"), str(BLUEPRINT / "tools/nitro_ast/src")]

import compiler_profiles  # noqa: E402,F401
from devices.common.document_graph import iter_owned_objects  # noqa: E402,F401
from devices.common.panel_helpers import connection, grid_layout, obj, value as v  # noqa: E402,F401

INPUTS = BLUEPRINT / "local/host-tools/linux-x86_64-bitwig-6.1.7/compiler-inputs.json"
CODEC = BLUEPRINT / "tools/document_codec/target/release/bwmodule-parser"
VERSION = "6.1.7"

# Bitwig's serialized units and domains (as KickForge's build).
U_NONE, U_PCT, U_DB, U_S, U_HZ, U_ST, U_BEATS, U_CENTS, U_ST_REL, U_DEG, U_MS = 0, 1, 2, 3, 4, 5, 8, 9, 10, 15, 18
D_LIN, D_DB, D_PITCH, D_PITCH_REL, D_LOG = 0, 1, 2, 6, 7


KNOB_W, KNOB_H = 12, 12


def owned(*objects):
    return [{"Object": item} for item in objects]


def settings(connections=(), poly=False):
    desktop = obj(17, "desktop_settings", {
        "x#17": v("Int16", 0), "y#18": v("Int16", 0), "color#19": v("Color", [0.5, 0.5, 0.5, 1.0]),
    })
    return v("Object", obj(236, "component_settings", {
        "desktop_settings#612": v("Object", desktop),
        "inport_connections#614": v("ObjectList", list(connections)),
        "is_polyphonic#615": v("Bool", poly),
    }))


def proxy_in(*, note):
    fields = {
        "name#498": v("String", ""), "description#4741": v("String", ""),
        "decorated_name#499": v("String", " Note out" if note else " Audio out (PARENT)"),
        "is_inport#500": v("Bool", False), "is_optional#1384": v("Bool", False),
        "exclude_from_graph#7174": v("Bool", False),
    }
    if note:
        fields["oversampling#13326"] = v("Byte", 0)
        port = obj(61, "note_port", fields)
    else:
        fields.update({"channel_count#372": v("Byte", 3), "oversampling#13324": v("Byte", 0)})
        port = obj(242, "audio_port", fields)
    return obj(154, "proxy_in_port_component", {"settings#6194": settings(), "port#301": v("Object", port)})


def proxy_out(connections):
    port = obj(242, "audio_port", {
        "name#498": v("String", ""), "description#4741": v("String", ""),
        "decorated_name#499": v("String", " Audio in (PARENT)"), "is_inport#500": v("Bool", True),
        "is_optional#1384": v("Bool", False), "exclude_from_graph#7174": v("Bool", False),
        "channel_count#372": v("Byte", 3), "oversampling#13324": v("Byte", 0),
    })
    return obj(50, "proxy_out_port_component", {"settings#6194": settings(connections), "port#301": v("Object", port)})


def decimal_atom(pid, label, short, lo, hi, default, unit, decimals, origin, domain=D_LIN):
    value_type = obj(123, "decimal_value_type", {
        "min#292": v("Double", lo), "max#293": v("Double", hi),
        "default_value#891": v("Double", default), "domain#294": v("Byte", domain),
        "engine_domain#295": v("Byte", domain if domain in (D_LIN, D_PITCH_REL) else D_LIN),
        "value_origin#3014": v("Byte", origin),
        "pixel_step_size#1988": v("Double", -1.0), "unit#296": v("Byte", unit),
        "parameter_smoothing#4433": v("Bool", True), "allow_automation_curves#4434": v("Bool", True),
        "#297": v("Byte", decimals),
    })
    return obj(289, "decimal_value_atom", {
        "settings#6194": settings(), "channel_count#607": v("Byte", 0), "oversampling#608": v("Byte", 0),
        "name#374": v("String", label), "short_name#821": v("String", short),
        "preset_identifier#701": v("String", pid), "modulations_to_ignore#3826": v("String", ""),
        "value_type#702": v("Object", value_type), "value#712": v("Double", default),
        "allow_automation#7489": v("Bool", True), "allow_modulation#7490": v("Bool", True),
    })


def indexed_atom(pid, label, items, default):
    entries = [obj(258, "indexed_value_item", {
        "id#650": v("Byte", i), "name#651": v("String", name), "icon#9823": v("String", ""),
        "description#9824": v("String", ""), "deprecated#10795": v("Bool", False),
    }) for i, name in enumerate(items)]
    value_type = obj(155, "indexed_value_type", {
        "items#393": v("ObjectList", owned(*entries)), "default_value#6958": v("Byte", default),
        "is_periodic#16667": v("Bool", False),
    })
    return obj(180, "indexed_value_atom", {
        "settings#6194": settings(), "channel_count#607": v("Byte", 0), "oversampling#608": v("Byte", 0),
        "preset_identifier#701": v("String", pid), "name#374": v("String", label),
        "short_name#821": v("String", label), "should_inherit_name#10561": v("Bool", False),
        "modulations_to_ignore#3826": v("String", ""), "value_type#702": v("Object", value_type),
        "allow_automation#7489": v("Bool", True), "allow_modulation#7490": v("Bool", True),
        "value#457": v("Byte", default),
    })


def toggle_group(binding, tooltip, x, y, w, h):
    return obj(1712, "button_group_chooser_panel_item", {
        "layout_settings#6226": layout(x, y, w, h), "is_visible#6309": v("Bool", True),
        "is_enabled#6310": v("Bool", True), "tooltip_text#6867": v("String", tooltip),
        "help_id#10543": v("String", ""), "help_location#10546": v("Byte", 0),
        "data_model#6220": binding, "attribute_id#11012": v("Int16", 457),
        "is_horizontal#6255": v("Bool", True), "break_count#6256": v("Byte", 0),
        "label_style#6257": v("Byte", 0), "button_style#7548": v("Byte", 0), "color#10143": v("Int16", 0),
    })


def nitro_port(name, index, channels, kind, *, output=False, event=""):
    return obj(2428, "nitro_port_info", {
        "name#8557": v("String", name), "desc#8558": v("String", ""),
        "channel_count#8559": v("Byte", channels), "index#8560": v("Byte", index),
        "kind#8561": v("Byte", kind), "is_input#8562": v("Bool", not output),
        "is_double_precision#10071": v("Bool", False), "is_compressed_mask#8563": v("Int32", 16777215),
        "is_compressable#8564": v("Bool", False), "event_size#8565": v("Byte", 44 if event else 0),
        "event_type#8566": v("String", event),
    })


def layout(x, y, w, h):
    return v("Object", grid_layout(x, y, w, h))


def knob(binding, title, tooltip, x, y, w=KNOB_W, h=KNOB_H):
    return obj(1687, "knob_panel_item", {
        "layout_settings#6226": layout(x, y, w, h), "is_visible#6309": v("Bool", True),
        "is_enabled#6310": v("Bool", True), "tooltip_text#6867": v("String", tooltip),
        "data_model#6220": binding, "title#6241": v("String", title), "knob_size#6223": v("Byte", 1),
        "show_value_popup#10569": v("Bool", True), "attribute_id#11012": v("Int16", 712),
        "knob_style#7055": v("Byte", 3), "label_color#7056": v("Int16", 6), "pie_color#7057": v("Byte", 0),
        "help_id#10543": v("String", ""),
    })


def grid(items):
    return obj(1681, "grid_panel_item", {
        "layout_settings#6226": v("NullObject"), "items#6221": v("ObjectList", owned(*items)),
        "border_style#6228": v("Byte", 0), "title#6242": v("String", ""),
        "show_title#6243": v("Bool", False), "title_color#6522": v("Byte", 6), "brightness#6245": v("Byte", 0),
    })


def panel(name, items, width, height, expressions=()):
    return obj(1680, "panel", {
        "name#6211": v("String", name), "root_item#6212": v("Object", grid(items)),
        "width#6232": v("Int16", width), "height#6233": v("Byte", height),
        "expressions#6277": v("ObjectList", owned(*expressions)),
    })


def num(x):
    """A number for a panel expression, never in exponent form (Bitwig refuses the minus sign)."""
    text = f"{x:.9g}"
    if "e" in text:
        text = f"{x:.12f}".rstrip("0").rstrip(".")
    assert not text.startswith("-"), x
    return text


def nearest_conditions(param, m):
    """For each of m positions evenly over the knob's travel (log travel for D_LOG), the panel
    expression true while the value is nearest to it. Bitwig refuses negative numbers in
    expressions: a range below zero is shifted (PID + 24 > ...)."""
    pid, lo, hi, domain = param[0], param[4], param[5], param[10]
    shift = -lo if lo < 0 else 0.0
    term = f"{pid} + {num(shift)}" if shift else pid

    def value(f):
        if domain == D_LOG:
            return math.exp(math.log(lo) + (math.log(hi) - math.log(lo)) * f)
        return lo + (hi - lo) * f

    # nudged off round numbers: a value exactly on an edge would show no pointer
    edges = [value((k + 0.5) / (m - 1) + 3.1415926e-6) + shift for k in range(m - 1)]
    out = []
    for k in range(m):
        parts = ([f"{term} > {num(edges[k - 1])}"] if k else []) + ([f"{term} < {num(edges[k])}"] if k < m - 1 else [])
        out.append(" && ".join(parts))
    return out


def check_backward_refs(root):
    """Bitwig resolves references while reading (depth-first, fields in order): a reference
    may only name an object already started."""
    started = 0

    def walk(item):
        nonlocal started
        started += 1
        for key, entry in item.get("fields", {}).items():
            kind, val = entry.get("type"), entry.get("value")
            if kind == "ObjectRef" and val > started:
                raise SystemExit(f"forward ObjectRef {val} in {item.get('class_name')}.{key}")
            if kind == "Object" and isinstance(val, dict):
                walk(val)
            elif kind == "ObjectList":
                for element in val:
                    if isinstance(element.get("Object"), dict):
                        walk(element["Object"])

    walk(root)
