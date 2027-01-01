package ai.kocherla.companion

import android.animation.ValueAnimator
import android.annotation.SuppressLint
import android.app.Activity
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.BitmapShader
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ComposeShader
import android.graphics.LinearGradient
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.RadialGradient
import android.graphics.Shader
import android.graphics.Shader.TileMode.CLAMP
import android.graphics.SweepGradient
import android.os.SystemClock
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.animation.PathInterpolator
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin

/**
 * The app's opening: Ko, the logo, lights up in the fire of KOCHERLA's pill and card, and the fire opens into the
 * page. It plays when the app is started from its icon and lasts [KoFire.END] seconds. A touch skips it, and with
 * Android's animations switched off it does not play.
 */
@SuppressLint("ViewConstructor")
class Opening private constructor(activity: Activity) : View(activity) {
    private val fire = KoFire(BitmapFactory.decodeResource(resources, R.drawable.ko_k))
    private var start = 0L

    override fun onDraw(canvas: Canvas) {
        val now = SystemClock.uptimeMillis()
        if (start == 0L) start = now
        val t = (now - start) / 1000f
        if (t >= KoFire.END) {
            post(::end)
            return
        }
        fire.draw(canvas, width.toFloat(), height.toFloat(), t)
        postInvalidateOnAnimation()
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onTouchEvent(event: MotionEvent): Boolean {
        post(::end)
        return true
    }

    private fun end() {
        (parent as? ViewGroup)?.removeView(this)
    }

    companion object {
        fun play(activity: Activity) {
            if (!ValueAnimator.areAnimatorsEnabled()) return
            val view = Opening(activity).apply { importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO }
            (activity.window.decorView as ViewGroup).addView(view, ViewGroup.LayoutParams(MATCH_PARENT, MATCH_PARENT))
        }
    }
}

/**
 * Draws one moment of the opening. The orb, its ring and the wave are those of the pill and the card on the PC
 * (apps/desktop/src/lib/fire.ts); the order of things is that of the PC's loading screen (src-tauri/splash).
 * [k] is the K without its orb. Lengths are in units of the logo's drawing, where the K is 228 by 224.
 */
class KoFire(private val k: Bitmap) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val adding = PorterDuffXfermode(PorterDuff.Mode.ADD) // light on light grows brighter
    private val path = Path()
    private var t = 0f
    private var u = 1f // one unit in pixels
    private var x = 0f // the middle of the orb
    private var y = 0f
    private var leave = 0f // from 0 to 1 when the opening goes over into the page

    fun draw(c: Canvas, w: Float, h: Float, t: Float) {
        this.t = t
        u = min(w, h) * 0.5f / 262
        x = w / 2 + 73 * u
        y = h / 2
        leave = smooth(part(LEAVE, LEAVE + 0.3f))
        val open = WIDEN.getInterpolation(part(LEAVE + 0.15f, END)) * hypot(max(x, w - x), max(y, h - y)) / 0.8f
        c.save()
        if (open > 0) c.clipOutPath(path.apply { rewind(); addCircle(x, y, open * 0.87f, Path.Direction.CW) })
        c.drawColor(Color.BLACK)
        wave(c, w)
        letter(c)
        burst(c)
        orb(c)
        c.restore()
        if (open > 0) { // its edge burns, and the page shows inside
            fill(radial(open, 0.8f to tint(WINE, 0f), 0.85f to tint(WINE), 0.89f to tint(RED), 0.93f to tint(ORANGE),
                0.96f to tint(AMBER), 0.98f to tint(CREAM), 1f to tint(CREAM, 0f)))
            c.drawCircle(x, y, open, paint)
        }
    }

    /** The fire burns across the K, away from the orb, and leaves it white. */
    private fun letter(c: Canvas) {
        val burnt = part(0.15f, 0.9f)
        val reach = (60 + 370 * BURN.getInterpolation(burnt)) * u
        val back = { units: Float -> max(0f, 1 - units * u / reach) }
        val shape = BitmapShader(k, CLAMP, CLAMP)
        shape.setLocalMatrix(Matrix().apply {
            setScale(228 * u / k.width, 224 * u / k.height)
            postTranslate(x - 204 * u, y - 112 * u)
        })
        val box = { c.drawRect(x - 204 * u, y - 112 * u, x + 24 * u, y + 112 * u, paint) }
        val white = radial(reach, 0f to Color.BLACK, back(110f) to Color.BLACK, back(30f) to Color.TRANSPARENT)
        fill(ComposeShader(shape, white, PorterDuff.Mode.DST_IN))
        box()
        if (burnt < 1) {
            val front = radial(reach, 0f to tint(CREAM, 0f), back(190f) to tint(CREAM, 0f), back(95f) to tint(AMBER),
                back(62f) to tint(ORANGE), back(34f) to tint(RED), 1f to tint(WINE, 0f))
            fill(ComposeShader(shape, front, PorterDuff.Mode.SRC_IN))
            box()
        }
    }

    private fun burst(c: Canvas) {
        val q = part(0.06f, 1.2f)
        if (q <= 0 || q >= 1) return
        val size = 36 * u * (if (q < 0.1f) mix(0.4f, 2.2f, q / 0.1f) else mix(2.2f, 4.5f, (q - 0.1f) / 0.9f))
        val a = if (q < 0.1f) q / 0.1f else (1 - (q - 0.1f) / 0.9f).pow(2)
        fill(radial(size, 0f to tint(AMBER, 0.9f * a), 0.4f to tint(ORANGE, 0.5f * a), 0.7f to tint(RED, 0f)), adding)
        c.drawCircle(x, y, size, paint)
    }

    /** An orb of radius 32 inside a ring of radius 56. One light runs round the ring, as while KOCHERLA thinks. */
    private fun orb(c: Canvas) {
        val born = 0.1f + 0.9f * LIGHT.getInterpolation(part(0f, 0.5f))
        val think = 1 - leave
        val lit = min(1f, 0.62f + 0.5f * leave + 0.25f * think)
        val r = 32 * u * (1 + 0.16f * leave)
        val ring = 56 * u * (1 + 0.07f * leave)
        c.save()
        c.scale(born, born, x, y)
        // the light that falls from the orb on the ring
        val far = ring * 1.32f
        val near = r * 0.8f / far
        fill(radial(far, 0f to tint(ORANGE, 0.42f * lit), near to tint(ORANGE, 0.42f * lit),
            near + 0.45f * (1 - near) to tint(RED, 0.13f * lit), 1f to tint(RED, 0f)))
        c.drawCircle(x, y, far, paint)
        // the ring: three strands that lie on each other, and part and bend when it opens
        val turn = Matrix().apply { setRotate((t * (0.7f + 4.6f * think + 1.2f * leave)) * 180 / PI.toFloat(), x, y) }
        val line = ring * 0.075f
        val band = radial(ring * 1.5f, 0.35f to Color.TRANSPARENT, 0.47f to tint(0, 0.16f), 0.57f to tint(0, 0.6f),
            0.667f to Color.BLACK, 0.765f to tint(0, 0.6f), 0.87f to tint(0, 0.16f), 1f to Color.TRANSPARENT)
        fill(ComposeShader(wheel(0.42f * lit, turn), band, PorterDuff.Mode.DST_IN), adding) // its glow
        c.drawCircle(x, y, ring * 1.5f, paint)
        strand(c, -1, ring, line * 0.6f, 0.34f + 0.3f * leave, turn)
        strand(c, 1, ring, line * 0.6f, 0.34f + 0.3f * leave, turn)
        strand(c, 0, ring, line, 0.95f, turn)
        // the orb: a ball of fire, lit from the upper left, with two lights that wander in it
        val ball = { shader: Shader, mode: PorterDuffXfermode? -> fill(shader, mode); c.drawCircle(x, y, r, paint) }
        ball(radial(r * 1.5f, 0f to BALL[0], 0.17f to BALL[1], 0.42f to BALL[2], 0.72f to BALL[3], 1f to BALL[4],
            dx = -0.3f * r, dy = -0.36f * r), null)
        ball(radial(0.8f * r, 0f to tint(RED, 0.5f), 1f to tint(RED, 0f), dx = 0.5f * r * cos(t), dy = 0.45f * r * sin(t * 1.2f)), null)
        ball(radial(0.62f * r, 0f to tint(AMBER, 0.5f + 0.3f * leave), 1f to tint(AMBER, 0f),
            dx = 0.42f * r * cos(t * 0.8f + 2.4f), dy = 0.42f * r * sin(t + 1)), adding)
        ball(radial(r, 0.72f to tint(DARK, 0f), 1f to tint(DARK, 0.62f)), null)
        ball(radial(0.26f * r, 0f to tint(0xFFFFFF, 0.8f), 1f to tint(0xFFFFFF, 0f), dx = -0.36f * r, dy = -0.44f * r), null)
        c.restore()
    }

    private fun strand(c: Canvas, i: Int, ring: Float, width: Float, a: Float, turn: Matrix) {
        val bend = ring * (0.012f + 0.16f * leave)
        val part = ring * (0.012f + 0.05f * leave)
        path.rewind()
        for (n in 0 until 96) {
            val at = n / 96f * TAU
            val wave = sin(2 * at + t * 1.9f + i * 0.75f) * 0.6f + sin(3 * at - t * 2.6f + i * 1.25f) * 0.45f +
                sin(5 * at + t * 3.1f - i) * 0.16f * leave
            val q = ring + i * part * sin(at + t * 0.7f + i) + bend * wave
            if (n == 0) path.moveTo(x + cos(at) * q, y + sin(at) * q) else path.lineTo(x + cos(at) * q, y + sin(at) * q)
        }
        path.close()
        fill(wheel(a, turn), adding, width)
        c.drawPath(path, paint)
    }

    /** The ring's colours: one light with a dark tail, and light all round when it opens. */
    private fun wheel(a: Float, turn: Matrix): Shader {
        val colours = intArrayOf(tint(CREAM, a), tint(AMBER, a), tint(ORANGE, a * (0.35f + 0.65f * leave)),
            tint(RED, a * (0.14f + 0.86f * leave)), tint(WINE, a * (0.25f + 0.75f * leave)), tint(AMBER, a * 0.85f * leave),
            tint(RED, a * (0.3f + 0.7f * leave)), tint(ORANGE, a), tint(CREAM, a))
        return SweepGradient(x, y, colours, WHEEL).apply { setLocalMatrix(turn) }
    }

    /** The strands run out from the orb to both sides, and back into it at the end. */
    private fun wave(c: Canvas, w: Float) {
        val out = smooth(part(0.2f, 0.95f)) * (1 - part(LEAVE, LEAVE + 0.34f))
        if (out <= 0) return
        val reach = 90 * u + out * (max(x, w - x) + 60 * u)
        val high = (88 + 12 * sin(t * 2.7f)) * u * out
        val seen = FloatArray(49) { n ->
            val q = n / 48f
            val far = abs(q * w - x)
            val begin = if (q * w < x) smooth((far / u - 78) / 14) else smooth((far / u - 58) / 32) // behind the K, beside the ring
            min(1f, min(q, 1 - q) / 0.2f) * begin * (1 - smooth((far - reach + 70 * u) / (70 * u)))
        }
        for (s in STRANDS) {
            path.rewind()
            var at = 0f
            while (at <= w + 6) {
                val q = min(1f, at / w)
                val tall = high * s.tall * sin(PI.toFloat() * q).coerceAtLeast(0f)
                val to = y + tall * sin(q * TAU * s.waves - (t + 3) * s.speed + s.start)
                if (at == 0f) path.moveTo(at, to) else path.lineTo(at, to)
                at += 6
            }
            for ((width, a) in listOf(22f to 0.03f, 17f to 0.04f, 13f to 0.05f, 9.5f to 0.07f, 6.5f to 0.1f, 4.2f to 0.2f, 2.4f to 0.9f)) {
                val colours = IntArray(49) { tint(s.colour, a * seen[it]) }
                fill(LinearGradient(0f, 0f, w, 0f, colours, null, CLAMP), adding, width * u)
                c.drawPath(path, paint)
            }
        }
    }

    // -- small helpers ------------------------------------------------------------------
    private fun part(from: Float, to: Float) = ((t - from) / (to - from)).coerceIn(0f, 1f)

    private fun fill(shader: Shader, mode: PorterDuffXfermode? = null, stroke: Float = 0f) {
        paint.shader = shader
        paint.xfermode = mode
        paint.style = if (stroke > 0) Paint.Style.STROKE else Paint.Style.FILL
        paint.strokeWidth = stroke
        paint.strokeJoin = Paint.Join.ROUND
    }

    /** Light round the orb's middle (or [dx], [dy] beside it): at which part of [radius] it has which colour. */
    private fun radial(radius: Float, vararg stops: Pair<Float, Int>, dx: Float = 0f, dy: Float = 0f) =
        RadialGradient(x + dx, y + dy, max(1f, radius), IntArray(stops.size) { stops[it].second },
            FloatArray(stops.size) { stops[it].first }, CLAMP)

    private class Strand(val colour: Int, val waves: Float, val speed: Float, val tall: Float, val start: Float)

    companion object {
        /** When the fire opens into the page, and when the opening is over, in seconds. */
        private const val LEAVE = 1.05f
        const val END = 1.7f

        private const val TAU = 2 * PI.toFloat()
        private const val CREAM = 0xFFE8C4
        private const val AMBER = 0xFFB15C
        private const val ORANGE = 0xFF7A1A
        private const val RED = 0xE11D2A
        private const val WINE = 0x7A0E16
        private const val DARK = 0x320408
        private val BALL = intArrayOf(0xFFF0D8, 0xFFC27A, 0xFF7F22, 0xC9231F, 0x4A070C).map { tint(it) }
        private val WHEEL = floatArrayOf(0f, 0.05f, 0.17f, 0.36f, 0.5f, 0.62f, 0.76f, 0.92f, 1f)
        private val STRANDS = listOf(Strand(WINE, 1.4f, 2.1f, 0.95f, 2.6f), Strand(RED, 1.9f, 3f, 1f, 1.5f),
            Strand(ORANGE, 2.4f, 4f, 0.92f, 0f), Strand(AMBER, 2.9f, 4.9f, 0.66f, 0.9f), Strand(CREAM, 2.4f, 4f, 0.5f, 0.5f))
        private val LIGHT = PathInterpolator(0.3f, 1.25f, 0.5f, 1f)
        private val BURN = PathInterpolator(0.35f, 0.1f, 0.35f, 1f)
        private val WIDEN = PathInterpolator(0.55f, 0f, 0.45f, 1f)

        private fun tint(rgb: Int, a: Float = 1f) = ((a.coerceIn(0f, 1f) * 255 + 0.5f).toInt() shl 24) or rgb
        private fun mix(a: Float, b: Float, q: Float) = a + (b - a) * q
        private fun smooth(v: Float) = v.coerceIn(0f, 1f).let { it * it * (3 - 2 * it) }
    }
}
