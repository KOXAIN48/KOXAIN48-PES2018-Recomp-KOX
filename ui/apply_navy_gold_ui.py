#!/usr/bin/env python3
"""Install the KOX navy/gold Android resource overlay into the checked-out upstream tree."""
from pathlib import Path
import re
import shutil
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: apply_navy_gold_ui.py <upstream-root>")

root = Path(sys.argv[1]).resolve()
source = Path(__file__).resolve().parent / "navy-gold"
res = root / "android" / "app" / "src" / "main" / "res"
manifest = root / "android" / "app" / "src" / "main" / "AndroidManifest.xml"

if not (root / "android" / "app" / "src" / "main").is_dir():
    raise SystemExit(f"Android source tree not found under {root}")
if not manifest.is_file():
    raise SystemExit("AndroidManifest.xml is missing")

copies = {
    source / "activity_main.xml": res / "layout" / "activity_main.xml",
    source / "colors.xml": res / "values" / "colors.xml",
    source / "drawable" / "kox_glass_panel.xml": res / "drawable" / "kox_glass_panel.xml",
    source / "drawable" / "kox_gold_button.xml": res / "drawable" / "kox_gold_button.xml",
    source / "drawable" / "kox_navy_button.xml": res / "drawable" / "kox_navy_button.xml",
}
for src, dst in copies.items():
    if not src.is_file():
        raise SystemExit(f"Required KOX UI resource missing: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

# Keep the game itself sensor-landscape (already so upstream), and lock launcher
# sub-pages to the same landscape orientation requested by the UI blueprint.
text = manifest.read_text(encoding="utf-8")
updated, count = re.subn(
    r'android:screenOrientation="fullUser"',
    'android:screenOrientation="sensorLandscape"',
    text,
)
if count < 1:
    raise SystemExit("Orientation patch guard failed: no fullUser activities found")
manifest.write_text(updated, encoding="utf-8")

# Guard the IDs that MainActivity wires to existing launcher actions.
layout = (res / "layout" / "activity_main.xml").read_text(encoding="utf-8")
required_ids = (
    "play", "patches", "settings", "driver", "log", "check_update",
    "entry_quit", "direct_launch_switch", "detail_title", "detail_text",
    "status", "footer", "version_tag",
)
missing = [name for name in required_ids if f'@+id/{name}' not in layout]
if missing:
    raise SystemExit("Launcher layout is missing required IDs: " + ", ".join(missing))

print(f"KOX navy/gold UI installed: {len(copies)} resources; landscape activities updated: {count}.")
