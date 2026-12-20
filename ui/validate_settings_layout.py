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
        match = re.fullmatch(r"@\+?id/([A-Za-z0-9_]+)", raw_id)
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

# Android selects layout-w600dp on wide landscape devices. It is generated
# before the Paket 1.05 page is injected unless explicitly regenerated later.
# Verify every Kotlin-bound ID exists in that selected resource as well.
wide_layout = layout_root.parent / "layout-w600dp" / "activity_settings.xml"
if not wide_layout.is_file():
    errors.append("wide Settings layout is missing: layout-w600dp/activity_settings.xml")
else:
    try:
        wide_tree = ET.parse(wide_layout)
        wide_defined = set()
        wide_nodes = {}
        wide_parent = {}
        wide_seen_layouts = set()

        def scan_wide_tree(tree):
            for parent in tree.getroot().iter():
                for child in list(parent):
                    wide_parent[child] = parent
                raw_id = next((value for key, value in parent.attrib.items()
                               if key.endswith("}id") or key == "android:id" or key.endswith(":id")), "")
                match = re.fullmatch(r"@\\+?id/([A-Za-z0-9_]+)", raw_id)
                if match:
                    name = match.group(1)
                    wide_defined.add(name)
                    wide_nodes[name] = parent
                for key, value in parent.attrib.items():
                    if key.endswith("}layout") or key == "layout":
                        include = re.fullmatch(r"@layout/([A-Za-z0-9_]+)", value)
                        if include and include.group(1) not in wide_seen_layouts:
                            include_name = include.group(1)
                            wide_seen_layouts.add(include_name)
                            include_path = layout_root / (include_name + ".xml")
                            if not include_path.is_file():
                                errors.append(f"wide included layout not found: {include_name}")
                                continue
                            try:
                                scan_wide_tree(ET.parse(include_path))
                            except ET.ParseError as exc:
                                errors.append(f"malformed wide included layout {include_name}: {exc}")

        scan_wide_tree(wide_tree)
        wide_missing = sorted(refs - wide_defined)
        print(f"Wide Settings layout: {wide_layout} | IDs found: {len(wide_defined)}")
        if wide_missing:
            errors.append("SettingsActivity references IDs absent from layout-w600dp/activity_settings.xml: " + ", ".join(wide_missing))
        # The tab itself must remain inside the tab bar in the wide variant.
        package_tab = wide_nodes.get("tab_package")
        tab_bar_wide = wide_nodes.get("tab_bar")
        if package_tab is None or tab_bar_wide is None or wide_parent.get(package_tab) is not tab_bar_wide:
            errors.append("tab_package must be present directly inside tab_bar in the wide Settings layout")
    except ET.ParseError as exc:
        errors.append(f"malformed wide Settings layout: {exc}")

print(f"SettingsActivity IDs: {len(refs)} | default IDs: {len(defined)} | layouts scanned: {len(seen_layouts)}")
if errors:
    for error in errors:
        print("FAIL:", error)
    raise SystemExit(1)
print("SettingsActivity/layout ID alignment passed")
