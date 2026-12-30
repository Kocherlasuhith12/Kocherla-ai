package ai.kocherla.companion

import android.app.admin.DeviceAdminReceiver
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** Device admin with one policy, "force-lock" (res/xml/device_admin.xml): lock the screen on request. */
class AdminReceiver : DeviceAdminReceiver()

/** Reconnect to the PC after the phone restarts, if it is paired and the user had not stopped it. */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED && Prefs.load(context) != null &&
            CompanionService.wanted(context)
        ) {
            CompanionService.start(context)
        }
    }
}
