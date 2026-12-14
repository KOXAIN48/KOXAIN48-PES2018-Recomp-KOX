package com.pes2017.recomp

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.widget.*
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.documentfile.provider.DocumentFile
import java.io.*
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.zip.ZipInputStream

class KoxJpPatchLibraryActivity : AppCompatActivity() {
    private val library by lazy { File(filesDir, "kox-jp-patch-library").apply { mkdirs() } }
    private val state by lazy { getSharedPreferences("kox_jp_patch_library", MODE_PRIVATE) }
    private lateinit var rows: LinearLayout
    private lateinit var status: TextView

    private val folders = registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) { runCatching { contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) }; importFolder(uri) }
    }
    private val files = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) { runCatching { contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION) }; importFile(uri) }
    }

    override fun onCreate(savedInstanceState: Bundle?) { super.onCreate(savedInstanceState); buildUi() }

    private fun buildUi() {
        val gold = 0xFFFFD45A.toInt()
        val root = LinearLayout(this).apply { orientation = 1; setPadding(dp(18), dp(16), dp(18), dp(16)); setBackgroundColor(0xFF101D36.toInt()) }
        val head = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        head.addView(Button(this).apply { text = "‹ BACK"; setTextColor(gold); setOnClickListener { finish() } })
        head.addView(TextView(this).apply { text = "KOX PATCH LIBRARY\nPES2018 RECOMP"; textSize = 20f; setTextColor(gold); setPadding(dp(12),0,0,0) })
        root.addView(head)
        root.addView(TextView(this).apply { text = "PATCH & DATA EDIT"; textSize = 19f; setTextColor(-1); setPadding(0,dp(18),0,dp(8)) })
        root.addView(Button(this).apply { text = "＋ TAMBAH PATCH"; textSize = 16f; setTextColor(0xFF101D36.toInt()); setBackgroundColor(gold); setOnClickListener { chooseSource() } }, LinearLayout.LayoutParams(-1,dp(52)))
        status = TextView(this).apply { setTextColor(0xFFB6C2D5.toInt()); setPadding(0,dp(12),0,dp(8)) }
        root.addView(status)
        val scroll = ScrollView(this)
        rows = LinearLayout(this).apply { orientation = 1 }
        scroll.addView(rows)
        root.addView(scroll, LinearLayout.LayoutParams(-1,0,1f))
        setContentView(root)
        refresh()
    }

    private fun chooseSource() {
        AlertDialog.Builder(this).setTitle("Pilih patch")
            .setItems(arrayOf("File ZIP / CPK", "Folder hasil ekstrak")) { _, n ->
                if (n == 0) files.launch(arrayOf("*/*")) else folders.launch(null)
            }.setNegativeButton("BATAL",null).show()
    }

    private fun importFile(uri: Uri) {
        try {
            val name = displayName(uri)
            when {
                name.endsWith(".cpk",true) -> {
                    val temp = File(cacheDir,"import.cpk")
                    contentResolver.openInputStream(uri)?.use { input -> temp.outputStream().use { input.copyTo(it) } } ?: error("File tidak dapat dibaca")
                    addCpk(temp); temp.delete()
                }
                name.endsWith(".zip",true) -> {
                    var count = 0
                    contentResolver.openInputStream(uri)?.use { raw ->
                        ZipInputStream(raw).use { zip ->
                            while (true) {
                                val entry = zip.nextEntry ?: break
                                if (!entry.isDirectory && entry.name.endsWith(".cpk",true)) {
                                    val temp = File(cacheDir,"zip-" + count + "-" + File(entry.name).name)
                                    temp.outputStream().use { zip.copyTo(it) }; addCpk(temp); temp.delete(); count++
                                }
                                zip.closeEntry()
                            }
                        }
                    } ?: error("Arsip tidak dapat dibaca")
                    if (count == 0) error("Tidak ada CPK di dalam ZIP")
                }
                else -> error("Pilih file .CPK atau .ZIP. RAR/7Z belum didukung importer ini.")
            }
            refresh(); toast("Impor selesai")
        } catch (t: Throwable) { toast(t.message ?: "Impor gagal") }
    }

    private fun importFolder(uri: Uri) {
        try {
            val tree = DocumentFile.fromTreeUri(this,uri) ?: error("Folder tidak dapat dibuka")
            var count = 0
            fun scan(dir: DocumentFile) {
                dir.listFiles().forEach { child ->
                    if (child.isDirectory) scan(child)
                    else if (child.name?.endsWith(".cpk",true) == true) {
                        val temp = File(cacheDir,"folder-" + count + ".cpk")
                        contentResolver.openInputStream(child.uri)?.use { input -> temp.outputStream().use { input.copyTo(it) } } ?: error("Gagal membaca CPK")
                        addCpk(temp); temp.delete(); count++
                    }
                }
            }
            scan(tree); if (count == 0) error("Tidak ditemukan CPK"); refresh(); toast("Impor " + count + " CPK selesai")
        } catch (t: Throwable) { toast(t.message ?: "Impor folder gagal") }
    }

    private fun addCpk(source: File) {
        val magic = FileInputStream(source).use { String(it.readNBytes(4),Charsets.ISO_8859_1) }
        if (magic != "CPK ") error("File bukan CPK valid: " + source.name)
        val target = File(library,source.name)
        if (target.exists()) error("Nama CPK sudah ada: " + source.name)
        source.copyTo(target)
        state.edit().putBoolean("active:" + target.name,false).apply()
    }

    private fun refresh() {
        rows.removeAllViews()
        val items = library.listFiles()?.filter { it.isFile && it.name.endsWith(".cpk",true) }?.sortedBy { it.name.lowercase() }.orEmpty()
        status.text = if (items.isEmpty()) "Belum ada patch." else "Pustaka patch: " + items.size + " file"
        items.forEach { file ->
            val card = LinearLayout(this).apply { orientation = 0; gravity = Gravity.CENTER_VERTICAL; setPadding(dp(10),dp(10),dp(6),dp(10)); setBackgroundColor(0xFF1A2C4B.toInt()) }
            val info = LinearLayout(this).apply { orientation = 1 }
            info.addView(TextView(this).apply { text=file.name; textSize=15f; setTextColor(0xFFFFD45A.toInt()) })
            info.addView(TextView(this).apply { text=formatSize(file.length()) + " · CPK"; textSize=12f; setTextColor(0xFFB6C2D5.toInt()) })
            card.addView(info,LinearLayout.LayoutParams(0,-2,1f))
            card.addView(Switch(this).apply {
                isChecked = state.getBoolean("active:" + file.name,false)
                setOnCheckedChangeListener { _, checked -> state.edit().putBoolean("active:" + file.name,checked).apply(); applyPatches() }
            })
            card.addView(Button(this).apply { text="×"; setTextColor(0xFFFFD45A.toInt()); setOnClickListener {
                AlertDialog.Builder(this@KoxJpPatchLibraryActivity).setMessage("Hapus " + file.name + "?")
                    .setNegativeButton("BATAL",null).setPositiveButton("HAPUS") { _,_ -> state.edit().remove("active:" + file.name).apply(); file.delete(); applyPatches(); refresh() }.show()
            } })
            val lp=LinearLayout.LayoutParams(-1,-2); lp.bottomMargin=dp(8); rows.addView(card,lp)
        }
    }

    private fun applyPatches() {
        try {
            val game=File(Prefs(this).gameDirectory)
            if (!game.isDirectory || !File(game,"default.xex").isFile) error("Pilih folder game yang berisi default.xex")
            val target=File(game.parentFile,"dlc/SYSTEM00000000")
            val backup=File(game.parentFile,"patch-backups/kox-jp-original")
            val active=library.listFiles()?.filter { it.isFile && it.name.endsWith(".cpk",true) && state.getBoolean("active:" + it.name,false) }?.sortedBy { it.name.lowercase() }.orEmpty()
            if (!backup.exists() && target.exists() && target.listFiles()?.isNotEmpty()==true) { backup.parentFile?.mkdirs(); target.copyRecursively(backup,false) }
            if (target.exists()) target.deleteRecursively()
            target.mkdirs()
            if (active.isEmpty()) {
                if (backup.isDirectory) { target.deleteRecursively(); backup.copyRecursively(target,true) }
                toast("Semua patch dinonaktifkan"); return
            }
            active.forEach { it.copyTo(File(target,it.name),true) }
            FileOutputStream(File(target,"DpFileList.bin")).use { out ->
                active.forEachIndexed { index,file ->
                    val name=file.name.toByteArray(Charsets.ISO_8859_1)
                    require(name.size <= 31) { "Nama CPK terlalu panjang: " + file.name }
                    val b=ByteBuffer.allocate(48).order(ByteOrder.BIG_ENDIAN)
                    b.putInt(0x262); b.putInt(index); b.putInt(100); b.putInt(101); b.put(name); b.position(48); out.write(b.array())
                }
            }
            toast("Patch aktif: " + active.size + " CPK")
        } catch (t: Throwable) { toast(t.message ?: "Gagal menerapkan patch"); refresh() }
    }

    private fun displayName(uri:Uri):String {
        contentResolver.query(uri,null,null,null,null)?.use { c ->
            val i=c.getColumnIndex(android.provider.OpenableColumns.DISPLAY_NAME)
            if (i>=0 && c.moveToFirst()) return c.getString(i) ?: "patch"
        }
        return uri.lastPathSegment?.substringAfterLast('/') ?: "patch"
    }
    private fun formatSize(n:Long)=if(n>=1000000) "%.1f MB".format(n/1000000.0) else (n/1024).toString()+" KB"
    private fun dp(n:Int)=(n*resources.displayMetrics.density).toInt()
    private fun toast(s:String)=Toast.makeText(this,s,Toast.LENGTH_LONG).show()
}
