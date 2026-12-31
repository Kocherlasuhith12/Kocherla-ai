package ai.kocherla.companion

import java.time.ZonedDateTime
import kotlin.math.abs

/** Checking an alarm that was asked of the phone's clock app: Android tells apps only when the next alarm rings. */
object ClockApp {
    /** The next time the clock shows [hour]:[minute]. */
    fun next(now: ZonedDateTime, hour: Int, minute: Int): ZonedDateTime {
        val t = now.withHour(hour).withMinute(minute).withSecond(0).withNano(0)
        return if (t.isAfter(now)) t else t.plusDays(1)
    }

    /**
     * "set": the phone's next alarm is at this time. "set_unseen": an earlier alarm comes first, so
     * Android does not show whether this one was saved. "not_seen": there is no alarm at this time.
     */
    fun check(nextAlarm: Long?, due: Long): String = when {
        nextAlarm == null -> "not_seen"
        abs(nextAlarm - due) < 60_000 -> "set"
        nextAlarm < due -> "set_unseen"
        else -> "not_seen"
    }
}
