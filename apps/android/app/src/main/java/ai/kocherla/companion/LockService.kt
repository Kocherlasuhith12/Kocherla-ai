package ai.kocherla.companion

import android.accessibilityservice.AccessibilityService
import android.content.Intent
import android.os.Build
import android.view.accessibility.AccessibilityEvent

/**
 * Locks the phone the way the side key does, so Extend Unlock (Smart Lock) and face unlock keep
 * working afterwards. The device-admin lock (DevicePolicyManager.lockNow) instead makes Android
 * require the PIN at the next unlock.
 *
 * Its only power is GLOBAL_ACTION_LOCK_SCREEN: res/xml/lock_service.xml subscribes to no events
 * and cannot read window content, and it never types or taps anything.
 */
class LockService : AccessibilityService() {
    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) = Unit

    override fun onInterrupt() = Unit

    override fun onUnbind(intent: Intent?): Boolean {
        instance = null
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        instance = null
        super.onDestroy()
    }

    companion object {
        @Volatile
        private var instance: LockService? = null

        /** On when the user has turned the service on in Settings → Accessibility (Android 9+). */
        val available: Boolean get() = Build.VERSION.SDK_INT >= Build.VERSION_CODES.P && instance != null

        /** Lock like the side key. False when the service is off or Android refused. */
        fun lockScreen(): Boolean {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.P) return false
            return instance?.performGlobalAction(GLOBAL_ACTION_LOCK_SCREEN) ?: false
        }
    }
}
