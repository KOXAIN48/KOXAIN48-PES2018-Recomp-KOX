#!/usr/bin/env python3
"""Install the KOX navy/gold Android resource overlay into the checked-out upstream tree."""
from pathlib import Path
import re
import shutil
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: apply_navy_gold_ui.py <upstream-root>")

root = Path(sys.argv[1]).resolve()
source = Path(__file__).resolve().parent / "navy-gold"
res = root / "android" / "app" / "src" / "main" / "res"
manifest = root / "android" / "app" / "src" / "main" / "AndroidManifest.xml"

if not (root / "android" / "app" / "src" / "main").is_dir():
    raise SystemExit(f"Android source tree not found under {root}")
if not manifest.is_file():
    raise SystemExit("AndroidManifest.xml is missing")

copies = {
    source / "activity_main.xml": res / "layout" / "activity_main.xml",
    source / "kox_logo.png": res / "drawable-nodpi" / "kox_logo.png",
    source / "kox_background.mp4": res / "raw" / "kox_background.mp4",
    source / "activity_driver.xml": res / "layout" / "activity_driver.xml",
    source / "view_back_bar.xml": res / "layout" / "view_back_bar.xml",
    source / "colors.xml": res / "values" / "colors.xml",
    source / "drawable" / "kox_glass_panel.xml": res / "drawable" / "kox_glass_panel.xml",
    source / "drawable" / "kox_gold_button.xml": res / "drawable" / "kox_gold_button.xml",
    source / "drawable" / "kox_navy_button.xml": res / "drawable" / "kox_navy_button.xml",
    source / "drawable" / "bg_ticker.xml": res / "drawable" / "bg_ticker.xml",
    **{source / "drawable" / f"{name}.xml": res / "drawable" / f"{name}.xml" for name in (
        "bg_panel", "bg_panel_title", "bg_setting_group", "bg_setting_row",
        "bg_section_bar", "bg_button_action", "bg_button_danger",
        "bg_tab_selected", "bg_entry_selected",
    )},
}
for src, dst in copies.items():
    if not src.is_file():
        raise SystemExit(f"Required KOX UI resource missing: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

# Keep the game itself sensor-landscape (already so upstream), and lock launcher
# sub-pages to the same landscape orientation requested by the UI blueprint.
text = manifest.read_text(encoding="utf-8")
updated, count = re.subn(
    r'android:screenOrientation="fullUser"',
    'android:screenOrientation="sensorLandscape"',
    text,
)
if count < 1:
    raise SystemExit("Orientation patch guard failed: no fullUser activities found")
manifest.write_text(updated, encoding="utf-8")

# Recolor the shared AppCompat theme, dialogs and system bars. Keep all existing
# styles and IDs; only replace legacy white/red surfaces and accents.
themes = res / "values" / "themes.xml"
if not themes.is_file():
    raise SystemExit("themes.xml is missing")
theme_text = themes.read_text(encoding="utf-8")
theme_replacements = {
    '<item name="colorAccent">@color/pes_red</item>': '<item name="colorAccent">@color/pes_gold</item>',
    '<item name="colorControlActivated">@color/pes_red</item>': '<item name="colorControlActivated">@color/pes_gold</item>',
    '<item name="android:windowLightStatusBar">true</item>': '<item name="android:windowLightStatusBar">false</item>',
    '<item name="android:windowLightNavigationBar">true</item>': '<item name="android:windowLightNavigationBar">false</item>',
    '<item name="android:statusBarColor">@color/pes_page</item>': '<item name="android:statusBarColor">@color/launcher_background</item>',
    '<item name="android:navigationBarColor">@color/pes_page</item>': '<item name="android:navigationBarColor">@color/launcher_background</item>',
}
for old, new in theme_replacements.items():
    theme_text = theme_text.replace(old, new)
theme_text = theme_text.replace('<style name="Theme.PES17.Dialog" parent="Theme.AppCompat.Light.Dialog.Alert">', '<style name="Theme.PES17.Dialog" parent="Theme.AppCompat.Dialog.Alert">')
theme_text = theme_text.replace('<item name="android:textColorSecondary">@color/pes_muted</item>', '<item name="android:textColorSecondary">@color/pes_muted</item>')
themes.write_text(theme_text, encoding="utf-8")

# Compact native settings typography and controls while preserving all IDs/actions.
def compact_style(name, pairs):
    global theme_text
    pattern = r'(<style name="' + re.escape(name) + r'"[^>]*>)(.*?)(</style>)'
    match = re.search(pattern, theme_text, re.S)
    if not match:
        raise SystemExit("Compact style missing: " + name)
    body = match.group(2)
    for old, new in pairs:
        if old not in body:
            raise SystemExit("Compact style anchor missing: " + name + " " + old)
        body = body.replace(old, new)
    theme_text = theme_text[:match.start()] + match.group(1) + body + match.group(3) + theme_text[match.end():]

compact_style("SectionHeading", [
    ('<item name="android:layout_marginTop">14dp</item>', '<item name="android:layout_marginTop">8dp</item>'),
    ('<item name="android:textSize">13sp</item>', '<item name="android:textSize">11sp</item>'),
    ('<item name="android:paddingStart">10dp</item>', '<item name="android:paddingStart">8dp</item>'),
])
compact_style("SettingLabel", [
    ('<item name="android:paddingTop">7dp</item>', '<item name="android:paddingTop">4dp</item>'),
    ('<item name="android:paddingBottom">5dp</item>', '<item name="android:paddingBottom">3dp</item>'),
    ('<item name="android:textSize">14sp</item>', '<item name="android:textSize">12sp</item>'),
])
compact_style("SettingHint", [
    ('<item name="android:paddingTop">2dp</item>', '<item name="android:paddingTop">1dp</item>'),
    ('<item name="android:paddingBottom">4dp</item>', '<item name="android:paddingBottom">2dp</item>'),
    ('<item name="android:textSize">11sp</item>', '<item name="android:textSize">10sp</item>'),
])
compact_style("SettingSwitch", [
    ('<item name="android:paddingTop">7dp</item>', '<item name="android:paddingTop">4dp</item>'),
    ('<item name="android:paddingBottom">5dp</item>', '<item name="android:paddingBottom">3dp</item>'),
    ('<item name="android:textSize">14sp</item>', '<item name="android:textSize">12sp</item>'),
])
compact_style("SettingGroup", [
    ('<item name="android:layout_marginTop">4dp</item>', '<item name="android:layout_marginTop">3dp</item>'),
    ('<item name="android:padding">4dp</item>', '<item name="android:padding">3dp</item>'),
])
compact_style("TabEntry", [
    ('<item name="android:minHeight">34dp</item>', '<item name="android:minHeight">30dp</item>'),
    ('<item name="android:textSize">12sp</item>', '<item name="android:textSize">11sp</item>'),
])
compact_style("BackButton", [
    ('<item name="android:minHeight">36dp</item>', '<item name="android:minHeight">32dp</item>'),
    ('<item name="android:textSize">14sp</item>', '<item name="android:textSize">12sp</item>'),
])
compact_style("ActionButton", [
    ('<item name="android:minHeight">48dp</item>', '<item name="android:minHeight">40dp</item>'),
    ('<item name="android:textSize">13sp</item>', '<item name="android:textSize">12sp</item>'),
])
themes.write_text(theme_text, encoding="utf-8")


# Immersive full-screen launcher/settings pages: hide both Android system bars.
# Keep transient swipe-to-reveal so users can still access system gestures.
ui_insets = root / "android/app/src/main/java/com/pes2017/recomp/UiInsets.kt"
if not ui_insets.is_file():
    raise SystemExit("UiInsets.kt is missing")
insets_text = ui_insets.read_text(encoding="utf-8")
start = insets_text.index("fun Activity.applySystemBars(")
replacement = """fun Activity.applySystemBars(lightIcons: Boolean = false) {
    WindowCompat.setDecorFitsSystemWindows(window, true)
    val controller = WindowInsetsControllerCompat(window, window.decorView)
    controller.isAppearanceLightStatusBars = lightIcons
    controller.isAppearanceLightNavigationBars = lightIcons
    controller.systemBarsBehavior =
        WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
    controller.hide(WindowInsetsCompat.Type.statusBars() or WindowInsetsCompat.Type.navigationBars())
}
"""
insets_text = insets_text[:start] + replacement
ui_insets.write_text(insets_text, encoding="utf-8")


# Install the launcher background video player into MainActivity. TextureView is
# used instead of VideoView so the 16:9 source can be center-cropped on 20:9 screens.
main_activity = root / "android/app/src/main/java/com/pes2017/recomp/MainActivity.kt"
if not main_activity.is_file():
    raise SystemExit("MainActivity.kt is missing")
main_text = main_activity.read_text(encoding="utf-8")
imports_anchor = "import android.os.Bundle\n"
if "import android.media.MediaPlayer" not in main_text:
    if main_text.count(imports_anchor) != 1:
        raise SystemExit("MainActivity import insertion anchor mismatch")
    main_text = main_text.replace(imports_anchor, imports_anchor +
        "import android.media.MediaPlayer\nimport android.view.Surface\n" +
        "import android.view.TextureView\n")
field_anchor = "    private var hasAutoLaunched = false\n"
if "private var launcherVideoPlayer: MediaPlayer?" not in main_text:
    if main_text.count(field_anchor) != 1:
        raise SystemExit("MainActivity video field anchor mismatch")
    main_text = main_text.replace(field_anchor, field_anchor +
        "    private var launcherVideoPlayer: MediaPlayer? = null\n" +
        "    private var launcherVideoSurface: Surface? = null\n" +
        "    private var launcherVideoPrepared = false\n")
setup_anchor = "        setContentView(R.layout.activity_main)\n        applySystemBars()"
if "setupLauncherBackgroundVideo()" not in main_text:
    if main_text.count(setup_anchor) != 1:
        raise SystemExit("MainActivity onCreate video insertion anchor mismatch")
    main_text = main_text.replace(setup_anchor,
        "        setContentView(R.layout.activity_main)\n" +
        "        setupLauncherBackgroundVideo()\n        applySystemBars()")
destroy_anchor = """    override fun onDestroy() {
        try {
            unregisterReceiver(downloadDone)"""
destroy_replacement = """    override fun onDestroy() {
        releaseLauncherBackgroundVideo()
        try {
            unregisterReceiver(downloadDone)"""
if "releaseLauncherBackgroundVideo()" not in main_text:
    if main_text.count(destroy_anchor) != 1:
        raise SystemExit("MainActivity onDestroy video insertion anchor mismatch")
    main_text = main_text.replace(destroy_anchor, destroy_replacement)
resume_anchor = """    override fun onResume() {
        super.onResume()
        recoverPatchesIfIdle()"""
resume_replacement = """    override fun onResume() {
        super.onResume()
        if (launcherVideoPrepared) launcherVideoPlayer?.start()
        recoverPatchesIfIdle()"""
if "if (launcherVideoPrepared) launcherVideoPlayer?.start()" not in main_text:
    if main_text.count(resume_anchor) != 1:
        raise SystemExit("MainActivity onResume video insertion anchor mismatch")
    main_text = main_text.replace(resume_anchor, resume_replacement)
pause_anchor = """    override fun onSaveInstanceState(outState: Bundle) {"""
pause_method = """    override fun onPause() {
        try { if (launcherVideoPlayer?.isPlaying == true) launcherVideoPlayer?.pause() } catch (_: Throwable) {}
        super.onPause()
    }

    private fun setupLauncherBackgroundVideo() {
        val videoView = findViewById<TextureView>(R.id.launcher_background_video) ?: return
        videoView.isOpaque = false
        videoView.surfaceTextureListener = object : TextureView.SurfaceTextureListener {
            override fun onSurfaceTextureAvailable(surfaceTexture: android.graphics.SurfaceTexture, width: Int, height: Int) {
                try {
                    val afd = resources.openRawResourceFd(R.raw.kox_background)
                    val player = MediaPlayer()
                    launcherVideoPlayer = player
                    launcherVideoSurface = Surface(surfaceTexture)
                    player.setDataSource(afd.fileDescriptor, afd.startOffset, afd.length)
                    afd.close()
                    player.setSurface(launcherVideoSurface)
                    player.isLooping = true
                    player.setVolume(0f, 0f)
                    player.setOnPreparedListener {
                        launcherVideoPrepared = true
                        val videoWidth = it.videoWidth.toFloat()
                        val videoHeight = it.videoHeight.toFloat()
                        // Leave TextureView's transform at identity. The full decoded frame
                        // is mapped to the full-screen view, stretching horizontally on 20:9
                        // displays without adding a second scale that zooms/crops the picture.
                        videoView.setTransform(android.graphics.Matrix())
                        if (lifecycle.currentState.isAtLeast(androidx.lifecycle.Lifecycle.State.STARTED)) it.start()
                    }
                    player.setOnErrorListener { _, _, _ ->
                        launcherVideoPrepared = false
                        true
                    }
                    player.prepareAsync()
                } catch (_: Throwable) {
                    releaseLauncherBackgroundVideo()
                }
            }

            override fun onSurfaceTextureSizeChanged(surface: android.graphics.SurfaceTexture, width: Int, height: Int) {
                // The view remains full-screen; the player is recreated on a new surface.
            }

            override fun onSurfaceTextureDestroyed(surfaceTexture: android.graphics.SurfaceTexture): Boolean {
                releaseLauncherBackgroundVideo()
                return true
            }

            override fun onSurfaceTextureUpdated(surfaceTexture: android.graphics.SurfaceTexture) = Unit
        }
    }

    private fun releaseLauncherBackgroundVideo() {
        launcherVideoPrepared = false
        try { launcherVideoPlayer?.setOnPreparedListener(null) } catch (_: Throwable) {}
        try { launcherVideoPlayer?.stop() } catch (_: Throwable) {}
        try { launcherVideoPlayer?.release() } catch (_: Throwable) {}
        launcherVideoPlayer = null
        try { launcherVideoSurface?.release() } catch (_: Throwable) {}
        launcherVideoSurface = null
    }

"""
if "private fun setupLauncherBackgroundVideo()" not in main_text:
    if main_text.count(pause_anchor) != 1:
        raise SystemExit("MainActivity video methods insertion anchor mismatch")
    main_text = main_text.replace(pause_anchor, pause_method + pause_anchor)
main_activity.write_text(main_text, encoding="utf-8")


# Guard the IDs that MainActivity wires to existing launcher actions.
layout = (res / "layout" / "activity_main.xml").read_text(encoding="utf-8")
required_ids = (
    "play", "patches", "settings", "driver", "log", "check_update",
    "entry_quit", "direct_launch_switch", "detail_title", "detail_text",
    "status", "footer", "version_tag",
)
missing = [name for name in required_ids if f'@+id/{name}' not in layout]
if missing:
    raise SystemExit("Launcher layout is missing required IDs: " + ", ".join(missing))


# Apply the same navy/gold palette to the upstream native Patches and Settings
# screens without replacing their layouts or click listeners. This deliberately
# preserves every original Android view ID and native Activity binding.
for name in ("activity_patches.xml", "activity_settings.xml"):
    page = res / "layout" / name
    page_text = page.read_text(encoding="utf-8")
    replacements = {
        "@color/pes_blue": "@color/pes_gold",
        "@color/pes_navy": "@color/pes_gold",
        "@color/pes_page": "@color/pes_page",
        "@color/pes_panel": "@color/pes_panel",
        "@color/pes_row": "@color/pes_row",
        "@color/pes_line": "@color/pes_line",
    }
    for old, new in replacements.items():
        page_text = page_text.replace(old, new)
    page.write_text(page_text, encoding="utf-8")

# Tighten page gutters on dense landscape screens without changing view IDs.
for name in ("activity_patches.xml", "activity_settings.xml"):
    page = res / "layout" / name
    page_text = page.read_text(encoding="utf-8")
    page_text = page_text.replace('android:layout_marginStart="16dp"', 'android:layout_marginStart="10dp"')
    page_text = page_text.replace('android:layout_marginEnd="16dp"', 'android:layout_marginEnd="10dp"')
    page_text = page_text.replace('android:layout_marginTop="10dp"', 'android:layout_marginTop="6dp"')
    page.write_text(page_text, encoding="utf-8")

# Validate the real native control IDs required by each page. The HTML mockup's
# simulated actions are intentionally NOT copied into Android; existing Kotlin
# Activities remain the only source of truth for game, patch, settings and driver
# operations.
native_required_ids = {
    "activity_patches.xml": (
        "patches_header_status", "patches_select_folder", "patch_badge",
        "patch_name", "patch_replace", "patch_restore", "patch_remove",
        "edit_badge", "edit_name", "edit_replace", "edit_restore",
        "edit_remove", "restore_patch_action", "restore_edit_action",
    ),
    "activity_settings.xml": (
        "tab_graphics", "tab_controls", "tab_advanced", "tab_files",
        "page_graphics", "page_performance", "page_controls",
        "page_advanced", "page_files", "page_shader", "tab_shader", "fps_limit", "hud_enabled",
        "widescreen", "msaa", "fsr", "grant_storage", "install_game",
        "change_folder", "forget", "backup_saves", "restore_saves",
        "clear_shaders", "clear_logs", "manage_captures", "export_diagnostics",
    ),
    "activity_driver.xml": (
        "driver_current", "download_driver", "import_driver", "driver_list",
    ),
}
for name, ids in native_required_ids.items():
    page_text = (res / "layout" / name).read_text(encoding="utf-8")
    missing = [item for item in ids if f"@+id/{item}" not in page_text]
    if missing:
        raise SystemExit(f"{name} is missing native IDs: " + ", ".join(missing))

# Verify submenu routes and all launcher entry points remain present.
for name in ("activity_patches.xml", "activity_settings.xml", "activity_driver.xml"):
    page_text = (res / "layout" / name).read_text(encoding="utf-8")
    if '@layout/view_back_bar' not in page_text:
        raise SystemExit(f"Native submenu header include missing: {name}")

# Patches, Settings and Graphics Driver are existing native Activities. Their
# layouts must keep the shared KOX submenu header so BACK remains wired to the
# original back_button ID; do not replace these screens with a WebView mock.
for name in ("activity_patches.xml", "activity_settings.xml", "activity_driver.xml"):
    page = res / "layout" / name
    if not page.is_file():
        raise SystemExit(f"Native submenu layout missing: {name}")
    page_text = page.read_text(encoding="utf-8")
    if '@layout/view_back_bar' not in page_text:
        raise SystemExit(f"Native submenu header include missing: {name}")

back_bar = (res / "layout" / "view_back_bar.xml").read_text(encoding="utf-8")
if '@+id/back_button' not in back_bar or 'KOX MOD' not in back_bar:
    raise SystemExit("KOX shared header must preserve back_button and KOX branding")


# Video-backed transparent surfaces for secondary pages only. Main menu stays intact.
subpage_drawables = {
    "bg_subpage_panel.xml": """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#73111E36" />
    <stroke android:width="1dp" android:color="#806B5720" />
    <corners android:radius="10dp" />
</shape>
""",
    "bg_subpage_group.xml": """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#80111E36" />
    <corners android:radius="7dp" />
    <stroke android:width="1dp" android:color="#806B5720" />
</shape>
""",
    "bg_subpage_header.xml": """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <gradient android:angle="0" android:startColor="#99111E36" android:endColor="#991B3154" />
</shape>
""",
}
for filename, content in subpage_drawables.items():
    (res / "drawable" / filename).write_text(content, encoding="utf-8")

for name in ("activity_patches.xml", "activity_settings.xml", "activity_driver.xml"):
    page = res / "layout" / name
    page_text = page.read_text(encoding="utf-8")
    page_text = page_text.replace('android:background="@color/pes_page"', 'android:background="@android:color/transparent"')
    page_text = page_text.replace('android:background="@drawable/bg_panel"', 'android:background="@drawable/bg_subpage_panel"')
    page_text = page_text.replace('android:background="@drawable/bg_panel_title"', 'android:background="@drawable/bg_subpage_header"')
    page_text = page_text.replace('style="@style/SettingGroup"', 'android:background="@drawable/bg_subpage_group" style="@style/SettingGroup"')
    page_text = page_text.replace('android:background="@color/pes_panel"', 'android:background="@drawable/bg_subpage_panel"')
    page_text = page_text.replace('android:background="@color/pes_row"', 'android:background="@drawable/bg_subpage_group"')
    page.write_text(page_text, encoding="utf-8")

# Only Settings contains the faded launcher player artwork. Remove that one
# decorative image while preserving tab icons and all native control IDs.
settings_page = res / "layout" / "activity_settings.xml"
settings_text = settings_page.read_text(encoding="utf-8")
settings_text, removed_player_art = re.subn(
    r'<ImageView\b(?:(?!</ImageView>).)*?android:src="@drawable/launcher_players"(?:(?!</ImageView>).)*?</ImageView>\s*',
    '',
    settings_text,
    count=1,
    flags=re.S,
)
if removed_player_art > 1:
    raise SystemExit(f"Unexpected duplicate Settings player artwork blocks: {removed_player_art}")
# Zero is valid: the KOX replacement layout may already omit this decoration.
settings_page.write_text(settings_text, encoding="utf-8")

helper = root / "android/app/src/main/java/com/pes2017/recomp/KoxSubpageVideo.kt"
helper.write_text("""package com.pes2017.recomp

import android.app.Activity
import android.graphics.Matrix
import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.view.Surface
import android.view.TextureView
import android.widget.FrameLayout
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner

object KoxSubpageVideo {
    fun attach(activity: Activity) {
        val content = activity.findViewById<FrameLayout>(android.R.id.content) ?: return
        val video = TextureView(activity).apply { isOpaque = false }
        content.addView(video, 0, FrameLayout.LayoutParams(-1, -1))
        var player: MediaPlayer? = null
        var surface: Surface? = null
        var prepared = false
        fun release() {
            prepared = false
            try { player?.setOnPreparedListener(null) } catch (_: Throwable) {}
            try { player?.stop() } catch (_: Throwable) {}
            try { player?.release() } catch (_: Throwable) {}
            player = null
            try { surface?.release() } catch (_: Throwable) {}
            surface = null
        }
        val lifecycleOwner = activity as? LifecycleOwner ?: return
        video.surfaceTextureListener = object : TextureView.SurfaceTextureListener {
            override fun onSurfaceTextureAvailable(st: SurfaceTexture, width: Int, height: Int) {
                try {
                    val afd = activity.resources.openRawResourceFd(R.raw.kox_background)
                    val mp = MediaPlayer()
                    player = mp
                    surface = Surface(st)
                    mp.setDataSource(afd.fileDescriptor, afd.startOffset, afd.length)
                    afd.close()
                    mp.setSurface(surface)
                    mp.isLooping = true
                    mp.setVolume(0f, 0f)
                    mp.setOnPreparedListener {
                        prepared = true
                        val vw = it.videoWidth.toFloat()
                        val vh = it.videoHeight.toFloat()
                        if (vw > 0f && vh > 0f && width > 0 && height > 0) {
                            // Keep the full video frame visible; stretch slightly to fill wide screens.
                            video.setTransform(Matrix().apply {
                                setScale(width / vw, height / vh)
                            })
                        }
                        if (lifecycleOwner.lifecycle.currentState.isAtLeast(androidx.lifecycle.Lifecycle.State.STARTED)) it.start()
                    }
                    mp.setOnErrorListener { _, _, _ -> prepared = false; true }
                    mp.prepareAsync()
                } catch (_: Throwable) { release() }
            }
            override fun onSurfaceTextureSizeChanged(st: SurfaceTexture, width: Int, height: Int) = Unit
            override fun onSurfaceTextureDestroyed(st: SurfaceTexture): Boolean { release(); return true }
            override fun onSurfaceTextureUpdated(st: SurfaceTexture) = Unit
        }
        lifecycleOwner.lifecycle.addObserver(object : DefaultLifecycleObserver {
            override fun onPause(owner: LifecycleOwner) {
                try { if (player?.isPlaying == true) player?.pause() } catch (_: Throwable) {}
            }
            override fun onResume(owner: LifecycleOwner) {
                if (prepared) try { player?.start() } catch (_: Throwable) {}
            }
            override fun onDestroy(owner: LifecycleOwner) {
                release()
                lifecycleOwner.lifecycle.removeObserver(this)
            }
        })
    }
}
""", encoding="utf-8")

for filename in ("PatchesActivity.kt", "SettingsActivity.kt", "DriverActivity.kt"):
    activity = root / "android/app/src/main/java/com/pes2017/recomp" / filename
    code = activity.read_text(encoding="utf-8")
    if "KoxSubpageVideo.attach(this)" not in code:
        match = re.search(r'setContentView\(R\.layout\.[^)]+\)', code)
        if not match:
            raise SystemExit("setContentView anchor missing in " + filename)
        code = code[:match.end()] + "\n        KoxSubpageVideo.attach(this)" + code[match.end():]
    activity.write_text(code, encoding="utf-8")



# KOX gameplay pause menu: dock native pause and its child dialogs on the left.
# The launcher menu is not touched; this patch runs only against GameActivity/QuickGraphics.
pause_helper = root / "android/app/src/main/java/com/pes2017/recomp/KoxPauseDialog.kt"
pause_helper.write_text("""package com.pes2017.recomp

import android.app.Activity
import android.app.Dialog
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.ViewGroup

internal fun styleKoxSideDialog(activity: Activity, dialog: Dialog) {
        val window = dialog.window ?: return
        val density = activity.resources.displayMetrics.density
        val screenWidth = activity.resources.displayMetrics.widthPixels
        val panelWidth = (screenWidth * 0.42f).toInt().coerceAtLeast((280 * density).toInt())
            .coerceAtMost((screenWidth * 0.62f).toInt())
        window.setBackgroundDrawable(GradientDrawable().apply {
            setColor(Color.rgb(15, 29, 51))
            cornerRadius = 12f * density
            setStroke((1.2f * density).toInt(), Color.rgb(190, 151, 65))
        })
        window.setDimAmount(0.58f)
        window.addFlags(android.view.WindowManager.LayoutParams.FLAG_DIM_BEHIND)
        window.setGravity(Gravity.START or Gravity.CENTER_VERTICAL)
        window.setLayout(panelWidth, ViewGroup.LayoutParams.MATCH_PARENT)
        window.decorView.setPadding(
            (8 * density).toInt(), (10 * density).toInt(),
            (8 * density).toInt(), (10 * density).toInt()
        )
}
""", encoding="utf-8")

# Keep Quick Graphics native; avoid rewriting every .show() call in GameActivity,
# because Toast and other APIs also return Unit.
quick = root / "android/app/src/main/java/com/pes2017/recomp/QuickGraphics.kt"
qs = quick.read_text(encoding="utf-8")

# Give the Quick Graphics content itself the same KOX navy/gold palette.
# Use line-level anchors so harmless upstream formatting changes do not abort the build.
if "setColor(android.graphics.Color.rgb(17, 30, 52))" not in qs:
    column_pattern = r'(setPadding\(px\(20\), px\(8\), px\(20\), px\(8\)\)\n)(\s*})'
    column_block = r'''\1            background = android.graphics.drawable.GradientDrawable().apply {
                setColor(android.graphics.Color.rgb(17, 30, 52))
                cornerRadius = px(8).toFloat()
                setStroke(px(1), android.graphics.Color.rgb(190, 151, 65))
            }
\2'''
    qs, column_count = re.subn(column_pattern, column_block, qs, count=1)
    if column_count != 1:
        raise SystemExit("Quick Graphics column background anchor mismatch")

if "setTextColor(android.graphics.Color.rgb(244, 239, 224))" not in qs:
    label_pattern = r'(?m)^        fun label\(text: String\) = TextView\(activity\)\.apply \{.*$'
    label_block = '''        fun label(text: String) = TextView(activity).apply {
            this.text = text; textSize = 13f
            setTextColor(android.graphics.Color.rgb(244, 239, 224))
            setPadding(0, px(10), 0, 0)
        }'''
    qs, label_count = re.subn(label_pattern, lambda _: label_block, qs, count=1)
    if label_count != 1:
        raise SystemExit("Quick Graphics label anchor mismatch")

switch_marker = "thumbTintList = android.content.res.ColorStateList.valueOf(android.graphics.Color.rgb(218, 178, 82))"
if switch_marker not in qs:
    switch_pattern = r'(?m)^        fun switch\(text: String\) = SwitchCompat\(activity\)\.apply \{.*$'
    switch_block = '''        fun switch(text: String) = SwitchCompat(activity).apply {
            this.text = text
            setTextColor(android.graphics.Color.rgb(244, 239, 224))
            setPadding(0, px(6), 0, px(6))
            thumbTintList = android.content.res.ColorStateList.valueOf(android.graphics.Color.rgb(218, 178, 82))
            trackTintList = android.content.res.ColorStateList.valueOf(android.graphics.Color.rgb(93, 105, 119))
        }'''
    qs, switch_count = re.subn(switch_pattern, lambda _: switch_block, qs, count=1)
    if switch_count != 1:
        raise SystemExit("Quick Graphics switch anchor mismatch")

radio_marker = "buttonTintList = android.content.res.ColorStateList.valueOf(android.graphics.Color.rgb(218, 178, 82))"
if radio_marker not in qs:
    radio_pattern = r'(?m)^            RadioButton\(activity\)\.apply \{.*$'
    radio_block = '''            RadioButton(activity).apply {
                text = tier.name.lowercase().replaceFirstChar { it.uppercase() }
                setTextColor(android.graphics.Color.rgb(244, 239, 224))
                buttonTintList = android.content.res.ColorStateList.valueOf(android.graphics.Color.rgb(218, 178, 82))
                id = View.generateViewId()
            }'''
    qs, radio_count = re.subn(radio_pattern, lambda _: radio_block, qs, count=1)
    if radio_count != 1:
        raise SystemExit("Quick Graphics radio button anchor mismatch")

# Note text color is cosmetic; upstream wording/format may vary.
# Apply it when the exact line exists, but never fail the whole build for this.
if "setTextColor(android.graphics.Color.rgb(202, 208, 218))" not in qs:
    note_pattern = r'(?m)^(\s*)setText\(R\.string\.qg_note\); textSize = 11f; alpha = [0-9.]+; setPadding\(0, px\(10\), 0, 0\)\s*$'
    note_replacement = r'\1setText(R.string.qg_note); textSize = 11f; alpha = 0.78f\n\1setTextColor(android.graphics.Color.rgb(202, 208, 218)); setPadding(0, px(10), 0, 0)'
    qs = re.sub(note_pattern, lambda m: note_replacement.replace(r'\1', m.group(1)), qs, count=1)

if "setColor(android.graphics.Color.rgb(17, 30, 52))" not in qs or "setTextColor(android.graphics.Color.rgb(244, 239, 224))" not in qs:
    raise SystemExit("Quick Graphics theme verification failed")
quick.write_text(qs, encoding="utf-8")

# Verify only the Quick Graphics styling actually injected by this script.
if "setColor(android.graphics.Color.rgb(17, 30, 52))" not in qs:
    raise SystemExit("Quick Graphics navy background verification failed")
print("KOX Quick Graphics navy/gold styling installed.")

print(
    f"KOX navy/gold UI installed: {len(copies)} resources; "
    f"native submenu routes preserved; landscape activities updated: {count}."
)

# KOX LIVE SHADER popup cleanup: folder picker remains in Settings > SHADER.
# This script runs after the earlier workflow step has generated the base shader UI.
shader_panel = root / "android/app/src/main/java/com/pes2017/recomp/KoxShaderPanel.kt"
panel_text = shader_panel.read_text(encoding="utf-8")
panel_text = panel_text.replace('import android.content.Intent\n', '')
panel_text = panel_text.replace('import android.provider.DocumentsContract\n', '')
panel_text = panel_text.replace('import android.widget.Toast\n', '')
panel_text = panel_text.replace('import org.json.JSONObject\n', '')
panel_text = panel_text.replace('import java.io.File\n', '')
# Drop the old folder picker, URI display, file listing, and SAF result handler.
panel_text = re.sub(r'(?s)\\s*panel\\.addView\\(label\\("SHADER FOLDER"\\)\\).*?\\n\\s*val dialog = AlertDialog\\.Builder\\(activity\\)', '\n                  val dialog = AlertDialog.Builder(activity)', panel_text, count=1)
panel_text = re.sub(r'(?s)\\n\\s*fun handleFolderResult\\(activity: Activity, resultCode: Int, data: Intent\\?\\) \\{.*?\\n\\s*\\}\\n\\s*\\}', '\n}', panel_text, count=1)
# Replace old panel content with a compact preset + custom control UI.
panel_text = re.sub(r'(?s)object KoxShaderPanel \\{.*\\n\\}', r'''object KoxShaderPanel {
    private const val PREFS = "kox_live_shader"
    private data class Values(val sharpen:Int,val clarity:Int,val contrast:Int,val saturation:Int,val hdr:Int,val vibrance:Int,val exposure:Int)
    private val presets = linkedMapOf(
        "Natural" to Values(18,12,100,100,0,8,100),
        "Ultra Clarity" to Values(42,38,108,105,8,12,100),
        "HDR Cinematic" to Values(28,24,115,112,42,10,102),
        "Vivid Grass" to Values(24,18,105,128,12,38,100),
        "Broadcast Pro" to Values(32,26,110,115,18,18,101)
    )
    fun show(activity: Activity) {
        val store=activity.getSharedPreferences(PREFS,Activity.MODE_PRIVATE)
        val d=activity.resources.displayMetrics.density
        fun px(v:Int)=(v*d).toInt()
        val panel=LinearLayout(activity).apply {
            orientation=LinearLayout.VERTICAL
            setPadding(px(14),px(10),px(14),px(10))
            background=GradientDrawable().apply {
                setColor(Color.argb(238,7,22,48)); cornerRadius=px(12).toFloat()
                setStroke(px(1),Color.argb(190,214,177,91))
            }
        }
        fun label(s:String,size:Float=12f)=TextView(activity).apply {
            text=s;textSize=size;setTextColor(Color.WHITE);setPadding(0,px(3),0,px(2))
        }
        panel.addView(label("KOX LIVE SHADER",18f))
        val enabled=SwitchCompat(activity).apply {
            text="SHADER ON / OFF";setTextColor(Color.WHITE);isChecked=store.getBoolean("enabled",false)
        }
        panel.addView(enabled)
        val defaults=linkedMapOf("sharpen" to 18,"clarity" to 12,"contrast" to 100,"saturation" to 100,"hdr" to 0,"vibrance" to 8,"exposure" to 100)
        val maxima=linkedMapOf("sharpen" to 100,"clarity" to 100,"contrast" to 150,"saturation" to 200,"hdr" to 100,"vibrance" to 100,"exposure" to 200)
        val titles=linkedMapOf("sharpen" to "Sharpen","clarity" to "Clarity","contrast" to "Contrast","saturation" to "Saturation","hdr" to "HDR Strength","vibrance" to "Vibrance","exposure" to "Exposure")
        val bars=linkedMapOf<String,SeekBar>()
        fun applyNative() {
            NativeBridge.nativeSetOption("PES17_KOX_SHADER",if(enabled.isChecked) "1" else "")
            for(k in defaults.keys) NativeBridge.nativeSetOption("PES17_KOX_"+k.uppercase(),(store.getInt(k,defaults[k]!!)/100.0).toString())
        }
        panel.addView(label("PRESET"))
        val row=LinearLayout(activity).apply { orientation=LinearLayout.HORIZONTAL }
        for(name in presets.keys) row.addView(Button(activity).apply {
            text=name;textSize=9f;isAllCaps=false;setPadding(px(2),0,px(2),0)
            setOnClickListener {
                val v=presets[name]!!
                val entries=linkedMapOf("sharpen" to v.sharpen,"clarity" to v.clarity,"contrast" to v.contrast,"saturation" to v.saturation,"hdr" to v.hdr,"vibrance" to v.vibrance,"exposure" to v.exposure)
                val edit=store.edit().putString("preset",name)
                for((k,n) in entries) edit.putInt(k,n)
                edit.apply()
                for((k,n) in entries) bars[k]?.progress=n
                applyNative()
            }
        },LinearLayout.LayoutParams(0,px(38),1f))
        panel.addView(row)
        for(k in defaults.keys) {
            val caption=label("")
            panel.addView(caption)
            val bar=SeekBar(activity).apply {
                max=maxima[k]!!
                progress=store.getInt(k,defaults[k]!!).coerceIn(0,max)
                caption.text=titles[k]+": "+progress+"%"
                setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener {
                    override fun onProgressChanged(seek:SeekBar,value:Int,fromUser:Boolean) {
                        caption.text=titles[k]+": "+value+"%"
                        if(fromUser) { store.edit().putInt(k,value).putString("preset","Custom").apply();applyNative() }
                    }
                    override fun onStartTrackingTouch(seek:SeekBar)=Unit
                    override fun onStopTrackingTouch(seek:SeekBar)=Unit
                })
            }
            caption.text=titles[k]+": "+bar.progress+"%"
            bars[k]=bar
            panel.addView(bar)
        }
        enabled.setOnCheckedChangeListener { _,v -> store.edit().putBoolean("enabled",v).apply();applyNative() }
        val dialog=AlertDialog.Builder(activity).setView(panel).create()
        dialog.show()
        dialog.window?.let { w ->
            w.setBackgroundDrawableResource(android.R.color.transparent)
            w.addFlags(android.view.WindowManager.LayoutParams.FLAG_DIM_BEHIND)
            w.setDimAmount(0.12f);w.setGravity(Gravity.START or Gravity.CENTER_VERTICAL)
            val width=(activity.resources.displayMetrics.widthPixels*0.44f).toInt().coerceAtLeast(px(280))
            w.setLayout(width.coerceAtMost(activity.resources.displayMetrics.widthPixels/2),(activity.resources.displayMetrics.heightPixels*0.90f).toInt())
        }
        applyNative()
    }
}''', panel_text, count=1)
shader_panel.write_text(panel_text,encoding="utf-8")

# Put document-tree folder selection on Settings > SHADER.
layout=root/"android/app/src/main/res/layout/activity_settings.xml"
xml=layout.read_text(encoding="utf-8")
if "kox_shader_folder_label" not in xml:
    folder_ui='''                          <TextView android:id="@+id/kox_shader_folder_label" style="@style/SettingHint"
                              android:layout_width="match_parent" android:layout_height="wrap_content"
                              android:text="Shader folder: not selected" />
                          <Button android:id="@+id/kox_shader_folder" android:layout_width="match_parent"
                              android:layout_height="wrap_content" android:text="SELECT SHADER FOLDER" />
'''
    anchor='android:id="@+id/kox_shader_preset_label"'
    pos=xml.find(anchor)
    if pos<0: raise SystemExit("Settings SHADER preset label not found for folder picker insertion")
    start=xml.rfind("<TextView",0,pos)
    xml=xml[:start]+folder_ui+xml[start:]
    layout.write_text(xml,encoding="utf-8")

settings=root/"android/app/src/main/java/com/pes2017/recomp/SettingsActivity.kt"
source=settings.read_text(encoding="utf-8")
if "kox_shader_folder_label" not in source:
    anchor='                  val presetLabel = findViewById<TextView>(R.id.kox_shader_preset_label)'
    setup='''                  val folderLabel=findViewById<TextView>(R.id.kox_shader_folder_label)
                  folderLabel.text="Shader folder: "+(store.getString("folder_uri",null) ?: "not selected")
                  findViewById<Button>(R.id.kox_shader_folder).setOnClickListener {
                      val intent=Intent(Intent.ACTION_OPEN_DOCUMENT_TREE).apply {
                          addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
                      }
                      startActivityForResult(intent,7418)
                  }
'''
    if source.count(anchor)!=1: raise SystemExit("SettingsActivity shader folder control anchor mismatch")
    source=source.replace(anchor,setup+anchor,1)
    close=source.rfind("}")
    handler='''
    override fun onActivityResult(requestCode:Int,resultCode:Int,data:Intent?) {
        super.onActivityResult(requestCode,resultCode,data)
        if(requestCode==7418 && resultCode==RESULT_OK && data?.data!=null) {
            val uri=data.data!!
            val flags=data.flags and (Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
            try {
                contentResolver.takePersistableUriPermission(uri,flags)
                getSharedPreferences("kox_live_shader",MODE_PRIVATE).edit().putString("folder_uri",uri.toString()).apply()
                findViewById<TextView>(R.id.kox_shader_folder_label).text="Shader folder: "+(uri.lastPathSegment ?: "selected")
            } catch(_:Exception) {
                findViewById<TextView>(R.id.kox_shader_folder_label).text="Folder permission could not be saved"
            }
        }
    }
'''
    source=source[:close]+handler+source[close:]
    settings.write_text(source,encoding="utf-8")

# Remove stale SAF result forwarding from the in-game Activity.
game=root/"android/app/src/main/java/com/pes2017/recomp/GameActivity.kt"
gs=game.read_text(encoding="utf-8")
gs=re.sub(r'\\s*override fun onActivityResult\\(requestCode: Int, resultCode: Int, data: android\\.content\\.Intent\\?\\)\\s*\\{\\s*super\\.onActivityResult\\(requestCode, resultCode, data\\)\\s*if \\(requestCode == KoxShaderPanel\\.FOLDER_REQUEST\\)\\s*\\{\\s*KoxShaderPanel\\.handleFolderResult\\(this, resultCode, data\\)\\s*\\}\\s*\\}',"",gs,count=1)
game.write_text(gs,encoding="utf-8")

panel_check=shader_panel.read_text(encoding="utf-8")
settings_check=settings.read_text(encoding="utf-8")
if any(x in panel_check for x in ("PILIH FOLDER","folder_uri","DocumentsContract","FOLDER_REQUEST")): raise SystemExit("Popup still contains folder picker")
if "kox_shader_folder" not in settings_check or "takePersistableUriPermission" not in settings_check: raise SystemExit("Settings folder picker verification failed")
if not all(x in panel_check for x in ("Ultra Clarity","HDR Cinematic","Vivid Grass","Broadcast Pro","Sharpen","Exposure")): raise SystemExit("Preset/editor verification failed")
print("KOX shader popup and Settings folder picker verified.")
