package ai.kocherla.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class BrightTest {
    @Test
    fun endsOfTheSlider() {
        assertEquals(Bright.MIN, Bright.toSetting(0))
        assertEquals(Bright.MAX, Bright.toSetting(100))
        assertEquals(0, Bright.toPercent(Bright.MIN))
        assertEquals(100, Bright.toPercent(Bright.MAX))
    }

    @Test
    fun theMiddleIsALowSetting() {
        // AOSP's curve: the slider's middle is 1/12 of the linear range, not setting 128
        assertEquals(22, Bright.toSetting(50))
        assertTrue(Bright.toPercent(128) in 80..90)
    }

    @Test
    fun percentRoundTrips() {
        // below ~15 % the setting has only a few steps (1..4), so only the order is kept there
        for (p in 15..100) {
            val back = Bright.toPercent(Bright.toSetting(p))
            assertTrue("$p -> $back", kotlin.math.abs(back - p) <= 3)
        }
        for (p in 1..100) assertTrue("$p", Bright.toSetting(p) >= Bright.toSetting(p - 1))
    }

    @Test
    fun outOfRangeIsClamped() {
        assertEquals(Bright.MIN, Bright.toSetting(-5))
        assertEquals(Bright.MAX, Bright.toSetting(140))
        assertEquals(100, Bright.toPercent(999))
    }
}
