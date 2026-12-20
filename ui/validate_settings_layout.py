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

# Validate the actual view hierarchy, not only whether IDs occur somewhere in XML.
try:
    settings_tree = ET.parse(layout)
    settings_root = settings_tree.getroot()
    parent_of = {}
    node_by_id = {}
    for parent in settings_root.iter():
        for child in list(parent):
            parent_of[child] = parent
        raw_id = parent.attrib.get("{http://schemas.android.com/apk/res/android}id", "")
        match = re.fullmatch(r"@\\+?id/([A-Za-z0-9_]+)", raw_id)
        if match:
            node_by_id[match.group(1)] = parent

    def require_same_parent(ids, label):
        nodes = [node_by_id.get(name) for name in ids]
        if any(node is None for node in nodes):
            errors.append(f"{label} hierarchy check missing IDs: " +
                          ", ".join(name for name, node in zip(ids, nodes) if node is None))
            return
        parents = [parent_of.get(node) for node in nodes]
        if any(parent is None for parent in parents) or any(parent is not parents[0] for parent in parents[1:]):
            errors.append(f"{label} must be sibling views in the same parent: " + ", ".join(ids))

    require_same_parent(
        ["tab_graphics", "tab_controls", "tab_advanced", "tab_package", "tab_files"],
        "Settings tabs",
    )
    require_same_parent(
        ["page_graphics", "page_controls", "page_advanced", "page_package", "page_files"],
        "Settings pages",
    )
    tab_bar = node_by_id.get("tab_bar")
    if tab_bar is not None and parent_of.get(node_by_id.get("tab_package")) is not tab_bar:
        errors.append("tab_package must be a direct child of tab_bar")
    page_ids = ["page_graphics", "page_controls", "page_advanced", "page_package", "page_files"]
    page_nodes = [node_by_id.get(name) for name in page_ids]
    if all(node is not None for node in page_nodes):
        page_parent = parent_of.get(page_nodes[0])
        actual_order = [child for child in list(page_parent) if child in page_nodes]
        if actual_order != page_nodes:
            errors.append("Settings page order must be Graphics, Controls, Advanced, Paket 1.05, Files")
except ET.ParseError as exc:
    errors.append(f"malformed activity_settings.xml during hierarchy validation: {exc}")
missing = sorted(refs - defined)
if missing:
    errors.append("SettingsActivity references IDs absent from activity_settings.xml and its includes: " + ", ".join(missing))

print(f"SettingsActivity IDs: {len(refs)} | IDs in settings layout/include tree: {len(defined)} | layouts scanned: {len(seen_layouts)}")
if errors:
    for error in errors:
        print("FAIL:", error)
    raise SystemExit(1)
print("SettingsActivity/layout ID alignment passed")
