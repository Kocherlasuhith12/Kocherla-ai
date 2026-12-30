package ai.kocherla.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class DiscoveryTest {
    @Test
    fun searchesTheWholeSubnetExceptItself() {
        val hosts = Discovery.subnetHosts("10.124.109.35")
        assertEquals(253, hosts.size)
        assertTrue("10.124.109.198" in hosts)
        assertFalse("10.124.109.35" in hosts)
        assertFalse("10.124.109.0" in hosts || "10.124.109.255" in hosts)
    }
}
