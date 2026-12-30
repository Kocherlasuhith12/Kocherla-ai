package ai.kocherla.companion

import android.content.Context
import android.os.Build
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject

object Pairing {
    /** Pair with the PC from its QR link. Runs network calls: call it off the main thread. */
    fun pair(ctx: Context, link: PairLink): PairedPc {
        val ca = Tls.fetchCa(link)
        val client = Tls.pinnedClient(ca)
        val name = "${Build.MANUFACTURER.replaceFirstChar { it.uppercase() }} ${Build.MODEL}".take(40)
        val body = JSONObject().put("code", link.code).put("name", name).toString()
            .toRequestBody("application/json".toMediaType())
        val req = Request.Builder().url("https://${link.host}:${link.port}/lan/pair-app").post(body).build()
        client.newCall(req).execute().use { r ->
            val text = r.body?.string() ?: ""
            if (r.code == 403) throw IllegalStateException("The pairing code did not work. On the PC, make a new QR code.")
            if (!r.isSuccessful) throw IllegalStateException("Pairing failed (HTTP ${r.code}).")
            val j = JSONObject(text)
            val pc = PairedPc(link.host, link.port, ca, j.getString("key"), j.getString("device_id"),
                j.optString("pc_name", "PC").take(40))
            Prefs.save(ctx, pc)
            return pc
        }
    }
}
