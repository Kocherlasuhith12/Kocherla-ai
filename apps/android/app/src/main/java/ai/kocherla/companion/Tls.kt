package ai.kocherla.companion

import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.ByteArrayInputStream
import java.security.KeyStore
import java.security.MessageDigest
import java.security.cert.CertificateFactory
import java.security.cert.X509Certificate
import java.util.concurrent.TimeUnit
import javax.net.ssl.SSLContext
import javax.net.ssl.TrustManagerFactory
import javax.net.ssl.X509TrustManager

/**
 * Encrypted connections to the paired PC only.
 *
 * The PC makes its own small certificate authority (backend/lan/certs.py). The app trusts that one
 * certificate and nothing else, so neither another device on the Wi-Fi nor a certificate a public
 * authority issued can stand in for the PC.
 */
object Tls {
    fun sha256(b: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(b).joinToString("") { "%02x".format(it) }

    /** A client that trusts only the PC's certificate, with keep-alive pings for the WebSocket. */
    fun pinnedClient(caDer: ByteArray): OkHttpClient {
        val ca = CertificateFactory.getInstance("X.509")
            .generateCertificate(ByteArrayInputStream(caDer)) as X509Certificate
        val ks = KeyStore.getInstance(KeyStore.getDefaultType()).apply {
            load(null, null)
            setCertificateEntry("kocherla-home-ca", ca)
        }
        val tmf = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm()).apply { init(ks) }
        val tm = tmf.trustManagers.first { it is X509TrustManager } as X509TrustManager
        val ssl = SSLContext.getInstance("TLS").apply { init(null, arrayOf(tm), null) }
        return OkHttpClient.Builder()
            .sslSocketFactory(ssl.socketFactory, tm)
            .connectTimeout(8, TimeUnit.SECONDS)
            .readTimeout(0, TimeUnit.SECONDS)
            .pingInterval(20, TimeUnit.SECONDS)
            .retryOnConnectionFailure(false)
            .build()
    }

    /**
     * Download the PC's certificate during pairing and check it against the fingerprint in the QR
     * code. This one request cannot verify the server yet (that is what it fetches), so it sends
     * nothing secret; a certificate whose fingerprint differs is refused.
     */
    fun fetchCa(link: PairLink): ByteArray {
        val trustAny = object : X509TrustManager {
            override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) {}
            override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {}
            override fun getAcceptedIssuers(): Array<X509Certificate> = arrayOf()
        }
        val ssl = SSLContext.getInstance("TLS").apply { init(null, arrayOf(trustAny), null) }
        val client = OkHttpClient.Builder()
            .sslSocketFactory(ssl.socketFactory, trustAny)
            .hostnameVerifier { _, _ -> true }
            .connectTimeout(8, TimeUnit.SECONDS)
            .build()
        val req = Request.Builder().url("https://${link.host}:${link.port}/lan/ca.cer").build()
        client.newCall(req).execute().use { r ->
            if (!r.isSuccessful) throw IllegalStateException("The PC did not send its certificate (HTTP ${r.code}).")
            val der = r.body?.bytes() ?: throw IllegalStateException("Empty certificate.")
            if (der.size > 8192) throw IllegalStateException("Certificate too large.")
            if (sha256(der) != link.fingerprint) {
                throw SecurityException("This is not your PC: its certificate does not match the QR code.")
            }
            return der
        }
    }
}
