#!/usr/bin/env python3
"""Keep the upstream PES2018 Recomp patch installer used by build 375.

The KOX JP-style patch-library redirect was an experimental replacement. Do not
copy its Activity, alter PatchesActivity, or register its manifest entry here.
The upstream PatchesActivity/PatchImportActivity flow remains authoritative.
"""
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
