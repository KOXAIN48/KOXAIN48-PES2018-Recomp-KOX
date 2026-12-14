from pathlib import Path

root = Path("upstream")
source = Path("ui/patch-library/KoxJpPatchLibraryActivity.kt")
target = root / "android/app/src/main/java/com/pes2017/recomp/KoxJpPatchLibraryActivity.kt"
if not source.is_file():
    raise SystemExit("KOX JP patch library Kotlin source missing")
target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")

patches = root / "android/app/src/main/java/com/pes2017/recomp/PatchesActivity.kt"
text = patches.read_text(encoding="utf-8")
anchor = "        super.onCreate(savedInstanceState)\n        setContentView(R.layout.activity_patches)"
replacement = """        super.onCreate(savedInstanceState)
        startActivity(Intent(this, KoxJpPatchLibraryActivity::class.java))
        finish()
        return
        setContentView(R.layout.activity_patches)"""
if "KoxJpPatchLibraryActivity::class.java" not in text:
    if text.count(anchor) != 1:
        raise SystemExit("PatchesActivity launch anchor is not unique")
    text = text.replace(anchor, replacement, 1)
patches.write_text(text, encoding="utf-8")

manifest = root / "android/app/src/main/AndroidManifest.xml"
xml = manifest.read_text(encoding="utf-8")
activity = """        <activity
            android:name=".KoxJpPatchLibraryActivity"
            android:exported="false"
            android:parentActivityName=".MainActivity"
            android:screenOrientation="fullUser"
            android:configChanges="orientation|screenSize|screenLayout|keyboardHidden|uiMode|density"
            tools:ignore="DiscouragedApi,LockedOrientationActivity" />

"""
marker = '        <activity\n            android:name=".PatchesActivity"'
if "android:name=\".KoxJpPatchLibraryActivity\"" not in xml:
    if xml.count(marker) != 1:
        raise SystemExit("Manifest PatchesActivity anchor is not unique")
    xml = xml.replace(marker, activity + marker, 1)
manifest.write_text(xml, encoding="utf-8")

print("KOX JP-style patch library wired as the PATCHES screen.")
