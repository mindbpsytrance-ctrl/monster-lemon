# Monster Lemon

A monophonic acid bass synthesizer for Bitwig Studio, built as a native Nitro device. A saw or square oscillator goes through a diode-ladder filter with slide and accent, in the manner of the classic acid bass machines, with the extra controls of the well-known "Devil Fish" modification (separate normal and accent decays, accent attack, filter FM, sweep speed, muffler, and more). A four-band distortion and a limiter finish the sound. All the DSP is original code, written after published analyses of the circuits.

![Monster Lemon's panel](media/panel.png)

*Français plus bas.*

## Features

- **Voice**: saw or square oscillator (the square has a single hard edge and about 47 % duty, as on the hardware it is modelled on), tuning, a sub-oscillator at -1 or -2 octaves, and a **Bass** control for the low end before the filter.
- **Filter**: a diode-ladder low-pass with Cut Off (200 Hz to 5 kHz), Resonance, Env Mod (0 to three times the original's reach), Filter Tracking, **Filter FM** (source: VCA or filter), and **Hi Res** for self-oscillation. Overdrive drives the filter and a tube-like stage after it.
- **Envelopes**: the main envelope's Normal Decay and Accent Decay (30 ms to 3 s each), the volume envelope's Decay (with a sustain part for held notes), Soft Attack, Env Attack, Release.
- **Slide**: overlapping notes glide, with no new attack. Slide Time from 20 ms to 1.5 s.
- **Accent**: strength on the filter (Accent), its own volume (Acc Vol), Acc Attack, and Sweep Speed (Fast, Normal, Slow, Off). The accent follows the note velocity, or is **Always** on. Two **TAP** buttons accent or slide the next note from the panel.
- **Muffler** (Off, Soft, Hard) and **Velocity** to volume.
- **4-band distortion**: three crossovers, and per band a Type (Tube, Drive, Dist, Grit, Fuzz, Metal, Fold, Crush), Drive and Level; Mix and Tone. The levels are matched so changing a type or drive does not jump in loudness.
- **Output**: Volume (-36 to +12 dB) and an always-on brickwall limiter at -1 dBFS.
- Parameter changes are smoothed, so turning a knob does not click.
- Mono: one voice, legato. It is a bass instrument, not a polysynth.

## Requirements

- Bitwig Studio **6.1.7** or later (the device uses compressed Nitro code). It was built and tested on Linux with 6.1.7 only.
- **Patchbay Mod Loader** with **Framework: Nitro Devices** (called **Custom Nitro Registration** in older releases). Bitwig does not load custom Nitro devices on its own.

## Install

1. Download a [Patchbay Mod Loader release](https://github.com/shaboogen-dev/Patchbay/releases) that supports your Bitwig version and follow `INSTALL.md` in the ZIP. On Windows and macOS you can use the [Patchbay Launcher](https://github.com/arius77R/patchbay-launcher/releases) instead.
2. Download this repository and keep the `Bitwig-6.1.7` folder somewhere permanent.
3. Close Bitwig. In Patchbay, enable **Framework: Nitro Devices**, open **Tools → Device Folders** and select the `Bitwig-6.1.7` folder. Click **Load** to start Bitwig.
4. Monster Lemon appears in the device browser under Synth. To get the preset, copy the `Presets` folder's file into `Bitwig Studio/Library/Presets/Monster Lemon`.

Register only one copy of Monster Lemon in Patchbay: every build has the same device ID.

## Updating

1. Close Bitwig and replace `Bitwig-6.1.7/Monster Lemon.bwdevice` with the new one. Copy the new preset too.
2. In projects that already use Monster Lemon, **delete the device and insert it again** (or drag a preset onto an empty slot). Bitwig keeps the drawings a device was created with (the panel art and the smiley), so an old device can show an old panel after an update.

## Presets

**Savage 303** by MindB, a loud, driven bass.

## Versions

- **v17** (current): metal bat toggles for the two- and three-position switches and a chrome rotary for Sweep Speed; reflections on knobs and selectors; the acid smiley changes through 31 expressions as Cut Off, Resonance, Env Mod, Overdrive and Dist go up.
- **v16**: new ivory and walnut look, rendered in Blender, with LED rings that run from blue to red.
- **v13 - v15**: click-free parameters, auto-gain on the distortion, always-on limiter, the oscillator waveforms of the modelled machine, TAP accent and slide, a narrower panel.
- **v12**: the 4-band distortion, as a second Nitro core.
- **v1 - v11**: the voice, filter calibration against published analyses and open-source emulations, accent and sweep circuit, the Devil Fish controls, sub-oscillator.

## Build from source

The device's sources are in [`source/`](source): the build script and graph (`build_device.py`, `devkit.py`, `build_voice.py`), the DSP in Nitro (`nitro/`), the panel art (`panel/`: layout and drawing in Python with Cairo, the 3D look in Blender, and the finished images in `panel/out`) and offline tests (`tests/`). Building them gives the same `Monster Lemon.bwdevice` as the one in `Bitwig-6.1.7`.

1. Set up [polarity/bitwig-devices-blueprint](https://github.com/polarity/bitwig-devices-blueprint) as its [BUILD guide](https://github.com/polarity/bitwig-devices-blueprint/blob/main/docs/BUILD.md) says: its Python environment, the Nitro bridge (it uses the compiler from your own Bitwig installation) and the document codec. The build looks for it in `~/Patchbay/bitwig-devices-blueprint`; set `MONSTER_LEMON_BLUEPRINT` if it is somewhere else.
2. Build, with the blueprint's Python, which needs Pillow and pycairo (the panel's drawing code is loaded by the build):

   ```bash
   cd source
   <blueprint>/.venv/bin/python -I build_device.py --out build/Monster\ Lemon.bwdevice
   ```

The rendered panel images are included (`source/panel/out`), so Blender is not needed to build. To change the look, edit `panel/print3d.py` and `panel/render3d.py`, render with Blender (`blender -b -P panel/render3d.py -- --what preview,cells --scale 16`, after `python3 panel/print3d.py`), then build with `--regen-art`. The renders (`panel/render3d/frames`, 137 MB) are not in the repository. The panel uses the [Rubik](https://fonts.google.com/specimen/Rubik) font (SIL Open Font License, not included), installed on your system.

**Offline tests** (no Bitwig needed to run them, but the bench uses Bitwig's own Nitro front end from `/opt/bitwig-studio`, a Java runtime and clang):

```bash
cd source/tools/nitro-ll && javac -cp /opt/bitwig-studio/bin/bitwig.jar:/opt/bitwig-studio/bin/libs.jar NitroLL.java && cd ../..
python3 -I build_voice.py
python3 -I tools/nitro_harness.py build build/acid_voice.nitro
python3 -I tests/check_all.py        # every control, end to end; ends with ALL OK
```

Contributions are welcome: open an issue or a pull request.

## Credits and License

Copyright (C) 2026 MindB.

Monster Lemon (the device, its sources and the preset) is free software: you can redistribute it and/or modify it under the terms of the [GNU General Public License version 3](LICENSE) (GPL-3.0) as published by the Free Software Foundation. It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the license for details.

The design draws on published work: Robin Whittle's Devil Fish modification manual, Tim Stinchcombe's analysis of the diode-ladder filter, a1k0n's filter and sweep measurements, and the open-source emulations Open303 (Robin Schmidt), TriggerFish, and Bidoo for VCV Rack, whose calibrations were used as references for the oscillator, envelopes and filter. No code or panel art from them is included. The panel art was drawn and rendered for this project; it uses no photograph, scan or asset of any hardware or of Bitwig.

303, TB-303 and Roland are trademarks of Roland Corporation. Devil Fish is the name of a modification by Robin Whittle (Devilfish, Real World Interfaces). TD-3 is a product of Behringer. Bitwig Studio is a trademark of Bitwig GmbH. Names are used only to describe what Monster Lemon is modelled on; this project is not affiliated with or endorsed by any of them.

---

## Français

Monster Lemon est un synthé de basse acid monophonique pour Bitwig Studio, sous forme de device Nitro natif. Un oscillateur scie ou carré passe dans un filtre à échelle de diodes avec slide et accent, à la manière des machines acid classiques, avec les contrôles supplémentaires de la modification « Devil Fish » (décays normal et accent séparés, attaque de l'accent, FM du filtre, vitesse du sweep, muffler, etc.). Une distorsion 4 bandes et un limiteur finissent le son. Tout le DSP est du code original, écrit d'après des analyses publiées des circuits.

**Fonctions :** voix saw/square avec sub-oscillateur (-1 ou -2 octaves) ; filtre (Cut Off, Resonance, Env Mod, Tracking, Filter FM, Hi Res, Overdrive) ; enveloppes (Normal Decay, Accent Decay, Decay, Soft Attack, Env Attack, Release) ; slide ; accent (Accent, Acc Vol, Acc Attack, Sweep Speed, vélocité ou toujours actif, boutons TAP) ; Muffler ; distorsion 4 bandes avec 8 types par bande ; Volume et limiteur à -1 dBFS. Les changements de réglage sont lissés. Mono : une seule voix, legato.

**Prérequis :** Bitwig Studio 6.1.7 ou plus récent, et Patchbay Mod Loader avec **Framework: Nitro Devices** (anciennement Custom Nitro Registration). Testé seulement sous Linux avec Bitwig 6.1.7.

**Installation :**
1. Installe Patchbay en suivant les étapes ci-dessus.
2. Dans **Tools → Device Folders**, sélectionne le dossier `Bitwig-6.1.7`, puis lance Bitwig avec **Load**.
3. Copie le preset dans `Bitwig Studio/Library/Presets/Monster Lemon`.

**Mise à jour :** remplace le fichier `Monster Lemon.bwdevice` et le preset, puis, dans les projets existants, **supprime Monster Lemon et réinsère-le** : Bitwig garde les dessins du device tel qu'il a été créé.

**Sources :** dans le dossier `source/`. Pour compiler le device et lancer les tests hors ligne, voir « Build from source » plus haut. Les contributions sont les bienvenues (issues et pull requests).

**Licence :** GNU GPL version 3 (GPL-3.0). Tu peux utiliser, partager, modifier et même vendre Monster Lemon, à condition de garder la même licence, de fournir les sources et de citer MindB. 303, TB-303 et Roland sont des marques de Roland Corporation ; ce projet n'est affilié à aucune des marques citées ni approuvé par elles.
