package ai.kocherla.companion

import android.content.Context
import android.util.Base64

/** The paired PC, kept in this app's private storage (other apps cannot read it). */
data class PairedPc(val host: String, val port: Int, val caDer: ByteArray, val key: String, val deviceId: String,
                    val pcName: String)

object Prefs {
    private fun sp(ctx: Context) = ctx.getSharedPreferences("kocherla_pc", Context.MODE_PRIVATE)

    fun load(ctx: Context): PairedPc? {
        val s = sp(ctx)
        val host = s.getString("host", null) ?: return null
        val key = s.getString("key", null) ?: return null
        val ca = s.getString("ca", null) ?: return null
        return PairedPc(host, s.getInt("port", 0), Base64.decode(ca, Base64.NO_WRAP), key,
            s.getString("device_id", "") ?: "", s.getString("pc_name", "PC") ?: "PC")
    }

    fun save(ctx: Context, pc: PairedPc) {
        sp(ctx).edit()
            .putString("host", pc.host).putInt("port", pc.port)
            .putString("ca", Base64.encodeToString(pc.caDer, Base64.NO_WRAP))
            .putString("key", pc.key).putString("device_id", pc.deviceId).putString("pc_name", pc.pcName)
            .apply()
    }

    fun clear(ctx: Context) = sp(ctx).edit().clear().apply()

    /** The PC's address changes when the router gives it a new one; the certificate and key stay. */
    fun updateHost(ctx: Context, host: String, port: Int) {
        sp(ctx).edit().putString("host", host).putInt("port", port).apply()
    }
}
