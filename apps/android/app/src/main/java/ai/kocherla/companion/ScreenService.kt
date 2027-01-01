package ai.kocherla.companion

import android.accessibilityservice.AccessibilityService
import android.content.Intent
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo

/**
 * Reads the text of the app on the screen, once, when the user asks KOCHERLA "what's on my phone's screen?".
 * A separate accessibility service from LockService, so that reading can be off while the lock stays on.
 *
 * It does nothing between two questions: what Android tells it about windows is ignored and nothing is stored.
 * It never taps, types or scrolls, skips password fields, and is not used while the phone is locked.
 */
class ScreenService : AccessibilityService() {
    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
        CompanionService.onAccessChanged?.invoke()
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) = Unit

    override fun onInterrupt() = Unit

    override fun onUnbind(intent: Intent?): Boolean {
        instance = null
        CompanionService.onAccessChanged?.invoke()
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        instance = null
        super.onDestroy()
    }

    /** One piece of text on the screen. [control]: the label of a button, icon or empty text box. */
    data class Piece(val text: String, val control: Boolean)

    class Screen(val packageName: String, val pieces: List<Piece>, val cut: Boolean)

    /** The app's own window: not the status bar, the keyboard or the notification shade over it. */
    private fun appRoot(): AccessibilityNodeInfo? {
        val apps = windows.filter { it.type == AccessibilityWindowInfo.TYPE_APPLICATION }
        val w = apps.firstOrNull { it.isActive } ?: apps.firstOrNull { it.isFocused } ?: apps.firstOrNull()
        return w?.root ?: rootInActiveWindow
    }

    private inner class Reader {
        val until = System.currentTimeMillis() + MAX_MS
        var nodes = 0
        var chars = 0
        var cut = false

        fun read(node: AccessibilityNodeInfo?, depth: Int = 0): List<Piece> {
            if (node == null || !node.isVisibleToUser || node.isPassword || depth > 60) return emptyList()
            if (++nodes > MAX_NODES || chars > MAX_CHARS || System.currentTimeMillis() > until) {
                cut = true
                return emptyList()
            }
            val out = ArrayList<Piece>()
            val kind = node.className?.toString().orEmpty()
            val text = Notes.clean(node.text)
            if (text.isNotEmpty()) {
                chars += text.length
                out.add(Piece(text, kind.endsWith("Button") || node.isShowingHintText))
            }
            for (i in 0 until node.childCount) out.addAll(read(node.getChild(i), depth + 1))
            // a picture's or a row's description, when there is no text inside it to read instead
            val about = Notes.clean(node.contentDescription)
            if (out.isEmpty() && about.isNotEmpty()) {
                chars += about.length
                out.add(Piece(about, node.isClickable || kind.endsWith("Button") || kind.endsWith("ImageView")))
            }
            return out
        }
    }

    companion object {
        private const val MAX_NODES = 4000
        private const val MAX_CHARS = 6000
        private const val MAX_MS = 5000L

        @Volatile
        private var instance: ScreenService? = null

        /** On when the user has turned the service on in Settings → Accessibility. */
        val available: Boolean get() = instance != null

        /** The text on the screen now, or null when Android gives no window to read. */
        fun read(): Screen? {
            val s = instance ?: return null
            val root = s.appRoot() ?: return null
            val r = s.Reader()
            val pieces = r.read(root)
            return Screen(root.packageName?.toString().orEmpty(), pieces, r.cut)
        }
    }
}
