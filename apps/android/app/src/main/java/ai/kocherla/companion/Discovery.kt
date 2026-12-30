package ai.kocherla.companion

import okhttp3.OkHttpClient
import okhttp3.Request
import java.net.Inet4Address
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.Socket
import java.util.concurrent.ExecutorCompletionService
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/**
 * Finds the paired PC again after its address changed (a phone hotspot or router gave it a new one).
 *
 * Looks only on the phone's Wi-Fi and hotspot networks (never mobile data), on home-network
 * addresses, at the PC's port. A device counts as the PC only when it completes an encrypted
 * connection with the PC's own pinned certificate and answers as KOCHERLA, so another device on
 * the network cannot take its place.
 */
object Discovery {
    // Wi-Fi (wlan0), Samsung's hotspot (swlan0), other hotspot names, and cable / USB networks.
    private val LOCAL_IFACE = Regex("^(wlan|swlan|ap|softap|wifi|wigig|eth|rndis|usb)\\d*$", RegexOption.IGNORE_CASE)

    /** Addresses to try: every other address in the /24 of each local network the phone is on. */
    fun candidates(): List<String> {
        val out = LinkedHashSet<String>()
        val ifaces = runCatching { NetworkInterface.getNetworkInterfaces()?.toList() }.getOrNull() ?: return emptyList()
        for (ni in ifaces) {
            if (!runCatching { ni.isUp && !ni.isLoopback }.getOrDefault(false)) continue
            if (!LOCAL_IFACE.matches(ni.name)) continue
            for (a in ni.inetAddresses.toList().filterIsInstance<Inet4Address>()) {
                val ip = a.hostAddress ?: continue
                if (!PairLink.isHomeAddress(ip)) continue
                out.addAll(subnetHosts(ip))
            }
        }
        return out.toList()
    }

    fun subnetHosts(own: String): List<String> {
        val p = own.split(".")
        if (p.size != 4) return emptyList()
        val base = "${p[0]}.${p[1]}.${p[2]}."
        return (1..254).map { base + it }.filter { it != own }
    }

    private fun portOpen(host: String, port: Int): Boolean = runCatching {
        Socket().use { it.connect(InetSocketAddress(host, port), 400); true }
    }.getOrDefault(false)

    private fun isThePc(client: OkHttpClient, host: String, port: Int): Boolean = runCatching {
        val c = client.newBuilder().connectTimeout(3, TimeUnit.SECONDS).readTimeout(3, TimeUnit.SECONDS).build()
        c.newCall(Request.Builder().url("https://$host:$port/health").build()).execute().use { r ->
            r.isSuccessful && (r.body?.string() ?: "").contains("KOCHERLA")
        }
    }.getOrDefault(false)

    /** The PC's new address, or null. Takes a few seconds; call it off the main thread. */
    fun find(client: OkHttpClient, port: Int, skip: String? = null): String? {
        val hosts = candidates().filter { it != skip }
        if (hosts.isEmpty()) return null
        val pool = Executors.newFixedThreadPool(32)
        try {
            val cs = ExecutorCompletionService<String?>(pool)
            for (h in hosts) cs.submit { if (portOpen(h, port) && isThePc(client, h, port)) h else null }
            repeat(hosts.size) {
                val f = cs.poll(15, TimeUnit.SECONDS) ?: return null
                f.get()?.let { return it }
            }
            return null
        } finally {
            pool.shutdownNow()
        }
    }
}
