# 3D models

Mechanical CAD lives here. Currently empty -- airframe design is the next
deliverable after the Phase 0 bench shakedown.

## Planned files (Phase 1)

| File | Purpose | Notes |
| --- | --- | --- |
| `nose_cone.f3d` / `nose_cone.stl` | Tangent ogive nose, 5:1 fineness | PETG, 40% gyroid infill |
| `body_tube.f3d` / `body_tube.stl` | 54 mm OD body, 600 mm long | Multi-piece, lap-jointed |
| `fin_can.f3d` / `fin_can.stl` | 4-fin trapezoidal fin can | Fillet > 6 mm radius |
| `av_bay.f3d` / `av_bay.stl` | Internal av-bay tray | Vibration-isolated mounts |
| `coupler.f3d` / `coupler.stl` | Av-bay coupler tube | 1:1 fit with body tube |
| `shock_cord_anchor.stl` | U-bolt mount | PLA+; double-bolted |

## Planned files (Phase 2)

| File | Purpose |
| --- | --- |
| `nose_cone_vk.stl` | Von Kármán nose for transonic regime |
| `fin_can_38mm.stl` | Fin can sized for 38 mm motor mount |
| `dual_deploy_bay.stl` | Av-bay with separate drogue / main charge wells |

## Print recommendations

| Part | Material | Layer | Walls | Infill | Notes |
| --- | --- | --- | --- | --- | --- |
| Nose cone | PETG | 0.2 mm | 4 | 40% gyroid | Print tip-up; sand to fair surface |
| Body tube | PETG | 0.24 mm | 5 | 25% | Multi-piece; epoxy lap joints |
| Fin can | PETG | 0.2 mm | 6 | 50% | Critical structural part; consider nylon |
| Av-bay | PLA+ | 0.2 mm | 3 | 25% | Non-structural |

## Dimensions / fit notes

* Body tube ID 50 mm, OD 54 mm.
* Motor mount: 29 mm OD nominal for Phase 1 (24 mm with adapter sleeve also OK).
* Av-bay coupler: 110 mm long, two #6-32 retention screws each end.
* Recovery bay: 150 mm long, fits a 60 cm hemispherical chute folded.

CAD source files (`.f3d` for Fusion 360) should be committed alongside the
exported STLs so future revisions don't lose the parametric history.
