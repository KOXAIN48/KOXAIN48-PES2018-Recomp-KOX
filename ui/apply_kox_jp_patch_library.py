#!/usr/bin/env python3
"""Restore build 375's upstream patch flow and expose HUD background opacity."""
from pathlib import Path

upstream = Path("upstream/android/app/src/main/java/com/pes2017/recomp")
patches = upstream / "PatchesActivity.kt"
importer = upstream / "PatchImportActivity.kt"
if not patches.is_file() or not importer.is_file():
    raise SystemExit("Original upstream patch system is missing; refusing to build")
source = patches.read_text(encoding="utf-8")
if "PatchImportActivity::class.java" not in source:
    raise SystemExit("Original PatchesActivity import flow not found; refusing to build")
print("Build 375 patch system restored: original upstream PatchesActivity/PatchImportActivity retained.")

# The HUD overlay already renders and persists bg_alpha. Expose that existing
# setting as a manual slider in the in-game FPS HUD appearance panel.
hud_script = Path("ui/apply_winlator_hud_overlay.py")
if not hud_script.is_file():
    raise SystemExit("Winlator HUD overlay script is missing")
hud = hud_script.read_text(encoding="utf-8")
anchor = '                          addSlider("HUD scale (Winlator 0x–2x)", "hud_scale", 0, 100, 50)\n'
slider = '                          addSlider("Background opacity (%)", "bg_alpha", 0, 100, 100)\n'
if slider not in hud:
    # The scale-slider line appears both in the patch's generated Kotlin
    # template and in its verification text. Target the template only.
    template_start = hud.find("appearance_insert = r'''")
    if template_start < 0:
        raise SystemExit("HUD Appearance template anchor is missing")
    insert_pos = hud.find(anchor, template_start)
    if insert_pos < 0:
        raise SystemExit("HUD scale slider is missing from Appearance template")
    insert_pos += len(anchor)
    hud = hud[:insert_pos] + slider + hud[insert_pos:]
    hud_script.write_text(hud, encoding="utf-8")
if 'addSlider("Background opacity (%)", "bg_alpha", 0, 100, 100)' not in hud:
    raise SystemExit("Manual FPS HUD background opacity slider verification failed")
print("FPS HUD background opacity slider added: 0–100%; text opacity is unchanged.")
