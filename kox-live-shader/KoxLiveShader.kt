package com.pes2017.recomp

import android.app.Activity
import android.view.Gravity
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

    fun show(activity: Activity) {
        val base = File(activity.getExternalFilesDir(null) ?: activity.filesDir, "PES2018")
        val shaderRoot = File(base, "SHADERS")
        val configFile = File(base, "config/shader_settings.ini")
        shaderRoot.mkdirs()
        configFile.parentFile?.mkdirs()
        if (!configFile.exists()) configFile.writeText("enabled=0\nchain=\n")

        val column = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(18, 8, 18, 8)
        }
        val scroll = ScrollView(activity).apply { addView(column) }
        val dialog = AlertDialog.Builder(activity)
            .setTitle("KOX LIVE SHADER")
            .setView(scroll)
            .setPositiveButton("TUTUP", null)
            .create()

        var settings = readSettings(configFile)
        var shaders = scan(shaderRoot)

        fun save() {
            val output = StringBuilder()
            output.append("enabled=").append(if (settings.enabled) "1" else "0").append('\n')
            output.append("chain=").append(settings.chain.joinToString(",")).append('\n')
            for (id in settings.chain) {
                output.append('\n').append('[').append(id).append("]\n")
                val values = settings.values[id.lowercase()].orEmpty()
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
                isChecked = settings.enabled
                setOnCheckedChangeListener { _, checked ->
                    settings.enabled = checked
                    save()
                }
            }
            column.addView(enabled)
            column.addView(TextView(activity).apply {
                text = "Folder shader: \${shaderRoot.absolutePath}"
                textSize = 11f
                alpha = 0.7f
                setPadding(0, 6, 0, 10)
            })
            column.addView(Button(activity).apply {
                text = "SCAN ULANG SHADER"
                setOnClickListener {
                    shaders = scan(shaderRoot)
                    render()
                }
            })

            if (shaders.isEmpty()) {
                column.addView(TextView(activity).apply {
                    text = "Belum ada shader. Buat folder di SHADERS berisi shader.ini dan fragment.glsl."
                    textSize = 13f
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
                    text = if (selected) "\${settings.chain.indexOf(shader.id) + 1}. \${shader.name}" else shader.name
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
                    row.addView(Button(activity).apply {
                        text = "↑"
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
                    row.addView(Button(activity).apply {
                        text = "↓"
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
                            text = "\${parameter.name}: %.3f".format(value)
                            textSize = 12f
                            setPadding(18, 4, 0, 0)
                        }
                        val slider = SeekBar(activity).apply {
                            max = steps
                            progress = ((value - parameter.minimum) / parameter.step).roundToInt().coerceIn(0, steps)
                            setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
                                override fun onProgressChanged(bar: SeekBar, progress: Int, fromUser: Boolean) {
                                    if (!fromUser) return
                                    val updated = (parameter.minimum + progress * parameter.step)
                                        .coerceIn(parameter.minimum, parameter.maximum)
                                    values[key] = updated
                                    label.text = "\${parameter.name}: %.3f".format(updated)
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
                alpha = 0.7f
                setPadding(0, 12, 0, 4)
            })
        }

        render()
        dialog.show()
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
