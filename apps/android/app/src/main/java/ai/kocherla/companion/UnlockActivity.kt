package ai.kocherla.companion

import android.app.Activity
import android.app.KeyguardManager
import android.content.ActivityNotFoundException
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.WindowManager
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.LinkedBlockingQueue

/**
 * An invisible screen that turns the display on and asks Android to dismiss the lock screen
 * (KeyguardManager.requestDismissKeyguard). Android decides: with Smart Lock (trusted device) or
 * face recognition the lock screen goes away; otherwise it shows the PIN screen to the user.
 * This activity never sees or enters a PIN.
 */
class UnlockActivity : Activity() {
    companion object {
        private val waiting = ConcurrentHashMap<String, LinkedBlockingQueue<String>>()

        fun expect(id: String): LinkedBlockingQueue<String> = LinkedBlockingQueue<String>().also { waiting[id] = it }
        fun forget(id: String) { waiting.remove(id) }
        private fun report(id: String?, result: String) { if (id != null) waiting[id]?.offer(result) }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
            setShowWhenLocked(true)
            setTurnScreenOn(true)
        } else {
            @Suppress("DEPRECATION")
            window.addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON)
        }
        val id = intent.getStringExtra("id")
        val pkg = intent.getStringExtra("package")
        if (intent.getStringExtra("mode") != "unlock") {  // "wake": the screen is on now
            Handler(Looper.getMainLooper()).postDelayed({ finish() }, 600)
            return
        }
        val km = getSystemService(KeyguardManager::class.java)
        if (!km.isKeyguardLocked) {
            report(id, "unlocked")
            openThenFinish(pkg)
            return
        }
        ask(km, id, pkg, again = true)
    }

    /**
     * Ask Android to dismiss the lock screen. If the display was on already, the lock screen notices only
     * now that this invisible screen covers it, and closes the PIN screen it has just opened (seen on a
     * Galaxy A53, Android 15). That "cancelled" comes at once, so ask once more; a later one is the user's.
     */
    private fun ask(km: KeyguardManager, id: String?, pkg: String?, again: Boolean) {
        val asked = SystemClock.elapsedRealtime()
        km.requestDismissKeyguard(this, object : KeyguardManager.KeyguardDismissCallback() {
            override fun onDismissSucceeded() {
                report(id, "unlocked")
                openThenFinish(pkg)
            }

            override fun onDismissCancelled() {
                if (again && SystemClock.elapsedRealtime() - asked < 1000) {
                    Handler(Looper.getMainLooper()).postDelayed({ if (!isFinishing) ask(km, id, pkg, again = false) }, 300)
                    return
                }
                report(id, "cancelled")
                finish()
            }

            override fun onDismissError() {
                report(id, "error")
                finish()
            }
        })
    }

    /** Open the app (by package), or the store search the Companion built (Commands.shop), then go. */
    private fun openThenFinish(pkg: String?) {
        val then = if (Build.VERSION.SDK_INT >= 33) {
            intent.getParcelableExtra("then", Intent::class.java)
        } else {
            @Suppress("DEPRECATION")
            intent.getParcelableExtra("then")
        }
        try {
            when {
                then != null -> startActivity(then)
                pkg != null -> packageManager.getLaunchIntentForPackage(pkg)?.let {
                    startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                }
            }
        } catch (e: ActivityNotFoundException) {
            // the app was removed meanwhile; the PC was already told what was asked
        }
        finish()
    }
}
