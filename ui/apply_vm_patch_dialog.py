#!/usr/bin/env python3
"""Install a VM-style Patch modal while keeping the upstream STFS installer."""
from pathlib import Path
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else "upstream")
src = root / "android/app/src/main/java/com/pes2017/recomp"
manifest = root / "android/app/src/main/AndroidManifest.xml"
main = src / "MainActivity.kt"
importer = src / "PatchImportActivity.kt"

required = [
    src / "PatchesActivity.kt",
    importer,
    src / "PatchesRepository.kt",
    src / "patch/StfsReader.kt",
    src / "patch/StfsPackage.kt",
    src / "patch/install/PatchInstaller.kt",
]
missing = [str(p) for p in required if not p.is_file()]
if missing:
    raise SystemExit("Required upstream patch installer files missing: " + ", ".join(missing))

activity = r'''package com.pes2017.recomp

import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.Window
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import kotlin.concurrent.thread

/** Compact VM-style Patch modal backed by the upstream STFS/CON installer. */
class VmPatchDialogActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        supportRequestWindowFeature(Window.FEATURE_NO_TITLE)
        window?.setBackgroundDrawableResource(android.R.color.transparent)
        window?.addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND)
        window?.let { dialogWindow ->
            val params = dialogWindow.attributes
            params.width = (resources.displayMetrics.widthPixels * 0.88f).toInt()
            params.height = WindowManager.LayoutParams.WRAP_CONTENT
            params.gravity = Gravity.CENTER
            params.dimAmount = 0.76f
            dialogWindow.attributes = params
        }

        val density = resources.displayMetrics.density
        fun dp(value: Int) = (value * density + 0.5f).toInt()
        val navy = Color.rgb(8, 25, 59)
        val cyan = Color.rgb(56, 203, 242)
        val white = Color.rgb(239, 246, 255)
        val muted = Color.rgb(160, 183, 216)

        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(22), dp(18), dp(22), dp(18))
            background = GradientDrawable().apply {
                setColor(navy)
                cornerRadius = dp(22).toFloat()
                setStroke(dp(1), Color.rgb(42, 163, 211))
            }
            elevation = dp(12).toFloat()
        }
        panel.addView(TextView(this).apply {
            text = "Patch"
            textSize = 23f
            setTextColor(white)
            typeface = Typeface.create("sans-serif-rounded", Typeface.BOLD)
            setPadding(0, 0, 0, dp(12))
        })
        panel.addView(TextView(this).apply {
            text = "Impor dan kelola patch PES 2018. Paket CON/STFS dipindai dan diekstrak oleh installer."
            textSize = 13f
            setTextColor(muted)
            setPadding(0, 0, 0, dp(12))
        })
        addAction(panel, "+ Impor .ZIP atau .CPK", cyan, white, dp(48)) {
            launchImport(folder = false)
        }
        addAction(panel, "+ Impor folder", cyan, white, dp(48)) {
            launchImport(folder = true)
        }
        addAction(panel, "Matikan semua di game", cyan, white, dp(48)) {
            confirmDisable()
        }
        panel.addView(TextView(this).apply {
            text = "TUTUP"
            textSize = 14f
            typeface = Typeface.create("sans-serif", Typeface.BOLD)
            setTextColor(cyan)
            gravity = Gravity.END or Gravity.CENTER_VERTICAL
            setPadding(0, dp(12), dp(4), dp(2))
            setOnClickListener { finish() }
        }, LinearLayout.LayoutParams(-1, dp(42)))
        setContentView(panel)
    }

    private fun addAction(
        panel: LinearLayout,
        label: String,
        stroke: Int,
        text: Int,
        height: Int,
        action: () -> Unit,
    ) {
        val button = Button(this).apply {
            this.text = label
            textSize = 15f
            isAllCaps = false
            setTextColor(text)
            background = GradientDrawable().apply {
                setColor(Color.argb(34, 65, 155, 220))
                cornerRadius = height * 0.28f
                setStroke(resources.displayMetrics.density.toInt().coerceAtLeast(1), stroke)
            }
            setOnClickListener { action() }
        }
        panel.addView(button, LinearLayout.LayoutParams(-1, height).apply {
            bottomMargin = (8 * resources.displayMetrics.density).toInt()
        })
    }

    private fun launchImport(folder: Boolean) {
        val intent = Intent(this, PatchImportActivity::class.java)
            .putExtra(PatchImportActivity.EXTRA_SLOT, PatchesRepository.SLOT_PATCH)
            .putExtra(PatchImportActivity.EXTRA_BACKUP, PatchesRepository.BackupPolicy.KEEP.name)
            .putExtra(PatchImportActivity.EXTRA_PICK_FOLDER, folder)
        startActivity(intent)
        finish()
    }

    private fun confirmDisable() {
        AlertDialog.Builder(this)
            .setTitle("Matikan patch di game?")
            .setMessage("Patch aktif akan dilepas dari folder game. Backup yang sudah ada tidak dihapus. Untuk memasang kembali, impor ulang paket patch.")
            .setNegativeButton("BATAL", null)
            .setPositiveButton("MATIKAN") { _, _ ->
                thread(name = "patch-disable", isDaemon = true) {
                    val result = PatchesRepository.removePatch(this)
                    runOnUiThread {
                        Toast.makeText(
                            this,
                            if (result.ok) "Patch dinonaktifkan dari game." else "Gagal: \${result.detail ?: result.failure}",
                            Toast.LENGTH_LONG,
                        ).show()
                        if (result.ok) finish()
                    }
                }
            }
            .show()
    }
}
'''
(src / "VmPatchDialogActivity.kt").write_text(activity, encoding="utf-8")

xml = manifest.read_text(encoding="utf-8")
if 'android:name=".VmPatchDialogActivity"' not in xml:
    anchor = '        <activity\n            android:name=".PatchesActivity"'
    if xml.count(anchor) != 1:
        raise SystemExit("Manifest PatchesActivity insertion anchor mismatch")
    entry = '''        <activity
            android:name=".VmPatchDialogActivity"
            android:exported="false"
            android:theme="@style/Theme.AppCompat.Dialog"
            android:parentActivityName=".MainActivity" />

'''
    xml = xml.replace(anchor, entry + anchor, 1)
manifest.write_text(xml, encoding="utf-8")

ms = main.read_text(encoding="utf-8")
old = 'startActivity(Intent(this, PatchesActivity::class.java))'
new = 'startActivity(Intent(this, VmPatchDialogActivity::class.java))'
if new not in ms:
    if ms.count(old) != 1:
        raise SystemExit("MainActivity PATCHES route anchor mismatch")
    ms = ms.replace(old, new, 1)
main.write_text(ms, encoding="utf-8")

ps = importer.read_text(encoding="utf-8")
if "const val EXTRA_PICK_FOLDER" not in ps:
    anchor = '        const val EXTRA_BACKUP = "patch_import.backup"'
    if ps.count(anchor) != 1:
        raise SystemExit("PatchImportActivity EXTRA_BACKUP anchor mismatch")
    ps = ps.replace(anchor, anchor + '\n        const val EXTRA_PICK_FOLDER = "patch_import.pick_folder"', 1)
    anchor2 = '''        } else {
            showStep(Step.PICK)
        }
    }

    override fun onStart()'''
    replacement = '''        } else {
            showStep(Step.PICK)
            if (intent.getBooleanExtra(EXTRA_PICK_FOLDER, false)) {
                folderPick.launch(null)
            }
        }
    }

    override fun onStart()'''
    if ps.count(anchor2) != 1:
        raise SystemExit("PatchImportActivity fresh PICK branch anchor mismatch")
    ps = ps.replace(anchor2, replacement, 1)
    importer.write_text(ps, encoding="utf-8")

checks = {
    "launcher routes to VM modal": 'Intent(this, VmPatchDialogActivity::class.java)' in ms,
    "CON/STFS reader retained": (src / "patch/StfsReader.kt").is_file() and (src / "patch/StfsPackage.kt").is_file(),
    "direct folder picker wired": "EXTRA_PICK_FOLDER" in ps and "folderPick.launch(null)" in ps,
    "disable action wired": "PatchesRepository.removePatch(this)" in activity,
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("VM-style Patch dialog integration verification failed")
print("VM-style Patch modal wired to the existing STFS/CON scan-and-install pipeline.")
