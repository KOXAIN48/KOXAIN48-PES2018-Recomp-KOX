#!/usr/bin/env python3
"""Copy the KOX multi-patch library core into the checked-out Android source."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: apply_kox_patch_library.py <upstream-root>")

repo_root = Path(__file__).resolve().parents[1]
upstream = Path(sys.argv[1]).resolve()
source = repo_root / "ui" / "patch-library" / "KoxPatchLibrary.kt"
target = upstream / "android/app/src/main/java/com/pes2017/recomp/patch/KoxPatchLibrary.kt"

if not source.is_file():
    raise SystemExit(f"KOX patch library source missing: {source}")
if not (upstream / "android/app/src/main/java/com/pes2017/recomp/patch/DpFileList.kt").is_file():
    raise SystemExit("Upstream DpFileList parser is missing; refusing incompatible patch-library injection.")

target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
text = target.read_text(encoding="utf-8")
required = (
    "class KoxPatchLibrary",
    "fun importFolder(",
    "fun setEnabled(",
    "fun move(",
    "fun buildMergedDpFileList(",
    "private fun readRecords(",
)
missing = [token for token in required if token not in text]
if missing:
    raise SystemExit("KOX Patch Library core is incomplete: " + ", ".join(missing))
activity_source = repo_root / "ui" / "patch-library" / "KoxPatchLibraryActivity.kt"
activity_target = upstream / "android/app/src/main/java/com/pes2017/recomp/KoxPatchLibraryActivity.kt"
if not activity_source.is_file():
    raise SystemExit(f"KOX patch library activity missing: {activity_source}")
activity_target.write_text(activity_source.read_text(encoding="utf-8"), encoding="utf-8")

manifest = upstream / "android/app/src/main/AndroidManifest.xml"
manifest_text = manifest.read_text(encoding="utf-8")
activity_declaration = """        <activity
            android:name=".KoxPatchLibraryActivity"
            android:exported="false"
            android:parentActivityName=".PatchesActivity"
            android:screenOrientation="fullUser"
            android:configChanges="orientation|screenSize|screenLayout|keyboardHidden|uiMode|density" />
"""
if ".KoxPatchLibraryActivity" not in manifest_text:
    marker = '        <activity\\n            android:name=".PatchImportActivity"'
    if marker not in manifest_text:
        raise SystemExit("Manifest insertion anchor for KOX Patch Library activity not found.")
    manifest_text = manifest_text.replace(marker, activity_declaration + marker, 1)
    manifest.write_text(manifest_text, encoding="utf-8")

print(f"Installed KOX Patch Library core: {target}")
