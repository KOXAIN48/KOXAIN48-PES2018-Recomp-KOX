#!/usr/bin/env python3
"""Remove stale HUD-level view bindings after the HUD UI is converted to a switch."""
from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: fix_settings_hud_binding.py <upstream>/android/app/src/main")

root = Path(sys.argv[1])
kt = root / "java/com/pes2017/recomp/SettingsActivity.kt"
xml = root / "res/layout/activity_settings.xml"
source = kt.read_text(encoding="utf-8")
layout = xml.read_text(encoding="utf-8")

# The HUD redesign replaces RadioGroup @id/hud_level with SwitchCompat @id/hud_enabled.
pattern = re.compile(
    r"(?ms)^[ \t]*// Off / Minimal / Normal / Complete, in Prefs\.HUD_\* order\.\n"
    r".*?^[ \t]*hudLevel\.setOnCheckedChangeListener[^\n]*\n"
)
source, removed = pattern.subn("", source, count=1)
if removed == 0 and "findViewById(R.id.hud_level)" in source:
    raise SystemExit("Stale hud_level binding found but safe removal pattern did not match")

binding = "        switch(R.id.hud_enabled, prefs.showStats) { prefs.showStats = it }"
if binding not in source:
    anchor = "        switch(R.id.prefer60, prefs.prefer60Hz) { prefs.prefer60Hz = it }"
    if source.count(anchor) != 1:
        raise SystemExit("Cannot safely insert hud_enabled binding")
    source = source.replace(anchor, anchor + "\n" + binding, 1)

if "R.id.hud_level" in source:
    raise SystemExit("Legacy hud_level reference remains in SettingsActivity")
if 'android:id="@+id/hud_enabled"' not in layout:
    raise SystemExit("hud_enabled switch is missing from activity_settings.xml")
if source.count(binding) != 1:
    raise SystemExit("hud_enabled binding must occur exactly once")

kt.write_text(source, encoding="utf-8")
print(f"HUD Settings binding reconciled; removed legacy block: {bool(removed)}")
