package ai.kocherla.companion

import org.junit.Assert.assertEquals
import org.junit.Test

/** What the PC is told about a call, from the broadcasts Android sends (two per change, in either order). */
class CallTrackerTest {
    private val told = mutableListOf<CallTracker.Call>()
    private val timers = mutableListOf<() -> Unit>()
    private val t = CallTracker({ ms, what -> assertEquals(CallTracker.WAIT_MS, ms); timers.add(what) }) { told.add(it) }
    private val number = "+919876543210"

    private fun later() { timers.toList().also { timers.clear() }.forEach { it() } }
    private fun plain(state: String, canSee: Boolean = true) = t.on(state, false, null, canSee)
    private fun numbered(state: String, n: String? = number) = t.on(state, true, n, true)
    private fun ringing(n: String? = null, hidden: Boolean = false) = CallTracker.Call("ringing", n, hidden)
    private val active = CallTracker.Call("active")
    private val idle = CallTracker.Call("idle")

    @Test
    fun theNumberIsToldOnceInEitherOrder() {
        plain("RINGING"); assertEquals(emptyList<CallTracker.Call>(), told)
        numbered("RINGING"); later()
        assertEquals(listOf(ringing(number)), told)
        plain("IDLE"); numbered("IDLE")
        numbered("RINGING"); plain("RINGING"); later()
        assertEquals(listOf(ringing(number), idle, ringing(number)), told)
    }

    @Test
    fun answeredAndOverAreToldOnce() {
        numbered("RINGING"); plain("RINGING")
        plain("OFFHOOK"); numbered("OFFHOOK")
        plain("IDLE"); numbered("IDLE"); later()
        assertEquals(listOf(ringing(number), active, idle), told)
    }

    @Test
    fun aPrivateCaller() {
        plain("RINGING"); numbered("RINGING", "")
        assertEquals(emptyList<CallTracker.Call>(), told)
        later()
        assertEquals(listOf(ringing(hidden = true)), told)
    }

    @Test
    fun anEmptyNumberInTheFirstBroadcastIsNotTakenForAPrivateCaller() {
        // Android's documentation says both "no number field" and "blank" for the broadcast without the number
        numbered("RINGING", ""); numbered("RINGING"); later()
        assertEquals(listOf(ringing(number)), told)
    }

    @Test
    fun withoutThePermissionItRingsAtOnceWithoutANumber() {
        plain("RINGING", canSee = false); later()
        assertEquals(listOf(ringing()), told)
    }

    @Test
    fun aNumberThatComesLateIsAnUpdate() {
        plain("RINGING"); later()
        numbered("RINGING"); numbered("RINGING")
        assertEquals(listOf(ringing(), ringing(number)), told)
    }

    @Test
    fun theTimerOfAnEarlierRingDoesNothing() {
        plain("RINGING"); plain("IDLE") // the caller gave up at once: the PC never heard of it
        plain("RINGING")
        val (first, second) = timers.toList()
        first()
        assertEquals(emptyList<CallTracker.Call>(), told)
        second()
        assertEquals(listOf(ringing()), told)
    }

    @Test
    fun aSecondCallDuringACall() {
        plain("OFFHOOK"); numbered("RINGING"); plain("OFFHOOK"); plain("IDLE")
        assertEquals(listOf(active, ringing(number), active, idle), told)
    }

    @Test
    fun whatWasMissedIsCaughtUpWhenThePcConnects() {
        assertEquals(idle, t.sync("idle"))
        assertEquals(ringing(), t.sync("ringing")) // the app started while the phone was ringing
        plain("IDLE"); assertEquals(listOf(idle), told) // so the end of the ringing is told
        numbered("RINGING")
        assertEquals(ringing(number), t.sync("ringing"))
        assertEquals(active, t.sync("active"))
        // the PC connects while the number is awaited: told now, and the number when it comes
        t.sync("idle"); told.clear(); timers.clear()
        plain("RINGING"); assertEquals(ringing(), t.sync("ringing"))
        later(); assertEquals(emptyList<CallTracker.Call>(), told)
        numbered("RINGING"); assertEquals(listOf(ringing(number)), told)
    }

    @Test
    fun anUnknownStateIsIgnored() {
        plain("SOMETHING"); later()
        assertEquals(idle, t.now)
        assertEquals(emptyList<CallTracker.Call>(), told)
    }
}
