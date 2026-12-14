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
    marker = '        <activity\n            android:name=".PatchImportActivity"'
    if marker not in manifest_text:
        raise SystemExit("Manifest insertion anchor for KOX Patch Library activity not found.")
    manifest_text = manifest_text.replace(marker, activity_declaration + marker, 1)
    manifest.write_text(manifest_text, encoding="utf-8")

# Add a visible entry point to the existing PATCHES page.
patches_activity = upstream / "android/app/src/main/java/com/pes2017/recomp/PatchesActivity.kt"
pa = patches_activity.read_text(encoding="utf-8")
if "R.id.kox_patch_library" not in pa:
    click_anchor = '        setContentView(R.layout.activity_patches)\n'
    if pa.count(click_anchor) != 1:
        raise SystemExit("PatchesActivity insertion anchor not found.")
    pa = pa.replace(click_anchor, click_anchor + '        findViewById<Button>(R.id.kox_patch_library).setOnClickListener { startActivity(Intent(this, KoxPatchLibraryActivity::class.java)) }\n', 1)
    patches_activity.write_text(pa, encoding="utf-8")

patches_layout = upstream / "android/app/src/main/res/layout/activity_patches.xml"
pl = patches_layout.read_text(encoding="utf-8")
if 'android:id="@+id/kox_patch_library"' not in pl:
    layout_anchor = '        <include layout="@layout/view_back_bar" />'
    button = layout_anchor + """
        <Button
            android:id="@+id/kox_patch_library"
            style="@style/ActionButton"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginStart="16dp"
            android:layout_marginEnd="16dp"
            android:text="KOX PATCH LIBRARY" />"""
    if pl.count(layout_anchor) != 1:
        raise SystemExit("PATCHES layout insertion anchor not found.")
    pl = pl.replace(layout_anchor, button, 1)
    patches_layout.write_text(pl, encoding="utf-8")


# Add a direct Library shortcut to the install summary, without removing the
# existing archive/folder/multipart installer or its install controls.
import_layout = upstream / "android/app/src/main/res/layout/activity_patch_import.xml"
il = import_layout.read_text(encoding="utf-8")
if 'android:id="@+id/kox_open_patch_library"' not in il:
    # step_summary is a LinearLayout, not a TextView. Anchor the shortcut
    # after the summary_source TextView inside its SettingGroup.
    summary_anchor = 'android:id="@+id/summary_source"'
    pos = il.find(summary_anchor)
    if pos < 0:
        raise SystemExit("Patch import summary source anchor not found.")
    close = il.find("</TextView>", pos)
    if close < 0:
        raise SystemExit("Patch import summary source TextView closing tag not found.")
    close += len("</TextView>")
    shortcut = """
                    <Button
                        android:id="@+id/kox_open_patch_library"
                        style="@style/ActionButton"
                        android:layout_width="match_parent"
                        android:layout_height="wrap_content"
                        android:layout_marginTop="6dp"
                        android:layout_marginBottom="6dp"
                        android:text="KOX PATCH LIBRARY  •  MANAGE MULTIPLE PATCHES" />"""
    il = il[:close] + shortcut + il[close:]
    import_layout.write_text(il, encoding="utf-8")

import_activity = upstream / "android/app/src/main/java/com/pes2017/recomp/PatchImportActivity.kt"
ia = import_activity.read_text(encoding="utf-8")
listener = '        findViewById<View>(R.id.back_button).setOnClickListener { onBackPressedDispatcher.onBackPressed() }'
if "R.id.kox_open_patch_library" not in ia:
    if ia.count(listener) != 1:
        raise SystemExit("PatchImportActivity shortcut insertion anchor not found.")
    ia = ia.replace(listener, listener + '\n        findViewById<Button>(R.id.kox_open_patch_library).setOnClickListener { startActivity(Intent(this, KoxPatchLibraryActivity::class.java)) }', 1)
    import_activity.write_text(ia, encoding="utf-8")

print(f"Installed KOX Patch Library core: {target}")
