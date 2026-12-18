#!/usr/bin/env python3
from pathlib import Path
import re

game = Path("android/app/src/main/java/com/pes2017/recomp/GameActivity.kt")
s = game.read_text(encoding="utf-8")

# Port Winlator Modern's actual interaction model: direct drag, saved X/Y,
# tap-to-switch horizontal/vertical, scale and background alpha.
touch_marker = "// kox_fps_hud_drag:"
touch_start = -1
touch_close_end = -1
if touch_marker in s:
    touch_start = s.rfind("\n", 0, s.index(touch_marker)) + 1
    touch_end_anchor = 'statsText.translationY = hudPositionStore.getFloat("ty", 0f)'
    touch_end_pos = s.find(touch_end_anchor, touch_start)
    if touch_end_pos < 0:
        raise SystemExit("Winlator HUD legacy position restore block end not found")
    touch_close_line = s.find("\n", touch_end_pos)
    touch_close_end = s.find("\n", touch_close_line + 1)
    if touch_close_line < 0 or touch_close_end < 0:
        raise SystemExit("Winlator HUD legacy position restore block is incomplete")
elif 'hudContainer.addView(\n            statsText,' in s:
    # Upstream 0.3.2 has no legacy position restore block; attach the handler
    # before adding statsText to hudContainer. The posted restore runs after layout.
    touch_start = s.index('        hudContainer.addView(\n            statsText,')
    touch_close_end = touch_start - 1
else:
    raise SystemExit("Upstream HUD label/container insertion anchor not found")

touch = r'''                  // Move the HUD container in the full-screen root; statsText's parent
                  // is only as wide as the label and cannot provide a draggable area.
                  // kox_fps_hud_drag: compatibility marker for the existing HUD-preservation guard.
                  val hudPositionStore = getSharedPreferences("kox_fps_hud", MODE_PRIVATE)
                  statsText.isClickable = true
                  statsText.isFocusable = true
                  statsText.elevation = pad(12).toFloat()
                  statsText.setPadding(pad(6), pad(6), pad(6), pad(6))
                  hudContainer.post {
                      val rootView = hudContainer.parent as? View
                      if (rootView != null && rootView.width > 0 && rootView.height > 0) {
                          val maxX = (rootView.width - hudContainer.width).coerceAtLeast(0).toFloat()
                          val maxY = (rootView.height - hudContainer.height).coerceAtLeast(0).toFloat()
                          hudContainer.x = hudPositionStore.getFloat("x", pad(8).toFloat()).coerceIn(0f, maxX)
                          hudContainer.y = hudPositionStore.getFloat("y", pad(6).toFloat()).coerceIn(0f, maxY)
                      }
                  }
                  var hudDownX = 0f
                  var hudDownY = 0f
                  var hudStartX = 0f
                  var hudStartY = 0f
                  var hudStartWidth = 0
                  var hudStartHeight = 0
                  var hudDragged = false
                  var hudResizing = false
                  statsText.setOnTouchListener { view, event ->
                      val rootView = hudContainer.parent as? View
                      when (event.actionMasked) {
                          android.view.MotionEvent.ACTION_DOWN -> {
                              hudDownX = event.rawX
                              hudDownY = event.rawY
                              hudStartX = hudContainer.x
                              hudStartY = hudContainer.y
                              hudStartWidth = view.width
                              hudStartHeight = view.height
                              hudDragged = false
                              hudResizing = event.x >= view.width - pad(22) && event.y >= view.height - pad(22)
                              view.parent?.requestDisallowInterceptTouchEvent(true)
                              true
                          }
                          android.view.MotionEvent.ACTION_MOVE -> {
                              val dx = event.rawX - hudDownX
                              val dy = event.rawY - hudDownY
                              if (kotlin.math.abs(dx) + kotlin.math.abs(dy) > pad(4)) hudDragged = true
                              if (hudDragged && rootView != null) {
                                  if (hudResizing) {
                                      val lp = view.layoutParams
                                      val maxWidth = (rootView.width - hudStartX.toInt()).coerceAtLeast(pad(80))
                                      val maxHeight = (rootView.height - hudStartY.toInt()).coerceAtLeast(pad(28))
                                      lp.width = (hudStartWidth + dx.toInt()).coerceIn(pad(80), maxWidth)
                                      lp.height = (hudStartHeight + dy.toInt()).coerceIn(pad(28), maxHeight)
                                      view.layoutParams = lp
                                  } else {
                                      val maxX = (rootView.width - hudContainer.width).coerceAtLeast(0).toFloat()
                                      val maxY = (rootView.height - hudContainer.height).coerceAtLeast(0).toFloat()
                                      hudContainer.x = (hudStartX + dx).coerceIn(0f, maxX)
                                      hudContainer.y = (hudStartY + dy).coerceIn(0f, maxY)
                                  }
                              }
                              true
                          }
                          android.view.MotionEvent.ACTION_UP -> {
                              if (rootView != null) {
                                  if (hudDragged) {
                                      hudPositionStore.edit()
                                          .putFloat("x", hudContainer.x)
                                          .putFloat("y", hudContainer.y)
                                          .putInt("width_px", view.width)
                                          .putInt("height_px", view.height)
                                          .apply()
                                  } else {
                                      val horizontal = hudPositionStore.getBoolean("horizontal", true)
                                      hudPositionStore.edit().putBoolean("horizontal", !horizontal).apply()
                                      statsText.setSingleLine(!horizontal)
                                      statsText.maxLines = if (!horizontal) 1 else 16
                                      statsText.requestLayout()
                                  }
                              }
                              view.parent?.requestDisallowInterceptTouchEvent(false)
                              true
                          }
                          android.view.MotionEvent.ACTION_CANCEL -> {
                              view.parent?.requestDisallowInterceptTouchEvent(false)
                              true
                          }
                          else -> false
                      }
                  }
'''
s = s[:touch_start] + touch + s[touch_close_end + 1:]

# Use Winlator's per-metric palette and behavior, with KOX's saved appearance controls.
color_method = r'''    // Winlator Modern metric palette: individual Paint-equivalent colors for each label.
              private fun koxColorizeHud(source: CharSequence): CharSequence {
                  val styled = android.text.SpannableString(source)
                  val appearance = getSharedPreferences("kox_fps_hud", MODE_PRIVATE)
                  val swatches = intArrayOf(
                      0xFF000000.toInt(), 0xFF76FF03.toInt(), 0xFF00E5FF.toInt(),
                      0xFFE040FB.toInt(), 0xFFFFEA00.toInt(), 0xFFFF8000.toInt(),
                      0xFFEF5350.toInt(), 0xFF40C440.toInt(), 0xFFA9D6FF.toInt(),
                      0xFFB0FFB0.toInt(), 0xFF00E676.toInt(), 0xFFFFFFFF.toInt(),
                      0xFF40C4FF.toInt(), 0xFFFFAB40.toInt(), 0xFFFF80AB.toInt(),
                      0xFFB2FF59.toInt(), 0xFF18FFFF.toInt(), 0xFFB0BEC5.toInt(),
                  )
                  fun metricColor(key: String, fallback: Int) =
                      swatches[appearance.getInt(key, fallback).coerceIn(0, swatches.lastIndex)]
                  val palette = listOf(
                      Regex("(?i)GPU") to metricColor("color_gpu", 3),
                      Regex("(?i)GPU Name") to metricColor("color_gpu_name", 8),
                      Regex("(?i)FPS") to metricColor("color_fps", 1),
                      Regex("(?i)CPU") to metricColor("color_cpu", 2),
                      Regex("(?i)RAM") to metricColor("color_ram", 9),
                      Regex("(?i)Tex") to metricColor("color_texture", 3),
                      Regex("(?i)Renderer|Vulkan") to metricColor("color_renderer", 4),
                      Regex("(?i)Temp|BAT|°C") to metricColor("color_temperature", 6),
                      Regex("(?i)PWR|Power") to metricColor("color_power", 5),
                      Regex("(?i)Shaders?") to metricColor("color_shader", 10),
                  )
                  for ((pattern, color) in palette) {
                      for (match in pattern.findAll(styled)) {
                          styled.setSpan(
                              android.text.style.ForegroundColorSpan(color),
                              match.range.first, match.range.last + 1,
                              android.text.Spannable.SPAN_EXCLUSIVE_EXCLUSIVE,
                          )
                      }
                  }
                  return styled
              }

'''
if "private fun koxColorizeHudWinlator(" not in s:
    companion = s.rfind("    companion object")
    if companion < 0:
        raise SystemExit("GameActivity companion object insertion anchor missing")
    winlator_color_method = color_method.replace(
        "private fun koxColorizeHud(source: CharSequence)",
        "private fun koxColorizeHudWinlator(source: CharSequence)",
    )
    s = s[:companion] + winlator_color_method + "\n" + s[companion:]
s = s.replace("koxColorizeHud(statsText.text)", "koxColorizeHudWinlator(statsText.text)")
s = s.replace("koxColorizeHud(text)", "koxColorizeHudWinlator(text)")
if "private fun koxColorizeHudWinlator(" not in s:
    raise SystemExit("Winlator metric color function was not installed")

# Replace the old text/background-only styling with Winlator's scale/opacity model
# plus independently adjustable KOX width/height and rounded background bounds.
appearance_anchor = 'val hudAppearance = getSharedPreferences("kox_fps_hud", MODE_PRIVATE)'
appearance_start_pos = s.find(appearance_anchor)
if appearance_start_pos < 0:
    raise SystemExit("HUD appearance start anchor not found")
appearance_start = s.rfind("\n", 0, appearance_start_pos) + 1
appearance_end_anchor = "statsText.setBackgroundColor(Color.argb((hudAlpha * 2.55f).roundToInt(), 0, 0, 0))"
appearance_end_pos = s.find(appearance_end_anchor, appearance_start_pos)
if appearance_end_pos < 0:
    raise SystemExit("HUD appearance end anchor not found")
appearance_end = s.find("\n", appearance_end_pos)
if appearance_end < 0:
    appearance_end = len(s)
else:
    appearance_end += 1
appearance_code = r'''                val hudAppearance = getSharedPreferences("kox_fps_hud", MODE_PRIVATE)
                val horizontalHud = hudAppearance.getBoolean("horizontal", true)
                statsText.isSingleLine = horizontalHud
                statsText.maxLines = if (horizontalHud) 1 else 16
                statsText.textSize = hudAppearance.getInt("text_size", 12).toFloat()
                val fontFamilies = arrayOf(
                    android.graphics.Typeface.MONOSPACE,
                    android.graphics.Typeface.SANS_SERIF,
                    android.graphics.Typeface.SERIF,
                )
                val fontFamily = fontFamilies[hudAppearance.getInt("font_family", 0).coerceIn(0, fontFamilies.lastIndex)]
                val fontStyle = if (hudAppearance.getBoolean("bold", true)) android.graphics.Typeface.BOLD else android.graphics.Typeface.NORMAL
                statsText.typeface = android.graphics.Typeface.create(fontFamily, fontStyle)
                val hudPalette = intArrayOf(
                    0xFF00FF66.toInt(), 0xFF00D9FF.toInt(), 0xFFB56BFF.toInt(), 0xFFFFD54F.toInt(),
                    0xFFFF7043.toInt(), Color.WHITE, 0xFFFF5252.toInt(), 0xFF69F0AE.toInt(),
                    0xFF40C4FF.toInt(), 0xFFE040FB.toInt(), 0xFFFFAB40.toInt(), 0xFFB2FF59.toInt(),
                    0xFF18FFFF.toInt(), 0xFFFF80AB.toInt(), 0xFFEA80FC.toInt(), 0xFFFFF176.toInt(),
                    0xFF90CAF9.toInt(), 0xFFB0BEC5.toInt()
                )
                statsText.setTextColor(hudPalette[hudAppearance.getInt("text_color_index", 5).coerceIn(0, hudPalette.lastIndex)])
                // Winlator Modern scale slider is centred on 1x at value 50.
                val hudScale = (hudAppearance.getInt("hud_scale", 50).coerceIn(0, 100) / 50f).coerceIn(0f, 2f)
                statsText.scaleX = hudScale
                statsText.scaleY = hudScale
                val parentWidth = hudContainer.width
                val widthPercent = hudAppearance.getInt("width_pct", 0).coerceIn(0, 100)
                val savedWidth = hudAppearance.getInt("width_px", 0)
                val heightDp = hudAppearance.getInt("height_dp", 0).coerceIn(0, 180)
                val savedHeight = hudAppearance.getInt("height_px", 0)
                val hudParams = statsText.layoutParams
                hudParams.width = when {
                    widthPercent > 0 && parentWidth > 0 -> (parentWidth * widthPercent / 100).coerceAtLeast(pad(80))
                    savedWidth > 0 -> savedWidth.coerceAtMost(parentWidth.coerceAtLeast(savedWidth))
                    else -> ViewGroup.LayoutParams.WRAP_CONTENT
                }
                hudParams.height = when {
                    heightDp > 0 -> pad(heightDp)
                    savedHeight > 0 -> savedHeight
                    else -> ViewGroup.LayoutParams.WRAP_CONTENT
                }
                statsText.layoutParams = hudParams
                val padding = hudAppearance.getInt("padding", 6).coerceIn(0, 24)
                statsText.setPadding(pad(padding), pad(padding), pad(padding), pad(padding))
                statsText.gravity = android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
                val bgSwatches = intArrayOf(
                    0xFF000000.toInt(), 0xFF76FF03.toInt(), 0xFF00E5FF.toInt(), 0xFFE040FB.toInt(),
                    0xFFFFEA00.toInt(), 0xFFFF8000.toInt(), 0xFFEF5350.toInt(), 0xFF40C440.toInt(),
                    0xFFA9D6FF.toInt(), 0xFFB0FFB0.toInt(), 0xFF00E676.toInt(), Color.WHITE,
                    0xFF40C4FF.toInt(), 0xFFFFAB40.toInt(), 0xFFFF80AB.toInt(), 0xFFB2FF59.toInt(),
                    0xFF18FFFF.toInt(), 0xFFB0BEC5.toInt()
                )
                val bgColor = bgSwatches[hudAppearance.getInt("bg_color_index", 0).coerceIn(0, bgSwatches.lastIndex)]
                val bgAlpha = hudAppearance.getInt("bg_alpha", 100).coerceIn(0, 100)
                val corner = pad(hudAppearance.getInt("corner", 5).coerceIn(0, 24)).toFloat()
                val borderWidth = pad(hudAppearance.getInt("border_width", 0).coerceIn(0, 5))
                val borderColors = intArrayOf(0xFFFFD45A.toInt(), Color.WHITE, 0xFF00D9FF.toInt(), 0xFF69F0AE.toInt(), 0xFFFF5252.toInt())
                val borderColor = borderColors[hudAppearance.getInt("border_color_index", 0).coerceIn(0, borderColors.lastIndex)]
                statsText.background = android.graphics.drawable.GradientDrawable().apply {
                    setColor(Color.argb((180 * bgAlpha / 100f).toInt(), Color.red(bgColor), Color.green(bgColor), Color.blue(bgColor)))
                    cornerRadius = corner
                    if (borderWidth > 0) setStroke(borderWidth, borderColor)
                }
'''
appearance_indent = s[appearance_start:appearance_start_pos]
appearance_lines = appearance_code.splitlines()
appearance_replacement = "\n".join(
    appearance_indent + (line[16:] if line.startswith(" " * 16) else line)
    for line in appearance_lines
)
s = s[:appearance_start] + appearance_replacement + "\n" + s[appearance_end:]

# Add the Winlator scale/opacity/background and position/size controls to Appearance.
appearance_insert = r'''                          addSlider("HUD scale (Winlator 0x–2x)", "hud_scale", 0, 100, 50)
                          addSlider("HUD opacity", "bg_alpha", 0, 100, 100)
                          addSlider("Panel width (0 = Auto)", "width_pct", 0, 100, 0)
                          addSlider("Panel height dp (0 = Auto)", "height_dp", 0, 180, 0)
                          addSlider("Panel padding", "padding", 0, 24, 6)
                          addSlider("Background corner radius", "corner", 0, 24, 5)
                          addSlider("Border thickness", "border_width", 0, 5, 0)

                          val hudSwatchNames = arrayOf(
                              "Black", "Green", "Cyan", "Purple", "Gold", "Orange", "Red",
                              "Mint", "Sky", "Pale Green", "Light Green", "White", "Blue",
                              "Amber", "Pink", "Lime", "Aqua", "Silver"
                          )
                          fun addHudColorPicker(labelText: String, key: String, fallback: Int) {
                              content.addView(TextView(this@GameActivity).apply {
                                  text = labelText
                                  setTextColor(Color.WHITE)
                                  setPadding(0, pad(6), 0, pad(2))
                              })
                              content.addView(android.widget.Spinner(this@GameActivity).apply {
                                  adapter = android.widget.ArrayAdapter(
                                      this@GameActivity,
                                      android.R.layout.simple_spinner_dropdown_item,
                                      hudSwatchNames,
                                  )
                                  setSelection(appearance.getInt(key, fallback).coerceIn(0, hudSwatchNames.lastIndex))
                                  onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
                                      override fun onNothingSelected(parent: android.widget.AdapterView<*>?) {}
                                      override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, position: Int, id: Long) {
                                          appearance.edit().putInt(key, position).apply()
                                      }
                                  }
                              })
                          }
                          addHudColorPicker("Background color", "bg_color_index", 0)
                          addHudColorPicker("Border color", "border_color_index", 0)
                          addHudColorPicker("FPS label color", "color_fps", 1)
                          addHudColorPicker("GPU label color", "color_gpu", 3)
                          addHudColorPicker("CPU label color", "color_cpu", 2)
                          addHudColorPicker("RAM label color", "color_ram", 9)
                          addHudColorPicker("Renderer label color", "color_renderer", 4)
                          addHudColorPicker("Temperature label color", "color_temperature", 6)
                          addHudColorPicker("Power label color", "color_power", 5)
                          val fontFamilySpinner = android.widget.Spinner(this@GameActivity).apply {
                              adapter = android.widget.ArrayAdapter(
                                  this@GameActivity,
                                  android.R.layout.simple_spinner_dropdown_item,
                                  arrayOf("Monospace", "Sans Serif", "Serif"),
                              )
                              setSelection(appearance.getInt("font_family", 0).coerceIn(0, 2))
                              onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
                                  override fun onNothingSelected(parent: android.widget.AdapterView<*>?) {}
                                  override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, position: Int, id: Long) {
                                      appearance.edit().putInt("font_family", position).apply()
                                  }
                              }
                          }
                          content.addView(TextView(this@GameActivity).apply { text = "Font family"; setTextColor(Color.WHITE) })
                          content.addView(fontFamilySpinner)
'''
horizontal_line = "content.addView(horizontal)"
horizontal_pos = s.find(horizontal_line)
if horizontal_pos < 0:
    raise SystemExit("HUD horizontal appearance switch anchor not found")
horizontal_line_end = s.find("\n", horizontal_pos)
if horizontal_line_end < 0:
    raise SystemExit("HUD horizontal appearance switch line is incomplete")
s = s[:horizontal_line_end + 1] + appearance_insert + s[horizontal_line_end + 1:]

# Keep the output idempotent and verify the critical behavior is present.
checks = {
    "Winlator tap orientation toggle": 'putBoolean("horizontal", !horizontal)' in s,
    "Free drag position persistence": 'putFloat("x", hudContainer.x)' in s and 'putFloat("y", hudContainer.y)' in s,
    "Resizable lower-right corner": "hudResizing" in s and 'putInt("width_px", view.width)' in s,
    "Winlator scale": 'getInt("hud_scale", 50)' in s and "statsText.scaleX = hudScale" in s,
    "Background opacity": 'getInt("bg_alpha", 100)' in s and 'addSlider("HUD opacity", "bg_alpha"' in s and "GradientDrawable()" in s,
    "Per-metric editable colors": 'getInt(key, fallback)' in s and 'addHudColorPicker("FPS label color"' in s,
    "Font family": 'getInt("font_family", 0)' in s,
    "20:9 panel width control": 'addSlider("Panel width (0 = Auto)"' in s,
}
for name, ok in checks.items():
    print(f"{name}: {'OK' if ok else 'MISSING'}")
if not all(checks.values()):
    raise SystemExit("Winlator-style KOX HUD implementation verification failed")


# Add the live FPS limiter to the HUD checklist using the actual dialog anchor.
# The upstream-generated HUD panel has changed formatting across patch revisions;
# anchor on the dialog's checklist binding rather than the appearanceButton layout.
fps_block = r"""
                  val fpsLockLabel = TextView(this).apply {
                      text = "FPS LOCK: ${prefs.fpsLimit.coerceIn(30, 120)}"
                      setTextColor(Color.WHITE)
                      textSize = 14f
                      setPadding(0, pad(14), 0, pad(4))
                  }
                  checklist.addView(fpsLockLabel)
                  checklist.addView(SeekBar(this).apply {
                      max = 90
                      progress = prefs.fpsLimit.coerceIn(30, 120) - 30
                      setOnSeekBarChangeListener(object : android.widget.SeekBar.OnSeekBarChangeListener {
                          override fun onProgressChanged(bar: SeekBar, value: Int, fromUser: Boolean) {
                              if (!fromUser) return
                              val limit = value + 30
                              fpsLockLabel.text = "FPS LOCK: $limit"
                              prefs.fpsLimit = limit
                              runCatching { NativeBridge.nativeSetOption("PES17_FPS_LIMIT", limit.toString()) }
                          }
                          override fun onStartTrackingTouch(bar: SeekBar) = Unit
                          override fun onStopTrackingTouch(bar: SeekBar) = Unit
                      })
                  })
"""
if "FPS LOCK:" not in s:
    candidates = [".setView(checklist)", ".setView(android.widget.ScrollView(this).apply"]
    anchor = next((a for a in candidates if s.count(a) == 1), None)
    if anchor is None:
        raise SystemExit("HUD dialog checklist binding anchor mismatch; found neither unique checklist view binding")
    # Insert executable Kotlin statements before the AlertDialog.Builder chain.
    # Inserting immediately before .setView(checklist) breaks the fluent builder
    # chain by placing val declarations between .setTitle(...) and .setView(...).
    dialog_anchor = "        val dialog = AlertDialog.Builder(this)"
    if s.count(dialog_anchor) != 1:
        raise SystemExit(
            f"HUD dialog declaration anchor mismatch: expected one, found {s.count(dialog_anchor)}"
        )
    pos = s.index(dialog_anchor)
    line_start = s.rfind("\\n", 0, pos) + 1
    indent = s[line_start:pos]
    block = "\\n".join(indent + line if line else "" for line in fps_block.strip("\\n").splitlines()) + "\\n"
    s = s[:line_start] + block + s[line_start:]

# Always place the metric checklist in a bounded vertical scroll container.
plain_view = ".setView(checklist)"
scroll_view = """.setView(android.widget.ScrollView(this).apply {
                          isFillViewport = true
                          addView(checklist)
                      })"""
if plain_view in s:
    if s.count(plain_view) != 1:
        raise SystemExit("HUD dialog plain checklist binding is ambiguous")
    s = s.replace(plain_view, scroll_view, 1)
elif ".setView(android.widget.ScrollView(this)" not in s:
    raise SystemExit("HUD dialog has no recognized checklist view binding")

if "FPS LOCK:" not in s or 'NativeBridge.nativeSetOption("PES17_FPS_LIMIT", limit.toString())' not in s:
    raise SystemExit("HUD live FPS lock insertion verification failed")
if ".setView(android.widget.ScrollView(this)" not in s:
    raise SystemExit("HUD scroll container verification failed")


# Normalize the keyboard dialog to an explicitly typed AppCompat dialog.
# This avoids Kotlin resolving chained Builder/window calls against the wrong receiver
# after the generated HUD code is inserted into GameActivity.
keyboard_pattern = re.compile(
    r'    override fun onKeyboard\(title: String, description: String, initial: String, maxLength: Int\) \{.*?'
    r'\n    override fun onRumble\(',
    re.S,
)
keyboard_replacement = r'''    override fun onKeyboard(title: String, description: String, initial: String, maxLength: Int) {
        runOnUiThread {
            val input = android.widget.EditText(this).apply {
                setText(initial)
                setSelection(text.length)
                filters = arrayOf(android.text.InputFilter.LengthFilter(if (maxLength > 0) maxLength else 256))
                inputType = android.text.InputType.TYPE_CLASS_TEXT
                imeOptions = android.view.inputmethod.EditorInfo.IME_ACTION_DONE
                setSingleLine(true)
            }
            val builder: androidx.appcompat.app.AlertDialog.Builder =
                androidx.appcompat.app.AlertDialog.Builder(this)
            builder.setTitle(if (title.isBlank()) "Enter text" else title)
            builder.setMessage(description)
            builder.setView(input)
            builder.setCancelable(false)
            builder.setPositiveButton(android.R.string.ok) { _, _ ->
                NativeBridge.nativeKeyboardResult(true, input.text.toString())
            }
            builder.setNegativeButton(android.R.string.cancel) { _, _ ->
                NativeBridge.nativeKeyboardResult(false, "")
            }
            val dialog: androidx.appcompat.app.AlertDialog = builder.create()
            input.setOnEditorActionListener { _, action, _ ->
                if (action == android.view.inputmethod.EditorInfo.IME_ACTION_DONE) {
                    dialog.getButton(android.content.DialogInterface.BUTTON_POSITIVE).performClick()
                    true
                } else false
            }
            dialog.setOnShowListener {
                dialog.window?.setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE)
            }
            dialog.show()
            input.requestFocus()
        }
    }

    override fun onRumble('''
updated = keyboard_pattern.subn(lambda _: keyboard_replacement, s, count=1)
if updated[1] != 1:
    raise SystemExit("Could not normalize the upstream onKeyboard dialog block")
s = updated[0]

game.write_text(s, encoding="utf-8")
print("Winlator Modern HUD interaction, metrics palette, scale/alpha and KOX panel customization applied.")
