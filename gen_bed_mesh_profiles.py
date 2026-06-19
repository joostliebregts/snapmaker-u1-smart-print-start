import json, os, glob, sys
BASE = "/home/lava/printer_data/config"
SNAP = os.path.join(BASE, "snapmaker")
OUT  = os.path.join(BASE, "extended/klipper/bed_mesh_profiles.cfg")

# Golden meshes only (m_*). "default" lives in printer.cfg; a_* (adaptive) is transient.
files = sorted(glob.glob(os.path.join(SNAP, "bed_mesh_m_*.json")))
PARAM_ORDER = ["x_count","y_count","mesh_x_pps","mesh_y_pps","algo","tension","min_x","max_x","min_y","max_y"]

lines = []
lines.append("# bed_mesh_profiles.cfg — golden meshes as config sections")
lines.append("# AUTO-GENERATED from /snapmaker/bed_mesh_m_*.json by gen_bed_mesh_profiles.py")
lines.append("# Purpose: put golden meshes into self.profiles at Klipper startup -> visible in Fluidd.")
lines.append("# LOAD still reads the JSON (source of truth); these sections are for UI/init only.")
lines.append("# After a new BUILD_GOLDEN_MESH: re-run this script + FIRMWARE_RESTART.")
lines.append("")
count = 0
for fp in files:
    name = os.path.basename(fp)[len("bed_mesh_"):-len(".json")]  # m_textured_60
    try:
        d = json.load(open(fp))
        prof = d["profile"]; pts = prof["points"]; mp = prof["mesh_params"]
    except Exception as e:
        lines.append(f"# SKIP {name}: {e}"); continue
    lines.append(f"[bed_mesh {name}]")
    lines.append(f"version = {d.get('version',1)}")
    lines.append("points =")
    for row in pts:
        lines.append("\t" + ", ".join("%.6f" % v for v in row))
    for k in PARAM_ORDER:
        if k in mp:
            lines.append(f"{k} = {mp[k]}")
    lines.append("")
    count += 1

with open(OUT, "w") as f:
    f.write("\n".join(lines) + "\n")
os.chmod(OUT, 0o644)
print(f"written: {OUT} ({count} golden sections): {[os.path.basename(f)[9:-5] for f in files]}")
