package ai.kocherla.companion

import android.app.Activity
import android.app.KeyguardManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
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
        km.requestDismissKeyguard(this, object : KeyguardManager.KeyguardDismissCallback() {
            override fun onDismissSucceeded() {
                report(id, "unlocked")
                openThenFinish(pkg)
            }

            override fun onDismissCancelled() {
                report(id, "cancelled")
                finish()
            }

            override fun onDismissError() {
                report(id, "error")
                finish()
            }
        })
    }

    private fun openThenFinish(pkg: String?) {
        if (pkg != null) {
            packageManager.getLaunchIntentForPackage(pkg)?.let {
                startActivity(it.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK))
            }
        }
        finish()
    }
}
