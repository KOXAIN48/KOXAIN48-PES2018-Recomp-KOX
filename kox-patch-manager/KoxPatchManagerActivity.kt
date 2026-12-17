package com.pes2017.recomp

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.documentfile.provider.DocumentFile
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.MessageDigest
import java.util.zip.ZipInputStream

/** Loose CPK manager. It stages imports privately and only swaps DLC after backup. */
class KoxPatchManagerActivity : AppCompatActivity() {
    private val staged = linkedMapOf<String, File>()
    private var priorityOrder: List<String>? = null
    private lateinit var status: TextView
    private val stage get() = File(filesDir, "kox-patch-manager/imports")
    private val backup get() = File(filesDir, "kox-patch-manager/backup")
    private val gameDir get() = Prefs(this).gameDirectory.let { if (it.isBlank()) null else File(it) }
    private val target get() = gameDir?.parentFile?.let { File(it, "dlc/SYSTEM00000000") }

    private val pickFile = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) importDocument(uri)
    }
    private val pickFolder = registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) importTree(uri)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        stage.mkdirs()
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(18), dp(18), dp(18), dp(18)) }
        root.addView(TextView(this).apply { text = "KOX PATCH MANAGER"; textSize = 23f; setTextColor(0xff10294d.toInt()) })
        status = TextView(this).apply { textSize = 13f; setPadding(0, dp(10), 0, dp(12)); setOnClickListener { managePriority() } }
        root.addView(status)
        addButton(root, "IMPORT .CPK / .ZIP") { pickFile.launch(arrayOf("*/*")) }
        addButton(root, "IMPORT FOLDER") { pickFolder.launch(null) }
        addButton(root, "MANAGE PRIORITY") { managePriority() }
        addButton(root, "APPLY PATCHES (BACKUP FIRST)") { confirmApply() }
        addButton(root, "RESTORE BACKUP") { confirmRestore() }
        addButton(root, "XBOX CON PATCH INSTALLER") { startActivity(Intent(this, PatchesActivity::class.java)) }
        addButton(root, "BACK") { finish() }
        setContentView(ScrollView(this).apply { addView(root) })
        render()
    }

    private fun addButton(root: LinearLayout, label: String, action: () -> Unit) {
        root.addView(Button(this).apply { text = label; isAllCaps = false; setOnClickListener { action() } },
            LinearLayout.LayoutParams(-1, ViewGroup.LayoutParams.WRAP_CONTENT).apply { bottomMargin = dp(6) })
    }

    private fun importDocument(uri: Uri) {
        val name = DocumentFile.fromSingleUri(this, uri)?.name ?: "import"
        val skipped = mutableListOf<String>()
        var imported = 0
        try {
            when {
                name.endsWith(".cpk", true) -> {
                    val result = importCandidate(name) { out ->
                        contentResolver.openInputStream(uri)?.use { input -> out.outputStream().use { input.copyTo(it) } }
                            ?: error("Cannot read file")
                    }
                    if (result == null) imported++ else skipped += "$name: $result"
                }
                name.endsWith(".zip", true) -> {
                    contentResolver.openInputStream(uri)?.use { input ->
                        ZipInputStream(input).use { zip ->
                            while (true) {
                                val entry = zip.nextEntry ?: break
                                if (!entry.isDirectory && entry.name.endsWith(".cpk", true)) {
                                    val entryName = entry.name.substringAfterLast('/')
                                    try {
                                        val result = importCandidate(entryName) { out ->
                                            out.outputStream().use { zip.copyTo(it) }
                                        }
                                        if (result == null) imported++ else skipped += "$entryName: $result"
                                    } catch (t: Throwable) {
                                        skipped += "$entryName: \${t.message ?: "invalid file"}"
                                    }
                                }
                                zip.closeEntry()
                            }
                        }
                    } ?: error("Cannot read ZIP")
                }
                else -> error("Choose .CPK or .ZIP")
            }
            render()
            toast(importSummary(imported, skipped))
        } catch (t: Throwable) {
            toast("Import failed: \${t.message}")
        }
    }

    private fun importTree(uri: Uri) {
        try {
            val root = DocumentFile.fromTreeUri(this, uri) ?: error("Cannot open folder")
            var imported = 0
            val skipped = mutableListOf<String>()
            fun walk(dir: DocumentFile) {
                val children = try { dir.listFiles() } catch (t: Throwable) {
                    skipped += "\${dir.name ?: "Folder"}: cannot list (\${t.message ?: "access denied"})"
                    return
                }
                children.forEach { doc ->
                    if (doc.isDirectory) {
                        walk(doc)
                    } else {
                        val name = doc.name ?: return@forEach
                        if (name.endsWith(".cpk", true)) {
                            try {
                                val result = importCandidate(name) { out ->
                                    contentResolver.openInputStream(doc.uri)?.use { input -> out.outputStream().use { input.copyTo(it) } }
                                        ?: error("Cannot read file")
                                }
                                if (result == null) imported++ else skipped += "$name: $result"
                            } catch (t: Throwable) {
                                skipped += "$name: \${t.message ?: "invalid file"}"
                            }
                        }
                    }
                }
            }
            walk(root)
            render()
            toast(importSummary(imported, skipped))
        } catch (t: Throwable) {
            toast("Folder import failed: \${t.message}")
        }
    }

    /** Stage into a unique temp file; never overwrite an existing staged CPK. */
    private fun importCandidate(rawName: String, copy: (File) -> Unit): String? {
        val name = try { safeName(rawName) } catch (t: Throwable) {
            return t.message ?: "Unsafe filename"
        }
        stage.mkdirs()
        val temp = File.createTempFile("kox_import_", ".tmp", stage)
        try {
            copy(temp)
            validateCpk(temp)
            val key = name.lowercase()
            val old = staged[key] ?: File(stage, name).takeIf { it.isFile && it != temp }
            if (old != null) {
                return if (sha256(old) == sha256(temp)) "already imported (identical file)"
                else "filename conflict; existing file preserved"
            }
            val destination = File(stage, name)
            if (destination.exists()) return "filename already exists; existing file preserved"
            check(temp.renameTo(destination)) { "Could not stage file" }
            staged[key] = destination
            priorityOrder = null
            return null
        } finally {
            if (temp.exists()) temp.delete()
        }
    }

    private fun importSummary(imported: Int, skipped: List<String>): String {
        val details = skipped.take(3).joinToString("; ")
        val extra = if (skipped.size > 3) " (+\${skipped.size - 3} more)" else ""
        return buildString {
            append("Imported: $imported CPK")
            if (skipped.isNotEmpty()) {
                append(" | Skipped: \${skipped.size}")
                if (details.isNotBlank()) append(" — $details$extra")
            }
            if (imported == 0 && skipped.isEmpty()) append(" | No CPK files found")
        }
    }

    private fun validateCpk(file: File) {
        require(file.isFile && file.length() >= 16) { "CPK is empty or truncated" }
        FileInputStream(file).use { input ->
            val head = ByteArray(4)
            require(input.read(head) == 4 && String(head, Charsets.US_ASCII) == "CPK ") {
                "not a CriPak CPK (missing CPK signature)"
            }
        }
    }

    private fun safeName(raw: String): String {
        val name = raw.substringAfterLast('/').substringAfterLast('\\').trim()
        require(name.matches(Regex("[A-Za-z0-9_. -]{1,120}")) && name.endsWith(".cpk", true)) {
            "unsafe CPK filename"
        }
        return name
    }

    private fun sha256(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        FileInputStream(file).use { input ->
            val buffer = ByteArray(64 * 1024)
            while (true) { val n = input.read(buffer); if (n < 0) break; digest.update(buffer, 0, n) }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    private fun managePriority() {
        val names = staged.keys.toList()
        if (names.isEmpty()) { toast("Import CPK files first"); return }
        AlertDialog.Builder(this).setTitle("Choose CPK to move")
            .setItems(names.toTypedArray()) { _, index ->
                val choices = arrayOf("Move up (higher priority)", "Move down (lower priority)", "Remove from staged list")
                AlertDialog.Builder(this).setTitle(names[index]).setItems(choices) { _, action ->
                    val order = staged.keys.toMutableList()
                    when (action) {
                        0 -> if (index > 0) java.util.Collections.swap(order, index, index - 1)
                        1 -> if (index < order.lastIndex) java.util.Collections.swap(order, index, index + 1)
                        2 -> { staged.remove(names[index]); priorityOrder = null; render(); return@setItems }
                    }
                    val values = order.mapNotNull { staged[it] }
                    staged.clear(); values.forEach { staged[it.name.lowercase()] = it }
                    priorityOrder = staged.keys.toList()
                    render()
                }.show()
            }.show()
    }

    private fun render() {
        status.text = buildString {
            append("Staged CPKs: ${staged.size}\n")
            append("Tap this list or MANAGE PRIORITY to change load order.\n")
            append("Destination: ${target?.absolutePath ?: "Select game folder first"}\n")
            staged.values.forEachIndexed { i, file ->
                append("${i + 1}. ${file.name} — ${android.text.format.Formatter.formatFileSize(this@KoxPatchManagerActivity, file.length())}\n")
            }
        }
    }

    private fun confirmApply() {
        if (SaveBackup.gameRunning(this)) { toast("Close the game before applying"); return }
        val dest = target ?: run { toast("Select the game folder first"); return }
        if (staged.isEmpty()) { toast("Import at least one CPK"); return }
        AlertDialog.Builder(this).setTitle("Apply CPK patches?")
            .setMessage("The current dlc/SYSTEM00000000 folder will be backed up before replacement. The staged CPKs and generated DpFileList.bin will then be installed.")
            .setNegativeButton("CANCEL", null).setPositiveButton("BACK UP & APPLY") { _, _ -> applyNow(dest) }.show()
    }

    private fun applyNow(dest: File) {
        try {
            val parent = dest.parentFile ?: error("Invalid DLC destination")
            val manager = File(filesDir, "kox-patch-manager").apply { mkdirs() }
            if (backup.exists()) backup.deleteRecursively()
            if (dest.exists()) copyTree(dest, backup)
            val temp = File(parent, "SYSTEM00000000.kox-staging")
            if (temp.exists()) temp.deleteRecursively()
            temp.mkdirs()
            val ordered = staged.values.toList()
            ordered.forEach { src -> FileInputStream(src).use { input ->
                FileOutputStream(File(temp, src.name)).use { input.copyTo(it) }
            } }
            FileOutputStream(File(temp, "DpFileList.bin")).use { out ->
                ordered.forEachIndexed { index, file ->
                    val name = file.name.toByteArray(Charsets.ISO_8859_1)
                    require(name.size <= 32) { "CPK name exceeds 32 bytes: ${file.name}" }
                    val record = ByteBuffer.allocate(48).order(ByteOrder.BIG_ENDIAN)
                    record.putInt(0x262); record.putInt(ordered.size - index)
                    record.putInt(100); record.putInt(101); record.put(name)
                    out.write(record.array())
                }
            }
            validateDpFileList(File(temp, "DpFileList.bin"), ordered)
            if (dest.exists()) dest.deleteRecursively()
            check(temp.renameTo(dest)) { "Unable to activate staged DLC folder" }
            toast("Installed ${ordered.size} CPK files. Previous DLC backup saved.")
        } catch (t: Throwable) { toast("Apply failed: ${t.message}. Backup remains available.") }
    }

    private fun validateDpFileList(file: File, cpks: List<File>) {
        val bytes = file.readBytes()
        require(bytes.size == cpks.size * 48) { "DpFileList length mismatch" }
        cpks.forEachIndexed { i, cpk ->
            val b = ByteBuffer.wrap(bytes, i * 48, 48).order(ByteOrder.BIG_ENDIAN)
            require(b.int == 0x262 && b.int == cpks.size - i && b.int == 100 && b.int == 101) { "Invalid DpFileList record $i" }
            val name = String(bytes.copyOfRange(i * 48 + 16, i * 48 + 48), Charsets.ISO_8859_1).substringBefore('\u0000')
            require(name.equals(cpk.name, true)) { "DpFileList entry does not match ${cpk.name}" }
        }
    }

    private fun confirmRestore() {
        if (SaveBackup.gameRunning(this)) { toast("Close the game before restoring"); return }
        if (!backup.isDirectory) { toast("No backup available"); return }
        AlertDialog.Builder(this).setTitle("Restore previous DLC?")
            .setMessage("The current DLC folder will be replaced by the saved backup.")
            .setNegativeButton("CANCEL", null).setPositiveButton("RESTORE") { _, _ -> restoreNow() }.show()
    }

    private fun restoreNow() {
        try {
            val dest = target ?: error("Select game folder first")
            val temp = File(dest.parentFile, "SYSTEM00000000.kox-restore")
            if (temp.exists()) temp.deleteRecursively()
            copyTree(backup, temp)
            if (dest.exists()) dest.deleteRecursively()
            check(temp.renameTo(dest)) { "Could not restore backup" }
            toast("Previous DLC restored")
        } catch (t: Throwable) { toast("Restore failed: ${t.message}") }
    }

    private fun copyTree(from: File, to: File) {
        if (from.isDirectory) { to.mkdirs(); from.listFiles()?.forEach { copyTree(it, File(to, it.name)) } }
        else { to.parentFile?.mkdirs(); FileInputStream(from).use { input -> FileOutputStream(to).use { input.copyTo(it) } } }
    }

    private fun toast(message: String) =
        android.widget.Toast.makeText(this, message, android.widget.Toast.LENGTH_LONG).show()
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()
}
