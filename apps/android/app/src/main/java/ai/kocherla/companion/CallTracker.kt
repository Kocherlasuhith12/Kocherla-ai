package ai.kocherla.companion

/**
 * Follows the calls on this phone and tells the PC once per change: it rings (and who it is, if the user
 * allowed "Say who is calling"), a call is on, it is over.
 *
 * With that permission Android sends two broadcasts for every change, in no fixed order, and only one of
 * them has the caller's number; the number is empty for a private caller. So a ring without a number
 * waits [WAIT_MS] for the other broadcast before the PC is told.
 *
 * Used on the main thread only. [later] runs something after so many milliseconds.
 */
class CallTracker(private val later: (Long, () -> Unit) -> Unit, private val tell: (Call) -> Unit) {
    /** [state]: "ringing", "active" or "idle". [number] and [hidden] (a private caller) only while it rings. */
    data class Call(val state: String, val number: String? = null, val hidden: Boolean = false)

    companion object {
        const val WAIT_MS = 800L
    }

    /** What the PC was told last. */
    var now = Call("idle")
        private set
    private var ring = 0 // counts the rings, so the timer of an earlier one does nothing
    private var waiting = false
    private var blank = false // a broadcast had an empty number: a private caller, unless the other one has it

    /** Android's PHONE_STATE broadcast. [hasNumber]: it has the number field, which may be empty. */
    fun on(state: String, hasNumber: Boolean, number: String?, canSee: Boolean) {
        when (state) {
            "RINGING" -> ringing(hasNumber, number?.trim().orEmpty(), canSee)
            "OFFHOOK" -> change("active")
            "IDLE" -> change("idle")
        }
    }

    /**
     * The connection to the PC (re)opened and Android reports [state] now. Changes that were missed (the
     * app was not running) are caught up; returns what to tell the PC.
     */
    fun sync(state: String): Call {
        if (now.state != state) {
            reset()
            now = Call(state)
        }
        return now
    }

    private fun reset() {
        ring++
        waiting = false
        blank = false
    }

    private fun say(c: Call) {
        now = c
        tell(c)
    }

    private fun change(state: String) {
        reset()
        if (now.state != state) say(Call(state))
    }

    private fun ringing(hasNumber: Boolean, number: String, canSee: Boolean) {
        if (now.state != "ringing" && !waiting) reset() // a new ring
        blank = blank || hasNumber && number.isEmpty()
        when {
            number.isNotEmpty() -> {
                waiting = false
                if (now != Call("ringing", number)) say(Call("ringing", number))
            }
            now.state == "ringing" || waiting -> Unit // the PC knows already, or will in a moment
            !canSee -> say(Call("ringing"))
            else -> {
                waiting = true
                val mine = ring
                later(WAIT_MS) {
                    if (waiting && ring == mine) {
                        waiting = false
                        say(Call("ringing", hidden = blank))
                    }
                }
            }
        }
    }
}
