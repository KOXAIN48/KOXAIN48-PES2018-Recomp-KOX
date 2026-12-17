#!/usr/bin/env python3
from pathlib import Path
import os
root = Path(".")
src = root / "android/app/src/main/java/com/pes2017/recomp"
manifest = root / "android/app/src/main/AndroidManifest.xml"
main = src / "MainActivity.kt"
workspace = Path(os.environ["GITHUB_WORKSPACE"])
source = workspace / "kox-patch-manager/KoxPatchManagerActivity.kt"
if not (src / "PatchesActivity.kt").is_file() or not source.is_file():
    raise SystemExit("Patch Manager or upstream patch installer source missing")
(src / "KoxPatchManagerActivity.kt").write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
xml = manifest.read_text(encoding="utf-8")
if 'android:name=".KoxPatchManagerActivity"' not in xml:
    anchor = '''        <activity
            android:name=".PatchesActivity"'''
    if xml.count(anchor) != 1:
        raise SystemExit("Manifest PatchesActivity anchor mismatch")
    activity = '''        <activity
            android:name=".KoxPatchManagerActivity"
            android:exported="false"
            android:parentActivityName=".MainActivity"
            android:screenOrientation="fullUser"
            android:configChanges="orientation|screenSize|screenLayout|keyboardHidden|uiMode|density"
            tools:ignore="DiscouragedApi,LockedOrientationActivity" />

'''
    xml = xml.replace(anchor, activity + anchor, 1)
manifest.write_text(xml, encoding="utf-8")
ms = main.read_text(encoding="utf-8")
old = 'startActivity(Intent(this, PatchesActivity::class.java))'
if 'Intent(this, KoxPatchManagerActivity::class.java)' not in ms:
    if ms.count(old) != 1:
        raise SystemExit("Launcher PATCHES navigation anchor mismatch")
    ms = ms.replace(old, 'startActivity(Intent(this, KoxPatchManagerActivity::class.java))', 1)
main.write_text(ms, encoding="utf-8")
print("KOX CPK Patch Manager installed; original Xbox CON installer remains available inside the manager.")
