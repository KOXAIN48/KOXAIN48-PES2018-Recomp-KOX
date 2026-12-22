#!/usr/bin/env python3
"""Add multi-select SAF import for loose patch package files to the VM patch wizard.

Selected files are staged into an app-private directory and then passed through
the existing PatchScanner -> PatchPlan -> transactional PatchInstaller pipeline.
No direct writes to the live game directory are introduced here.
"""
from pathlib import Path

root = Path("upstream/android/app/src/main")
activity = root / "java/com/pes2017/recomp/PatchImportActivity.kt"
layout = root / "res/layout/activity_patch_import.xml"
if not activity.is_file() or not layout.is_file():
    raise SystemExit("PatchImportActivity or activity_patch_import.xml is missing")

k = activity.read_text(encoding="utf-8")
x = layout.read_text(encoding="utf-8")

picker_anchor = """    private val folderPick = registerForActivityResult(
        ActivityResultContracts.OpenDocumentTree(),
    ) { uri ->
        if (uri == null) return@registerForActivityResult
        takePersistable(uri)
        val name = treeName(uri)
        startScan(
            PatchSourceSpec(
                kind = PatchSourceSpec.Kind.TREE,
                tree = uri,
                displayName = name,
            ),
        )
    }
"""
picker_add = picker_anchor + """
    // Select several extracted STFS package files (for example CPK and
    // DpFileList CON containers) without first building a ZIP archive.
    private val directFilesPick = registerForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments(),
    ) { uris ->
        if (uris.isEmpty()) return@registerForActivityResult
        try {
            uris.forEach { uri -> takePersistable(uri) }
            val named = uris.map { uri -> uri to documentName(uri) }
            val staged = KoxPatchLibrary.stageDocuments(this, named)
            startScan(
                PatchSourceSpec(
                    kind = PatchSourceSpec.Kind.PATH,
                    path = staged.absolutePath,
                    displayName = "${uris.size} selected patch file(s)",
                ),
            )
        } catch (error: Throwable) {
            showResult(ResultKind.FAILED, error.message ?: error.toString())
        }
    }
"""
if "private val directFilesPick =" not in k:
    if picker_anchor not in k:
        raise SystemExit("Folder picker anchor changed; refusing unsafe patch")
    k = k.replace(picker_anchor, picker_add, 1)

listener_anchor = """        findViewById<Button>(R.id.pick_multipart).setOnClickListener { folderPick.launch(null) }
"""
listener_add = listener_anchor + """        findViewById<Button>(R.id.pick_direct_files).setOnClickListener {
            directFilesPick.launch(arrayOf("*/*"))
        }
"""
if "R.id.pick_direct_files" not in k:
    if listener_anchor not in k:
        raise SystemExit("Patch picker listener anchor changed; refusing unsafe patch")
    k = k.replace(listener_anchor, listener_add, 1)

button_anchor = """                        <Button
                            android:id="@+id/pick_multipart"
                            style="@style/ActionButton"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:layout_marginTop="6dp"
                            android:text="@string/patch_import_multipart" />
"""
button_add = button_anchor + """
                        <Button
                            android:id="@+id/pick_direct_files"
                            style="@style/ActionButton"
                            android:layout_width="match_parent"
                            android:layout_height="wrap_content"
                            android:layout_marginTop="6dp"
                            android:text="Pilih File Patch Langsung" />
"""
if '@+id/pick_direct_files' not in x:
    if button_anchor not in x:
        raise SystemExit("Patch import layout anchor changed; refusing unsafe patch")
    x = x.replace(button_anchor, button_add, 1)

activity.write_text(k, encoding="utf-8")
layout.write_text(x, encoding="utf-8")
print("Direct multi-file patch picker integrated.")
print("Selected files are staged privately and scanned by the existing STFS/title/DpFileList validator.")
print("Installation continues through the existing transactional installer and backup/rollback.")
