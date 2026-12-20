#!/usr/bin/env python3
"""Install the KOX private patch inbox into the checked-out Android source."""
from pathlib import Path

root = Path("upstream/android/app/src/main/java/com/pes2017/recomp")
root.mkdir(parents=True, exist_ok=True)
helper = Path("kox-patch-library/KoxPatchLibrary.kt").read_text(encoding="utf-8")
(root / "KoxPatchLibrary.kt").write_text(helper, encoding="utf-8")

spec = root / "PatchSourceSpec.kt"
text = spec.read_text(encoding="utf-8")
old_archive = """Kind.ARCHIVE -> PatchSources.fromDocument(
            context,
            uri ?: throw IllegalArgumentException("archive source has no URI"),
            displayName,
            password,
        )"""
new_archive = """Kind.ARCHIVE -> PatchSources.fromFile(
            KoxPatchLibrary.stageDocument(
                context,
                uri ?: throw IllegalArgumentException("archive source has no URI"),
                displayName,
            ),
            password,
        )"""
old_tree = """Kind.TREE -> PatchSources.fromTree(
            context,
            tree ?: throw IllegalArgumentException("folder source has no tree URI"),
            displayName,
            password,
        )"""
new_tree = """Kind.TREE -> PatchSources.fromFile(
            KoxPatchLibrary.stageTree(
                context,
                tree ?: throw IllegalArgumentException("folder source has no tree URI"),
                displayName,
            ),
            password,
        )"""
for old, new, label in (
    (old_archive, new_archive, "document import"),
    (old_tree, new_tree, "folder/multipart import"),
):
    if old in text:
        text = text.replace(old, new, 1)
    elif new not in text:
        raise SystemExit(f"Cannot safely patch PatchSourceSpec: {label} route not found")
spec.write_text(text, encoding="utf-8")
print("KOX private patch inbox integrated: files/patch/imports")
print("Archive and folder sources are staged before scan and service installation.")
