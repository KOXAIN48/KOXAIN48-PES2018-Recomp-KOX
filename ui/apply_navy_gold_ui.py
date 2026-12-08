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
    source / "kox_logo.webp": res / "drawable-nodpi" / "kox_logo.webp",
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
        "import android.view.TextureView\nimport android.graphics.Matrix\n")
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
                        if (videoWidth > 0f && videoHeight > 0f && width > 0 && height > 0) {
                            val scale = maxOf(width / videoWidth, height / videoHeight)
                            val scaledWidth = videoWidth * scale
                            val scaledHeight = videoHeight * scale
                            val dx = (width - scaledWidth) / 2f
                            val dy = (height - scaledHeight) / 2f
                            val transform = Matrix()
                            transform.setScale(scale, scale)
                            transform.postTranslate(dx, dy)
                            videoView.setTransform(transform)
                        }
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
if (!main_text.includes("private fun setupLauncherBackgroundVideo()")) {
    if (main_text.count(pause_anchor) !== 1) throw new Error("MainActivity video methods insertion anchor mismatch");
    main_text = main_text.replace(pause_anchor, pause_method + pause_anchor);
}
main_activity.write_text(main_text, encoding="utf-8")



# Apply the translucent video-backed treatment to subpages only. The launcher
# activity_main.xml is deliberately excluded so its appearance stays unchanged.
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

# Convert existing page surfaces to transparent / translucent while preserving
# all native IDs, actions and view hierarchy. Main menu resources are untouched.
for name in ("activity_patches.xml", "activity_settings.xml", "activity_driver.xml"):
    page = res / "layout" / name
    page_text = page.read_text(encoding="utf-8")
    page_text = page_text.replace('android:background="@color/pes_page"', 'android:background="@android:color/transparent"')
    page_text = page_text.replace('android:background="@drawable/bg_panel"', 'android:background="@drawable/bg_subpage_panel"')
    page_text = page_text.replace('android:background="@drawable/bg_panel_title"', 'android:background="@drawable/bg_subpage_header"')
    page_text = page_text.replace('style="@style/SettingGroup"', 'android:background="@drawable/bg_subpage_group" style="@style/SettingGroup"')
    page_text = page_text.replace('android:background="@color/pes_panel"', 'android:background="@drawable/bg_subpage_panel"')
    page_text = page_text.replace('android:background="@color/pes_row"', 'android:background="@drawable/bg_subpage_group"')
    # The old faded hero artwork is removed; the video is the only page backdrop.
    page_text = re.sub(r'    <ImageView(?:(?!    </ImageView>).)*?    </ImageView>\\s*', '', page_text, flags=re.S)
    page.write_text(page_text, encoding="utf-8")

# DriverActivity uses a LinearLayout root; all three screens are hosted in the
# Activity content FrameLayout, where the reusable video surface is inserted.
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

/** Shared muted, looping, center-cropped KOX background for native subpages. */
object KoxSubpageVideo {
    fun attach(activity: Activity) {
        val content = activity.findViewById<FrameLayout>(android.R.id.content) ?: return
        val video = TextureView(activity).apply {
            isOpaque = false
            importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        content.addView(video, 0, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.MATCH_PARENT
        ))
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
                            val scale = maxOf(width / vw, height / vh)
                            val matrix = Matrix().apply {
                                setScale(scale, scale)
                                postTranslate((width - vw * scale) / 2f, (height - vh * scale) / 2f)
                            }
                            video.setTransform(matrix)
                        }
                        if (activity.lifecycle.currentState.isAtLeast(androidx.lifecycle.Lifecycle.State.STARTED)) it.start()
                    }
                    mp.setOnErrorListener { _, _, _ -> prepared = false; true }
                    mp.prepareAsync()
                } catch (_: Throwable) { release() }
            }
            override fun onSurfaceTextureSizeChanged(st: SurfaceTexture, width: Int, height: Int) = Unit
            override fun onSurfaceTextureDestroyed(st: SurfaceTexture): Boolean { release(); return true }
            override fun onSurfaceTextureUpdated(st: SurfaceTexture) = Unit
        }
        activity.lifecycle.addObserver(object : DefaultLifecycleObserver {
            override fun onPause(owner: LifecycleOwner) {
                try { if (player?.isPlaying == true) player?.pause() } catch (_: Throwable) {}
            }
            override fun onResume(owner: LifecycleOwner) {
                if (prepared) try { player?.start() } catch (_: Throwable) {}
            }
            override fun onDestroy(owner: LifecycleOwner) {
                release()
                activity.lifecycle.removeObserver(this)
            }
        })
    }
}
""", encoding="utf-8")

# Install the shared video behind content in each native subpage Activity.
for filename in ("PatchesActivity.kt", "SettingsActivity.kt", "DriverActivity.kt"):
    activity = root / "android/app/src/main/java/com/pes2017/recomp" / filename
    if not activity.is_file():
        raise SystemExit("Missing native Activity: " + filename)
    code = activity.read_text(encoding="utf-8")
    if "KoxSubpageVideo.attach(this)" not in code:
        anchor_call = "setContentView(R.layout."
        match = re.search(r'(?m)^\\s*setContentView\\(R\\.layout\\.[^)]+\\)\\s*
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
        "page_advanced", "page_files", "fps_limit", "hud_level",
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

print(
    f"KOX navy/gold UI installed: {len(copies)} resources; "
    f"native submenu routes preserved; landscape activities updated: {count}."
)
, code)
        if not match:
            raise SystemExit("setContentView anchor missing in " + filename)
        end = match.end()
        code = code[:end] + "\\n        KoxSubpageVideo.attach(this)" + code[end:]
    activity.write_text(code, encoding="utf-8")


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
        "page_advanced", "page_files", "fps_limit", "hud_level",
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

print(
    f"KOX navy/gold UI installed: {len(copies)} resources; "
    f"native submenu routes preserved; landscape activities updated: {count}."
)
