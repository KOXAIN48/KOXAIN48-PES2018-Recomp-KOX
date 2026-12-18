#!/usr/bin/env python3
"""Install a persistent, freely draggable KOX FPS HUD on upstream 0.3.2."""
from pathlib import Path

game = Path("android/app/src/main/java/com/pes2017/recomp/GameActivity.kt")
source = game.read_text(encoding="utf-8")

marker = "// kox_winlator_fps_hud_drag_installed"
if marker in source:
    print("Winlator-style draggable FPS HUD already installed.")
    raise SystemExit(0)

anchor = "        // Icon only, a square of its own: a text Button keeps its minimum width."
if source.count(anchor) != 1:
    raise SystemExit(
        "FPS HUD insertion point mismatch: expected exactly one menu-button anchor; "
        f"found {source.count(anchor)}"
    )

patch = r'''
        // kox_winlator_fps_hud_drag_installed
        // Drag the complete HUD container, not only its text label. Persist screen
        // coordinates so the player's placement survives activity recreation.
        val koxHudPosition = getSharedPreferences("kox_fps_hud", MODE_PRIVATE)
        hudContainer.post {
            val maxX = (root.width - hudContainer.width).coerceAtLeast(0).toFloat()
            val maxY = (root.height - hudContainer.height).coerceAtLeast(0).toFloat()
            hudContainer.x = koxHudPosition.getFloat("x", hudContainer.x).coerceIn(0f, maxX)
            hudContainer.y = koxHudPosition.getFloat("y", hudContainer.y).coerceIn(0f, maxY)
        }

        var koxHudDownRawX = 0f
        var koxHudDownRawY = 0f
        var koxHudStartX = 0f
        var koxHudStartY = 0f
        var koxHudWasDragged = false
        statsText.isClickable = true
        statsText.isLongClickable = false
        statsText.setOnTouchListener { view, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    koxHudDownRawX = event.rawX
                    koxHudDownRawY = event.rawY
                    koxHudStartX = hudContainer.x
                    koxHudStartY = hudContainer.y
                    koxHudWasDragged = false
                    view.parent?.requestDisallowInterceptTouchEvent(true)
                    true
                }
                MotionEvent.ACTION_MOVE -> {
                    val dx = event.rawX - koxHudDownRawX
                    val dy = event.rawY - koxHudDownRawY
                    if (kotlin.math.abs(dx) + kotlin.math.abs(dy) > pad(5)) {
                        koxHudWasDragged = true
                    }
                    if (koxHudWasDragged) {
                        val maxX = (root.width - hudContainer.width).coerceAtLeast(0).toFloat()
                        val maxY = (root.height - hudContainer.height).coerceAtLeast(0).toFloat()
                        hudContainer.x = (koxHudStartX + dx).coerceIn(0f, maxX)
                        hudContainer.y = (koxHudStartY + dy).coerceIn(0f, maxY)
                    }
                    true
                }
                MotionEvent.ACTION_UP -> {
                    if (koxHudWasDragged) {
                        koxHudPosition.edit()
                            .putFloat("x", hudContainer.x)
                            .putFloat("y", hudContainer.y)
                            .apply()
                    } else if (prefs.developerTools) {
                        hudIsExpanded = true
                        statsText.visibility = View.GONE
                        hudExpandedCard.visibility = View.VISIBLE
                    }
                    view.parent?.requestDisallowInterceptTouchEvent(false)
                    true
                }
                MotionEvent.ACTION_CANCEL -> {
                    view.parent?.requestDisallowInterceptTouchEvent(false)
                    true
                }
                else -> false
            }
        }

'''
source = source.replace(anchor, patch + anchor, 1)
game.write_text(source, encoding="utf-8")
print("Installed persistent free-position FPS HUD drag handler.")
