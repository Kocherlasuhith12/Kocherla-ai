package ai.kocherla.companion

import android.app.admin.DeviceAdminReceiver
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** Device admin with one policy, "force-lock" (res/xml/device_admin.xml): lock the screen on request. */
class AdminReceiver : DeviceAdminReceiver()

/**
 * Reconnect to the PC after the phone restarts, and after this app is updated (an update stops its
 * service), if it is paired and the user had not stopped it.
 */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val restart = intent.action == Intent.ACTION_BOOT_COMPLETED || intent.action == Intent.ACTION_MY_PACKAGE_REPLACED
        if (restart && Prefs.load(context) != null && CompanionService.wanted(context)) {
            CompanionService.start(context)
        }
    }
}
