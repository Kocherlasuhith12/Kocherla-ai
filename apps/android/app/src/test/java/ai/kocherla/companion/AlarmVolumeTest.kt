package ai.kocherla.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** "Where's my phone?" turns the alarm volume up. The user's own alarm must be as loud as before afterwards. */
class AlarmVolumeTest {
    private var volume = 4
    private var muted = false
    private var kept: Int? = null
    private fun alarm() = AlarmVolume(max = 15, now = { if (muted) 0 else volume }, muted = { muted }, set = { volume = it },
        saved = { kept }, save = { kept = it })

    @Test
    fun itIsPutBackAfterTheRinging() {
        alarm().full()
        assertEquals(15, volume)
        alarm().back()
        assertEquals(4, volume)
        assertNull(kept)
    }

    @Test
    fun askedTwiceItStillKnowsTheFirstVolume() {
        alarm().full()
        alarm().full()
        alarm().back()
        assertEquals(4, volume)
    }

    @Test
    fun itIsPutBackWhenTheAppWasEndedMeanwhile() {
        alarm().full() // then Android ends the app; at its next start:
        alarm().back()
        assertEquals(4, volume)
        alarm().back() // nothing is left to put back
        assertEquals(4, volume)
    }

    @Test
    fun aMutedAlarmIsNeverRememberedAsSilent() {
        muted = true // Do Not Disturb, "total silence": Android reports 0
        alarm().full()
        assertNull(kept)
        muted = false
        alarm().back()
        assertEquals(4, volume)
    }

    @Test
    fun anAlarmThatTheUserTurnedDownStaysDown() {
        volume = 0
        alarm().full()
        assertEquals(15, volume)
        alarm().back()
        assertEquals(0, volume)
    }
}
