package ai.kocherla.companion

import android.app.KeyguardManager
import android.app.admin.DevicePolicyManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.BatteryManager
import android.os.Build
import android.os.PowerManager
import android.provider.Settings
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID
import java.util.concurrent.TimeUnit

class CmdError(val code: String, message: String) : Exception(message)

/**
 * The fixed list of things the PC may ask for. Anything else is refused. None of them read
 * messages, type text or touch the lock screen's PIN: "unlock" asks Android to dismiss the lock
 * screen, which it does only when Smart Lock or face recognition allows.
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
        else -> throw CmdError("bad_command", "unknown command")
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
            .put("can_wake", Settings.canDrawOverlays(ctx))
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

    private fun startUnlockActivity(ctx: Context, mode: String, id: String?, pkg: String?) {
        val i = Intent(ctx, UnlockActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_ANIMATION)
            .putExtra("mode", mode)
        if (id != null) i.putExtra("id", id)
        if (pkg != null) i.putExtra("package", pkg)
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
    private fun askToDismiss(ctx: Context, pkg: String?): String {
        val km = ctx.getSystemService(KeyguardManager::class.java)
        val id = UUID.randomUUID().toString()
        val q = UnlockActivity.expect(id)
        try {
            startUnlockActivity(ctx, "unlock", id, pkg)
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
        return JSONObject().put("state", "started")
    }
}
