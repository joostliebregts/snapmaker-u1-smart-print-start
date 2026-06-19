# Smart print-start for the Snapmaker U1

I got tired of every print on my Snapmaker U1 doing the same slow ritual: a full nozzle-contact bed probe, a long soak, a deep nozzle clean and four flow calibrations, before a single line of plastic. On this printer the bed probe is the nozzle physically touching the bed at every point, so a full mesh is slow. Most of my prints run on the same plate at the same temperature, so re-measuring the bed shape every time felt wasteful.

So I vibecoded a replacement start macro. It caches the bed mesh and reuses it when it safely can, and only re-probes when something actually changed. It works well for me, but I have not tested it rigorously, and I am mostly sharing it because I want to know where the gaps are and how you would close them. Please be kind, but please be honest.

## Read this first: it is U1 and firmware specific

This is not a drop-in for a generic Klipper printer. It leans on macros and behaviour that are specific to the Snapmaker U1 running the paxx12 [SnapmakerU1-Extended-Firmware](https://github.com/paxx12-snapmaker-u1/SnapmakerU1-Extended-Firmware):

- nozzle-contact probing (no inductive standoff), so a dirty tip means a broken mesh
- Snapmaker macros like `SM_PRINT_AUTO_FEED`, `MOVE_TO_DISCARD_FILAMENT_POSITION`, `FINELY_CLEAN_NOZZLE_STAGE_1`, `DETECT_BED_PLATE`, `DEFECT_DETECTION_*`
- a `BED_MESH_CALIBRATE` that is wrapped to force adaptive meshing
- named meshes stored as JSON on the firmware side, not loaded into `bed_mesh.profiles` at boot
- a `HEAT_SOAK` macro (mine lives in a separate `heat_soak.cfg`)

If you are on a different printer, treat this as an idea to steal, not a config to paste.

## What it does

On every print start, the macro looks at the plate type and the bed temperature, then decides how to get a mesh:

```
golden mesh exists for (plate, temp-bucket)  -> load it instantly (no probe, no soak)   <- the time saving
adaptive cache covers this object's bbox      -> load it instantly
object smaller than 30mm on an axis           -> load a fallback mesh
mode NEVER / skip-next                         -> load best available, short clean
otherwise                                      -> re-probe (adaptive on object shape), cache it
a re-probe                                     -> ALWAYS deep-clean first (contact probe needs a clean tip)
```

A "golden" mesh is a full-bed 13x13 probe you build once per plate and temperature bucket (buckets are 10C wide, so 55C and 64C share the 60C golden). After that, prints on that plate and temperature load it instantly instead of re-probing. Cleaning and soaking become conditional: deep clean only on a cold start, extruder change, plate change, a forced probe or a big temperature jump, soak only before a fresh probe on a new bucket.

The slicer start gcode shrinks to one line that hands the macro everything it needs:

```gcode
OPTIMIZED_PRINT_START INITIAL_EXTRUDER={initial_extruder} BED_TEMP={bed_temperature_initial_layer_single} EXTRUDER_TEMP={nozzle_temperature_initial_layer[initial_extruder]} BED_TYPE="{curr_bed_type}" MESH_MIN_X={adaptive_bed_mesh_min[0]} MESH_MIN_Y={adaptive_bed_mesh_min[1]} MESH_MAX_X={adaptive_bed_mesh_max[0]} MESH_MAX_Y={adaptive_bed_mesh_max[1]}
```

State (mode, one-shot flags, last plate/bucket/extruder, per-plate squish) is kept as plain numbers in `variables.cfg` via `SAVE_VARIABLE`, because string quoting there is version-fragile.

## Fluidd buttons

Each of these is a macro, so they show up as buttons:

- `SET_CALIBRATION_MODE_AUTO` / `_ALWAYS` / `_NEVER`: pick the mesh strategy
- `FORCE_CALIBRATE_NEXT_PRINT`: re-probe once, next print only
- `SKIP_ALL_NEXT_PRINT`: skip mesh and deep-clean once
- `CLEAR_MESH_CACHE`: drop the adaptive cache (golden meshes stay)
- `BUILD_GOLDEN_MESH BED_TYPE="Textured PEI Plate" TEMP=60`: build a golden mesh (long soak, full-bed probe, then `SAVE_CONFIG`)

## Files

- `optimized_start.cfg`: the macros (the whole system)
- `gen_bed_mesh_profiles.py`: regenerates `bed_mesh_profiles.cfg` so golden meshes show up in Fluidd after a restart
- `example_bed_mesh_profiles.cfg`: an example of a generated golden mesh section (my own bed, for illustration)

## Try it yourself

1. Drop `optimized_start.cfg` into `extended/klipper/` (it is auto-included via the existing `[include extended/klipper/*.cfg]`).
2. Make sure your slicer's "Label objects" is on (needed for adaptive meshing) and replace the machine start gcode with the one-liner above.
3. `FIRMWARE_RESTART`, then build at least one golden mesh for a plate and temperature you actually use, and run `SAVE_CONFIG`.
4. Run `gen_bed_mesh_profiles.py` on the printer and `FIRMWARE_RESTART` if you want the golden meshes visible in Fluidd.

Rollback is just `mv optimized_start.cfg optimized_start.cfg.disabled` and a `FIRMWARE_RESTART`. It is a new file, so your `printer.cfg` and `fluidd.cfg` stay untouched.

## Known rough edges (this is where I want your help)

I already see a few weak spots. If you spot more, or a cleaner fix for these, that is exactly the feedback I am after:

- **Cached meshes skip the soak they were measured under.** A golden mesh is measured on a fully soaked bed, but the fast path loads it as soon as the thermistor hits target, before the bed has mechanically expanded. I lean on the static per-plate Z offset to absorb that, but I have not proven a single offset is correct for both cold-start and soaked states.
- **`CLEAR_MESH_CACHE` does not reset the adaptive region metadata.** It removes the profiles but leaves the `a_*_rx*` region floats in `variables.cfg`, so the next print can still decide "load adaptive" against a profile that is gone.
- **Mesh loads are not guarded.** If a golden registry flag outlives its JSON (for example you ran `BUILD_GOLDEN_MESH` but skipped `SAVE_CONFIG`, or deleted a mesh by hand), `BED_MESH_PROFILE LOAD` throws and aborts the start after the bed is already hot. There is no fallback on the golden and primary-adaptive paths.
- **One-shot flags reset only on a full, non-dryrun run.** A dry run or an aborted start leaves `force_next` / `skip_next` set, so they fire on the next real print.
- **`fp_small` triggers on either axis.** A long thin part (say 250mm x 20mm) counts as "small" and takes the fallback mesh instead of probing.
- **The fallback `default` mesh has no temperature, plate or age binding.** In never-mode, skip, or small-object cases with no golden, it loads `default` with no probe and no warning. If `default` was captured on another plate or temperature, the first layer rides a wrong mesh.
- **No staleness check on golden reuse.** It trusts the cached mesh indefinitely, which is great until you re-seat the plate or move a clip and get a quietly bad first layer.
- **Plate identity is binary** (textured vs smooth). Two different physical plates of the same type are treated as one.

## Status

This is an idea, not a product. It runs on my machine and I am not promising to maintain it. Do with it what you will.

## Built with

Vibecoded together with [Claude Code](https://claude.com/claude-code) as my build partner, on top of a lot of reading of the actually-executed U1 start gcode. The architecture and code are largely AI-built from my direction, decisions and live tuning, so call it a high AI-involvement project that I drove and verified on my own printer.
