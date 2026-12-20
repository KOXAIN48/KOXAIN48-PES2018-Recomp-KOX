#!/usr/bin/env python3
"""Validate SettingsActivity view IDs against activity_settings.xml and included layouts."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

if len(sys.argv) != 2:
    raise SystemExit("usage: validate_settings_layout.py <upstream>/android/app/src/main")

root = Path(sys.argv[1])
java = root / "java/com/pes2017/recomp/SettingsActivity.kt"
layout_root = root / "res/layout"
layout = layout_root / "activity_settings.xml"
if not java.is_file() or not layout.is_file():
    raise SystemExit("SettingsActivity.kt or activity_settings.xml is missing")

source = java.read_text(encoding="utf-8")
refs = set(re.findall(r"R[.]id[.]([A-Za-z0-9_]+)", source))
seen_layouts = set()
defined = set()
errors = []

def scan_layout(name):
    if name in seen_layouts:
        return
    seen_layouts.add(name)
    path = layout_root / (name + ".xml")
    if not path.is_file():
        errors.append(f"included layout not found: {name}")
        return
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        errors.append(f"malformed layout {name}: {exc}")
        return
    for node in tree.iter():
        for key, value in node.attrib.items():
            if key.endswith("}id") or key == "android:id":
                match = re.fullmatch(r"@[+]?id/([A-Za-z0-9_]+)", value)
                if match:
                    defined.add(match.group(1))
            if key.endswith("}layout") or key == "layout":
                match = re.fullmatch(r"@layout/([A-Za-z0-9_]+)", value)
                if match:
                    scan_layout(match.group(1))

scan_layout("activity_settings")
missing = sorted(refs - defined)
if missing:
    errors.append("SettingsActivity references IDs absent from activity_settings.xml and its includes: " + ", ".join(missing))

print(f"SettingsActivity IDs: {len(refs)} | IDs in settings layout/include tree: {len(defined)} | layouts scanned: {len(seen_layouts)}")
if errors:
    for error in errors:
        print("FAIL:", error)
    raise SystemExit(1)
print("SettingsActivity/layout ID alignment passed")
