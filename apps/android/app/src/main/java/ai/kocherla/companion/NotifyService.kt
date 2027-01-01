package ai.kocherla.companion

import android.app.Notification
import android.app.KeyguardManager
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Person
import android.app.RemoteInput
import android.content.ComponentName
import android.content.Context
import android.content.Intent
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
 * It answers a chat only when the PC asks for that, which it does after the user said the words and then "yes". The
 * answer goes through the notification's own "Reply" box, as if it was typed there: see [answer].
 *
 * Nothing is stored. One-time codes are blanked out here (Notes.hideCodes), so they never leave the phone. It never
 * dismisses or opens a notification. Left out: ongoing ones (music, downloads, calls), those an app
 * marks as secret, and this app's own.
 */
class NotifyService : NotificationListenerService() {
    private val told = Told()

    /** The last answer that was sent from here, so that it is not read out as somebody's new message. */
    @Volatile
    private var answered: Answered? = null

    private class Answered(val key: String, val text: String, val at: Long)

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

        val messages = messages(x).map { if (isAnswer(sbn.key, it)) it.copy(from = null) else it }
        val group = if (Build.VERSION.SDK_INT >= 28) x.getBoolean(Notification.EXTRA_IS_GROUP_CONVERSATION)
            else x.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE) != null
        val title = title(x)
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
        val chat = messages.isNotEmpty() || n.category == Notification.CATEGORY_MESSAGE
        return JSONObject().put("app", label(sbn.packageName)).put("package", sbn.packageName)
            .put("title", safe.first()).put("lines", JSONArray(safe.drop(1)))
            .put("message", chat).put("reply", chat && replyAction(n) != null).put("group", chat && group)
            .put("at", sbn.postTime).put("key", shortKey(sbn))
    }

    private fun title(x: Bundle): String = Notes.clean(x.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE)
        ?: x.getCharSequence(Notification.EXTRA_TITLE))

    private fun shortKey(sbn: StatusBarNotification): String = Integer.toHexString(sbn.key.hashCode())

    /** The button of a chat's notification that takes a typed answer, or null. */
    private fun replyAction(n: Notification): Notification.Action? {
        val all = n.actions.orEmpty().toList() + Notification.WearableExtender(n).actions
        val typed = all.filter { a -> a.actionIntent != null && a.remoteInputs?.any { it.allowFreeFormInput } == true }
        if (Build.VERSION.SDK_INT < 28) return typed.firstOrNull()
        return typed.firstOrNull { it.semanticAction == Notification.Action.SEMANTIC_ACTION_REPLY }
            ?: typed.firstOrNull { it.semanticAction == Notification.Action.SEMANTIC_ACTION_NONE }
    }

    private fun isAnswer(key: String, m: Notes.Message): Boolean =
        answered.let { it != null && it.key == key && it.text == m.text && m.at >= it.at - CLOCK_MS }

    /**
     * Sends [text] through the "Reply" box of the chat [key], if that is still [who]'s: an app may use one
     * notification for one person after another. Android's own rule stays: an app can ask for the phone to be
     * unlocked first, and then nothing is sent from the lock screen.
     *
     * "sent": afterwards the app shows the answer in the chat's notification, or took the notification away.
     * "passed": the app got it, and nothing was seen. "gone", "other" (somebody else's now), "locked": nothing sent.
     */
    private fun answer(key: String, who: String, text: String): String {
        val sbn = activeNotifications.orEmpty().filter { shortKey(it) == key }.singleOrNull() ?: return "gone"
        if (!Notes.sameChat(Notes.hideCodes(title(sbn.notification.extras)), who)) return "other"
        val action = replyAction(sbn.notification) ?: return "gone"
        if (Build.VERSION.SDK_INT >= 31 && action.isAuthenticationRequired &&
            getSystemService(KeyguardManager::class.java).isKeyguardLocked) return "locked"
        val box = action.remoteInputs.first { it.allowFreeFormInput }
        val filled = Intent().addFlags(Intent.FLAG_RECEIVER_FOREGROUND)
        RemoteInput.addResultsToIntent(action.remoteInputs, filled, Bundle().apply { putCharSequence(box.resultKey, text) })
        if (Build.VERSION.SDK_INT >= 28) RemoteInput.setResultsSource(filled, RemoteInput.SOURCE_FREE_FORM_INPUT)
        val mine = Answered(sbn.key, Notes.clean(text), System.currentTimeMillis())
        answered = mine
        try {
            action.actionIntent.send(this, 0, filled)
        } catch (_: PendingIntent.CanceledException) {
            answered = null
            return "gone"
        }
        val end = System.currentTimeMillis() + SEEN_MS
        while (System.currentTimeMillis() < end) {
            Thread.sleep(150)
            if (shows(mine)) return "sent"
        }
        return "passed"
    }

    private fun shows(a: Answered): Boolean {
        val x = activeNotifications.orEmpty().firstOrNull { it.key == a.key }?.notification?.extras ?: return true
        return messages(x).any { isAnswer(a.key, it) } ||
            x.getCharSequenceArray(Notification.EXTRA_REMOTE_INPUT_HISTORY)?.any { Notes.clean(it) == a.text } == true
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
        private const val SEEN_MS = 6_000L // so long an app has to show that it took an answer
        private const val CLOCK_MS = 5_000L // an app's time of a message can be a little off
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

        /** See [NotifyService.answer]; null while Android has not connected the service. Not for the main thread. */
        fun reply(key: String, who: String, text: String): String? = instance?.answer(key, who, text)

        /** Android can leave the service unconnected after an app update; this asks it to connect again. */
        fun reconnect(ctx: Context) {
            if (instance == null && allowed(ctx)) runCatching { requestRebind(component(ctx)) }
        }
    }
}
