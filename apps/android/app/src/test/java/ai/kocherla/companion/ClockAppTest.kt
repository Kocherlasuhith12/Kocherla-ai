package ai.kocherla.companion

import java.time.ZoneId
import java.time.ZonedDateTime
import org.junit.Assert.assertEquals
import org.junit.Test

class ClockAppTest {
    private val now = ZonedDateTime.of(2026, 12, 31, 15, 0, 20, 0, ZoneId.of("Asia/Kolkata"))

    @Test
    fun theNextTimeTheClockShowsIt() {
        assertEquals("2026-12-31T15:01", ClockApp.next(now, 15, 1).toLocalDateTime().toString())
        assertEquals("2027-01-01T15:00", ClockApp.next(now, 15, 0).toLocalDateTime().toString())
        assertEquals("2027-01-01T06:30", ClockApp.next(now, 6, 30).toLocalDateTime().toString())
        assertEquals("2026-12-31T23:59", ClockApp.next(now, 23, 59).toLocalDateTime().toString())
    }

    @Test
    fun onlyAnAlarmAtThatTimeCountsAsSet() {
        val due = ClockApp.next(now, 6, 30).toInstant().toEpochMilli()
        assertEquals("set", ClockApp.check(due, due))
        assertEquals("set", ClockApp.check(due + 20_000, due))
        assertEquals("set_unseen", ClockApp.check(due - 3_600_000, due)) // an earlier alarm hides it
        assertEquals("not_seen", ClockApp.check(due + 3_600_000, due))
        assertEquals("not_seen", ClockApp.check(null, due))
    }
}
