package ai.kocherla.companion

import android.annotation.SuppressLint
import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.media.AudioManager
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.KeyEvent
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/**
 * While the phone rings because it is looked for (Ringer.kt): a bright page over the lock screen, easy to see in the
 * dark, with one button. It shows nothing private, and the phone stays locked behind it.
 */
class RingActivity : Activity() {
    companion object {
        @SuppressLint("StaticFieldLeak") // set while the page is open, cleared in onDestroy; main thread only
        private var open: RingActivity? = null

        fun close() { open?.finish() }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (!Ringer.ringing) { // it ended before Android brought the page up
            finish()
            return
        }
        open = this
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
            setShowWhenLocked(true)
            setTurnScreenOn(true)
        } else {
            @Suppress("DEPRECATION")
            window.addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON)
        }
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        window.attributes = window.attributes.apply { screenBrightness = WindowManager.LayoutParams.BRIGHTNESS_OVERRIDE_FULL }
        volumeControlStream = AudioManager.STREAM_ALARM
        setContentView(page())
    }

    private fun page() = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        setBackgroundColor(Color.WHITE)
        setPadding(dp(28), dp(48), dp(28), dp(48))
        addView(line("Here I am", 36f, bold = true))
        addView(line("KOCHERLA on your PC is looking for this phone.", 17f))
        addView(Button(context).apply {
            text = "Found it"
            isAllCaps = false
            textSize = 26f
            typeface = Typeface.DEFAULT_BOLD
            setTextColor(Color.WHITE)
            setBackgroundColor(Color.BLACK)
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(112)).apply { topMargin = dp(36) }
            setOnClickListener { found() }
        })
        addView(line("A volume key stops it too.", 15f).apply { setPadding(0, dp(18), 0, 0) })
    }

    private fun line(s: String, size: Float, bold: Boolean = false) = TextView(this).apply {
        text = s
        textSize = size
        gravity = Gravity.CENTER
        setTextColor(Color.BLACK)
        if (bold) typeface = Typeface.DEFAULT_BOLD
        setPadding(0, dp(6), 0, dp(6))
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun found() {
        Ringer.stop(this)
        finish()
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent?): Boolean = when (keyCode) {
        KeyEvent.KEYCODE_VOLUME_UP, KeyEvent.KEYCODE_VOLUME_DOWN, KeyEvent.KEYCODE_VOLUME_MUTE -> {
            found()
            true
        }
        else -> super.onKeyDown(keyCode, event)
    }

    @Deprecated("the platform Activity's back button")
    override fun onBackPressed() = found()

    override fun onDestroy() {
        if (open === this) open = null
        super.onDestroy()
    }
}
