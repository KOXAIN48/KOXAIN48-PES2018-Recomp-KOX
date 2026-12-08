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
    source / "kox_logo.webp": res / "drawable-nodpi" / "kox_logo.webp",
    source / "activity_driver.xml": res / "layout" / "activity_driver.xml",
    source / "view_back_bar.xml": res / "layout" / "view_back_bar.xml",
    source / "colors.xml": res / "values" / "colors.xml",
    source / "drawable" / "kox_glass_panel.xml": res / "drawable" / "kox_glass_panel.xml",
    source / "drawable" / "kox_gold_button.xml": res / "drawable" / "kox_gold_button.xml",
    source / "drawable" / "kox_navy_button.xml": res / "drawable" / "kox_navy_button.xml",
    source / "drawable" / "bg_ticker.xml": res / "drawable" / "bg_ticker.xml",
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

# Compact native settings typography and controls while preserving all IDs/actions.
def compact_style(name, pairs):
    global theme_text
    pattern = r'(<style name="' + re.escape(name) + r'"[^>]*>)(.*?)(</style>)'
    match = re.search(pattern, theme_text, re.S)
    if not match:
        raise SystemExit("Compact style missing: " + name)
    body = match.group(2)
    for old, new in pairs:
        if old not in body:
            raise SystemExit("Compact style anchor missing: " + name + " " + old)
        body = body.replace(old, new)
    theme_text = theme_text[:match.start()] + match.group(1) + body + match.group(3) + theme_text[match.end():]

compact_style("SectionHeading", [
    ('<item name="android:layout_marginTop">14dp</item>', '<item name="android:layout_marginTop">8dp</item>'),
    ('<item name="android:textSize">13sp</item>', '<item name="android:textSize">11sp</item>'),
    ('<item name="android:paddingStart">10dp</item>', '<item name="android:paddingStart">8dp</item>'),
])
compact_style("SettingLabel", [
    ('<item name="android:paddingTop">7dp</item>', '<item name="android:paddingTop">4dp</item>'),
    ('<item name="android:paddingBottom">5dp</item>', '<item name="android:paddingBottom">3dp</item>'),
    ('<item name="android:textSize">14sp</item>', '<item name="android:textSize">12sp</item>'),
])
compact_style("SettingHint", [
    ('<item name="android:paddingTop">2dp</item>', '<item name="android:paddingTop">1dp</item>'),
    ('<item name="android:paddingBottom">4dp</item>', '<item name="android:paddingBottom">2dp</item>'),
    ('<item name="android:textSize">11sp</item>', '<item name="android:textSize">10sp</item>'),
])
compact_style("SettingSwitch", [
    ('<item name="android:paddingTop">7dp</item>', '<item name="android:paddingTop">4dp</item>'),
    ('<item name="android:paddingBottom">5dp</item>', '<item name="android:paddingBottom">3dp</item>'),
    ('<item name="android:textSize">14sp</item>', '<item name="android:textSize">12sp</item>'),
])
compact_style("SettingGroup", [
    ('<item name="android:layout_marginTop">4dp</item>', '<item name="android:layout_marginTop">3dp</item>'),
    ('<item name="android:padding">4dp</item>', '<item name="android:padding">3dp</item>'),
])
compact_style("TabEntry", [
    ('<item name="android:minHeight">34dp</item>', '<item name="android:minHeight">30dp</item>'),
    ('<item name="android:textSize">12sp</item>', '<item name="android:textSize">11sp</item>'),
])
compact_style("BackButton", [
    ('<item name="android:minHeight">36dp</item>', '<item name="android:minHeight">32dp</item>'),
    ('<item name="android:textSize">14sp</item>', '<item name="android:textSize">12sp</item>'),
])
compact_style("ActionButton", [
    ('<item name="android:minHeight">48dp</item>', '<item name="android:minHeight">40dp</item>'),
    ('<item name="android:textSize">13sp</item>', '<item name="android:textSize">12sp</item>'),
])
themes.write_text(theme_text, encoding="utf-8")


# Immersive full-screen launcher/settings pages: hide both Android system bars.
# Keep transient swipe-to-reveal so users can still access system gestures.
ui_insets = root / "android/app/src/main/java/com/pes2017/recomp/UiInsets.kt"
if not ui_insets.is_file():
    raise SystemExit("UiInsets.kt is missing")
insets_text = ui_insets.read_text(encoding="utf-8")
start = insets_text.index("fun Activity.applySystemBars(")
replacement = """fun Activity.applySystemBars(lightIcons: Boolean = false) {
    WindowCompat.setDecorFitsSystemWindows(window, true)
    val controller = WindowInsetsControllerCompat(window, window.decorView)
    controller.isAppearanceLightStatusBars = lightIcons
    controller.isAppearanceLightNavigationBars = lightIcons
    controller.systemBarsBehavior =
        WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
    controller.hide(WindowInsetsCompat.Type.statusBars() or WindowInsetsCompat.Type.navigationBars())
}
"""
insets_text = insets_text[:start] + replacement
ui_insets.write_text(insets_text, encoding="utf-8")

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


# Apply the same navy/gold palette to the upstream native Patches and Settings
# screens without replacing their layouts or click listeners. This deliberately
# preserves every original Android view ID and native Activity binding.
for name in ("activity_patches.xml", "activity_settings.xml"):
    page = res / "layout" / name
    page_text = page.read_text(encoding="utf-8")
    replacements = {
        "@color/pes_blue": "@color/pes_gold",
        "@color/pes_navy": "@color/pes_gold",
        "@color/pes_page": "@color/pes_page",
        "@color/pes_panel": "@color/pes_panel",
        "@color/pes_row": "@color/pes_row",
        "@color/pes_line": "@color/pes_line",
    }
    for old, new in replacements.items():
        page_text = page_text.replace(old, new)
    page.write_text(page_text, encoding="utf-8")

# Tighten page gutters on dense landscape screens without changing view IDs.
for name in ("activity_patches.xml", "activity_settings.xml"):
    page = res / "layout" / name
    page_text = page.read_text(encoding="utf-8")
    page_text = page_text.replace('android:layout_marginStart="16dp"', 'android:layout_marginStart="10dp"')
    page_text = page_text.replace('android:layout_marginEnd="16dp"', 'android:layout_marginEnd="10dp"')
    page_text = page_text.replace('android:layout_marginTop="10dp"', 'android:layout_marginTop="6dp"')
    page.write_text(page_text, encoding="utf-8")

# Validate the real native control IDs required by each page. The HTML mockup's
# simulated actions are intentionally NOT copied into Android; existing Kotlin
# Activities remain the only source of truth for game, patch, settings and driver
# operations.
native_required_ids = {
    "activity_patches.xml": (
        "patches_header_status", "patches_select_folder", "patch_badge",
        "patch_name", "patch_replace", "patch_restore", "patch_remove",
        "edit_badge", "edit_name", "edit_replace", "edit_restore",
        "edit_remove", "restore_patch_action", "restore_edit_action",
    ),
    "activity_settings.xml": (
        "tab_graphics", "tab_controls", "tab_advanced", "tab_files",
        "page_graphics", "page_performance", "page_controls",
        "page_advanced", "page_files", "fps_limit", "hud_level",
        "widescreen", "msaa", "fsr", "grant_storage", "install_game",
        "change_folder", "forget", "backup_saves", "restore_saves",
        "clear_shaders", "clear_logs", "manage_captures", "export_diagnostics",
    ),
    "activity_driver.xml": (
        "driver_current", "download_driver", "import_driver", "driver_list",
    ),
}
for name, ids in native_required_ids.items():
    page_text = (res / "layout" / name).read_text(encoding="utf-8")
    missing = [item for item in ids if f"@+id/{item}" not in page_text]
    if missing:
        raise SystemExit(f"{name} is missing native IDs: " + ", ".join(missing))

# Verify submenu routes and all launcher entry points remain present.
for name in ("activity_patches.xml", "activity_settings.xml", "activity_driver.xml"):
    page_text = (res / "layout" / name).read_text(encoding="utf-8")
    if '@layout/view_back_bar' not in page_text:
        raise SystemExit(f"Native submenu header include missing: {name}")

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
