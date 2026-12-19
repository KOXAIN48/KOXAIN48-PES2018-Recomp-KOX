#!/usr/bin/env python3
"""Use the complete upstream VM GAMEDROID patch UI and installer in KOX.

The VM APK is built around the same PES2018 Recomp patch subsystem. The
upstream source contains the matching scanner, STFS/CON reader, transactional
installer, import service and dashboard. Do not replace that flow with the
legacy KOX loose-CPK manager or a custom dialog.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else "upstream")
src = root / "android/app/src/main/java/com/pes2017/recomp"
manifest = root / "android/app/src/main/AndroidManifest.xml"
main = src / "MainActivity.kt"

required = [
    src / "PatchesActivity.kt",
    src / "PatchImportActivity.kt",
    src / "PatchInstallService.kt",
    src / "PatchesRepository.kt",
    src / "patch/PatchScanner.kt",
    src / "patch/StfsReader.kt",
    src / "patch/StfsPackage.kt",
    src / "patch/install/PatchInstaller.kt",
]
missing = [str(p) for p in required if not p.is_file()]
if missing:
    raise SystemExit("VM patch subsystem incomplete; missing: " + ", ".join(missing))

# Restore the real upstream dashboard as the PATCHES destination.
text = main.read_text(encoding="utf-8")
target = "startActivity(Intent(this, PatchesActivity::class.java))"
if target not in text:
    import re
    text, count = re.subn(
        r"startActivity\(Intent\(this, (?:VmPatchDialogActivity|KoxPatchManagerActivity)::class.java\)\)",
        target,
        text,
        count=1,
    )
    if count != 1:
        raise SystemExit("Cannot identify the PATCHES launcher route; refusing unsafe edit")
    main.write_text(text, encoding="utf-8")

# Do not add a parallel importer: PatchesActivity already opens the full
# upstream PatchImportActivity with archive/folder selection, scan summary,
# install selection, progress, verification and transactional rollback.
manifest_text = manifest.read_text(encoding="utf-8")
if 'android:name=".PatchesActivity"' not in manifest_text:
    raise SystemExit("PatchesActivity is not registered in AndroidManifest.xml")
if 'android:name=".PatchImportActivity"' not in manifest_text:
    raise SystemExit("PatchImportActivity is not registered in AndroidManifest.xml")

checks = {
    "PATCHES launcher opens upstream dashboard": target in text,
    "archive/folder scanner present": (src / "patch/PatchScanner.kt").is_file(),
    "STFS/CON reader present": (src / "patch/StfsReader.kt").is_file() and (src / "patch/StfsPackage.kt").is_file(),
    "transactional installer present": (src / "patch/install/PatchInstaller.kt").is_file(),
    "import activity registered": 'android:name=".PatchImportActivity"' in manifest_text,
}
for label, ok in checks.items():
    print(f"{label}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("VM patch subsystem verification failed")

# KOX path contract: gameDirectory points at the folder containing default.xex;
# the importer installs the inner CPKs and DpFileList into the sibling game
# root's dlc slot, and save payloads into its saves slots. This intentionally
# differs from VM's app-private files/patch staging directory.
install_types = src / "patch/install/InstallTypes.kt"
repository = src / "PatchesRepository.kt"
types_text = install_types.read_text(encoding="utf-8")
repository_text = repository.read_text(encoding="utf-8")
path_contract = {
    "CPK/DpFileList target is dlc/SYSTEM00000000":
        'PATCH("patch", "dlc/SYSTEM00000000")' in types_text,
    "edited-data target is saves/EDIT00000000":
        'EDITED_DATA("edit", "saves/EDIT00000000")' in types_text,
    "system-save target is saves/SYSTEM00000000":
        'SYSTEM("system", "saves/SYSTEM00000000")' in types_text,
    "configured game folder resolves to its parent game root":
        "return game.parentFile ?: SaveBackup.savesDir(ctx, prefs).parentFile" in repository_text,
}
for label, ok in path_contract.items():
    print(f"{label}: {'OK' if ok else 'MISSING'}")
if not all(path_contract.values()):
    raise SystemExit("KOX patch install path contract failed; refusing to build")

print("KOX patch dashboard, STFS importer and KOX game-root install paths verified.")
