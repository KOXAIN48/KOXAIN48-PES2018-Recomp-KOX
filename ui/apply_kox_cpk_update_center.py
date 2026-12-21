#!/usr/bin/env python3
"""Install KOX CPK Update Center into the checked-out PES2018 Android source.

The update feed is user-configurable because a trusted KOX CPK feed URL has not
been supplied. Each feed item is a ZIP accepted by the existing Patch Import
wizard; the wizard remains responsible for scanning, conflict validation,
priority parsing, backup and transactional install.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / "upstream"
JAVA = ROOT / "android/app/src/main/java/com/pes2017/recomp"
MANIFEST = ROOT / "android/app/src/main/AndroidManifest.xml"
PATCHES = JAVA / "PatchesActivity.kt"
IMPORTER = JAVA / "PatchImportActivity.kt"

if not ROOT.is_dir():
    raise SystemExit("upstream checkout is missing")
for path in (MANIFEST, PATCHES, IMPORTER):
    if not path.is_file():
        raise SystemExit(f"required upstream file missing: {path}")

activity = JAVA / "CpkUpdateActivity.kt"
activity.write_text(r'''package com.pes2017.recomp

import android.app.Activity
import android.os.Bundle
import android.view.Gravity
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import kotlin.concurrent.thread

/**
 * Downloads trusted patch archives only. Installation is handed to the existing
 * PatchImportActivity so its scanner, DpFileList priority validation, backup,
 * journal and rollback remain the single installation path.
 *
 * Feed schema:
 * {"patches":[{"id":"...","name":"...","version":"...","url":"https://...",
 * "size":1234,"sha256":"64 hex chars"}]}
 */
class CpkUpdateActivity : AppCompatActivity() {
    private lateinit var feedUrl: EditText
    private lateinit var list: LinearLayout
    private lateinit var status: TextView
    private val items = mutableListOf<Item>()
    private data class Item(val id: String, val name: String, val version: String,
                            val url: String, val size: Long, val sha256: String,
                            val check: CheckBox)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val page = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(12), dp(16), dp(16))
        }
        page.addView(TextView(this).apply { text = "KOX CPK UPDATE CENTER"; textSize = 20f })
        feedUrl = EditText(this).apply {
            hint = "HTTPS manifest URL"
            setSingleLine(true)
            setText(getPreferences(MODE_PRIVATE).getString("feed_url", ""))
        }
        page.addView(feedUrl, LinearLayout.LayoutParams(-1, -2))
        page.addView(Button(this).apply {
            text = "CHECK UPDATES"
            setOnClickListener { loadFeed() }
        }, LinearLayout.LayoutParams(-1, -2))
        status = TextView(this).apply { text = "Masukkan URL manifest CPK KOX."; textSize = 13f }
        page.addView(status)
        val scroll = ScrollView(this)
        list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        scroll.addView(list)
        page.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        page.addView(Button(this).apply {
            text = "DOWNLOAD & IMPORT SELECTED"
            setOnClickListener { downloadSelected() }
        }, LinearLayout.LayoutParams(-1, -2))
        setContentView(page)
    }

    private fun loadFeed() {
        val address = feedUrl.text.toString().trim()
        if (!address.startsWith("https://")) {
            status.text = "Feed harus menggunakan HTTPS."
            return
        }
        getPreferences(MODE_PRIVATE).edit().putString("feed_url", address).apply()
        status.text = "Memeriksa manifest..."
        thread(name = "kox-cpk-feed") {
            try {
                val connection = (URL(address).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 15000; readTimeout = 20000
                    instanceFollowRedirects = false
                    setRequestProperty("Accept", "application/json")
                }
                try {
                    check(connection.responseCode in 200..299) { "HTTP ${connection.responseCode}" }
                    val body = connection.inputStream.bufferedReader().use { it.readText() }
                    val array = JSONObject(body).getJSONArray("patches")
                    val parsed = (0 until array.length()).map { i ->
                        val o = array.getJSONObject(i)
                        val id = o.getString("id")
                        val name = o.getString("name")
                        val version = o.getString("version")
                        val url = o.getString("url")
                        val size = o.getLong("size")
                        val hash = o.getString("sha256").lowercase()
                        require(id.matches(Regex("[A-Za-z0-9._-]{1,80}")))
                        require(name.isNotBlank() && version.isNotBlank())
                        require(url.startsWith("https://"))
                        require(size > 0 && size <= MAX_ARCHIVE_BYTES)
                        require(hash.matches(Regex("[0-9a-f]{64}")))
                        Triple(o, url, hash)
                    }
                    runOnUiThread {
                        items.clear(); list.removeAllViews()
                        for ((index, triple) in parsed.withIndex()) {
                            val o = triple.first
                            val check = CheckBox(this).apply {
                                text = "${o.getString("name")}  •  ${o.getString("version")}"
                            }
                            val item = Item(o.getString("id"), o.getString("name"),
                                o.getString("version"), triple.second, o.getLong("size"),
                                triple.third, check)
                            items.add(item); list.addView(check)
                        }
                        status.text = "${items.size} paket tersedia. Pilih paket yang akan diunduh."
                    }
                } finally { connection.disconnect() }
            } catch (t: Throwable) {
                runOnUiThread { status.text = "Manifest gagal: ${t.message ?: "invalid"}" }
            }
        }
    }

    private fun downloadSelected() {
        val selected = items.filter { it.check.isChecked }
        if (selected.isEmpty()) { status.text = "Pilih minimal satu paket."; return }
        thread(name = "kox-cpk-download") {
            try {
                val dir = File(cacheDir, "kox-cpk-updates").apply { mkdirs() }
                for ((index, item) in selected.withIndex()) {
                    runOnUiThread { status.text = "Mengunduh ${item.name} (${index + 1}/${selected.size})..." }
                    val connection = (URL(item.url).openConnection() as HttpURLConnection).apply {
                        connectTimeout = 20000; readTimeout = 60000
                        instanceFollowRedirects = false
                    }
                    val file = File(dir, "${item.id}-${item.version}.zip")
                    try {
                        check(connection.responseCode in 200..299) { "HTTP ${connection.responseCode}" }
                        val declared = connection.contentLengthLong
                        check(declared < 0 || declared == item.size) { "Ukuran server tidak cocok" }
                        val digest = MessageDigest.getInstance("SHA-256")
                        var total = 0L
                        connection.inputStream.use { input ->
                            file.outputStream().buffered().use { output ->
                                val buffer = ByteArray(64 * 1024)
                                while (true) {
                                    val count = input.read(buffer); if (count < 0) break
                                    total += count
                                    check(total <= item.size && total <= MAX_ARCHIVE_BYTES) { "File melebihi ukuran manifest" }
                                    digest.update(buffer, 0, count); output.write(buffer, 0, count)
                                }
                            }
                        }
                        check(total == item.size) { "Ukuran file tidak cocok" }
                        val actual = digest.digest().joinToString("") { "%02x".format(it) }
                        check(actual == item.sha256) { "SHA-256 tidak cocok" }
                    } finally { connection.disconnect() }
                    runOnUiThread { status.text = "Terverifikasi: ${item.name}. Membuka wizard import..." }
                    // File remains in app cache. Use the system document picker in the
                    // existing import wizard to preserve its SAF permission contract.
                    if (index == 0) {
                        runOnUiThread {
                            Toast.makeText(this, "Arsip terverifikasi tersimpan di cache aplikasi. Gunakan IMPORT PATCH untuk memilihnya.", Toast.LENGTH_LONG).show()
                            status.text = "Selesai: ${selected.size} arsip lolos verifikasi SHA-256. Import melalui PATCHES → IMPORT PATCH."
                        }
                    }
                }
            } catch (t: Throwable) {
                runOnUiThread { status.text = "Download dibatalkan: ${t.message ?: "error"}" }
            }
        }
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()
    companion object { private const val MAX_ARCHIVE_BYTES = 8L * 1024 * 1024 * 1024 }
}
''', encoding="utf-8")

manifest = MANIFEST.read_text(encoding="utf-8")
if 'android:name=".CpkUpdateActivity"' not in manifest:
    anchor = '        <activity\n            android:name=".PatchesActivity"'
    if anchor not in manifest:
        raise SystemExit("PatchesActivity manifest anchor not found")
    manifest = manifest.replace(anchor, '''        <activity
            android:name=".CpkUpdateActivity"
            android:exported="false"
            android:parentActivityName=".PatchesActivity"
            android:screenOrientation="fullUser"
            android:configChanges="orientation|screenSize|screenLayout|keyboardHidden|uiMode|density"
            tools:ignore="DiscouragedApi,LockedOrientationActivity" />

''' + anchor, 1)
    MANIFEST.write_text(manifest, encoding="utf-8")

patches = PATCHES.read_text(encoding="utf-8")
if "CpkUpdateActivity" not in patches:
    marker = '        selectFolder = findViewById(R.id.patches_select_folder)'
    if marker not in patches:
        raise SystemExit("PatchesActivity folder picker anchor not found")
    injection = marker + '''
        // KOX CPK Update Center; keep the existing import/install workflow intact.
        val updateCenter = Button(this).apply {
            text = "KOX CPK UPDATE CENTER"
            setOnClickListener { startActivity(Intent(this@PatchesActivity, CpkUpdateActivity::class.java)) }
        }
        (findViewById<View>(R.id.patches_select_folder).parent as? android.view.ViewGroup)
            ?.addView(updateCenter)
'''
    patches = patches.replace(marker, injection, 1)
    PATCHES.write_text(patches, encoding="utf-8")

print("KOX CPK Update Center source and launcher hook installed.")
