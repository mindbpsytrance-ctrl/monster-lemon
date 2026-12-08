"""Builds Monster Lemon (Acid Citron until v13), a monophonic Bitwig instrument (.bwdevice, Bitwig 6.1.7 Linux) loaded
through Patchbay: the voice (nitro/acid_voice.nitro.in, build_voice.py) and its drawn panel
(panel/art.py: the layout; v16: panel/print3d.py -> render3d.py (Blender) -> cells3d.py: the images).

Graph (mono, as Macro 24's legato voice and KickForge): note proxy -> the voice core (note_in,
then the parameters and switches, the Tap count) -> its 4x stream (two stereo ports: four sub-samples
per frame) and the accent's volume -> the post core (nitro/acid_post.nitro.in: the 4-band distortion,
the accent's gain, the ceiling, the decimator, Volume) -> x1 -> audio out. v12: two cores, the voice's
audio inputs being nearly all taken (30 at most). The TAP button: a trigger atom -> a counter core
(nitro/tap_counter.nitro) -> the voice (v13c: no LED on the button: Bitwig drew it as a stripe).
Panel (as Macro 24): the native knobs and button groups first, the opaque panel image over them
(images take no clicks), then one image per knob pointer position and per switch state, each
shown by a panel expression on its parameter's value.

usage: python3 -I build_device.py [--out PATH] [--json PATH] [--regen-art]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "panel"))
sys.path.append(str(HERE))

import devkit as bd  # noqa: E402  (the document helpers)
import art  # noqa: E402
import cells3d  # noqa: E402
import build_voice  # noqa: E402
from devkit import (D_LIN, D_LOG, D_PITCH_REL, U_DB, U_HZ, U_MS, U_PCT, U_ST_REL,  # noqa: E402
                          compiler_profiles, connection, decimal_atom, indexed_atom, iter_owned_objects,
                          knob, layout, nearest_conditions, nitro_port, obj, owned, panel, proxy_in,
                          proxy_out, settings, toggle_group, v)

UUID = "b7d3c0a2-6e41-4f58-9a1d-3c5e7f20a9b4"
NAME = "Monster Lemon"   # v13b (the user): was Acid Citron; same UUID
CREATOR = "Monster Lemon"
DESCRIPTION = ("Monophonic acid bass synthesizer: VCO, diode ladder filter, slide and accent, with "
               "the extended controls of Robin Whittle's Devil Fish modification")
KEYWORDS = "acid bass 303 devil fish diode ladder slide accent monophonic synth"
REVISION_TAG = "v17k-monster-lemon"

# (preset id, Nitro port, label, short, min, max, default, unit, decimals, origin, domain);
# the voice's audio inputs after note_in, in this order.
PARAMS = [
    ("TUNE", "tune", "Tuning", "Tune", -12.0, 12.0, 0.0, U_ST_REL, 2, 0, D_LIN),
    # v2: no log-domain parameters (the core got no values from them in Bitwig): 0..1, mapped in the core
    ("CUTOFF", "cutoff", "Cut Off", "Cutoff", 0.0, 1.0, 0.037, U_PCT, 0, 0, D_LIN),
    ("RES", "res", "Resonance", "Res", 0.0, 1.0, 0.37, U_PCT, 0, 0, D_LIN),
    ("ENV_MOD", "env_mod", "Env Mod", "EnvMod", 0.0, 1.0, 0.223, U_PCT, 0, 0, D_LIN),
    ("DECAY", "decay", "Decay", "Decay", 0.0, 1.0, 0.313, U_PCT, 0, 0, D_LIN),
    ("ACCENT", "accent", "Accent", "Accent", 0.0, 1.0, 0.587, U_PCT, 0, 0, D_LIN),
    ("OVERDRIVE", "overdrive", "Overdrive", "Drive", 0.0, 1.0, 0.333, U_PCT, 0, 0, D_LIN),
    ("NORM_DECAY", "norm_decay", "Normal Decay", "NrmDec", 0.0, 1.0, 1.0, U_PCT, 0, 0, D_LIN),
    ("ACC_DECAY", "acc_decay", "Accent Decay", "AccDec", 0.0, 1.0, 0.5, U_PCT, 0, 0, D_LIN),
    ("SOFT_ATTACK", "soft_attack", "Soft Attack", "Attack", 0.0, 1.0, 0.071, U_PCT, 0, 0, D_LIN),
    ("SLIDE", "slide", "Slide Time", "Slide", 0.0, 1.0, 0.5, U_PCT, 0, 0, D_LIN),
    ("TRACKING", "tracking", "Filter Tracking", "Track", 0.0, 1.0, 0.0, U_PCT, 0, 0, D_LIN),
    ("FILTER_FM", "filter_fm", "Filter FM", "FltFM", 0.0, 1.0, 0.0, U_PCT, 0, 0, D_LIN),
    ("ACC_ATTACK", "acc_attack", "Accent Attack", "AccAtt", 0.0, 1.0, 0.353, U_PCT, 0, 0, D_LIN),
    ("VEL_AMP", "vel_amp", "Velocity to Volume", "VelAmp", 0.0, 1.0, 0.5, U_PCT, 0, 0, D_LIN),
    ("BASS", "bass", "Bass", "Bass", 0.0, 1.0, 0.063, U_PCT, 0, 0, D_LIN),
    ("SUB", "sub", "Sub Osc", "Sub", 0.0, 1.0, 0.03, U_PCT, 0, 0, D_LIN),
    ("ACC_VOL", "acc_vol", "Accent Volume", "AccVol", 0.0, 1.0, 0.627, U_PCT, 0, 0, D_LIN),
    ("RELEASE", "release", "Release", "Rel", 0.0, 1.0, 0.137, U_PCT, 0, 0, D_LIN),
    ("ENV_ATTACK", "env_attack", "Env Attack", "EnvAtt", 0.0, 1.0, 0.083, U_PCT, 0, 0, D_LIN),
]
# v12: the post core's audio inputs after os01, os23, acc_g (nitro/acid_post_ports.nitro.inc), in this order
BAND_NAMES = [("LO", "lo", "Low"), ("LM", "lm", "Lo-Mid"), ("HM", "hm", "Hi-Mid"), ("HI", "hi", "High")]
POST_PARAMS = [
    ("DIST", "dist", "Dist Mix", "DstMix", 0.0, 1.0, 0.54, U_PCT, 0, 0, D_LIN),
    ("DIST_TONE", "dist_tone", "Dist Tone", "Tone", 0.0, 1.0, 0.683, U_PCT, 0, 0, D_LIN),
    *[(f"DRV_{b}", f"drv_{p}", f"{n} Drive", f"{n[:2]}Drv", 0.0, 1.0, d, U_PCT, 0, 0, D_LIN)
      for (b, p, n), d in zip(BAND_NAMES, (0.223, 0.6, 0.743, 0.8))],
    *[(f"LVL_{b}", f"lvl_{p}", f"{n} Level", f"{n[:2]}Lvl", 0.0, 1.0, lv, U_PCT, 0, 0, D_LIN)
      for (b, p, n), lv in zip(BAND_NAMES, (0.707, 0.567, 0.747, 0.873))],
    ("XO_1", "xo_1", "Crossover Low", "XoLow", 0.0, 1.0, 0.6, U_PCT, 0, 0, D_LIN),
    ("XO_2", "xo_2", "Crossover Mid", "XoMid", 0.0, 1.0, 0.427, U_PCT, 0, 0, D_LIN),
    ("XO_3", "xo_3", "Crossover High", "XoHigh", 0.0, 1.0, 0.713, U_PCT, 0, 0, D_LIN),
    ("VOLUME", "volume", "Volume", "Vol", -36.0, 12.0, 4.0, U_DB, 1, 0, D_LIN),
]
TYPE_ITEMS = ["Tube", "Drive", "Dist", "Grit", "Fuzz", "Metal", "Fold", "Crush"]
TYPE_TIP = ("{n} band's distortion. Tube: a triode's soft, warm bend. Drive: an overdrive pedal's soft "
            "clip. Dist: hard diodes, the distortion pedal type. Grit: an op-amp into its rails, nearly "
            "square and asymmetric. Fuzz: two biased stages, woolly and gated. Metal: very high gain, two "
            "hard stages. Fold: a wavefolder, the louder the more it folds back. Crush: fewer bits and "
            "a lower rate with Drive")
POST_SWITCHES = [(f"TYPE_{b}", f"type_{p}", f"{n} Type", TYPE_ITEMS, t, TYPE_TIP.format(n=n))
                 for (b, p, n), t in zip(BAND_NAMES, (4, 5, 5, 4))]
POST_TYPES = list(POST_SWITCHES)
# v13c: the output limiter (the post core's last value port)
LIMITER_SW = ("LIMITER", "limiter", "Limiter", ["Off", "On"], 1,
              "A brickwall limiter at the very end: peaks held under -1 dBFS (1.3 ms look-ahead), "
              "transparent below. Off: the raw output (it can go over 0 dB)")
POST_SWITCHES = POST_TYPES   # v13d: no Limiter switch (the user): the limiter is always on
# (preset id, Nitro port, label, items, default, tooltip): indexed atoms into i32 value ports
SWITCHES = [
    ("WAVE", "wave", "Waveform", ["Saw", "Square"], 1, "The oscillator's waveform"),
    ("SWEEP_SPEED", "sweep_speed", "Sweep Speed", ["Fast", "Normal", "Slow", "Off"], 2,
     "The accent sweep circuit's speed. Fast: the first accent strongest, the next ones less. "
     "Normal (the original's): with Resonance up, each accent in a row sweeps higher than the last. "
     "Slow: rises later but up to twice as high, and cools down over the next notes. "
     "Off: accents don't sweep the filter (still louder and shorter)"),
    ("HI_RES", "hi_res", "Hi Res", ["Off", "On"], 1,
     "Hi Res: 1.5x the resonance's feedback, the filter self-oscillates from about two "
     "thirds of Resonance, the bass kept. Accents still sweep"),
    ("MUFFLER", "muffler", "Muffler", ["Off", "Soft", "Hard"], 1,
     "Clips the VCA's output above its bass: a darker, buzzing, compressed sound, the bass passes "
     "(before the distortion and the accent's volume)"),
    ("ACCENT_LOCK", "accent_lock", "Accent In", ["Velocity", "Always"], 0,
     "Velocity: each note's accent follows its velocity (squared: soft notes hardly accented, 127 fully). "
     "Always: every note fully accented (the manual accent button held)"),
    ("SUB_OCT", "sub_oct", "Sub Octave", ["-1 Oct", "-2 Oct"], 0,
     "The sub-oscillator: one octave down (square) or two (a narrow 25 % pulse); locked to the oscillator"),
    ("FM_SRC", "fm_src", "FM Source", ["VCA", "Filter"], 0,
     "Filter FM's source: the VCA's output (the notes' own level) or the filter's output before the VCA "
     "(continuous, inverted: wilder)"),
]
TIPS = {
    "TUNE": "Oscillator tuning in semitones (the filter doesn't follow it)",
    "CUTOFF": "Filter cutoff, 200 Hz .. 5 kHz: where it sings with Env Mod at 0 (28 %: 500 Hz)",
    "RES": "Filter resonance. With Sweep Speed Normal or Slow it also sends the accent through "
           "the sweep circuit's lag (the 'wow')",
    "ENV_MOD": "How far the main envelope sweeps the filter: from none to three times the original's",
    "DECAY": "Volume envelope: first half, the decay from 16 ms to 3 s; second half, the long "
             "decay with a sustain level from silence to full (held notes last)",
    "ACCENT": "Accent strength on the filter: how far accented notes sweep it (their loudness: Acc Volume). "
              "How accented a note is: its velocity",
    "OVERDRIVE": "Drive: at 0 the original's level; up, the filter is driven harder (up to 3x) and a "
                 "tube-like stage after it saturates (soft, asymmetric: warm low harmonics, up to 30x)",
    "NORM_DECAY": "Main (filter) envelope decay on normal notes, 30 ms .. 3 s (50 %: 300 ms)",
    "ACC_DECAY": "Main envelope decay on accented notes, 30 ms .. 3 s (41 %: 200 ms, the original's); a softer accent is between the two decays",
    "SOFT_ATTACK": "Attack of normal notes, 0.3 ms .. 300 ms (33 %: 3 ms, the original's); accented notes are faster, down to 1 ms",
    "SLIDE": "Slide time, 20 ms .. 1.5 s (60 ms by default, the original's): a note played while "
             "another is still held glides to its pitch, no new attack. Notes must overlap",
    "TRACKING": "Filter tracking: from none to over-tracking (2.7 kHz per octave, from C2)",
    "FILTER_FM": "The VCA's output modulates the filter's frequency: edgy, then chaotic; "
                 "stronger on accents",
    "ACC_ATTACK": "Attack of the accent, 1 .. 200 ms: accents swell in (filter and volume) from each "
                  "note's start, then fall with the envelope. With Sweep Speed Normal or Slow and Resonance up, "
                  "the sweep circuit adds its own lag",
    "VEL_AMP": "How much the velocity sets the level (the VCA): 0 every note equally loud, 50 % a soft note (velocity 45) about 5 dB down, 100 % about 9 dB. Accents lift on top",
    "BASS": "Sub before the filter: 0 the original's input coupling (60 % of the sub cut, mids forward), "
            "100 % all of it",
    "SUB": "Sub-oscillator level (0: off), mixed into the filter with the oscillator",
    "ACC_VOL": "How much louder accented notes are (Accent sets their filter sweep): a clean gain after "
               "the distortion, accents don't push it harder",
    "RELEASE": "The note's end after the key is released, 3.5 ms .. 3.5 s (30 %: 28 ms, the Devil Fish's)",
    "ENV_ATTACK": "Attack of the filter envelope, 0 .. 300 ms: a swell instead of the instant snap",
    "DIST": "The 4-band distortion's mix: 0 off (the dry synth), 100 % the bands only. An auto-gain keeps the loudness of the dry synth whatever the mix and drives (the filter's own level changes stay)",
    "DIST_TONE": "Distortion tone: dark .. flat (50 %) .. bright",
    **{f"DRV_{b}": f"{n} band's drive, 1 .. 100x (Crush: fewer bits, lower rate); its level is kept"
       for b, _, n in BAND_NAMES},
    **{f"LVL_{b}": f"{n} band's level: 0 muted, 71 % unity, 100 % +6 dB" for b, _, n in BAND_NAMES},
    "XO_1": "Crossover between Low and Lo-Mid, 40 .. 400 Hz (57 %: 150 Hz)",
    "XO_2": "Crossover between Lo-Mid and Hi-Mid, 200 Hz .. 2 kHz (60 %: 800 Hz)",
    "XO_3": "Crossover between Hi-Mid and High, 1 .. 10 kHz (54 %: 3.5 kHz)",
    "TAP": "Tap Accent: the next note is fully accented (a tap up to 25 ms late accents the note just "
           "started). Map it to a pad or a key",
    "TAP_SLIDE": "Tap Slide: the next note slides from the last one's pitch (Slide Time), no new filter "
                 "envelope, as if the notes were tied. Map it to a pad or a key",
    "VOLUME": "Output level",
}
NOTE_EVENT = "NoteEvent"


def image(name, cell, svg_dir):
    svg = (svg_dir / f"{name}.svg").read_text(encoding="utf-8")
    x, y, w, h = cell
    assert f'width="{w * 4.0:.2f}" height="{h * 4.0:.2f}"' in svg, name
    return obj(1719, "image_panel_item", {
        "layout_settings#6226": layout(x, y, w, h), "is_visible#6309": v("Bool", True),
        "svg_data#6259": v("String", svg), "horizontal_alignment#6400": v("Byte", 1),
        "vertical_alignment#6401": v("Byte", 1), "scale#6767": v("Double", 1.0),
        "opacity#6768": v("Double", 1.0),
    })


def button_group(binding, tooltip, x, y, w, h, vertical=False):
    item = toggle_group(binding, tooltip, x, y, w, h)
    item["fields"]["is_horizontal#6255"] = v("Bool", not vertical)
    return item



def flip_group_cells(cell, pivot_x, n, target, W, band=3):
    """v17h (the user: the zone sat above the lever, on its name): Bitwig keeps a button group's buttons
    at their own height at the top of the item, so one tall group only answered near the top. Now a stack
    of thin side-by-side groups (`band` units each) covers the whole switch cell; columns as wide as the
    cell (narrower only if the panel's edge needs it), the target one centred on the lever."""
    x, y, w, h = cell
    for col in range(w, 3, -1):
        left = int(round(pivot_x - col / 2)) - target * col
        if 0 <= left and left + n * col <= W:
            break
    else:
        raise ValueError(cell)
    return [(left, yy, n * col, min(band, y + h - yy)) for yy in range(y, y + h, band)]

def metadata(revision):
    fields = {
        "application_version_name": v("String", bd.VERSION), "branch": v("String", ""),
        "comment": v("String", ""), "creator": v("String", CREATOR),
        "device_category": v("String", "Synth"), "device_creator": v("String", CREATOR),
        "device_description": v("String", DESCRIPTION), "device_id": v("String", UUID),
        "device_name": v("String", NAME), "device_type": v("String", "note_to_audio"),
        "device_uuid": v("Uuid", UUID), "has_audio_input": v("Bool", False),
        "has_audio_output": v("Bool", True), "has_note_input": v("Bool", True),
        "has_note_output": v("Bool", False), "preset_name": v("String", NAME),
        "revision_id": v("String", revision), "revision_no": v("Int32", 1),
        "suggest_for_audio_input": v("Bool", False), "suggest_for_note_input": v("Bool", True),
        "tags": v("String", KEYWORDS), "type": v("String", "application/bitwig-device"),
    }
    return {**obj(4, "meta", fields), "wide_names": [False] * len(fields)}


def counter_port(name, index, channels, kind, *, output=False, event=""):
    """A port info without NoteEvent's size (a void event: Brume's tap counter)."""
    item = nitro_port(name, index, channels, kind, output=output)
    item["fields"]["event_type#8566"] = v("String", event)
    return item


def popup(binding, tooltip, x, y, w, h):
    return obj(1714, "popup_chooser_panel_item", {
        "layout_settings#6226": layout(x, y, w, h), "is_visible#6309": v("Bool", True),
        "is_enabled#6310": v("Bool", True), "tooltip_text#6867": v("String", tooltip),
        "data_model#6220": binding, "attribute_id#11012": v("Int16", 457),
        "label_style#6262": v("Byte", 0), "style#6266": v("Byte", 7), "color#7528": v("Int16", 6),
    })


def trigger(binding, tooltip, x, y, w, h):
    return obj(1880, "trigger_panel_item", {
        "layout_settings#6226": layout(x, y, w, h), "is_visible#6309": v("Bool", True),
        "is_enabled#6310": v("Bool", True), "tooltip_text#6867": v("String", tooltip),
        "data_model#6220": binding, "title#6241": v("String", ""), "style#6694": v("Int32", 0),
    })


def led(binding, tooltip, x, y, w, h):
    return obj(1723, "led_panel_item", {
        "layout_settings#6226": layout(x, y, w, h), "is_visible#6309": v("Bool", True),
        "is_enabled#6310": v("Bool", True), "tooltip_text#6867": v("String", tooltip),
        "data_model#6220": binding, "color#10432": v("Int16", 0),
    })


def document(voice_binary, post_binary, tap_binary):
    bindings = []

    def ref(target):
        wrapper = v("ObjectRef", 0)
        bindings.append((wrapper, target))
        return wrapper

    def wire(target, port=0):
        entry = connection(port=port)
        entry["Object"]["fields"]["source_component#248"] = ref(target)
        return entry

    audio_proxy = proxy_in(note=False)
    note_proxy = proxy_in(note=True)
    atoms = {p[0]: decimal_atom(p[0], *p[2:]) for p in PARAMS + POST_PARAMS}
    switches = {sw[0]: indexed_atom(sw[0], sw[2], sw[3], sw[4]) for sw in SWITCHES + POST_SWITCHES}

    def core(binary, connections, inputs, outputs):
        return obj(1721, "nitro_atom", {
            "settings#6194": settings(connections),
            "channel_count#607": v("Byte", 0), "oversampling#608": v("Byte", 0),
            "fft_order#6567": v("Byte", 0), "code_storage#10421": v("ByteArray", [0, *binary]),
            "is_code_storage_binary_ast#14616": v("Bool", True),
            "use_code_path#11360": v("Bool", False), "code_path#11357": v("String", ""),
            "nitro_inputs#15756": v("ObjectList", owned(*inputs)),
            "nitro_outputs#15757": v("ObjectList", owned(*outputs)),
        })

    # the TAP buttons (as Brume's): trigger atoms counted by small cores, their flashes to LEDs
    taps, counters, leds = {}, {}, {}
    for key, pid, name in (("TAP", "TAP", "Tap Accent"), ("TAP_SLIDE", "TAP_SLIDE", "Tap Slide")):
        taps[key] = obj(239, "trigger_atom", {
            "settings#6194": settings(), "channel_count#607": v("Byte", 0), "oversampling#608": v("Byte", 0),
            "preset_identifier#701": v("String", pid), "name#374": v("String", name),
            "short_name#821": v("String", name),
        })
        counters[key] = core(tap_binary, [wire(taps[key])],
                             [counter_port("tap", 0, 1, 2, event="void")],
                             [counter_port("tap_count", 0, 1, 3, output=True),
                              counter_port("flash", 1, 1, 1, output=True)])
        # v13d (the user: a LED on the Tap buttons after all): the flash -> a value LED, 3 x 3 as Polarity's
        # (v12's 2 x 2 one showed in Bitwig as a stripe)
        leds[key] = obj(189, "value_led_atom", {
            "settings#6194": settings([wire(counters[key], 1)]), "channel_count#607": v("Byte", 0),
        })

    inputs = [nitro_port("note_in", 0, 1, 2, event=NOTE_EVENT)]
    inputs += [nitro_port(p[1], 1 + i, 1, 1) for i, p in enumerate(PARAMS)]
    inputs += [nitro_port(sw[1], 1 + len(PARAMS) + i, 1, 3) for i, sw in enumerate(SWITCHES)]
    inputs += [nitro_port("tap", 1 + len(PARAMS) + len(SWITCHES), 1, 3),
               nitro_port("tap_slide", 2 + len(PARAMS) + len(SWITCHES), 1, 3)]
    voice = core(voice_binary,
                 [wire(note_proxy)] + [wire(atoms[p[0]]) for p in PARAMS]
                 + [wire(switches[sw[0]]) for sw in SWITCHES] + [wire(counters["TAP"], 0), wire(counters["TAP_SLIDE"], 0)],
                 inputs,
                 [nitro_port("os01", 0, 2, 1, output=True), nitro_port("os23", 1, 2, 1, output=True),
                  nitro_port("acc_g", 2, 1, 1, output=True)])
    post_inputs = [nitro_port("os01", 0, 2, 1), nitro_port("os23", 1, 2, 1), nitro_port("acc_g", 2, 1, 1)]
    post_inputs += [nitro_port(p[1], 3 + i, 1, 1) for i, p in enumerate(POST_PARAMS)]
    post_inputs += [nitro_port(sw[1], 3 + len(POST_PARAMS) + i, 1, 3) for i, sw in enumerate(POST_SWITCHES)]
    post = core(post_binary,
                [wire(voice, 0), wire(voice, 1), wire(voice, 2)] + [wire(atoms[p[0]]) for p in POST_PARAMS]
                + [wire(switches[sw[0]]) for sw in POST_SWITCHES],
                post_inputs, [nitro_port("out_lr", 0, 2, 1, output=True)])
    gain = obj(303, "constant_multiply_atom", {
        "settings#6194": settings([wire(post)]),
        "channel_count#607": v("Byte", 0), "oversampling#608": v("Byte", 0),
        "constant_value#750": v("Double", 1.0),
    })
    output_proxy = proxy_out([wire(gain)])

    # ---- the panel
    cells = json.loads((art.OUT / "cells.json").read_text())
    items, expressions = [], []

    def visible_if(item, condition):
        expressions.append(obj(1728, "panel_expression", {
            "expression#6274": v("String", condition), "attribute_id#6316": v("Int16", 6309),
            "panel_item#6275": ref(item),
        }))

    by_id = {p[0]: p for p in PARAMS + POST_PARAMS}
    assert set(art.KNOBS) == set(by_id), set(art.KNOBS) ^ set(by_id)
    DRAWN = SWITCHES
    assert set(art.SWITCHES) == {sw[0] for sw in DRAWN}, set(art.SWITCHES) ^ {sw[0] for sw in DRAWN}
    assert set(art.TYPES) == {sw[0] for sw in POST_TYPES}
    assert [n.lower() for n in art.TYPE_NAMES] == [n.lower() for n in TYPE_ITEMS]
    # v17f (the user: hard to click): each toggle has one native group per state, shown while the
    # switch is in it and shifted so the row under the lever is the next state: a click anywhere on the
    # lever flips it (3 positions cycle). The groups come first: the knobs and taps after them win where a
    # shifted group runs over them, and the switches go left to right (a group running right onto its
    # neighbour, HI_RES onto FM_SRC, lies under it).
    pivots = {k: g["pivot"][0] for k, g in json.loads((art.HERE / "render3d" / "layout.json").read_text())["switches"].items()}
    for sw in sorted(DRAWN, key=lambda sw: art.switch_cell(sw[0])[0]):
        assert len(sw[3]) == len(art.SWITCHES[sw[0]][5]), sw[0]
        if sw[0] in art.ROTARY:
            continue
        n = len(sw[3])
        for s in range(n):
            for gcell in flip_group_cells(art.switch_cell(sw[0]), pivots[sw[0]], n, (s + 1) % n, art.W):
                group = button_group(ref(switches[sw[0]]), sw[5], *gcell)
                items.append(group)
                visible_if(group, f"{sw[0]} == {s}")
    for key in art.KNOBS:
        items.append(knob(ref(atoms[key]), "", TIPS[key], *art.knob_cell(key)))
    for sw in DRAWN:
        if sw[0] in art.ROTARY:     # v17c (the user: turn it, no list): a native knob on the indexed atom
            x, y, w, h = art.switch_cell(sw[0])      # (attribute 255, as Polarity's SHARD), over the dial
            item = knob(ref(switches[sw[0]]), "", sw[5], x, y + (h - w) // 2, w, w)
            item["fields"]["attribute_id#11012"] = v("Int16", 255)
            item["fields"]["show_value_popup#10569"] = v("Bool", False)   # v17f: its popup drew a grid
            items.append(item)
    for sw in POST_TYPES:   # v12: the type menus, under their drawn windows
        items.append(popup(ref(switches[sw[0]]), sw[5], *art.TYPES[sw[0]]))
    for key in art.TAPS:
        items.append(trigger(ref(taps[key]), TIPS[key], *art.TAPS[key][:4]))
    items.append(image("bg", cells["bg"], art.OUT))
    # v16c (the user): the smiley goes from kind to mad as the sound gets aggressive: its stage from the
    # sum of a few knobs' values (print3d.EMBLEM_SCORE, edges in layout.json)
    em = json.loads((art.HERE / "render3d" / "layout.json").read_text())["emblem"]
    score = " + ".join(em["score"])
    edges = em["edges"]
    for j in range(em["stages"]):
        parts = ([f"{score} > {edges[j - 1]:.4f}"] if j else []) + ([f"{score} < {edges[j]:.4f}"] if j < len(edges) else [])
        item = image(f"emb_{j}", cells[f"emb_{j}"], art.OUT)
        items.append(item)
        visible_if(item, " && ".join(parts))
    for key in art.KNOBS:
        for k, condition in enumerate(nearest_conditions(by_id[key], art.POINTERS)):
            item = image(f"ptr_{key}_{k}", cells[f"ptr_{key}_{k}"], art.OUT)
            items.append(item)
            visible_if(item, condition)
    for sw in DRAWN:
        for s in range(len(sw[3])):
            item = image(f"sw_{sw[0]}_{s}", cells[f"sw_{sw[0]}_{s}"], art.OUT)
            items.append(item)
            visible_if(item, f"{sw[0]} == {s}")
    for sw in POST_TYPES:
        for t in range(len(TYPE_ITEMS)):
            item = image(f"type_{sw[0]}_{t}", cells[f"type_{sw[0]}_{t}"], art.OUT)
            items.append(item)
            visible_if(item, f"{sw[0]} == {t}")
    for key in art.TAPS:   # v13d: the native LED, over the art (drawn last)
        items.append(led(ref(leds[key]), TIPS[key], *art.tap_led_cell(key)))
    main = panel("Main", items, art.W, art.H, expressions)

    body = obj(151, "device_contents", {
        "proxy_in_ports#177": v("ObjectList", owned(audio_proxy, note_proxy)),
        "child_components#173": v("ObjectList", owned(*atoms.values(), *switches.values(), *taps.values(),
                                                       *counters.values(), *leds.values(), voice, post, gain)),
        "panels#6213": v("ObjectList", owned(main)),
        "proxy_out_ports#178": v("ObjectList", owned(output_proxy)),
        "device_UUID#385": v("Uuid", UUID), "device_name#386": v("String", NAME),
        "description#2057": v("String", DESCRIPTION), "creator#387": v("String", CREATOR),
        "category#390": v("String", "Synth"),
        "suggest_for_note_input#4846": v("Bool", True), "suggest_for_audio_input#4847": v("Bool", False),
        "settings#6194": v("NullObject"), "fft_order#6566": v("Byte", 0),
        "analysis_fft_order#11047": v("Byte", 11), "analysis_fft_fall_speed#11110": v("Byte", 1),
        "device_revision#13647": v("Byte", 1), "sleep_level_threshold#1977": v("Double", -96.0),
        "sleep_level_timeout#1978": v("Double", 0.55), "prevent_sleep#14608": v("Bool", False),
        "comment#388": v("String", ""), "keywords#389": v("String", KEYWORDS),
        "device_type#391": v("Byte", 2), "has_been_modified#392": v("Bool", True),
        "color_tint#13354": v("Color", [0.0, 0.0, 0.0, 0.0]),
        "header_area_panel#6417": v("NullObject"), "maximized_panel#7549": v("NullObject"),
        "synth_display_panel#10713": v("NullObject"), "synth_overview_panel#10727": v("NullObject"),
        "mixer_eq_panel#10992": v("NullObject"), "is_allowed_to_show_maximized_panel#10663": v("Bool", True),
    })

    ids = {id(item): index for index, item in enumerate(iter_owned_objects(body), 1)}
    for wrapper, target in bindings:
        wrapper["value"] = ids[id(target)]
    bd.check_backward_refs(body)

    revision = hashlib.sha1(f"{UUID}/{REVISION_TAG}".encode()).hexdigest()
    return {
        "header": {"format_version": 3, "serialization_format": 2, "document_version": 207,
                   "object_offset": 0, "resources_offset": 0, "flags": 0},
        "metadata": metadata(revision), "body": body,
        "meta_nonce": "0" * 32, "body_nonce": "0" * 32,
    }


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--out", type=Path, default=HERE / "build" / f"{NAME}.bwdevice")
    cli.add_argument("--json", type=Path, help="also write the document JSON here")
    cli.add_argument("--regen-art", action="store_true",
                     help="rebuild panel/out from the Blender renders (panel/render3d/frames, not in the repository: "
                          "see the README) before building; by default the shipped panel/out is used")
    args = cli.parse_args()
    out = args.out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    defaults = {}
    for p in PARAMS + POST_PARAMS:
        conds = nearest_conditions(p, art.POINTERS)
        defaults[p[0]] = next(k for k, c in enumerate(conds) if all(_holds(t, p) for t in c.split(" && ")))
    for sw in SWITCHES + POST_SWITCHES:
        defaults[sw[0]] = sw[4]
    if args.regen_art:
        cells3d.main()   # the Blender renders (render3d.py --what preview,cells --scale 16 first)
    voice_src = build_voice.build(HERE / "build" / "dev_voice.nitro", "device")
    post_src = build_voice.build(HERE / "build" / "dev_post.nitro", "device", HERE / "nitro" / "acid_post.nitro.in")
    with TemporaryDirectory(dir=out.parent) as tmp:
        tmp = Path(tmp)
        bins = []
        for name, src in (("voice", voice_src), ("post", post_src), ("tap", HERE / "nitro" / "tap_counter.nitro")):
            binary = tmp / f"{name}.nitrobin"
            compiler_profiles.compile_source(src, binary, bd.INPUTS)
            bins.append(binary.read_bytes())
        doc = document(*bins)
        source = tmp / "device.json"
        source.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        if args.json:
            args.json.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        candidate = tmp / out.name
        result = subprocess.run([str(bd.CODEC), "from-json", str(source), str(candidate)],
                                capture_output=True, text=True, timeout=300)
        if result.returncode:
            raise SystemExit(f"codec failed: {result.stderr or result.stdout}")
        candidate.replace(out)
    print(f"{hashlib.sha256(out.read_bytes()).hexdigest()}  {out}")
    return 0


def _holds(term, p):
    """Whether the parameter's default satisfies one 'PID [+ shift] > / < number' term."""
    parts = term.split()
    value = p[6] + (float(parts[2]) if parts[1] == "+" else 0.0)
    op, bound = parts[-2], float(parts[-1])
    return value > bound if op == ">" else value < bound


if __name__ == "__main__":
    raise SystemExit(main())
