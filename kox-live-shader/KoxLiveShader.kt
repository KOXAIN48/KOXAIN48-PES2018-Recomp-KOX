package com.pes2017.recomp

import android.app.Activity
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.SeekBar
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.widget.SwitchCompat
import java.io.File
import kotlin.math.roundToInt

/** Live post-processing controls. The native Vulkan presenter polls the same INI file while a match runs. */
object KoxLiveShader {
    private data class Parameter(
        val name: String, val initial: Float, val minimum: Float, val maximum: Float, val step: Float,
    )
    private data class Shader(val id: String, val name: String, val parameters: List<Parameter>)
    private data class Settings(
        var enabled: Boolean = false,
        val chain: MutableList<String> = mutableListOf(),
        val values: MutableMap<String, MutableMap<String, Float>> = mutableMapOf(),
    )

    // KOX Navy-Gold theme, matching ui/navy-gold resources.
    private const val TEXT = 0xFFFFFFFF.toInt()
    private const val MUTED = 0xFFA8B8D0.toInt()
    private const val NAVY = 0xFF0A1428.toInt()
    private const val PANEL = 0xE6111E36.toInt()
    private const val GOLD = 0xFFF2C94C.toInt()
    private const val GOLD_LINE = 0x997A6320.toInt()
    private const val ACCENT = GOLD
    private const val BUTTON = 0xE6223555.toInt()

    private fun panelBackground(color: Int = PANEL, radius: Float = 14f): GradientDrawable =
        GradientDrawable().apply {
            cornerRadius = radius
            setColor(color)
            setStroke(1, 0x99D4AF37.toInt())
        }

    private fun makeButton(activity: Activity, label: String): Button = Button(activity).apply {
        text = label
        setTextColor(TEXT)
        background = GradientDrawable().apply {
            cornerRadius = 10f
            setColor(BUTTON)
            setStroke(1, GOLD_LINE)
        }
        setPadding(14, 6, 14, 6)
    }

    private fun readable(text: TextView, color: Int = TEXT) {
        text.setTextColor(color)
        text.setShadowLayer(3f, 1f, 1f, Color.BLACK)
    }

    fun show(activity: Activity) {
        val base = File(activity.getExternalFilesDir(null) ?: activity.filesDir, "PES2018")
        val shaderRoot = File(base, "SHADERS")
        val configFile = File(base, "config/shader_settings.ini")
        shaderRoot.mkdirs()
        configFile.parentFile?.mkdirs()
        if (!configFile.exists()) configFile.writeText("enabled=0\nchain=\n")

        val root = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(8, 6, 8, 6)
            background = panelBackground(NAVY, 18f)
        }
        val header = TextView(activity).apply {
            text = "KOX LIVE SHADER  •  GESER UNTUK PINDAH"
            textSize = 15f
            setTypeface(typeface, android.graphics.Typeface.BOLD)
            setTextColor(GOLD)
            setPadding(8, 6, 8, 8)
            readable(this, GOLD)
            background = GradientDrawable().apply {
                cornerRadius = 12f
                setColor(0xCC111E36.toInt())
                setStroke(1, GOLD_LINE)
            }
        }
        root.addView(header)
        val column = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(6, 2, 6, 2)
            background = panelBackground(PANEL, 12f)
        }
        val scroll = ScrollView(activity).apply {
            setBackgroundColor(Color.TRANSPARENT)
            isFillViewport = false
            addView(column)
        }
        root.addView(scroll, LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f
        ))

        val dialog = AlertDialog.Builder(activity)
            .setView(root)
            .setPositiveButton("TUTUP", null)
            .create()

        var settings = readSettings(configFile)
        var shaders = scan(shaderRoot)

        fun save() {
            val output = StringBuilder()
            output.append("enabled=").append(if (settings.enabled) "1" else "0").append('\n')
            output.append("chain=").append(settings.chain.joinToString(",")).append('\n')
            for ((id, values) in settings.values) {
                output.append('\n').append('[').append(id).append("]\n")
                for ((key, value) in values) output.append(key).append('=').append(value).append('\n')
            }
            val temporary = File(configFile.parentFile, "shader_settings.ini.tmp")
            temporary.writeText(output.toString())
            if (!temporary.renameTo(configFile)) {
                configFile.writeText(output.toString())
                temporary.delete()
            }
        }

        fun render() {
            column.removeAllViews()
            val enabled = SwitchCompat(activity).apply {
                text = "Aktifkan shader"
                setTextColor(GOLD)
                buttonTintList = android.content.res.ColorStateList.valueOf(GOLD)
                isChecked = settings.enabled
                setOnCheckedChangeListener { _, checked ->
                    settings.enabled = checked
                    save()
                }
            }
            column.addView(enabled)
            column.addView(TextView(activity).apply {
                text = "Folder shader: ${shaderRoot.absolutePath}"
                textSize = 11f
                readable(this, MUTED)
                setPadding(0, 6, 0, 10)
            })
            column.addView(makeButton(activity, "SCAN ULANG SHADER").apply {
                setOnClickListener {
                    shaders = scan(shaderRoot)
                    render()
                }
            })

            if (shaders.isEmpty()) {
                column.addView(TextView(activity).apply {
                    text = "Belum ada shader. Buat folder di SHADERS berisi shader.ini dan fragment.glsl."
                    textSize = 13f
                    readable(this)
                    setPadding(0, 12, 0, 12)
                })
            }

            for (shader in shaders) {
                val selected = settings.chain.contains(shader.id)
                val row = LinearLayout(activity).apply {
                    orientation = LinearLayout.HORIZONTAL
                    gravity = Gravity.CENTER_VERTICAL
                }
                val check = CheckBox(activity).apply {
                    text = if (selected) "${settings.chain.indexOf(shader.id) + 1}. ${shader.name}" else shader.name
                    setTextColor(TEXT)
                    buttonTintList = android.content.res.ColorStateList.valueOf(GOLD)
                    isChecked = selected
                    setOnCheckedChangeListener { _, checked ->
                        if (checked && !settings.chain.contains(shader.id)) settings.chain.add(shader.id)
                        if (!checked) settings.chain.remove(shader.id)
                        save()
                        render()
                    }
                }
                row.addView(check, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
                if (selected) {
                    row.addView(makeButton(activity, "↑").apply {
                        isEnabled = settings.chain.indexOf(shader.id) > 0
                        setOnClickListener {
                            val index = settings.chain.indexOf(shader.id)
                            if (index > 0) {
                                val item = settings.chain.removeAt(index)
                                settings.chain.add(index - 1, item)
                                save()
                                render()
                            }
                        }
                    })
                    row.addView(makeButton(activity, "↓").apply {
                        isEnabled = settings.chain.indexOf(shader.id) < settings.chain.lastIndex
                        setOnClickListener {
                            val index = settings.chain.indexOf(shader.id)
                            if (index in 0 until settings.chain.lastIndex) {
                                val item = settings.chain.removeAt(index)
                                settings.chain.add(index + 1, item)
                                save()
                                render()
                            }
                        }
                    })
                }
                column.addView(row)

                if (shader.parameters.isNotEmpty()) {
                    val values = settings.values.getOrPut(shader.id.lowercase()) { mutableMapOf() }
                    for (parameter in shader.parameters) {
                        val key = parameter.name.lowercase()
                        val value = values[key] ?: parameter.initial
                        val steps = ((parameter.maximum - parameter.minimum) / parameter.step)
                            .roundToInt().coerceIn(1, 1000)
                        val label = TextView(activity).apply {
                            text = "${parameter.name}: %.3f".format(value)
                            textSize = 12f
                            readable(this)
                            setPadding(18, 4, 0, 0)
                        }
                        val slider = SeekBar(activity).apply {
                            max = steps
                            progress = ((value - parameter.minimum) / parameter.step).roundToInt().coerceIn(0, steps)
                            progressTintList = android.content.res.ColorStateList.valueOf(ACCENT)
                            thumbTintList = android.content.res.ColorStateList.valueOf(ACCENT)
                            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                                override fun onProgressChanged(bar: SeekBar, progress: Int, fromUser: Boolean) {
                                    if (!fromUser) return
                                    val updated = (parameter.minimum + progress * parameter.step)
                                        .coerceIn(parameter.minimum, parameter.maximum)
                                    values[key] = updated
                                    label.text = "${parameter.name}: %.3f".format(updated)
                                    save()
                                }
                                override fun onStartTrackingTouch(bar: SeekBar) = Unit
                                override fun onStopTrackingTouch(bar: SeekBar) = Unit
                            })
                        }
                        column.addView(label)
                        column.addView(slider)
                    }
                }
            }

            column.addView(TextView(activity).apply {
                text = "Perubahan disimpan otomatis dan diterapkan saat pertandingan berjalan. Maksimal 8 shader dalam satu chain."
                textSize = 11f
                readable(this, MUTED)
                setPadding(0, 12, 0, 4)
            })
        }

        render()
        dialog.show()
        dialog.window?.let { window ->
            window.setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
            window.clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND)
            val display = activity.resources.displayMetrics
            val density = display.density
            // Match the compact left KOX slide-out menu instead of covering most of the game.
            val width = (260f * density).roundToInt()
            val height = (display.heightPixels * 0.78f).roundToInt()
            window.setLayout(width, height)
            window.setGravity(Gravity.START or Gravity.CENTER_VERTICAL)
            window.setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
            dialog.getButton(AlertDialog.BUTTON_POSITIVE)?.apply {
                setTextColor(TEXT)
                background = GradientDrawable().apply {
                    cornerRadius = 10f
                    setColor(0xFF111E36.toInt())
                    setStroke(1, GOLD)
                }
            }

            // Drag from the header. Keep the window inside the visible screen bounds.
            header.setOnTouchListener(object : View.OnTouchListener {
                var downX = 0f
                var downY = 0f
                var startX = 0
                var startY = 0
                override fun onTouch(view: View, event: MotionEvent): Boolean {
                    when (event.action) {
                        MotionEvent.ACTION_DOWN -> {
                            downX = event.rawX
                            downY = event.rawY
                            startX = window.attributes.x
                            startY = window.attributes.y
                            return true
                        }
                        MotionEvent.ACTION_MOVE -> {
                            val params = window.attributes
                            val halfW = display.widthPixels / 2
                            val halfH = display.heightPixels / 2
                            val halfWindowH = height / 2
                            params.x = (startX + (event.rawX - downX).roundToInt())
                                .coerceIn(-halfW + width / 2, halfW - width / 2)
                            params.y = (startY + (event.rawY - downY).roundToInt())
                                .coerceIn(-halfH + halfWindowH, halfH - halfWindowH)
                            window.attributes = params
                            return true
                        }
                        MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> return true
                    }
                    return false
                }
            })
        }
    }


    private fun scan(root: File): List<Shader> {
        return root.listFiles()?.filter { it.isDirectory }?.mapNotNull { dir ->
            val ini = File(dir, "shader.ini")
            if (!ini.isFile) return@mapNotNull null
            var section = ""
            var name = dir.name
            val parameters = mutableListOf<Parameter>()
            for (raw in ini.readLines()) {
                val line = raw.trim()
                if (line.isEmpty() || line.startsWith(";") || line.startsWith("#")) continue
                if (line.startsWith("[") && line.endsWith("]")) {
                    section = line.substring(1, line.length - 1).trim().lowercase()
                    continue
                }
                val split = line.indexOf('=')
                if (split <= 0) continue
                val key = line.substring(0, split).trim()
                val value = line.substring(split + 1).trim()
                if (section == "shader" && key.equals("Name", true)) name = value
                if (section == "parameters" && parameters.size < 16) {
                    val fields = value.split(',').map { it.trim().toFloatOrNull() }
                    val initial = fields.getOrNull(0) ?: 1f
                    val minimum = fields.getOrNull(1) ?: 0f
                    val maximum = fields.getOrNull(2) ?: 2f
                    val step = (fields.getOrNull(3) ?: 0.01f).coerceAtLeast(0.0001f)
                    parameters.add(Parameter(key, initial, minOf(minimum, maximum), maxOf(minimum, maximum), step))
                }
            }
            if (!File(dir, "fragment.glsl").isFile) null else Shader(dir.name, name, parameters)
        }?.sortedBy { it.name.lowercase() } ?: emptyList()
    }

    private fun readSettings(file: File): Settings {
        val settings = Settings()
        var section = ""
        for (raw in file.readLines()) {
            val line = raw.trim()
            if (line.isEmpty() || line.startsWith(";") || line.startsWith("#")) continue
            if (line.startsWith("[") && line.endsWith("]")) {
                section = line.substring(1, line.length - 1).trim().lowercase()
                continue
            }
            val split = line.indexOf('=')
            if (split <= 0) continue
            val key = line.substring(0, split).trim()
            val value = line.substring(split + 1).trim()
            if (section.isEmpty() && key.equals("enabled", true)) {
                settings.enabled = value == "1" || value.equals("true", true)
            } else if (section.isEmpty() && key.equals("chain", true)) {
                settings.chain.addAll(value.split(',').map { it.trim() }.filter { it.isNotEmpty() }.take(8))
            } else if (section.isNotEmpty()) {
                settings.values.getOrPut(section) { mutableMapOf() }[key.lowercase()] = value.toFloatOrNull() ?: 0f
            }
        }
        return settings
    }
}