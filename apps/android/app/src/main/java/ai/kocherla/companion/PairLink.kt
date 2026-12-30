package ai.kocherla.companion

import java.net.URI
import java.net.URLDecoder

/**
 * The PC's pairing link from its QR code:
 * kocherla://pair?h=<PC address>&p=<port>&c=<one-time code>&f=<SHA-256 of the PC's home certificate>
 *
 * Only home-network addresses are accepted, and the certificate fingerprint is required: it is how
 * the app knows it is talking to your PC and not to another device on the Wi-Fi.
 */
data class PairLink(val host: String, val port: Int, val code: String, val fingerprint: String) {
    companion object {
        private val CODE = Regex("^[A-Za-z0-9_-]{8,100}$")
        private val FP = Regex("^[0-9a-f]{64}$")
        private val IPV4 = Regex("^(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})$")

        fun isHomeAddress(host: String): Boolean {
            val m = IPV4.matchEntire(host) ?: return false
            val b = m.groupValues.drop(1).map { it.toInt() }
            if (b.any { it > 255 }) return false
            return b[0] == 10 || (b[0] == 172 && b[1] in 16..31) || (b[0] == 192 && b[1] == 168) ||
                (b[0] == 169 && b[1] == 254)
        }

        /** The link's parts, or null when it is not a valid KOCHERLA pairing link. */
        fun parse(text: String): PairLink? {
            val uri = try { URI(text.trim()) } catch (e: Exception) { return null }
            if (uri.scheme != "kocherla" || uri.host != "pair") return null
            val q = (uri.rawQuery ?: return null).split("&").mapNotNull {
                val i = it.indexOf('=')
                if (i <= 0) null else it.substring(0, i) to URLDecoder.decode(it.substring(i + 1), "UTF-8")
            }.toMap()
            val host = q["h"] ?: return null
            val port = q["p"]?.toIntOrNull() ?: return null
            val code = q["c"] ?: return null
            val fp = q["f"]?.lowercase() ?: return null
            if (!isHomeAddress(host) || port !in 1024..65535 || !CODE.matches(code) || !FP.matches(fp)) return null
            return PairLink(host, port, code, fp)
        }
    }
}
