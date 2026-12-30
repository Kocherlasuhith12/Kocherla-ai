package ai.kocherla.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PairLinkTest {
    private val fp = "a".repeat(64)

    @Test
    fun parsesThePcsLink() {
        val l = PairLink.parse("kocherla://pair?h=192.168.1.20&p=8766&c=AbC_12-xyzQRSTUVwx&f=$fp")
        assertEquals(PairLink("192.168.1.20", 8766, "AbC_12-xyzQRSTUVwx", fp), l)
    }

    @Test
    fun onlyHomeNetworkAddresses() {
        assertNull(PairLink.parse("kocherla://pair?h=8.8.8.8&p=8766&c=AbC_12-xyzQRSTUVwx&f=$fp"))
        assertNull(PairLink.parse("kocherla://pair?h=example.com&p=8766&c=AbC_12-xyzQRSTUVwx&f=$fp"))
        assertNull(PairLink.parse("kocherla://pair?h=192.168.1.300&p=8766&c=AbC_12-xyzQRSTUVwx&f=$fp"))
        assertEquals("10.0.0.5", PairLink.parse("kocherla://pair?h=10.0.0.5&p=8766&c=AbC_12-xyzQRSTUVwx&f=$fp")?.host)
        assertEquals("172.20.1.1", PairLink.parse("kocherla://pair?h=172.20.1.1&p=8766&c=AbC_12-xyzQRSTUVwx&f=$fp")?.host)
        assertNull(PairLink.parse("kocherla://pair?h=172.32.1.1&p=8766&c=AbC_12-xyzQRSTUVwx&f=$fp"))
    }

    @Test
    fun needsTheFingerprintCodeAndAValidPort() {
        assertNull(PairLink.parse("kocherla://pair?h=192.168.1.20&p=8766&c=AbC_12-xyzQRSTUVwx"))
        assertNull(PairLink.parse("kocherla://pair?h=192.168.1.20&p=8766&c=AbC_12-xyzQRSTUVwx&f=abc"))
        assertNull(PairLink.parse("kocherla://pair?h=192.168.1.20&p=80&c=AbC_12-xyzQRSTUVwx&f=$fp"))
        assertNull(PairLink.parse("kocherla://pair?h=192.168.1.20&p=8766&c=bad code!&f=$fp"))
        assertNull(PairLink.parse("https://192.168.1.20:8766/lan/pair?code=x"))
        assertNull(PairLink.parse("kocherla://other?h=192.168.1.20&p=8766&c=AbC_12-xyzQRSTUVwx&f=$fp"))
    }
}
