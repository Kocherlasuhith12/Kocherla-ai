package ai.kocherla.companion

import android.app.Notification
import android.app.NotificationManager
import android.app.Person
import android.content.ComponentName
import android.content.Context
import android.os.Build
import android.os.Bundle
import android.os.Parcelable
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import androidx.core.app.NotificationManagerCompat
import org.json.JSONArray
import org.json.JSONObject

/**
 * Reads the phone's notifications for KOCHERLA on the user's own PC: new ones as they come, while the PC asks
 * for that, and the ones in the notification shade when the user asks "what are my notifications?". Works only
 * after the user turned it on in Android's Settings ("Notification access"), and stops when they turn it off there.
 *
 * Nothing is stored. One-time codes are blanked out here (Notes.hideCodes), so they never leave the phone. It never
 * dismisses, answers or opens a notification. Left out: ongoing ones (music, downloads, calls), those an app
 * marks as secret, and this app's own.
 */
class NotifyService : NotificationListenerService() {
    private val told = Told()

    override fun onListenerConnected() {
        instance = this
        CompanionService.onAccessChanged?.invoke()
    }

    override fun onListenerDisconnected() {
        instance = null
        CompanionService.onAccessChanged?.invoke()
    }

    override fun onDestroy() {
        instance = null
        super.onDestroy()
    }

    override fun onNotificationPosted(sbn: StatusBarNotification, map: RankingMap) {
        val send = CompanionService.onNote ?: return
        runCatching { read(sbn, map, live = true) }.getOrNull()?.let(send)
    }

    /** What is in the notification shade now, newest first. */
    private fun shade(): JSONArray {
        val all = activeNotifications ?: return JSONArray()
        val out = JSONArray()
        // a group's summary only repeats its notifications, unless it is the only one
        all.filter { n -> n.notification.flags and Notification.FLAG_GROUP_SUMMARY == 0 || all.count { it.groupKey == n.groupKey } == 1 }
            .sortedByDescending { it.postTime }
            .mapNotNull { runCatching { read(it, currentRanking, live = false) }.getOrNull() }
            .take(MAX).forEach { out.put(it) }
        return out
    }

    private fun read(sbn: StatusBarNotification, map: RankingMap?, live: Boolean): JSONObject? {
        val n = sbn.notification
        val x = n.extras
        if (sbn.packageName == packageName || sbn.packageName in SYSTEM || !sbn.isClearable) return null
        if (n.category in SKIP || n.visibility == Notification.VISIBILITY_SECRET) return null
        if (x.containsKey(Notification.EXTRA_MEDIA_SESSION) || x.getInt(Notification.EXTRA_PROGRESS_MAX) > 0 ||
            x.getBoolean(Notification.EXTRA_PROGRESS_INDETERMINATE)) return null
        val rank = Ranking()
        val known = map?.getRanking(sbn.key, rank) == true
        if (known && rank.importance <= NotificationManager.IMPORTANCE_MIN) return null
        if (live) {
            // only what the phone itself would sound or show for: a muted chat stays quiet here as well
            if (n.flags and Notification.FLAG_GROUP_SUMMARY != 0) return null
            if (known && rank.importance < NotificationManager.IMPORTANCE_DEFAULT) return null
        }

        val messages = messages(x)
        val group = if (Build.VERSION.SDK_INT >= 28) x.getBoolean(Notification.EXTRA_IS_GROUP_CONVERSATION)
            else x.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE) != null
        val title = Notes.clean(x.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE)
            ?: x.getCharSequence(Notification.EXTRA_TITLE))
        val lines: List<String>
        if (messages.isNotEmpty()) {
            val since = if (live) told.lastTime(sbn.key, System.currentTimeMillis() - NEW_MS) else 0L
            lines = Notes.messageLines(messages, since, group)
            if (live) told.sent(sbn.key, messages.maxOf { it.at })
        } else {
            val text = Notes.clean(x.getCharSequence(Notification.EXTRA_BIG_TEXT))
                .ifEmpty { Notes.clean(x.getCharSequence(Notification.EXTRA_TEXT)) }
            if (live && !told.isNew(sbn.key, "$title\n$text")) return null
            lines = listOf(text).filter { it.isNotEmpty() }
        }
        if (lines.isEmpty() && (title.isEmpty() || messages.isNotEmpty())) return null
        // a code and the word "OTP" can stand in different lines, so they are looked at together
        val safe = Notes.hideCodes((listOf(title) + lines).joinToString("\n")).split("\n")
        return JSONObject().put("app", label(sbn.packageName)).put("package", sbn.packageName)
            .put("title", safe.first()).put("lines", JSONArray(safe.drop(1)))
            .put("message", messages.isNotEmpty() || n.category == Notification.CATEGORY_MESSAGE)
            .put("at", sbn.postTime).put("key", Integer.toHexString(sbn.key.hashCode()))
    }

    private fun messages(x: Bundle): List<Notes.Message> {
        @Suppress("DEPRECATION")
        val raw: Array<Parcelable> = x.getParcelableArray(Notification.EXTRA_MESSAGES) ?: return emptyList()
        return raw.filterIsInstance<Bundle>().map { b ->
            @Suppress("DEPRECATION")
            val person = if (Build.VERSION.SDK_INT >= 28) b.getParcelable<Parcelable>("sender_person") as? Person else null
            val from = if (Build.VERSION.SDK_INT >= 28 && person != null) person.name else b.getCharSequence("sender")
            Notes.Message(from?.let { Notes.clean(it) }, Notes.clean(b.getCharSequence("text")), b.getLong("time"))
        }
    }

    private fun label(pkg: String): String = runCatching {
        packageManager.getApplicationLabel(packageManager.getApplicationInfo(pkg, 0)).toString()
    }.getOrDefault(pkg.substringAfterLast('.')).take(60)

    companion object {
        private const val MAX = 20
        private const val NEW_MS = 20_000L // a chat's first notification also holds older messages
        private val SYSTEM = setOf("android", "com.android.systemui")
        private val SKIP = setOf(Notification.CATEGORY_TRANSPORT, Notification.CATEGORY_PROGRESS, Notification.CATEGORY_SERVICE,
            Notification.CATEGORY_CALL, Notification.CATEGORY_SYSTEM)

        @Volatile
        private var instance: NotifyService? = null

        fun component(ctx: Context) = ComponentName(ctx, NotifyService::class.java)

        /** Turned on by the user in Settings → Notification access. */
        fun allowed(ctx: Context): Boolean = ctx.packageName in NotificationManagerCompat.getEnabledListenerPackages(ctx)

        /** The notifications in the shade, or null while Android has not connected the service. */
        fun current(): JSONArray? = instance?.shade()

        /** Android can leave the service unconnected after an app update; this asks it to connect again. */
        fun reconnect(ctx: Context) {
            if (instance == null && allowed(ctx)) runCatching { requestRebind(component(ctx)) }
        }
    }
}
