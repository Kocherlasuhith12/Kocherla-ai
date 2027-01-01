package ai.kocherla.companion

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.media.AudioManager
import android.net.ConnectivityManager
import android.net.Network
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.telephony.TelephonyManager
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.util.concurrent.Executors

/**
 * Keeps one encrypted WebSocket open to KOCHERLA on the PC (wss://<PC>/ws/phone), reconnecting
 * with a growing delay when the Wi-Fi or the PC goes away. Shows a notification while it runs,
 * as Android requires. Commands from the PC run one at a time on a worker thread. When the phone rings
 * or a call starts or ends, the PC is told (CallTracker.kt), if the user allowed it. New notifications are
 * passed on (NotifyService.kt) only if the user allowed that, and only while the PC asks for them. While the phone rings
 * because it is looked for (Ringer.kt), the PC is told when that ends.
 */
class CompanionService : Service() {
    companion object {
        const val CHANNEL = "connection"
        const val NOTE_ID = 1
        @Volatile var state: String = "Not connected"
        @Volatile var connected = false
        /** Where new notifications go; null while the PC has not asked for them ("notify" command). */
        @Volatile var onNote: ((JSONObject) -> Unit)? = null
        /** The user turned reading notifications or the screen on or off: the PC is told. */
        @Volatile var onAccessChanged: (() -> Unit)? = null

        private fun sp(ctx: Context) = ctx.getSharedPreferences("kocherla_state", Context.MODE_PRIVATE)

        /** Whether the user wants the connection on (they can stop it in the app). */
        fun wanted(ctx: Context) = sp(ctx).getBoolean("wanted", true)

        fun start(ctx: Context) {
            sp(ctx).edit().putBoolean("wanted", true).apply()
            ctx.startForegroundService(Intent(ctx, CompanionService::class.java))
        }

        fun stop(ctx: Context) {
            sp(ctx).edit().putBoolean("wanted", false).apply()
            ctx.stopService(Intent(ctx, CompanionService::class.java))
        }
    }

    private val main = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private var client: OkHttpClient? = null
    private var ws: WebSocket? = null
    private var delayMs = 1000L
    private var stopped = false
    private var failures = 0
    @Volatile private var searching = false
    private var lastSearch = 0L
    private var lastBattery = -2
    private var lastCharging: Boolean? = null
    private val netCallback = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
            main.post { if (!connected && !stopped) { delayMs = 1000; reconnectNow() } }
        }
    }
    private val events = object : BroadcastReceiver() {
        override fun onReceive(c: Context, i: Intent) {
            if (i.action == Intent.ACTION_BATTERY_CHANGED) {
                val info = Commands.info(this@CompanionService)
                val b = info.optInt("battery", -1)
                val ch = info.optBoolean("charging")
                if (b == lastBattery && ch == lastCharging) return
                lastBattery = b
                lastCharging = ch
                sendStatus(info)
            } else {
                if (i.action == Intent.ACTION_USER_PRESENT) Ringer.unlocked(this@CompanionService)
                sendStatus(Commands.info(this@CompanionService))
            }
        }
    }

    private val tracker = CallTracker({ ms, what -> main.postDelayed({ what() }, ms) }) { sendCall(ws, it) }
    private val calls = object : BroadcastReceiver() {
        // deprecated in favour of being the phone's call-screening app, which would see (and could block) every call
        @Suppress("DEPRECATION")
        override fun onReceive(c: Context, i: Intent) {
            val number = TelephonyManager.EXTRA_INCOMING_NUMBER
            tracker.on(i.getStringExtra(TelephonyManager.EXTRA_STATE) ?: return, i.hasExtra(number),
                i.getStringExtra(number), Commands.canSeeCaller(this@CompanionService))
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CHANNEL, "Connection to your PC", NotificationManager.IMPORTANCE_LOW))
        startInForeground("Connecting to your PC…")
        getSystemService(ConnectivityManager::class.java).registerDefaultNetworkCallback(netCallback)
        val f = IntentFilter().apply {
            addAction(Intent.ACTION_BATTERY_CHANGED)
            addAction(Intent.ACTION_SCREEN_ON)
            addAction(Intent.ACTION_SCREEN_OFF)
            addAction(Intent.ACTION_USER_PRESENT)
        }
        registerReceiver(events, f)
        // Android sends it only if the user allowed "Phone calls"; the number, only with "Say who is calling"
        registerReceiver(calls, IntentFilter(TelephonyManager.ACTION_PHONE_STATE_CHANGED))
        onAccessChanged = { main.post { if (!stopped) sendStatus(Commands.info(this)) } }
        Ringer.onChange = onAccessChanged
        Ringer.tidy(this)
        NotifyService.reconnect(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        stopped = false
        if (intent?.action == Ringer.FOUND) Ringer.stop(this)
        if (ws == null) connect()
        return START_STICKY
    }

    override fun onDestroy() {
        stopped = true
        onNote = null
        onAccessChanged = null
        Ringer.onChange = null
        Ringer.stop(this)
        main.removeCallbacksAndMessages(null)
        ws?.close(1000, "stopped on the phone")
        ws = null
        connected = false
        state = "Not connected"
        runCatching { getSystemService(ConnectivityManager::class.java).unregisterNetworkCallback(netCallback) }
        runCatching { unregisterReceiver(events) }
        runCatching { unregisterReceiver(calls) }
        worker.shutdownNow()
        super.onDestroy()
    }

    private fun startInForeground(text: String) {
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = Notification.Builder(this, CHANNEL)
            .setSmallIcon(android.R.drawable.stat_sys_data_bluetooth)
            .setContentTitle("KOCHERLA Companion")
            .setContentText(text)
            .setContentIntent(open)
            .setOngoing(true)
            .build()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(NOTE_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
        } else {
            startForeground(NOTE_ID, n)
        }
    }

    private fun setState(text: String, isConnected: Boolean) {
        state = text
        connected = isConnected
        if (!isConnected) onNote = null
        main.post { if (!stopped) startInForeground(text) }
    }

    private fun connect() {
        val pc = Prefs.load(this) ?: run { setState("Not paired", false); stopSelf(); return }
        if (client == null) client = Tls.pinnedClient(pc.caDer)
        setState("Connecting to ${pc.pcName}…", false)
        val req = Request.Builder()
            .url("wss://${pc.host}:${pc.port}/ws/phone")
            .header("Cookie", "kocherla_device=${pc.key}")
            .build()
        ws = client!!.newWebSocket(req, Listener(pc))
    }

    private fun reconnectNow() {
        ws?.cancel()
        ws = null
        connect()
    }

    /**
     * After two failed attempts, look for the PC on the phone's Wi-Fi / hotspot networks: its
     * address may have changed (Discovery.kt). At most every 20 seconds.
     */
    private fun maybeSearch() {
        val pc = Prefs.load(this) ?: return
        val c = client ?: return
        if (searching || failures < 2 || System.currentTimeMillis() - lastSearch < 20_000) return
        searching = true
        lastSearch = System.currentTimeMillis()
        setState("Looking for ${pc.pcName} on this network…", false)
        Thread {
            val found = runCatching { Discovery.find(c, pc.port, skip = pc.host) }.getOrNull()
            searching = false
            if (found != null && !stopped) {
                Prefs.updateHost(this, found, pc.port)
                main.post { delayMs = 1000; if (!connected) reconnectNow() }
            } else {
                setState("PC not reachable; retrying…", false)
            }
        }.start()
    }

    private fun scheduleReconnect() {
        if (stopped) return
        failures++
        maybeSearch()
        val wait = delayMs
        delayMs = (delayMs * 2).coerceAtMost(60_000)
        main.postDelayed({ if (!stopped && !connected) reconnectNow() }, wait)
    }

    private fun sendStatus(info: JSONObject) {
        if (connected) ws?.send(JSONObject().put("type", "status").put("info", info).toString())
    }

    private fun sendCall(to: WebSocket?, call: CallTracker.Call) {
        if (!connected || to == null) return
        val j = JSONObject().put("type", "call").put("state", call.state)
        if (call.state == "ringing") {
            if (call.number != null) j.put("number", call.number) else if (call.hidden) j.put("hidden", true)
            j.put("quiet", ringsQuietly())
        }
        to.send(j.toString())
    }

    /** The PC asked for new notifications as they come ([on]), or asked to stop. Off again after every disconnect. */
    private fun passNotes(to: WebSocket, on: Boolean) {
        onNote = if (!on) null else { note ->
            if (connected && ws === to) {
                to.send(JSONObject().put("type", "notification").put("note", note).put("quiet", ringsQuietly()).toString())
            }
        }
    }

    /** On vibrate, silent or Do Not Disturb the PC does not say aloud who is calling or what came either. */
    private fun ringsQuietly(): Boolean {
        val dnd = getSystemService(NotificationManager::class.java).currentInterruptionFilter
        return getSystemService(AudioManager::class.java).ringerMode != AudioManager.RINGER_MODE_NORMAL ||
            dnd != NotificationManager.INTERRUPTION_FILTER_ALL && dnd != NotificationManager.INTERRUPTION_FILTER_UNKNOWN
    }

    private inner class Listener(val pc: PairedPc) : WebSocketListener() {
        override fun onOpen(webSocket: WebSocket, response: Response) {
            delayMs = 1000
            failures = 0
            setState("Connected to ${pc.pcName}", true)
            worker.execute {
                webSocket.send(JSONObject().put("type", "hello").put("app_version", BuildConfig.VERSION_NAME)
                    .put("info", Commands.info(this@CompanionService)).toString())
                webSocket.send(JSONObject().put("type", "apps").put("apps", Commands.apps(this@CompanionService)).toString())
                main.post { // it may be ringing already
                    val call = tracker.sync(Commands.callState(this@CompanionService))
                    if (call.state != "idle") sendCall(webSocket, call)
                }
            }
        }

        override fun onMessage(webSocket: WebSocket, text: String) {
            val m = runCatching { JSONObject(text) }.getOrNull() ?: return
            if (m.optString("type") != "cmd") return
            val id = m.optString("id").take(40)
            val cmd = m.optString("cmd")
            val args = m.optJSONObject("args") ?: JSONObject()
            worker.execute {
                val reply = JSONObject().put("type", "result").put("id", id)
                try {
                    if (cmd == "notify") passNotes(webSocket, Commands.notifyOn(this@CompanionService, args.optString("state")))
                    reply.put("ok", true).put("result", Commands.run(this@CompanionService, cmd, args))
                } catch (e: CmdError) {
                    reply.put("ok", false).put("code", e.code).put("error", e.message ?: "")
                } catch (e: Exception) {
                    reply.put("ok", false).put("code", "failed").put("error", e.javaClass.simpleName)
                }
                webSocket.send(reply.toString())
            }
        }

        override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
            webSocket.close(1000, null)
            closed(code, reason)
        }

        override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
            if (ws !== webSocket) return
            ws = null
            // Refused during the handshake (not paired any more, or another device): keep the pairing,
            // since a wrong refusal must not unpair the phone, and retry slowly.
            if (response?.code == 401 || response?.code == 403) {
                setState("The PC refused this phone. If you removed it on the PC, pair again.", false)
                delayMs = 60_000
                scheduleReconnect()
                return
            }
            setState("PC not reachable; retrying…", false)
            scheduleReconnect()
        }

        private fun closed(code: Int, reason: String) {
            ws = null
            if (code == 4401 || code == 4403) Ringer.stop(this@CompanionService) // nobody there may stop it any more
            when (code) {
                4401 -> removed()
                4403 -> { setState("Turned off on the PC: ${reason.take(60)}", false); delayMs = 60_000; scheduleReconnect() }
                else -> { setState("Disconnected; retrying…", false); scheduleReconnect() }
            }
        }

        private fun removed() {
            setState("This phone was removed on the PC. Pair again.", false)
            Prefs.clear(this@CompanionService)
            main.post { stop(this@CompanionService) }
        }
    }
}
