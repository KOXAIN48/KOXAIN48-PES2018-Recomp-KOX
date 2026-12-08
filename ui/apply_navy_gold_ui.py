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
    source / "activity_driver.xml": res / "layout" / "activity_driver.xml",
    source / "view_back_bar.xml": res / "layout" / "view_back_bar.xml",
    source / "colors.xml": res / "values" / "colors.xml",
    source / "drawable" / "kox_glass_panel.xml": res / "drawable" / "kox_glass_panel.xml",
    source / "drawable" / "kox_gold_button.xml": res / "drawable" / "kox_gold_button.xml",
    source / "drawable" / "kox_navy_button.xml": res / "drawable" / "kox_navy_button.xml",
    **{source / "drawable" / f"{name}.xml": res / "drawable" / f"{name}.xml" for name in (
        "bg_panel", "bg_panel_title", "bg_setting_group", "bg_setting_row",
        "bg_section_bar", "bg_button_action", "bg_button_danger",
        "bg_tab_selected", "bg_entry_selected",
    )},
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

# Recolor the shared AppCompat theme, dialogs and system bars. Keep all existing
# styles and IDs; only replace legacy white/red surfaces and accents.
themes = res / "values" / "themes.xml"
if not themes.is_file():
    raise SystemExit("themes.xml is missing")
theme_text = themes.read_text(encoding="utf-8")
theme_replacements = {
    '<item name="colorAccent">@color/pes_red</item>': '<item name="colorAccent">@color/pes_gold</item>',
    '<item name="colorControlActivated">@color/pes_red</item>': '<item name="colorControlActivated">@color/pes_gold</item>',
    '<item name="android:windowLightStatusBar">true</item>': '<item name="android:windowLightStatusBar">false</item>',
    '<item name="android:windowLightNavigationBar">true</item>': '<item name="android:windowLightNavigationBar">false</item>',
    '<item name="android:statusBarColor">@color/pes_page</item>': '<item name="android:statusBarColor">@color/launcher_background</item>',
    '<item name="android:navigationBarColor">@color/pes_page</item>': '<item name="android:navigationBarColor">@color/launcher_background</item>',
}
for old, new in theme_replacements.items():
    theme_text = theme_text.replace(old, new)
theme_text = theme_text.replace('<style name="Theme.PES17.Dialog" parent="Theme.AppCompat.Light.Dialog.Alert">', '<style name="Theme.PES17.Dialog" parent="Theme.AppCompat.Dialog.Alert">')
theme_text = theme_text.replace('<item name="android:textColorSecondary">@color/pes_muted</item>', '<item name="android:textColorSecondary">@color/pes_muted</item>')
themes.write_text(theme_text, encoding="utf-8")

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

# Patches, Settings and Graphics Driver are existing native Activities. Their
# layouts must keep the shared KOX submenu header so BACK remains wired to the
# original back_button ID; do not replace these screens with a WebView mock.
for name in ("activity_patches.xml", "activity_settings.xml", "activity_driver.xml"):
    page = res / "layout" / name
    if not page.is_file():
        raise SystemExit(f"Native submenu layout missing: {name}")
    page_text = page.read_text(encoding="utf-8")
    if '@layout/view_back_bar' not in page_text:
        raise SystemExit(f"Native submenu header include missing: {name}")

back_bar = (res / "layout" / "view_back_bar.xml").read_text(encoding="utf-8")
if '@+id/back_button' not in back_bar or 'KOX MOD' not in back_bar:
    raise SystemExit("KOX shared header must preserve back_button and KOX branding")

print(
    f"KOX navy/gold UI installed: {len(copies)} resources; "
    f"native submenu routes preserved; landscape activities updated: {count}."
)
