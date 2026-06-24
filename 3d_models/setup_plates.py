"""Generate Bambu Studio print settings + 2 process profiles for Starshot.

One plate per filament, packed:
  Plate 1 (PLA Aero):  nose_cone, electronics_bay, electronics_bay_cover,
                       parachute_bay, coupler, launch_lug
  Plate 2 (ASA):       fin_can_half_a, fin_can_half_b, fin x3, motor_retainer

Writes:
    PRINT_SETTINGS.md                - step-by-step UI instructions + layout
    profiles/Starshot_PLA_Aero.json  - process profile (importable)
    profiles/Starshot_ASA.json       - process profile (importable)

If %APPDATA%\\BambuStudio\\user\\default\\process\\ exists, the process
profiles are also copied there so they appear in Bambu Studio automatically.

Target printer: Bambu Lab H2D, 0.4 mm nozzle, 256 x 256 x 256 mm build volume.

Filament temps and fan speeds are NOT in the process profile (they live in
the filament profile). The MD walks through setting them on the stock
'Generic PLA Aero' / 'Generic ASA' filament presets - that's the 'no extra
profiles' approach the user asked for.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILES_DIR = HERE / "profiles"
MD_PATH = HERE / "PRINT_SETTINGS.md"

PRINTER_PROCESS_INHERIT = "0.20mm Standard @BBL H2D"
PRINTER_COMPATIBLE = ["Bambu Lab H2D 0.4 nozzle"]


def arr(value):
    """H2D process profiles use 5-element arrays for the extruder/flow variants."""
    return [str(value)] * 5


PLA_AERO_PROCESS = {
    "type": "process",
    "name": "Starshot PLA Aero 0.2mm",
    "inherits": PRINTER_PROCESS_INHERIT,
    "from": "User",
    "is_custom_defined": "1",
    "instantiation": "true",
    "description": "Starshot rocket - PLA Aero (LW-PLA) foaming preset for nose cone, "
                   "electronics bay, parachute bay, coupler, launch lug.",

    "layer_height":               "0.2",
    "initial_layer_print_height": "0.2",
    "wall_loops":                 "4",
    "top_shell_layers":           "5",
    "bottom_shell_layers":        "5",
    "sparse_infill_density":      "15%",
    "sparse_infill_pattern":      "gyroid",

    "outer_wall_speed":            arr(35),
    "inner_wall_speed":            arr(35),
    "sparse_infill_speed":         arr(60),
    "internal_solid_infill_speed": arr(60),
    "top_surface_speed":           arr(35),
    "initial_layer_speed":         arr(25),
    "initial_layer_infill_speed":  arr(40),
    "small_perimeter_speed":       arr("50%"),

    "compatible_printers": PRINTER_COMPATIBLE,
}

ASA_PROCESS = {
    "type": "process",
    "name": "Starshot ASA 0.2mm",
    "inherits": PRINTER_PROCESS_INHERIT,
    "from": "User",
    "is_custom_defined": "1",
    "instantiation": "true",
    "description": "Starshot rocket - ASA structural preset for fin can halves, "
                   "fins, motor retainer. Enclosed chamber required.",

    "layer_height":               "0.2",
    "initial_layer_print_height": "0.2",
    "wall_loops":                 "4",
    "top_shell_layers":           "5",
    "bottom_shell_layers":        "5",
    "sparse_infill_density":      "20%",
    "sparse_infill_pattern":      "gyroid",

    "outer_wall_speed":            arr(40),
    "inner_wall_speed":            arr(40),
    "sparse_infill_speed":         arr(80),
    "internal_solid_infill_speed": arr(80),
    "top_surface_speed":           arr(40),
    "initial_layer_speed":         arr(25),
    "initial_layer_infill_speed":  arr(50),
    "small_perimeter_speed":       arr("50%"),

    "compatible_printers": PRINTER_COMPATIBLE,
}


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=4), encoding="utf-8")
    print(f"  wrote  {path}")


def copy_to_appdata(local_path: Path) -> None:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return
    target_dir = Path(appdata) / "BambuStudio" / "user" / "default" / "process"
    if not target_dir.is_dir():
        print(f"  skip   {target_dir} (does not exist)")
        return
    target = target_dir / local_path.name
    shutil.copy2(local_path, target)
    print(f"  copy   {target}")


PRINT_SETTINGS_MD = """\
# Starshot - Bambu Studio Print Settings

**Printer:** Bambu Lab **H2D**, 0.4 mm nozzle, 256 x 256 x 256 mm.
**Goal:** 2 plates total. One per filament. Pack everything.

If you ran `setup_plates.py`, the two process presets were copied to
`%APPDATA%\\BambuStudio\\user\\default\\process\\`. Restart Bambu Studio
and they appear in the Process dropdown:

- **Starshot PLA Aero 0.2mm**
- **Starshot ASA 0.2mm**

Each preset has the wall count, infill, layer, and speed values baked in.
Filament temps and fan speeds are still set on the filament profile - see
the per-plate sections below.

---

## Plate 1 - PLA Aero (single plate, 6 parts)

**Parts:** nose_cone, electronics_bay, electronics_bay_cover, parachute_bay, coupler, launch_lug

### Layout (256 x 256 plate)
All six parts fit on one plate. Suggested arrangement (rows from front of plate to back):

| Slot | Part | Footprint | Orientation |
|---|---|---|---|
| Row 1 left | nose_cone | ~76 mm dia | tip up, base on plate |
| Row 1 center | electronics_bay | ~76 mm dia | tube standing on end |
| Row 1 right | parachute_bay | ~76 mm dia | tube standing on end |
| Row 2 left | coupler | ~74 mm dia | tube standing on end |
| Row 2 center | electronics_bay_cover | ~76 mm dia | flat side down |
| Row 2 right | launch_lug | ~10 mm dia | standing |

3 columns x 76 mm = 228 mm wide -> fits in 256 mm with ~14 mm margin per side.
2 rows x 76 mm = 152 mm deep -> plenty of room. The launch_lug is tiny and tucks anywhere.

**In Bambu Studio:**
1. Drag all six STL/3MF files in (`File -> Import -> Import 3MF/STL...`).
2. Select all parts (`Ctrl+A`).
3. `Right-click -> Auto orient` (or toolbar "Auto orient") to put each part on its best face.
4. `Right-click -> Auto arrange` (or `A` key). Set spacing to **5 mm**.
5. Visually verify nothing overlaps and no part is off the plate. If the launch_lug ended up far away, drag it into a corner.
6. **Verify the nose cone is tip-up** - auto-orient sometimes flips it. Use the rotate gizmo if needed.

### Filament selection
1. Top-right filament slot 1 -> dropdown -> **Generic PLA Aero** (or your specific LW-PLA brand).
2. Click the pencil icon next to the filament name -> **Filament Settings**.

### Filament settings to override

| Setting | Value | UI path |
|---|---|---|
| Nozzle temperature (other layers) | **235 C** | Filament -> Temperature -> Nozzle |
| Nozzle temperature (initial layer) | **235 C** | Filament -> Temperature -> Initial layer |
| Bed temp (Cool/Eng/HighT/Textured) | **45 C** | Filament -> Temperature, all plate types |
| Bed temp - initial layer | **45 C** | same section, "Initial layer" rows |
| Fan max speed | **65 %** | Cooling -> Part cooling fan -> Max fan speed |
| Fan min speed | **65 %** | Cooling -> Part cooling fan -> Min fan speed |
| Slow down for layer time | **10 s** | Cooling -> Auto cooling -> Slow down for layer cooling |
| Close fan first N layers | **1** | Cooling -> Part cooling fan -> Close fan for the first N layers |

### Process selection
- Process dropdown -> **Starshot PLA Aero 0.2mm**.

That preset already sets:
- Layer height 0.2 mm
- Wall loops 4 / Top 5 / Bottom 5
- 15 % gyroid infill
- 35 mm/s walls, 60 mm/s infill

### Recommendations
- **Flow ratio:** start at **0.45** for foaming PLA Aero (Filament -> Filament -> Flow ratio). Tune by 0.02 after a test cube.
- **Pressure advance:** disable for LW-PLA (Filament -> Setting Overrides -> Enable pressure advance = off).
- **Brim:** 5 mm outer brim on the nose cone (small base lifts). Process Settings -> Others -> Brim type = Outer only, width = 5.
- **Supports:** off. All PLA Aero parts in the kit are designed self-supporting.

---

## Plate 2 - ASA (single plate, 6 parts)

**Parts:** fin_can_half_a, fin_can_half_b, fin x3, motor_retainer

> **Enclosure required.** Close the H2D's doors and top. ASA warps badly otherwise.

### Layout (256 x 256 plate)
All six parts fit on one plate. Suggested arrangement:

| Region | Parts | Notes |
|---|---|---|
| Front strip | 3 x fin (100 x 92 x 4 mm) | Lay flat, airfoil up. Stagger the three fins along the front 100 mm of the bed. |
| Back left | fin_can_half_a (~87 mm wide) | Cut/flat side down, length runs front-to-back. |
| Back right | fin_can_half_b (~87 mm wide) | Cut/flat side down, length runs front-to-back. |
| Any gap | motor_retainer | Tiny - drop it in any free spot. |

Two halves side by side = ~174 mm + ~5 mm gap = ~180 mm wide, leaving ~76 mm on the right edge for the motor retainer or a fin if needed.
Three fins at 92 mm wide each = 276 mm if laid in a single row -> WON'T FIT in one row. Instead arrange them as:
  - 2 fins front-to-back along one edge (92 + gap + 92 = ~190 mm deep) + 1 fin behind.
  - OR rotate one fin 45 deg to nest with the others. Bambu Studio auto-arrange handles this.

**In Bambu Studio:**
1. `File -> Import -> Import 3MF/STL...` -> select all six ASA files.
2. `Ctrl+A` -> `Right-click -> Auto orient`. Confirm:
   - fin_can halves are flat-side-down (mating face on plate).
   - fins are flat (4 mm tall, not 100 mm tall).
   - motor_retainer flange-down.
3. `Right-click -> Auto arrange` with **5 mm** spacing.
4. If auto-arrange complains "too large", increase fin spacing tolerance or rotate one fin 90 deg manually.
5. Verify nothing collides and everything is on the plate. The plate outline must contain every part fully.

### Filament selection
1. Filament slot 1 -> dropdown -> **Generic ASA**.
2. Pencil icon -> **Filament Settings**.

### Filament settings to override

| Setting | Value | UI path |
|---|---|---|
| Nozzle temperature (other layers) | **260 C** | Filament -> Temperature -> Nozzle |
| Nozzle temperature (initial layer) | **260 C** | Filament -> Temperature -> Initial layer |
| Bed temp (Hot / Eng / Textured PEI) | **100 C** | Filament -> Temperature |
| Bed temp - initial layer | **100 C** | same section, "Initial layer" rows |
| Fan max speed | **30 %** | Cooling -> Part cooling fan -> Max fan speed |
| Fan min speed | **20 %** | Cooling -> Part cooling fan -> Min fan speed |
| Slow down for layer time | **8 s** | Cooling -> Auto cooling -> Slow down for layer cooling |
| Close fan first N layers | **3** | Cooling -> Part cooling fan -> Close fan for the first N layers |

### Process selection
- Process dropdown -> **Starshot ASA 0.2mm**.

That preset already sets:
- Layer height 0.2 mm
- Wall loops 4 / Top 5 / Bottom 5
- 20 % gyroid infill
- 40 mm/s walls, 80 mm/s infill

### Recommendations
- **Brim:** 8 mm outer brim on the fin_can halves (long thin features lift). Process Settings -> Others -> Brim type = Outer only, width = 8.
- **Supports:** off for fins. Auto-tree on the motor_retainer if it has any overhang > 45 deg.
- **First-layer adhesion:** clean the textured PEI plate with IPA. Glue stick is OK if you see edge lift.
- **Chamber soak:** once the print starts, wait 5 minutes before judging warp - chamber needs to come up to temp.
- **Z hop:** enable Z hop 0.4 mm to avoid dragging across the curved fin can surfaces during travel.

---

## Quick reference - delta vs. stock 0.20mm Standard @BBL H2D

| Setting | Stock | PLA Aero | ASA |
|---|---|---|---|
| Layer height | 0.2 | 0.2 | 0.2 |
| Wall loops | 2 | **4** | **4** |
| Top/bottom layers | 4/3 | **5/5** | **5/5** |
| Infill density | 15% | 15% | **20%** |
| Infill pattern | grid | **gyroid** | **gyroid** |
| Outer/inner wall speed | 200/300 | **35/35** | **40/40** |
| Sparse infill speed | 350 | **60** | **80** |
| Nozzle temp | filament default | **235** | **260** |
| Bed temp | filament default | **45** | **100** |
| Fan max | filament default | **65 %** | **30 %** |
| Min layer time | filament default | **10 s** | **8 s** |
| Plates | - | 1 | 1 |
"""


def main() -> None:
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)

    files = [
        (PROFILES_DIR / "Starshot_PLA_Aero.json", PLA_AERO_PROCESS),
        (PROFILES_DIR / "Starshot_ASA.json",      ASA_PROCESS),
    ]

    print("Writing process profiles:")
    for path, payload in files:
        write_json(path, payload)

    print("\nInstalling to Bambu Studio user dir:")
    for path, _ in files:
        copy_to_appdata(path)

    print(f"\nWriting print settings doc:\n  wrote  {MD_PATH}")
    MD_PATH.write_text(PRINT_SETTINGS_MD, encoding="utf-8")

    print("\nDone. Restart Bambu Studio to see the 'Starshot ...' presets in the Process dropdown.")


if __name__ == "__main__":
    main()
