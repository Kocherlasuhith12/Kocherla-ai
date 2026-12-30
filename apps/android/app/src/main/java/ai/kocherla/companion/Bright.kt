package ai.kocherla.companion

import kotlin.math.exp
import kotlin.math.ln
import kotlin.math.roundToInt
import kotlin.math.sqrt

/**
 * Brightness percent <-> Android's SCREEN_BRIGHTNESS setting (1..255).
 *
 * Android's brightness slider is not linear: since Android 9 it uses the HLG curve from AOSP's
 * BrightnessUtils, so the slider's middle is a low setting value. "Brightness 50" therefore means
 * the slider's middle, not setting 128 (which shows as about 85 % on the slider). Phone makers may
 * tune the curve a little, so the percent is close to, not exactly, what the slider shows.
 */
object Bright {
    private const val R = 0.5
    private const val A = 0.17883277
    private const val B = 0.28466892
    private const val C = 0.55991073
    const val MIN = 1
    const val MAX = 255

    /** Slider position 0..1 -> linear brightness 0..1. */
    fun gammaToLinear(g: Double): Double {
        val x = g.coerceIn(0.0, 1.0)
        val v = if (x <= R) (x / R) * (x / R) else exp((x - C) / A) + B
        return (v / 12.0).coerceIn(0.0, 1.0)
    }

    /** Linear brightness 0..1 -> slider position 0..1. */
    fun linearToGamma(l: Double): Double {
        val v = l.coerceIn(0.0, 1.0) * 12.0
        val g = if (v <= 1.0) R * sqrt(v) else A * ln(v - B) + C
        return g.coerceIn(0.0, 1.0)
    }

    fun toSetting(percent: Int): Int =
        (MIN + (MAX - MIN) * gammaToLinear(percent.coerceIn(0, 100) / 100.0)).roundToInt().coerceIn(MIN, MAX)

    fun toPercent(setting: Int): Int =
        (linearToGamma((setting.coerceIn(MIN, MAX) - MIN).toDouble() / (MAX - MIN)) * 100).roundToInt()
}
