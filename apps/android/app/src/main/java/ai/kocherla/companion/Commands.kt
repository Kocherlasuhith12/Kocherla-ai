package ai.kocherla.companion

import android.Manifest
import android.annotation.SuppressLint
import android.app.AlarmManager
import android.app.KeyguardManager
import android.app.admin.DevicePolicyManager
import android.content.ActivityNotFoundException
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.hardware.camera2.CameraAccessException
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.media.AudioManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.BatteryManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.provider.AlarmClock
import android.provider.Settings
import android.telecom.TelecomManager
import android.telephony.TelephonyManager
import android.view.KeyEvent
import kotlin.math.roundToInt
import org.json.JSONArray
import org.json.JSONObject
import java.time.ZonedDateTime
import java.util.UUID
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference

class CmdError(val code: String, message: String) : Exception(message)

/**
 * The fixed list of things the PC may ask for. Anything else is refused. None of them read
 * contacts or the call log, type into an app or touch the lock screen's PIN: "unlock" asks
 * Android to dismiss the lock screen, which it does only when Smart Lock or face recognition allows.
 * "call" dials only the number the PC sends, after the user said yes on the PC. "shop" opens a store
 * from the fixed list in Shop.kt on a search; it never orders or pays. (Who is calling comes from
 * Android's own broadcast while the phone rings, only with the user's permission: CallTracker.kt.)
 * "notify", "notifications" and "reply" need "Read notifications" (NotifyService.kt), and "read_screen" needs "Read
 * the screen when you ask" (ScreenService.kt); the user turns each on, and off again, in Android's Settings. "reply"
 * sends words into one chat's own reply box, after the user said "yes" to them on the PC. "ring" lets the phone ring
 * so that it is found (Ringer.kt).
 */
object Commands {
    private val PACKAGE = Regex("^[A-Za-z][\\w]*(\\.[A-Za-z_][\\w]*)+$")

    fun run(ctx: Context, cmd: String, args: JSONObject): JSONObject = when (cmd) {
        "status" -> JSONObject().put("info", info(ctx))
        "wake" -> wake(ctx)
        "unlock" -> unlock(ctx)
        "lock" -> lock(ctx)
        "list_apps" -> JSONObject().put("apps", apps(ctx))
        "open_app" -> openApp(ctx, args.optString("package"))
        "close_app" -> closeApp(ctx, args.optString("package"))
        "volume" -> volume(ctx, args)
        "brightness" -> brightness(ctx, args)
        "dial" -> dial(ctx, args.optString("number"))
        "call" -> call(ctx, args.optString("number"))
        "end_call" -> endCall(ctx)
        "answer_call" -> answerCall(ctx)
        "media" -> media(ctx, args.optString("action"))
        "torch" -> torch(ctx, args.optString("state"))
        "set_alarm" -> setAlarm(ctx, args)
        "set_timer" -> setTimer(ctx, args)
        "show_clock" -> showClock(ctx, args.optString("tab"))
        "shop" -> shop(ctx, args.optString("store"), args.optString("query"))
        "notify" -> JSONObject().put("on", notifyOn(ctx, args.optString("state")))
        "notifications" -> notifications(ctx)
        "reply" -> reply(ctx, args.optString("key"), args.optString("who"), args.optString("text"))
        "read_screen" -> readScreen(ctx)
        "ring" -> ring(ctx, args.optString("state"))
        else -> throw CmdError("bad_command", "unknown command")
    }

    /** "Where's my phone?": ring at full volume and light the screen up until it is found, or stop that. */
    private fun ring(ctx: Context, state: String): JSONObject {
        if (state == "off") {
            return JSONObject().put("state", if (Ringer.stop(ctx)) "stopped" else "not_ringing").put("info", info(ctx))
        }
        if (state != "on") throw CmdError("bad_command", "on or off")
        val rings = Ringer.start(ctx)
        if (rings == "ringing") {
            wakeScreen(ctx) // also without "Display over other apps", which the page with "Found it" needs
            waitFor(1500) { screenOn(ctx) }
        }
        return JSONObject().put("state", rings).put("level", Ringer.level(ctx)).put("muted", Ringer.muted(ctx))
            .put("lit", screenOn(ctx)).put("info", info(ctx))
    }

    private fun needNotes(ctx: Context) {
        if (!NotifyService.allowed(ctx)) throw CmdError("needs_notifications", "'Read notifications' is not allowed")
    }

    /** Should new notifications be passed on as they come? CompanionService does it. */
    fun notifyOn(ctx: Context, state: String): Boolean {
        if (state != "on" && state != "off") throw CmdError("bad_command", "on or off")
        if (state == "on") needNotes(ctx)
        return state == "on"
    }

    private fun noReader() = CmdError("failed", "Android has not connected the notification reader")

    /** What is in the notification shade now, newest first. */
    private fun notifications(ctx: Context): JSONObject {
        needNotes(ctx)
        NotifyService.reconnect(ctx)
        waitFor(3000) { NotifyService.current() != null }
        val notes = NotifyService.current() ?: throw noReader()
        return JSONObject().put("notes", notes).put("now", System.currentTimeMillis())
    }

    private val NOTE_KEY = Regex("^[0-9a-f]{1,8}$")

    /** Answer the chat [key], which the PC takes for [who]'s, through its notification. */
    private fun reply(ctx: Context, key: String, who: String, text: String): JSONObject {
        needNotes(ctx)
        if (!NOTE_KEY.matches(key) || who.isBlank() || who.length > 200 || !Notes.validAnswer(text))
            throw CmdError("bad_command", "bad reply")
        return JSONObject().put("state", NotifyService.reply(key, who, text) ?: throw noReader())
    }

    /** The text of the app on the screen: "ok", "home" (the home screen), "locked", "off" or "empty". */
    private fun readScreen(ctx: Context): JSONObject {
        if (!ScreenService.available) throw CmdError("needs_screen", "'Read the screen when you ask' is not allowed")
        if (!screenOn(ctx)) return JSONObject().put("state", "off")
        if (ctx.getSystemService(KeyguardManager::class.java).isKeyguardLocked) return JSONObject().put("state", "locked")
        var screen = ScreenService.read()
        val end = System.currentTimeMillis() + 1500
        while (screen?.pieces.isNullOrEmpty() && System.currentTimeMillis() < end) { // an app that is just opening
            Thread.sleep(200)
            screen = ScreenService.read() ?: screen
        }
        if (screen == null) return JSONObject().put("state", "empty")
        val label = runCatching {
            ctx.packageManager.getApplicationLabel(ctx.packageManager.getApplicationInfo(screen.packageName, 0)).toString()
        }.getOrDefault("")
        val j = JSONObject().put("app", label).put("package", screen.packageName)
        if (screen.packageName == Foreground.launcher(ctx)) return j.put("state", "home")
        val safe = Notes.hideCodes(screen.pieces.joinToString("\n") { it.text }).split("\n")
        val out = JSONArray()
        screen.pieces.forEachIndexed { i, p -> out.put(JSONObject().put("t", safe[i]).put("c", p.control)) }
        return j.put("state", if (screen.pieces.isEmpty()) "empty" else "ok").put("pieces", out).put("cut", screen.cut)
    }

    private val NUMBER = Regex("^\\+?\\d{3,15}$")

    private fun granted(ctx: Context, p: String) = ctx.checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED

    /** Make calls, see whether a call is ringing or on, and end it: one "Phone" permission on screen. */
    fun canCall(ctx: Context) = granted(ctx, Manifest.permission.CALL_PHONE) &&
        granted(ctx, Manifest.permission.READ_PHONE_STATE) && granted(ctx, Manifest.permission.ANSWER_PHONE_CALLS)

    /** The number of a ringing call ("Say who is calling"); Android calls this permission "Call logs". */
    fun canSeeCaller(ctx: Context) =
        granted(ctx, Manifest.permission.READ_CALL_LOG) && granted(ctx, Manifest.permission.READ_PHONE_STATE)

    /** "ringing", "active" (a call is on) or "idle"; "idle" too when the app may not see it. */
    @SuppressLint("MissingPermission")
    @Suppress("DEPRECATION") // callState: its replacement asks one SIM at a time
    fun callState(ctx: Context): String {
        if (!granted(ctx, Manifest.permission.READ_PHONE_STATE)) return "idle"
        return when (ctx.getSystemService(TelephonyManager::class.java).callState) {
            TelephonyManager.CALL_STATE_RINGING -> "ringing"
            TelephonyManager.CALL_STATE_OFFHOOK -> "active"
            else -> "idle"
        }
    }

    /** One of "level" (0..100) or "delta" (-100..100), as checked on the PC; checked again here. */
    private fun target(args: JSONObject, before: Int): Int {
        val hasLevel = args.has("level")
        if (hasLevel == args.has("delta")) throw CmdError("bad_command", "give a level or a change")
        val v = args.optInt(if (hasLevel) "level" else "delta", Int.MIN_VALUE)
        if (hasLevel && v !in 0..100 || !hasLevel && v !in -100..100) throw CmdError("bad_command", "bad value")
        return if (hasLevel) v else (before + v).coerceIn(0, 100)
    }

    fun info(ctx: Context): JSONObject {
        val j = JSONObject()
        val b = ctx.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        if (b != null) {
            val level = b.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
            val scale = b.getIntExtra(BatteryManager.EXTRA_SCALE, 100)
            val status = b.getIntExtra(BatteryManager.EXTRA_STATUS, -1)
            j.put("battery", if (level >= 0 && scale > 0) level * 100 / scale else -1)
            j.put("charging", status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL)
        }
        val cm = ctx.getSystemService(ConnectivityManager::class.java)
        val caps = cm.getNetworkCapabilities(cm.activeNetwork)
        val net = when {
            caps == null -> "none"
            caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "wifi"
            caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "mobile"
            caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) -> "ethernet"
            else -> "other"
        }
        val km = ctx.getSystemService(KeyguardManager::class.java)
        j.put("network", net).put("wifi", net == "wifi")
            .put("screen_on", ctx.getSystemService(PowerManager::class.java).isInteractive)
            .put("locked", km.isKeyguardLocked).put("secure", km.isDeviceSecure)
            .put("can_lock", LockService.available || adminActive(ctx)).put("can_side_lock", LockService.available)
            .put("can_wake", Settings.canDrawOverlays(ctx)).put("can_see_apps", Foreground.allowed(ctx))
            .put("can_call", canCall(ctx)).put("can_see_caller", canSeeCaller(ctx))
            .put("can_brightness", Settings.System.canWrite(ctx))
            .put("can_read_notifications", NotifyService.allowed(ctx)).put("can_reply", NotifyService.allowed(ctx))
            .put("can_read_screen", ScreenService.available)
            .put("can_ring", true).put("ringing", Ringer.ringing)
            .put("model", Build.MODEL).put("manufacturer", Build.MANUFACTURER)
            .put("android", Build.VERSION.RELEASE).put("sdk", Build.VERSION.SDK_INT)
            .put("app_version", BuildConfig.VERSION_NAME)
        return j
    }

    fun adminComponent(ctx: Context) = ComponentName(ctx, AdminReceiver::class.java)

    fun adminActive(ctx: Context) =
        ctx.getSystemService(DevicePolicyManager::class.java).isAdminActive(adminComponent(ctx))

    private fun screenOn(ctx: Context) = ctx.getSystemService(PowerManager::class.java).isInteractive

    private fun waitFor(ms: Long, cond: () -> Boolean): Boolean {
        val end = System.currentTimeMillis() + ms
        while (System.currentTimeMillis() < end) {
            if (cond()) return true
            Thread.sleep(100)
        }
        return cond()
    }

    @Suppress("DEPRECATION")
    private fun wakeScreen(ctx: Context) {
        if (screenOn(ctx)) return
        // Turning the screen on from the background: a short wake lock that causes a wake-up.
        val pm = ctx.getSystemService(PowerManager::class.java)
        val wl = pm.newWakeLock(PowerManager.SCREEN_BRIGHT_WAKE_LOCK or PowerManager.ACQUIRE_CAUSES_WAKEUP,
            "kocherla:wake")
        wl.acquire(3000)
    }

    private fun wake(ctx: Context): JSONObject {
        wakeScreen(ctx)
        if (!waitFor(1500) { screenOn(ctx) } && Settings.canDrawOverlays(ctx)) {
            startUnlockActivity(ctx, "wake", null, null)
            waitFor(1500) { screenOn(ctx) }
        }
        return JSONObject().put("screen_on", screenOn(ctx)).put("info", info(ctx))
    }

    /** [then]: what to open once the lock screen is gone (built here, never from the PC's text). */
    private fun startUnlockActivity(ctx: Context, mode: String, id: String?, pkg: String?, then: Intent? = null) {
        val i = Intent(ctx, UnlockActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_ANIMATION)
            .putExtra("mode", mode)
        if (id != null) i.putExtra("id", id)
        if (pkg != null) i.putExtra("package", pkg)
        if (then != null) i.putExtra("then", then)
        ctx.startActivity(i)
    }

    private fun unlock(ctx: Context): JSONObject {
        val km = ctx.getSystemService(KeyguardManager::class.java)
        wakeScreen(ctx)
        if (!km.isKeyguardLocked) {
            return JSONObject().put("state", "already_unlocked").put("info", info(ctx))
        }
        if (!Settings.canDrawOverlays(ctx)) {
            throw CmdError("needs_overlay", "Allow 'Display over other apps' for the Companion app.")
        }
        val state = askToDismiss(ctx, null)
        return JSONObject().put("state", state).put("info", info(ctx))
    }

    /** Ask Android to dismiss the lock screen; the answer comes from UnlockActivity. */
    private fun askToDismiss(ctx: Context, pkg: String?, then: Intent? = null): String {
        val km = ctx.getSystemService(KeyguardManager::class.java)
        val id = UUID.randomUUID().toString()
        val q = UnlockActivity.expect(id)
        try {
            startUnlockActivity(ctx, "unlock", id, pkg, then)
            // A trusted device or the face answer within a second or two. Without them Android shows
            // the PIN screen and the answer only comes once the user unlocks, so stop waiting then.
            val first = q.poll(5, TimeUnit.SECONDS)
            return when {
                first == "unlocked" -> "unlocked"
                first == "cancelled" -> "cancelled"
                !km.isKeyguardLocked -> "unlocked"
                else -> "needs_you"
            }
        } finally {
            UnlockActivity.forget(id)
        }
    }

    /**
     * Prefer the side-key lock: the device-admin lock makes Android ask for the PIN at the next
     * unlock and turns off Extend Unlock and face unlock until then.
     */
    private fun lock(ctx: Context): JSONObject {
        val method = when {
            LockService.lockScreen() -> "side_key"
            adminActive(ctx) -> {
                ctx.getSystemService(DevicePolicyManager::class.java).lockNow()
                "admin"
            }
            else -> throw CmdError("lock_needs_admin", "Allow 'Lock like the side key' in the Companion app first.")
        }
        val km = ctx.getSystemService(KeyguardManager::class.java)
        val ok = waitFor(2000) { !screenOn(ctx) || km.isKeyguardLocked }
        return JSONObject().put("locked", ok).put("method", method).put("info", info(ctx))
    }

    fun apps(ctx: Context): JSONArray {
        val pm = ctx.packageManager
        val main = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        val seen = HashSet<String>()
        val out = JSONArray()
        @Suppress("DEPRECATION")
        val list = pm.queryIntentActivities(main, 0)
        for (ri in list.sortedBy { it.loadLabel(pm).toString().lowercase() }) {
            val pkg = ri.activityInfo.packageName
            if (pkg == ctx.packageName || !seen.add(pkg)) continue
            out.put(JSONObject().put("label", ri.loadLabel(pm).toString().take(60)).put("package", pkg))
        }
        return out
    }

    private fun openApp(ctx: Context, pkg: String): JSONObject {
        if (!PACKAGE.matches(pkg)) throw CmdError("bad_command", "bad package name")
        val launch = ctx.packageManager.getLaunchIntentForPackage(pkg)
            ?: throw CmdError("app_not_found", "That app is not installed.")
        if (!Settings.canDrawOverlays(ctx)) {
            throw CmdError("needs_overlay", "Allow 'Display over other apps' for the Companion app.")
        }
        val km = ctx.getSystemService(KeyguardManager::class.java)
        wakeScreen(ctx)
        if (km.isKeyguardLocked) {
            // Opened after the lock screen is dismissed (trusted device / face), or once the user unlocks.
            val state = askToDismiss(ctx, pkg)
            return JSONObject().put("state", if (state == "unlocked") "started" else "waiting_for_unlock")
        }
        ctx.startActivity(launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        val r = JSONObject().put("state", "started")
        // With Usage access, check that the app really came to the front.
        if (Foreground.allowed(ctx)) r.put("in_front", waitFor(3000) { Foreground.app(ctx) == pkg })
        return r
    }

    /**
     * "Order biryani on Swiggy": open the store's app on its search page; the app when it does not take
     * the search link (or for Zomato, which has none); the store's website when the app is not
     * installed. Nothing is added to a cart, ordered or paid: the user does that in the app.
     */
    private fun shop(ctx: Context, store: String, query: String): JSONObject {
        val s = Shop.STORES[store] ?: throw CmdError("bad_command", "unknown store")
        if (!Shop.validQuery(query)) throw CmdError("bad_command", "bad search words")
        if (!Settings.canDrawOverlays(ctx)) {
            throw CmdError("needs_overlay", "Allow 'Display over other apps' for the Companion app.")
        }
        val (where, searched, open) = shopIntent(ctx, s, query)
        val km = ctx.getSystemService(KeyguardManager::class.java)
        wakeScreen(ctx)
        if (km.isKeyguardLocked) {
            // Opened after the lock screen is dismissed (trusted device / face), or once the user unlocks.
            val state = askToDismiss(ctx, null, open)
            return JSONObject().put("state", if (state == "unlocked") "started" else "waiting_for_unlock")
                .put("where", where).put("searched", searched)
        }
        try {
            ctx.startActivity(open)
        } catch (e: ActivityNotFoundException) {
            throw CmdError("no_browser", "This phone has no app that opens web pages.")
        }
        val r = JSONObject().put("state", "started").put("where", where).put("searched", searched)
        val front = if (where == "app") s.pkg else browserPackage(ctx)
        if (Foreground.allowed(ctx) && front != null) r.put("in_front", waitFor(4000) { Foreground.app(ctx) == front })
        return r
    }

    private data class Opening(val where: String, val searched: Boolean, val intent: Intent)

    @Suppress("DEPRECATION") // resolveActivity(Intent, Int): the flags form is API 33+
    private fun shopIntent(ctx: Context, s: Shop.Store, query: String): Opening {
        val pm = ctx.packageManager
        val url = Shop.searchUrl(s, query)
        val launch = pm.getLaunchIntentForPackage(s.pkg)
        if (launch != null) {
            // the search page in the app; else the store's own page in it (Instamart's tab); else the app
            for ((link, searched) in listOf(url to true, s.appLink to false)) {
                if (link == null) continue
                val i = Intent(Intent.ACTION_VIEW, Uri.parse(link)).setPackage(s.pkg)
                if (pm.resolveActivity(i, PackageManager.MATCH_DEFAULT_ONLY) != null) {
                    return Opening("app", searched, i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                }
            }
            return Opening("app", false, launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        }
        val web = Intent(Intent.ACTION_VIEW, Uri.parse(url ?: s.web)).addCategory(Intent.CATEGORY_BROWSABLE)
        return Opening("browser", url != null, web.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    /** The phone's default browser, or null when Android would ask which one to use. */
    @Suppress("DEPRECATION")
    private fun browserPackage(ctx: Context): String? =
        ctx.packageManager.resolveActivity(
            Intent(Intent.ACTION_VIEW, Uri.parse("https://example.com/")).addCategory(Intent.CATEGORY_BROWSABLE),
            PackageManager.MATCH_DEFAULT_ONLY,
        )?.activityInfo?.packageName?.takeIf { it != "android" }

    /**
     * "Close YouTube": Android does not let one app close another (since Android 14 not even its
     * background processes), so this does what the Home button does: the app leaves the screen and
     * stays in Recent apps. With Usage access it acts only when that app is in front, and checks
     * that the home screen came up.
     */
    private fun closeApp(ctx: Context, pkg: String): JSONObject {
        if (!PACKAGE.matches(pkg)) throw CmdError("bad_command", "bad package name")
        if (ctx.packageManager.getLaunchIntentForPackage(pkg) == null) {
            throw CmdError("app_not_found", "That app is not installed.")
        }
        val km = ctx.getSystemService(KeyguardManager::class.java)
        if (km.isKeyguardLocked) return JSONObject().put("state", "locked")
        val canSee = Foreground.allowed(ctx)
        val home = Foreground.launcher(ctx)
        if (canSee) {
            val front = Foreground.app(ctx)
            if (front != pkg) {
                return JSONObject().put("state", if (front == null || front == home) "on_home" else "not_in_front")
            }
        }
        if (!Settings.canDrawOverlays(ctx)) {
            throw CmdError("needs_overlay", "Allow 'Display over other apps' for the Companion app.")
        }
        ctx.startActivity(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        if (!canSee || home == null) return JSONObject().put("state", "home")
        val ok = waitFor(3000) { Foreground.app(ctx) == home }
        return JSONObject().put("state", if (ok) "closed" else "home_failed")
    }

    private fun sign(d: Int) = if (d > 0) 1 else -1

    /** The media volume (music and videos), read back from Android after the change. */
    private fun volume(ctx: Context, args: JSONObject): JSONObject {
        val am = ctx.getSystemService(AudioManager::class.java)
        val s = AudioManager.STREAM_MUSIC
        val max = am.getStreamMaxVolume(s)
        val min = if (Build.VERSION.SDK_INT >= 28) am.getStreamMinVolume(s) else 0
        if (max <= 0) throw CmdError("volume_failed", "This phone reports no media volume.")
        fun pct(i: Int) = (i * 100.0 / max).roundToInt()
        val before = am.getStreamVolume(s)
        var idx = (target(args, pct(before)) * max / 100.0).roundToInt().coerceIn(min, max)
        // "volume up" moves at least one step, even when 10 % is less than one of the phone's steps
        val d = args.optInt("delta", 0)
        if (args.has("delta") && idx == before && d != 0) idx = (before + sign(d)).coerceIn(min, max)
        try {
            am.setStreamVolume(s, idx, AudioManager.FLAG_SHOW_UI)
        } catch (e: SecurityException) {
            throw CmdError("volume_failed", "Android did not allow the volume change.")
        }
        val after = am.getStreamVolume(s)
        // With headphones in, Android may hold the volume at the "safe" level until the user agrees.
        return JSONObject().put("before", pct(before)).put("level", pct(after)).put("set", after == idx)
    }

    /**
     * Screen brightness, as a percent of the brightness slider. With adaptive brightness on, Android
     * would move it straight back, so it is turned off; the answer says so, and the user can turn it
     * on again in Settings or from the quick panel.
     */
    private fun brightness(ctx: Context, args: JSONObject): JSONObject {
        if (!Settings.System.canWrite(ctx)) {
            throw CmdError("needs_write_settings", "Allow 'Modify system settings' for the Companion app.")
        }
        val cr = ctx.contentResolver
        val auto = Settings.System.getInt(cr, Settings.System.SCREEN_BRIGHTNESS_MODE, 0) ==
            Settings.System.SCREEN_BRIGHTNESS_MODE_AUTOMATIC
        val raw = Settings.System.getInt(cr, Settings.System.SCREEN_BRIGHTNESS, Bright.MAX / 2)
        val before = Bright.toPercent(raw)
        var v = Bright.toSetting(target(args, before))
        val d = args.optInt("delta", 0)
        if (args.has("delta") && v == raw && d != 0) v = (raw + sign(d)).coerceIn(Bright.MIN, Bright.MAX)
        if (auto) {
            Settings.System.putInt(cr, Settings.System.SCREEN_BRIGHTNESS_MODE,
                Settings.System.SCREEN_BRIGHTNESS_MODE_MANUAL)
        }
        Settings.System.putInt(cr, Settings.System.SCREEN_BRIGHTNESS, v)
        val after = Settings.System.getInt(cr, Settings.System.SCREEN_BRIGHTNESS, -1)
        return JSONObject().put("before", before).put("level", Bright.toPercent(after))
            .put("set", after in (v - 1)..(v + 1)).put("auto_off", auto)
    }

    /** Calls and the dialer need the phone unlocked: Android's own unlock (trusted device or face), never a PIN. */
    private fun unlockFirst(ctx: Context): Boolean {
        wakeScreen(ctx)
        if (!ctx.getSystemService(KeyguardManager::class.java).isKeyguardLocked) return true
        return askToDismiss(ctx, null) == "unlocked"
    }

    /** Open the phone's dialer, with a number typed in when one is given. Nothing is called. */
    private fun dial(ctx: Context, number: String): JSONObject {
        if (number.isNotEmpty() && !NUMBER.matches(number)) throw CmdError("bad_command", "bad phone number")
        if (!Settings.canDrawOverlays(ctx)) {
            throw CmdError("needs_overlay", "Allow 'Display over other apps' for the Companion app.")
        }
        if (!unlockFirst(ctx)) return JSONObject().put("state", "locked")
        val i = Intent(Intent.ACTION_DIAL).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (number.isNotEmpty()) i.data = Uri.fromParts("tel", number, null)
        try {
            ctx.startActivity(i)
        } catch (e: ActivityNotFoundException) {
            throw CmdError("no_dialer", "This phone has no dialer app.")
        }
        val r = JSONObject().put("state", "started")
        val dialer = ctx.getSystemService(TelecomManager::class.java).defaultDialerPackage
        if (Foreground.allowed(ctx) && dialer != null) r.put("in_front", waitFor(3000) { Foreground.app(ctx) == dialer })
        return r
    }

    /**
     * Call a number. The PC asks the user first ("Shall I call Amma?") and sends only the number;
     * the phone must be unlocked by Android's own unlock. Checked by Android reporting a call.
     */
    @SuppressLint("MissingPermission") // canCall() checks all three permissions
    private fun call(ctx: Context, number: String): JSONObject {
        if (!NUMBER.matches(number)) throw CmdError("bad_command", "bad phone number")
        if (!canCall(ctx)) throw CmdError("needs_call_permission", "Allow 'Phone calls' in the Companion app.")
        if (!Settings.canDrawOverlays(ctx)) {
            throw CmdError("needs_overlay", "Allow 'Display over other apps' for the Companion app.")
        }
        val tm = ctx.getSystemService(TelecomManager::class.java)
        if (tm.isInCall) return JSONObject().put("state", "busy")
        if (!unlockFirst(ctx)) return JSONObject().put("state", "locked")
        try {
            ctx.startActivity(Intent(Intent.ACTION_CALL, Uri.fromParts("tel", number, null))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (e: ActivityNotFoundException) {
            throw CmdError("no_dialer", "This phone has no dialer app.")
        }
        // A dual-SIM phone set to "Ask every time" waits for the SIM choice before the call starts.
        val on = waitFor(6000) { tm.isInCall }
        return JSONObject().put("state", if (on) "calling" else "not_started")
    }

    /** Decline a ringing call, or end the call that is on. */
    @SuppressLint("MissingPermission") // canCall() checks all three permissions
    // endCall: deprecated for wearables, still the way for an app with ANSWER_PHONE_CALLS; callState:
    // deprecated for listeners, and READ_PHONE_STATE (checked in canCall) is what it needs
    @Suppress("DEPRECATION")
    private fun endCall(ctx: Context): JSONObject {
        if (Build.VERSION.SDK_INT < 28) throw CmdError("unsupported", "Ending calls needs Android 9 or newer.")
        if (!canCall(ctx)) throw CmdError("needs_call_permission", "Allow 'Phone calls' in the Companion app.")
        val tm = ctx.getSystemService(TelecomManager::class.java)
        val phone = ctx.getSystemService(TelephonyManager::class.java)
        fun ringing() = phone.callState == TelephonyManager.CALL_STATE_RINGING
        if (!tm.isInCall) return JSONObject().put("state", "no_call")
        val wasRinging = ringing()
        if (!tm.endCall()) return JSONObject().put("state", "no_call")
        val done = waitFor(3000) { if (wasRinging) !ringing() else !tm.isInCall }
        return JSONObject().put("state", if (!done) "still_on" else if (wasRinging) "declined" else "ended")
    }

    /**
     * Answer the ringing call. Like the answer button on the lock screen it needs no unlock; the
     * talking happens on the phone. SIM calls only: Android lets no other app answer WhatsApp's.
     */
    @SuppressLint("MissingPermission") // canCall() checks all three permissions
    @Suppress("DEPRECATION") // still the way for an app with ANSWER_PHONE_CALLS that is not the phone app
    private fun answerCall(ctx: Context): JSONObject {
        if (!canCall(ctx)) throw CmdError("needs_call_permission", "Allow 'Phone calls' in the Companion app.")
        val state = when (callState(ctx)) {
            "idle" -> "no_call"
            "active" -> "already_on"
            else -> {
                ctx.getSystemService(TelecomManager::class.java).acceptRingingCall()
                if (waitFor(4000) { callState(ctx) == "active" }) "answered" else "not_answered"
            }
        }
        return JSONObject().put("state", state)
    }

    /**
     * Play (carry on), pause, next, previous: the media key of a headset, sent to the player that was used
     * last. Whether something plays is read back; which song it is, Android does not say. During a
     * call nothing is sent, because phones also use these keys for calls.
     */
    private fun media(ctx: Context, action: String): JSONObject {
        val key = when (action) {
            "play" -> KeyEvent.KEYCODE_MEDIA_PLAY
            "pause" -> KeyEvent.KEYCODE_MEDIA_PAUSE
            "next" -> KeyEvent.KEYCODE_MEDIA_NEXT
            "previous" -> KeyEvent.KEYCODE_MEDIA_PREVIOUS
            else -> throw CmdError("bad_command", "bad action")
        }
        val am = ctx.getSystemService(AudioManager::class.java)
        if (am.mode != AudioManager.MODE_NORMAL) throw CmdError("on_a_call", "There is a call on the phone.")
        val playing = am.isMusicActive
        val nothingToDo = if (action == "play") playing else !playing
        if (!nothingToDo) {
            am.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, key))
            am.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_UP, key))
        }
        val state = when {
            nothingToDo -> if (playing) "already_playing" else "not_playing"
            action == "play" -> if (waitFor(5000) { am.isMusicActive }) "playing" else "not_started"
            action == "pause" -> if (waitFor(3000) { !am.isMusicActive }) "paused" else "still_playing"
            else -> "sent"
        }
        return JSONObject().put("state", state)
    }

    /** The flashlight, checked by what Android reports. Android turns it off if this app stops. */
    private fun torch(ctx: Context, state: String): JSONObject {
        val on = when (state) {
            "on" -> true
            "off" -> false
            else -> throw CmdError("bad_command", "bad state")
        }
        val cams = ctx.getSystemService(CameraManager::class.java)
        try {
            fun <T> about(id: String, what: CameraCharacteristics.Key<T>) = cams.getCameraCharacteristics(id).get(what)
            val lights = cams.cameraIdList.filter { about(it, CameraCharacteristics.FLASH_INFO_AVAILABLE) == true }
            val id = lights.firstOrNull {
                about(it, CameraCharacteristics.LENS_FACING) == CameraCharacteristics.LENS_FACING_BACK
            } ?: lights.firstOrNull() ?: throw CmdError("no_flash", "This phone has no flashlight.")
            val lit = AtomicReference<Boolean?>()
            val seen = object : CameraManager.TorchCallback() {
                override fun onTorchModeChanged(cameraId: String, enabled: Boolean) {
                    if (cameraId == id) lit.set(enabled)
                }
            }
            cams.registerTorchCallback(seen, Handler(Looper.getMainLooper()))
            try {
                cams.setTorchMode(id, on)
                val ok = waitFor(2000) { lit.get() == on }
                return JSONObject().put("on", lit.get() == true).put("set", ok)
            } finally {
                cams.unregisterTorchCallback(seen)
            }
        } catch (e: CameraAccessException) {
            throw CmdError("flash_busy", "The camera is in use.")
        }
    }

    /**
     * Hand [i] (one of Android's alarm-clock actions) to the phone's clock app: "started"; or, on a locked
     * phone, once Android's own unlock is done: "waiting_for_unlock" while the lock screen asks for
     * the PIN, "locked" when it was sent away (then nothing is asked of the clock).
     */
    private fun startClock(ctx: Context, i: Intent): String {
        if (!Settings.canDrawOverlays(ctx)) {
            throw CmdError("needs_overlay", "Allow 'Display over other apps' for the Companion app.")
        }
        i.setPackage(clockPackage(ctx, i) ?: throw CmdError("no_clock", "This phone has no clock app that takes alarms."))
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        wakeScreen(ctx)
        if (ctx.getSystemService(KeyguardManager::class.java).isKeyguardLocked) {
            return when (askToDismiss(ctx, null, i)) {
                "unlocked" -> "started"
                "cancelled" -> "locked"
                else -> "waiting_for_unlock"
            }
        }
        try {
            ctx.startActivity(i)
        } catch (e: ActivityNotFoundException) {
            throw CmdError("no_clock", "This phone has no clock app that takes alarms.")
        }
        return "started"
    }

    /** The clock app the user chose, or the phone's own when Android would ask which one to use. */
    @Suppress("DEPRECATION") // the flags form of these is API 33+
    private fun clockPackage(ctx: Context, i: Intent): String? {
        val pm = ctx.packageManager
        val chosen = pm.resolveActivity(i, PackageManager.MATCH_DEFAULT_ONLY)?.activityInfo?.packageName
        if (chosen != "android") return chosen
        return pm.queryIntentActivities(i, PackageManager.MATCH_DEFAULT_ONLY).map { it.activityInfo }
            .firstOrNull { it.applicationInfo.flags and ApplicationInfo.FLAG_SYSTEM != 0 }?.packageName
    }

    /**
     * An alarm in the phone's own clock app, the next time the clock shows this time. Checked by the
     * next alarm Android reports (ClockApp.check). The clock app keeps it: it also rings with the PC off.
     */
    private fun setAlarm(ctx: Context, args: JSONObject): JSONObject {
        val hour = args.optInt("hour", -1)
        val minute = args.optInt("minute", -1)
        if (hour !in 0..23 || minute !in 0..59) throw CmdError("bad_command", "bad time")
        val state = startClock(ctx, Intent(AlarmClock.ACTION_SET_ALARM).putExtra(AlarmClock.EXTRA_HOUR, hour)
            .putExtra(AlarmClock.EXTRA_MINUTES, minute).putExtra(AlarmClock.EXTRA_MESSAGE, "KOCHERLA")
            .putExtra(AlarmClock.EXTRA_SKIP_UI, true))
        if (state != "started") return JSONObject().put("state", state)
        val due = ClockApp.next(ZonedDateTime.now(), hour, minute).toInstant().toEpochMilli()
        val am = ctx.getSystemService(AlarmManager::class.java)
        fun check() = ClockApp.check(am.nextAlarmClock?.triggerTime, due)
        waitFor(5000) { check() == "set" }
        return JSONObject().put("state", check())
    }

    /** A timer in the phone's own clock app. Android does not tell other apps about timers. */
    private fun setTimer(ctx: Context, args: JSONObject): JSONObject {
        val seconds = args.optInt("seconds", -1)
        if (seconds !in 1..86_400) throw CmdError("bad_command", "bad length")
        return JSONObject().put("state", startClock(ctx, Intent(AlarmClock.ACTION_SET_TIMER)
            .putExtra(AlarmClock.EXTRA_LENGTH, seconds).putExtra(AlarmClock.EXTRA_SKIP_UI, true)))
    }

    /** Show the clock app's alarms or timers, where the user can change or stop them. */
    private fun showClock(ctx: Context, tab: String): JSONObject {
        val i = Intent(when (tab) {
            "alarms" -> AlarmClock.ACTION_SHOW_ALARMS
            "timers" -> AlarmClock.ACTION_SHOW_TIMERS
            else -> throw CmdError("bad_command", "bad tab")
        })
        val r = JSONObject().put("state", startClock(ctx, i))
        if (r.getString("state") == "started" && Foreground.allowed(ctx)) {
            r.put("in_front", waitFor(3000) { Foreground.app(ctx) == i.`package` })
        }
        return r
    }
}
