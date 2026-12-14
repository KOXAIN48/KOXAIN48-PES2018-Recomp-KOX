package com.pes2017.recomp

import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import com.pes2017.recomp.patch.KoxPatchLibrary
import com.pes2017.recomp.patch.install.InstallSlot
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.util.Locale
import kotlin.concurrent.thread

/** A standalone multi-entry patch library. The active game slot is changed only by Apply. */
class KoxPatchLibraryActivity : AppCompatActivity() {
    private lateinit var library: KoxPatchLibrary
    private lateinit var list: LinearLayout
    private lateinit var status: TextView
    private var busy = false
    private val panelColor = 0xff142545.toInt()
    private val goldColor = 0xffffd34e.toInt()
    private val mutedColor = 0xffaab7ce.toInt()

    private val folderPicker = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode != RESULT_OK) return@registerForActivityResult
        val path = result.data?.getStringExtra(FileBrowserActivity.EXTRA_PATH) ?: return@registerForActivityResult
        val folder = File(path)
        if (!folder.isDirectory) { toast("Folder patch tidak valid."); return@registerForActivityResult }
        runBusy("Mengimpor patch…") {
            library.importFolder(folder, folder.name)
            "Patch berhasil ditambahkan ke Library."
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = 0xff09152b.toInt()
        window.navigationBarColor = 0xff09152b.toInt()
        val navy = 0xff0b1932.toInt()
                val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(18), dp(14), dp(18), dp(18))
            setBackgroundColor(navy)
        }
        val header = TextView(this).apply {
            text = "KOX PATCH LIBRARY"
            textSize = 22f
            setTextColor(goldColor)
            setTypeface(null, 1)
            letterSpacing = 0.08f
        }
        val subtitle = TextView(this).apply {
            text = "PATCH MANAGER  •  PES2018 RECOMP"
            textSize = 11f
            setTextColor(mutedColor)
            setPadding(0, dp(2), 0, dp(10))
        }
        status = TextView(this).apply {
            textSize = 13f
            setTextColor(0xffe7edf7.toInt())
            setPadding(dp(12), dp(10), dp(12), dp(10))
            setBackgroundColor(panelColor)
        }
        val actions = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        actions.addView(actionButton("IMPORT FOLDER") { folderPicker.launch(Intent(this, FileBrowserActivity::class.java)) }, LinearLayout.LayoutParams(0, -2, 1f))
        actions.addView(actionButton("APPLY") { confirmApply() }, LinearLayout.LayoutParams(0, -2, 1f))
        list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        val scroll = ScrollView(this).apply { addView(list) }
        root.addView(header); root.addView(subtitle); root.addView(status); root.addView(actions)
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        root.addView(actionButton("KEMBALI") { finish() })
        setContentView(root)
        val libraryRoot = File(filesDir, "kox-patch-library")
        library = KoxPatchLibrary(libraryRoot)
        render()
    }

    private fun render() {
        list.removeAllViews()
        val snapshot = library.snapshot()
        status.text = "${snapshot.patches.size} patch • ${snapshot.enabledCpkCount} CPK aktif • Konflik: ${snapshot.conflicts.size}\nUrutan teratas memiliki prioritas lebih tinggi."
        snapshot.conflicts.forEach { conflict ->
            addLabel("KONFLIK: ${conflict.cpkName} — prioritas: ${conflict.winnerPatch}; tertimpa: ${conflict.shadowedPatches.joinToString()}")
        }
        if (snapshot.patches.isEmpty()) addLabel("Belum ada patch. Pilih IMPORT FOLDER dan arahkan ke folder hasil ekstrak yang berisi CPK serta DpFileList.bin.")
        snapshot.patches.forEachIndexed { index, patch ->
            val card = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(12), dp(10), dp(12), dp(10)); setBackgroundColor(panelColor) }
            val title = TextView(this).apply { text = patch.name; textSize = 17f; setTextColor(goldColor); setTypeface(null, 1) }
            val meta = TextView(this).apply { text = "${patch.cpks.size} CPK • DpFileList: ${if (patch.hasDpFileList) "ADA" else "TIDAK ADA"}"; textSize = 12f; setTextColor(mutedColor); setPadding(0, dp(4), 0, dp(8)) }
            val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
            row.addView(actionButton(if (patch.enabled) "ON" else "OFF") { library.setEnabled(patch.id, !patch.enabled); render() }, LinearLayout.LayoutParams(0, -2, 1f))
            row.addView(actionButton("↑") { library.move(patch.id, -1); render() }, LinearLayout.LayoutParams(0, -2, 0.5f))
            row.addView(actionButton("↓") { library.move(patch.id, 1); render() }, LinearLayout.LayoutParams(0, -2, 0.5f))
            row.addView(actionButton("HAPUS") { confirmRemove(patch.id, patch.name) }, LinearLayout.LayoutParams(0, -2, 1f))
            card.addView(title); card.addView(meta); card.addView(row)
            list.addView(card, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) })
        }
    }

    private fun confirmRemove(id: String, name: String) {
        AlertDialog.Builder(this).setTitle("Hapus patch?")
            .setMessage("Hapus $name dari Library? File sumber di luar Library tidak diubah.")
            .setNegativeButton("BATAL", null).setPositiveButton("HAPUS") { _, _ -> library.remove(id); render() }.show()
    }

    private fun confirmApply() {
        val enabled = library.snapshot().patches.filter { it.enabled }
        if (enabled.isEmpty()) { toast("Aktifkan minimal satu patch."); return }
        AlertDialog.Builder(this).setTitle("Terapkan Patch Library?")
            .setMessage("Patch aktif akan digabung dan mengganti slot PATCH game. Salinan slot sebelumnya disimpan sebagai backup. Tutup game sebelum menerapkan.")
            .setNegativeButton("BATAL", null).setPositiveButton("TERAPKAN") { _, _ -> applyLibrary() }.show()
    }

    private fun applyLibrary() {
        if (busy) return
        val prefs = Prefs(this)
        val gameDirectory = prefs.gameDirectory
        val game = File(gameDirectory)
        val gameRoot = game.parentFile
        if (gameDirectory.isBlank() || !game.isDirectory || gameRoot == null || !File(game, "default.xex").isFile) {
            toast("Pilih folder game yang valid terlebih dahulu."); return
        }
        runBusy("Menyiapkan patch…") {
            val mergedDp = library.buildMergedDpFileList()
            val slot = File(gameRoot, InstallSlot.PATCH.relativePath)
            val stage = File(gameRoot, "patch.kox-staging")
            val backup = File(gameRoot, "patch.kox-backup-${System.currentTimeMillis()}")
            stage.deleteRecursively()
            check(stage.mkdirs()) { "Tidak bisa membuat folder staging." }
            try {
                val snap = library.snapshot()
                val seen = HashSet<String>()
                snap.patches.filter { it.enabled }.forEach { patch ->
                    patch.cpks.forEach { name ->
                        if (seen.add(name.lowercase(Locale.ROOT))) {
                            val source = File(patch.directory, name)
                            FileInputStream(source).use { input ->
                                FileOutputStream(File(stage, name)).use { output -> input.copyTo(output) }
                            }
                        }
                    }
                }
                FileOutputStream(File(stage, "DpFileList.bin")).use { it.write(mergedDp) }
                check(File(stage, "DpFileList.bin").length() == mergedDp.size.toLong()) { "Verifikasi DpFileList gagal." }
                if (slot.exists()) check(slot.renameTo(backup)) { "Tidak bisa membuat backup slot PATCH lama." }
                if (!stage.renameTo(slot)) {
                    if (backup.exists()) backup.renameTo(slot)
                    error("Tidak bisa mengaktifkan patch baru; backup lama dipulihkan.")
                }
                "Patch diterapkan. Backup slot sebelumnya: ${if (backup.exists()) backup.name else "tidak ada"}"
            } catch (t: Throwable) {
                stage.deleteRecursively()
                if (!slot.exists() && backup.exists()) backup.renameTo(slot)
                throw t
            }
        }
    }

    private fun runBusy(message: String, work: () -> String) {
        if (busy) return
        busy = true
        status.text = message
        thread(name = "kox-patch-library") {
            val result = runCatching(work)
            runOnUiThread {
                busy = false
                result.onSuccess { toast(it) }.onFailure { toast(it.message ?: "Operasi gagal.") }
                render()
            }
        }
    }

    private fun actionButton(label: String, action: () -> Unit) = Button(this).apply {
        text = label; isAllCaps = false; setTextColor(0xff09152b.toInt()); setBackgroundColor(0xffffd34e.toInt()); setOnClickListener { if (!busy) action() }
    }
    private fun addLabel(value: String) { list.addView(TextView(this).apply { text = value; textSize = 13f; setTextColor(0xffff8585.toInt()); setPadding(dp(8), dp(8), dp(8), dp(8)) }) }
    private fun toast(value: String) = Toast.makeText(this, value, Toast.LENGTH_LONG).show()
    private fun dp(value: Int) = (value * resources.displayMetrics.density).toInt()
}
