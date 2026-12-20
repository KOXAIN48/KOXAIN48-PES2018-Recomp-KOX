#!/usr/bin/env python3
"""Add a real Settings shortcut for the existing Konami 1.05 patch installer."""
from pathlib import Path

root = Path("upstream/android/app/src/main")
kt = root / "java/com/pes2017/recomp/SettingsActivity.kt"
xml = root / "res/layout/activity_settings.xml"
k = kt.read_text(encoding="utf-8")
x = xml.read_text(encoding="utf-8")

# Extend the existing tab/page arrays without changing the graphics/controls/advanced pages.
old_constants = """        const val TAB_ADVANCED = 2
        const val TAB_FILES = 3"""
new_constants = """        const val TAB_ADVANCED = 2
        const val TAB_PACKAGE = 3
        const val TAB_FILES = 4"""
if old_constants in k:
    k = k.replace(old_constants, new_constants, 1)
elif new_constants not in k:
    raise SystemExit("Settings tab constants changed; refusing unsafe patch")

old_tabs = """listOf(R.id.tab_graphics, R.id.tab_controls, R.id.tab_advanced, R.id.tab_files)"""
new_tabs = """listOf(R.id.tab_graphics, R.id.tab_controls, R.id.tab_advanced, R.id.tab_package, R.id.tab_files)"""
old_pages = """listOf(R.id.page_graphics, R.id.page_controls, R.id.page_advanced, R.id.page_files)"""
new_pages = """listOf(R.id.page_graphics, R.id.page_controls, R.id.page_advanced, R.id.page_package, R.id.page_files)"""
if old_tabs in k: k = k.replace(old_tabs, new_tabs, 1)
elif new_tabs not in k: raise SystemExit("Settings tab list changed; refusing unsafe patch")
if old_pages in k: k = k.replace(old_pages, new_pages, 1)
elif new_pages not in k: raise SystemExit("Settings page list changed; refusing unsafe patch")

listener = """        findViewById<Button>(R.id.install_game).setOnClickListener {
            startActivity(Intent(this, InstallActivity::class.java))
        }"""
package_listener = listener + """

        // Package 1.05 is a game data pack, not an APK update. Reuse the
        // existing archive/folder scanner and transactional PATCH installer.
        findViewById<Button>(R.id.install_package_105).setOnClickListener {
            startActivity(
                Intent(this, PatchImportActivity::class.java)
                    .putExtra(PatchImportActivity.EXTRA_SLOT, PatchesRepository.SLOT_PATCH)
                    .putExtra(PatchImportActivity.EXTRA_BACKUP, PatchesRepository.BackupPolicy.KEEP.name),
            )
        }
        val packageStatus: TextView = findViewById(R.id.package_105_status)
        PatchesDashboard.load(this) { snapshot ->
            if (!isFinishing && !isDestroyed) {
                val installed = snapshot.state.patch
                packageStatus.text = if (installed == null) {
                    "Belum ada data pack terpasang. Pilih paket Konami 1.05 yang sesuai dengan versi game."
                } else {
                    "Data pack terdeteksi: ${installed.name} · ${if (installed.complete) "terpasang lengkap" else "perlu pemeriksaan"}"
                }
            }
        }"""
if listener in k:
    k = k.replace(listener, package_listener, 1)
elif "R.id.install_package_105" not in k:
    raise SystemExit("Install game listener anchor missing; refusing unsafe patch")

tab_anchor = """        <Button
            android:id="@+id/tab_files"
            style="@style/TabEntry"
            android:text="@string/tab_files" />"""
tab_insert = """        <Button
            android:id="@+id/tab_package"
            style="@style/TabEntry"
            android:text="Paket 1.05" />

""" + tab_anchor
if tab_anchor in x:
    x = x.replace(tab_anchor, tab_insert, 1)
elif '@+id/tab_package' not in x:
    raise SystemExit("Settings tab XML anchor missing; refusing unsafe patch")

page_anchor = """            <!-- GAME FILES: where the game is, the saves, what the app keeps. -->"""
package_page = """            <!-- KONAMI DATA PACK 1.05: routes into the real patch import/scan/install pipeline. -->
            <LinearLayout
                android:id="@+id/page_package"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:orientation="vertical">

                <TextView
                    style="@style/SectionHeading"
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:text="Paket 1.05" />

                <LinearLayout style="@style/SettingGroup">
                    <TextView
                        android:id="@+id/package_105_status"
                        style="@style/SettingHint"
                        android:layout_width="match_parent"
                        android:layout_height="wrap_content"
                        android:text="Memeriksa data pack yang terpasang..." />

                    <TextView
                        style="@style/SettingHint"
                        android:layout_width="match_parent"
                        android:layout_height="wrap_content"
                        android:layout_marginTop="8dp"
                        android:text="Paket data Konami untuk game, bukan pembaruan aplikasi. Arsip atau folder akan dipindai untuk memeriksa isi dan kecocokan sebelum instalasi. Data lama disimpan sebagai backup." />

                    <Button
                        android:id="@+id/install_package_105"
                        android:layout_width="match_parent"
                        android:layout_height="wrap_content"
                        android:layout_marginTop="10dp"
                        android:text="Pilih &amp; Instal Paket 1.05" />
                </LinearLayout>
            </LinearLayout>

""" + page_anchor
if page_anchor in x:
    x = x.replace(page_anchor, package_page, 1)
elif '@+id/page_package' not in x:
    raise SystemExit("Settings package page insertion point missing; refusing unsafe patch")

kt.write_text(k, encoding="utf-8")
xml.write_text(x, encoding="utf-8")
print("Added Paket 1.05 Settings tab beside Advanced.")
print("Installer action reuses PatchImportActivity, PATCH slot, KEEP backup policy, archive/folder scan and transactional install.")
