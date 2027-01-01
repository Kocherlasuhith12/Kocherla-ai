package ai.kocherla.companion

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.app.admin.DevicePolicyManager
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.google.zxing.integration.android.IntentIntegrator

/**
 * Pair with KOCHERLA on the PC, grant the permissions the commands need, and see the connection.
 * Every permission is explained and granted by the user in Android's own settings screens.
 */
class MainActivity : Activity() {
    private val ui = Handler(Looper.getMainLooper())
    private lateinit var status: TextView
    private lateinit var pcLine: TextView
    private lateinit var perms: LinearLayout
    private lateinit var actions: LinearLayout
    private val tick = object : Runnable {
        override fun run() {
            refresh()
            ui.postDelayed(this, 1000)
        }
    }

    private val CALL_PERMS = arrayOf(Manifest.permission.CALL_PHONE, Manifest.permission.READ_PHONE_STATE,
        Manifest.permission.ANSWER_PHONE_CALLS)
    private val CALLER_PERMS = arrayOf(Manifest.permission.READ_PHONE_STATE, Manifest.permission.READ_CALL_LOG)
    private val asked = HashSet<Int>()

    /** Ask with Android's prompt; after two "Don't allow" it stops asking, and App info → Permissions has the switch. */
    private fun ask(perms: Array<String>, code: Int) {
        if (perms.any { shouldShowRequestPermissionRationale(it) } || asked.add(code)) {
            requestPermissions(perms, code)
        } else {
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        buildPerms()
    }

    private val orange = Color.parseColor("#F97316")
    private val muted = Color.parseColor("#A1A1AA")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(28), dp(20), dp(28))
            setBackgroundColor(Color.parseColor("#0B0B0F"))
        }
        root.addView(text("KOCHERLA Companion", 24f, Color.WHITE, bold = true))
        root.addView(text("Lets KOCHERLA on your PC wake, unlock (with Smart Lock or your face), lock and open " +
            "apps, change the volume and brightness, make, answer or decline calls, say who is calling, play or " +
            "pause music, use the flashlight, set alarms and timers, open Swiggy, Zomato, Blinkit or Zepto on a " +
            "search, read this phone's notifications and screen to you, answer a message when you say so, and let this " +
            "phone ring at full volume when you can't find it, over your home Wi-Fi. Each needs the permission below. You order and pay in the app yourself. KOCHERLA never stores or types your PIN.", 14f, muted))
        status = text("", 16f, Color.WHITE, bold = true).also { it.setPadding(0, dp(18), 0, dp(2)) }
        pcLine = text("", 13f, muted)
        root.addView(status)
        root.addView(pcLine)
        actions = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        root.addView(actions)
        root.addView(text("Permissions", 18f, Color.WHITE, bold = true).also { it.setPadding(0, dp(22), 0, dp(4)) })
        perms = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        root.addView(perms)
        setContentView(ScrollView(this).apply { setBackgroundColor(Color.parseColor("#0B0B0F")); addView(root) })
        if (savedInstanceState == null && intent.hasCategory(Intent.CATEGORY_LAUNCHER)) Opening.play(this)
        handleLink(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleLink(intent)
    }

    override fun onResume() {
        super.onResume()
        Ringer.stop(this) // the phone that was looked for is in somebody's hand
        buildActions()
        ui.post(tick)
    }

    override fun onPause() {
        ui.removeCallbacks(tick)
        super.onPause()
    }

    // -- pairing ------------------------------------------------------------------------
    private fun handleLink(i: Intent?) {
        val data = i?.data?.toString() ?: return
        i.data = null
        confirmPair(data)
    }

    /** A pairing link is always confirmed on screen, so a link on a web page cannot pair the phone silently. */
    private fun confirmPair(raw: String) {
        val link = PairLink.parse(raw)
        if (link == null) {
            alert("Not a KOCHERLA pairing code", "Scan the QR code from KOCHERLA on your PC: Settings → iPad & phone → Pair the Android app.")
            return
        }
        AlertDialog.Builder(this)
            .setTitle("Pair with this PC?")
            .setMessage("KOCHERLA at ${link.host}:${link.port} will be able to wake, lock and open apps on this phone, use its " +
                "music, flashlight and clock, make it ring so that you find it, answer or decline calls, and make calls " +
                "after asking you. If you allow it " +
                "in Android's settings, it also reads this phone's notifications, answers a message after asking you, " +
                "and reads its screen when you ask. " +
                "Only do this with your own PC.")
            .setPositiveButton("Pair") { _, _ -> doPair(link) }
            .setNegativeButton("Cancel", null)
            .show()
    }

    private fun doPair(link: PairLink) {
        status.text = "Pairing…"
        Thread {
            val err = runCatching { Pairing.pair(this, link) }.exceptionOrNull()
            ui.post {
                if (err == null) {
                    CompanionService.start(this)
                    buildActions()
                } else {
                    alert("Pairing failed", err.message ?: err.javaClass.simpleName)
                }
            }
        }.start()
    }

    @Deprecated("Activity result API of the platform Activity")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        val r = IntentIntegrator.parseActivityResult(requestCode, resultCode, data)
        if (r != null) {
            r.contents?.let { confirmPair(it) }
            return
        }
        @Suppress("DEPRECATION")
        super.onActivityResult(requestCode, resultCode, data)
        buildActions()
    }

    private fun scan() {
        IntentIntegrator(this)
            .setDesiredBarcodeFormats(IntentIntegrator.QR_CODE)
            .setPrompt("Scan the QR code on your PC (Settings → iPad & phone → Pair the Android app)")
            .setBeepEnabled(false)
            .setOrientationLocked(false)
            .initiateScan()
    }

    private fun pasteLink() {
        val input = EditText(this).apply { hint = "kocherla://pair?..." }
        AlertDialog.Builder(this).setTitle("Pairing link").setView(input)
            .setPositiveButton("Next") { _, _ -> confirmPair(input.text.toString()) }
            .setNegativeButton("Cancel", null).show()
    }

    // -- screen -------------------------------------------------------------------------
    private fun buildActions() {
        actions.removeAllViews()
        val pc = Prefs.load(this)
        if (pc == null) {
            actions.addView(button("Scan the PC's QR code", primary = true) { scan() })
            actions.addView(button("Enter a pairing link instead") { pasteLink() })
        } else {
            if (CompanionService.wanted(this)) {
                actions.addView(button("Disconnect now") { CompanionService.stop(this); buildActions() })
            } else {
                actions.addView(button("Connect", primary = true) { CompanionService.start(this); buildActions() })
            }
            actions.addView(button("Forget this PC") {
                AlertDialog.Builder(this).setTitle("Forget ${pc.pcName}?")
                    .setMessage("This phone stops connecting. Also remove it on the PC: Settings → iPad & phone.")
                    .setPositiveButton("Forget") { _, _ ->
                        CompanionService.stop(this); Prefs.clear(this); buildActions()
                    }.setNegativeButton("Cancel", null).show()
            })
            if (CompanionService.wanted(this) && !CompanionService.connected) CompanionService.start(this)
        }
        buildPerms()
    }

    private fun buildPerms() {
        perms.removeAllViews()
        val notif = Build.VERSION.SDK_INT < 33 ||
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
        perm("Show the connection notification", "Android needs it to keep the connection running.", notif) {
            if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2)
        }
        perm("Display over other apps", "Needed to bring up the lock screen and open apps when you ask from the PC, and " +
            "to show \"Found it\" while the phone rings because you are looking for it.",
            Settings.canDrawOverlays(this)) {
            startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
        }
        perm("Usage access (see which app is open)", "Lets \"close YouTube on my phone\" act only when YouTube " +
            "is on the screen, and lets KOCHERLA check that apps opened and closed. It shows app names and times " +
            "only, never what is inside an app. Settings → Usage data access → KOCHERLA Companion → On.",
            Foreground.allowed(this)) {
            startActivity(Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS))
        }
        perm("Phone calls", "Lets you say \"call Amma on my phone\" (KOCHERLA asks you first), \"answer the call\" and " +
            "\"decline the call\". KOCHERLA calls only the number it read back to you, and does not read this phone's " +
            "contacts.", Commands.canCall(this)) { ask(CALL_PERMS, 4) }
        perm("Say who is calling", "KOCHERLA says who it is when this phone rings aloud, and answers \"who is " +
            "calling?\". Android calls this permission \"Call logs\", but the app uses only the number of the call that " +
            "is ringing and sends it only to your PC; it never reads your call history. Names come from the Contacts " +
            "page on your PC.", Commands.canSeeCaller(this)) { ask(CALLER_PERMS, 5) }
        perm("Read notifications and reply", "KOCHERLA on your PC reads new notifications aloud as they come, and answers \"what " +
            "are my notifications?\". They go only to your PC and are not saved. One-time codes (OTP) are blanked out on " +
            "this phone first. Say \"reply, I'm on my way\" to answer a message: KOCHERLA reads your answer back and sends " +
            "it only after your \"yes\". Say \"stop reading my notifications\" to keep them quiet, or turn it off here for good. " +
            "If the switch is greyed out: App info → ⋮ → Allow restricted settings.", NotifyService.allowed(this)) {
            openNotificationAccess()
        }
        perm("Read the screen when you ask", "For \"what's on my phone's screen?\": reads the text of the open app once and " +
            "sends it only to your PC. It skips password fields and does nothing at other times. Settings → Accessibility → " +
            "Installed apps → \"KOCHERLA Companion: read the screen when you ask\" → On. Some banking and payment apps do " +
            "not open while this is on; turn it off for those.", ScreenService.available) {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
        perm("Modify system settings (brightness)", "Lets \"phone brightness 40\" change the screen brightness. " +
            "Settings → Modify system settings → KOCHERLA Companion → On.", Settings.System.canWrite(this)) {
            startActivity(Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS, Uri.parse("package:$packageName")))
        }
        if (Build.VERSION.SDK_INT >= 28) {
            perm("Lock like the side key (recommended)", "So \"lock my phone\" keeps Extend Unlock working. Settings → " +
                "Accessibility → Installed apps → \"KOCHERLA Companion: lock like the side key\" → On. Android warns strongly, but this service can " +
                "only lock the screen: it does not read the screen or type. If the switch is greyed out: App info → ⋮ → " +
                "Allow restricted settings.", LockService.available) {
                startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            }
        }
        perm("Lock the screen (fallback)", "Used only when the side-key lock is off. Android then asks for your PIN " +
            "at the next unlock. This is the only device-admin power the app asks for.",
            Commands.adminActive(this)) {
            startActivityForResult(Intent(DevicePolicyManager.ACTION_ADD_DEVICE_ADMIN)
                .putExtra(DevicePolicyManager.EXTRA_DEVICE_ADMIN, Commands.adminComponent(this))
                .putExtra(DevicePolicyManager.EXTRA_ADD_EXPLANATION, getString(R.string.admin_description)), 3)
        }
        perm("Battery: Unrestricted", "Samsung may put the app to sleep. Open App info → Battery → Unrestricted.", null) {
            startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
        }
        perm("Smart Lock: your PC as a trusted device", "So \"unlock my phone\" opens it without a PIN while it is near " +
            "your PC. Settings → Lock screen → Smart Lock → Trusted devices.", null) {
            startActivity(Intent(Settings.ACTION_SECURITY_SETTINGS))
        }
    }

    private fun openNotificationAccess() {
        val all = Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)
        if (Build.VERSION.SDK_INT < 30) return startActivity(all)
        val own = Intent(Settings.ACTION_NOTIFICATION_LISTENER_DETAIL_SETTINGS)
            .putExtra(Settings.EXTRA_NOTIFICATION_LISTENER_COMPONENT_NAME, NotifyService.component(this).flattenToString())
        runCatching { startActivity(own) }.onFailure { startActivity(all) }
    }

    private fun refresh() {
        val pc = Prefs.load(this)
        status.text = if (pc == null) "Not paired" else CompanionService.state
        status.setTextColor(if (CompanionService.connected) Color.parseColor("#2DD4BF") else Color.WHITE)
        pcLine.text = if (pc == null) "Pair with KOCHERLA on your PC to start." else "PC: ${pc.pcName} (${pc.host}:${pc.port})"
    }

    // -- small view helpers ---------------------------------------------------------------
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun text(s: String, size: Float, color: Int, bold: Boolean = false) = TextView(this).apply {
        text = s
        textSize = size
        setTextColor(color)
        if (bold) typeface = Typeface.DEFAULT_BOLD
        setPadding(0, dp(4), 0, dp(4))
    }

    private fun button(label: String, primary: Boolean = false, onClick: () -> Unit) = Button(this).apply {
        text = label
        isAllCaps = false
        setTextColor(if (primary) Color.BLACK else orange)
        setBackgroundColor(if (primary) orange else Color.parseColor("#1C1C22"))
        layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
            .apply { topMargin = dp(10) }
        setOnClickListener { onClick() }
    }

    /** granted: true / false, or null when Android cannot tell the app (shown as a shortcut). */
    private fun perm(title: String, why: String, granted: Boolean?, open: () -> Unit) {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(0, dp(8), 0, dp(8))
        }
        val mark = when (granted) { true -> "✓ "; false -> "• "; null -> "→ " }
        row.addView(text(mark + title, 15f, if (granted == true) Color.parseColor("#2DD4BF") else Color.WHITE, bold = true))
        row.addView(text(why, 13f, muted))
        if (granted != true) {
            row.addView(button(if (granted == null) "Open settings" else "Allow") { open() })
        }
        perms.addView(row)
        perms.addView(View(this).apply {
            setBackgroundColor(Color.parseColor("#27272A"))
            layoutParams = LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 1)
        })
    }

    private fun alert(title: String, msg: String) {
        AlertDialog.Builder(this).setTitle(title).setMessage(msg).setPositiveButton("OK", null).show()
        refresh()
    }
}
