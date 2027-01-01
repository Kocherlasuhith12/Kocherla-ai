package ai.kocherla.companion

import android.app.KeyguardManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.graphics.drawable.Icon
import android.media.AudioAttributes
import android.media.AudioDeviceInfo
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaPlayer
import android.media.ToneGenerator
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.provider.Settings
import kotlin.math.roundToInt

/**
 * "Where's my phone?": the phone rings at full volume until it is found, also on silent or vibrate. It plays the
 * phone's ringtone as an alarm clock does, because silent mode leaves alarms alone, and only from the phone's own
 * speaker, so that it is never this loud in somebody's headphones. Not during a call.
 *
 * It ends with "Found it" on the phone (RingActivity.kt, or the notification), with a volume key, by unlocking the
 * phone, with "stop ringing" on the PC, when a call comes in, or by itself after two minutes, also when the PC is gone.
 * Then the alarm volume is what it was before.
 */
object Ringer {
    /** The "Found it" of the notification, sent to CompanionService. */
    const val FOUND = "ai.kocherla.companion.FOUND"
    private const val CHANNEL = "find"
    private const val NOTE_ID = 2
    private const val LIMIT_MS = 120_000L
    private const val STREAM = AudioManager.STREAM_ALARM

    @Volatile var ringing = false
        private set

    /** Called when the ringing starts or ends, whatever the reason (CompanionService tells the PC). */
    @Volatile var onChange: (() -> Unit)? = null

    private val main = Handler(Looper.getMainLooper())
    private val asAlarm by lazy {
        AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build()
    }
    private var player: MediaPlayer? = null
    private var tone: ToneGenerator? = null
    private var focus: AudioFocusRequest? = null
    private var awake: PowerManager.WakeLock? = null
    private var until = 0L
    private var wasLocked = false

    private fun audio(ctx: Context) = ctx.getSystemService(AudioManager::class.java)

    /** Start, or start the two minutes again: "ringing", "in_call" (nothing is done) or "no_sound". */
    @Synchronized
    fun start(ctx: Context): String {
        val app = ctx.applicationContext
        if (onACall(app)) return "in_call"
        until = SystemClock.elapsedRealtime() + LIMIT_MS
        alarmVolume(app).full()
        if (!ringing) {
            wasLocked = app.getSystemService(KeyguardManager::class.java).isKeyguardLocked
            focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT).setAudioAttributes(asAlarm).build()
                .also { audio(app).requestAudioFocus(it) } // music on the phone pauses meanwhile
            player = play(app)
            if (player == null) tone = beep()
            if (player == null && tone == null) {
                silence(app)
                return "no_sound"
            }
            ringing = true
            watch(app)
        }
        awake = (awake ?: app.getSystemService(PowerManager::class.java)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "kocherla:ring").apply { setReferenceCounted(false) })
            .also { it.acquire(LIMIT_MS + 5_000) }
        showNotification(app)
        showScreen(app)
        onChange?.invoke()
        return "ringing"
    }

    /** End it. False when it was not ringing. */
    @Synchronized
    fun stop(ctx: Context): Boolean {
        if (!ringing) return false
        ringing = false
        val app = ctx.applicationContext
        silence(app)
        app.getSystemService(NotificationManager::class.java).cancel(NOTE_ID)
        main.post { RingActivity.close() }
        onChange?.invoke()
        return true
    }

    /** The phone was unlocked: somebody has it in their hand. (Without a lock screen Android says so on every wake-up.) */
    fun unlocked(ctx: Context) {
        if (wasLocked) stop(ctx)
    }

    /** The app starts: put the alarm volume back if it was ended while the phone rang. */
    @Synchronized
    fun tidy(ctx: Context) {
        if (!ringing) alarmVolume(ctx.applicationContext).back()
    }

    /** The alarm volume now, in percent. */
    fun level(ctx: Context): Int {
        val am = audio(ctx)
        return (am.getStreamVolume(STREAM) * 100.0 / am.getStreamMaxVolume(STREAM).coerceAtLeast(1)).roundToInt()
    }

    /** Do Not Disturb can mute alarms too ("total silence", or alarms not among its exceptions). */
    fun muted(ctx: Context): Boolean {
        val am = audio(ctx)
        val dnd = ctx.getSystemService(NotificationManager::class.java).currentInterruptionFilter
        return dnd == NotificationManager.INTERRUPTION_FILTER_NONE || am.isStreamMute(STREAM) ||
            Build.VERSION.SDK_INT >= 28 && am.getStreamVolume(STREAM) < am.getStreamMinVolume(STREAM)
    }

    /** A call rings or is on, also one in WhatsApp or the like. */
    private fun onACall(ctx: Context) = Commands.callState(ctx) != "idle" || audio(ctx).mode != AudioManager.MODE_NORMAL

    private fun alarmVolume(app: Context): AlarmVolume {
        val am = audio(app)
        val sp = app.getSharedPreferences("kocherla_ring", Context.MODE_PRIVATE)
        return AlarmVolume(
            max = am.getStreamMaxVolume(STREAM), now = { am.getStreamVolume(STREAM) }, muted = { muted(app) },
            set = { runCatching { am.setStreamVolume(STREAM, it, 0) } }, // Android may refuse; level() shows it
            saved = { if (sp.contains("alarm")) sp.getInt("alarm", 0) else null },
            save = { v -> sp.edit().apply { if (v == null) remove("alarm") else putInt("alarm", v) }.commit() },
        )
    }

    /** The phone's ringtone; its alarm sound when the ringtone is "Silent". */
    private fun play(app: Context): MediaPlayer? {
        for (sound in listOf(Settings.System.DEFAULT_RINGTONE_URI, Settings.System.DEFAULT_ALARM_ALERT_URI)) {
            val p = MediaPlayer()
            val plays = runCatching {
                p.setAudioAttributes(asAlarm)
                p.setDataSource(app, sound)
                p.isLooping = true
                p.prepare()
                if (Build.VERSION.SDK_INT >= 28) speaker(app)?.let { p.setPreferredDevice(it) }
                p.start()
                val end = SystemClock.elapsedRealtime() + 1_500
                while (p.currentPosition == 0 && SystemClock.elapsedRealtime() < end) Thread.sleep(50)
                p.currentPosition > 0
            }.getOrDefault(false)
            if (plays) return p
            p.release()
        }
        return null
    }

    private fun speaker(app: Context) = audio(app).getDevices(AudioManager.GET_DEVICES_OUTPUTS)
        .firstOrNull { it.type == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER }

    /** A phone with neither sound: the ringing tone that Android makes itself. */
    private fun beep(): ToneGenerator? = runCatching {
        val t = ToneGenerator(STREAM, ToneGenerator.MAX_VOLUME)
        if (t.startTone(ToneGenerator.TONE_SUP_RINGTONE)) t else { t.release(); null }
    }.getOrNull()

    private fun silence(app: Context) {
        player?.let { p -> runCatching { p.stop() }; p.release() }
        player = null
        tone?.release()
        tone = null
        focus?.let { audio(app).abandonAudioFocusRequest(it) }
        focus = null
        alarmVolume(app).back()
        awake?.let { if (it.isHeld) it.release() }
        awake = null
    }

    /** Once a second: are the two minutes over, or does a call come in? */
    private fun watch(app: Context) {
        main.postDelayed(object : Runnable {
            override fun run() {
                if (!ringing) return
                if (SystemClock.elapsedRealtime() >= until || onACall(app)) stop(app) else main.postDelayed(this, 1_000)
            }
        }, 1_000)
    }

    /** The bright page over the lock screen; Android allows it only with "Display over other apps". */
    private fun showScreen(app: Context) {
        if (!Settings.canDrawOverlays(app)) return
        runCatching {
            app.startActivity(Intent(app, RingActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_ANIMATION))
        }
    }

    private fun showNotification(app: Context) {
        val nm = app.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CHANNEL, "Find my phone", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "Shown while this phone rings because you are looking for it"
            setSound(null, null) // the ringing itself is played above
        })
        val found = PendingIntent.getService(app, 1, Intent(app, CompanionService::class.java).setAction(FOUND),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        nm.notify(NOTE_ID, Notification.Builder(app, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_lock_silent_mode_off)
            .setContentTitle("KOCHERLA is looking for this phone")
            .setContentText("Tap “Found it” to stop the ringing.")
            .setCategory(Notification.CATEGORY_ALARM)
            .setVisibility(Notification.VISIBILITY_PUBLIC)
            .setOngoing(true)
            .setContentIntent(found)
            .setDeleteIntent(found)
            .addAction(Notification.Action.Builder(null as Icon?, "Found it", found).build())
            .build())
    }
}

/**
 * Turns the alarm volume up for the ringing and puts it back. What it was is kept in the app's storage until then, so
 * that it is also put back after Android ended the app in between, or the phone restarted.
 */
class AlarmVolume(
    private val max: Int,
    private val now: () -> Int,
    private val muted: () -> Boolean,
    private val set: (Int) -> Unit,
    private val saved: () -> Int?,
    private val save: (Int?) -> Unit,
) {
    fun full() {
        // Android reports 0 for a muted stream. Put back later, that would silence the user's next alarm.
        if (muted()) return
        if (saved() == null) save(now())
        set(max)
    }

    fun back() {
        set(saved() ?: return)
        save(null)
    }
}
