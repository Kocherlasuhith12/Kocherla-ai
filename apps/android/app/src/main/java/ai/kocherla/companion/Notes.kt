package ai.kocherla.companion

/**
 * What is taken from a notification before it goes to the PC (NotifyService.kt). Plain functions without
 * Android classes, so they are covered by unit tests.
 */
object Notes {
    /** Stands where a one-time code was. The code itself never leaves the phone. */
    const val HIDDEN = "••••"
    private const val MAX_TEXT = 600

    private val CODE_WORDS = Regex(
        "\\b(?:otp|o\\.t\\.p|one[\\s-]?time|pass\\s?code|pass\\s?word|verification|verify|security code|login code|sign[\\s-]?in code|" +
            "access code|confirmation code|auth(?:entication|orisation|orization)? code|code|m?pin|cvv|2fa)\\b|" +
            "ఓటీపీ|ఓటిపి|కోడ్|పాస్‌?వర్డ్|ओटीपी|ओ\\.टी\\.पी|कोड|पासवर्ड|पिन",
        RegexOption.IGNORE_CASE,
    )

    /** 3 to 8 digits, also written "123 456", "123-456" or "G-123456"; not an amount and not part of a longer number. */
    private val CODE = Regex("(?<![\\w.,/:+₹\$-])(?:[A-Z]{1,3}-)?(?:\\d{3}[\\s-]\\d{3}|\\d{3,8})(?![\\w/:]|[.,]\\d|-\\d)")
    private val AMOUNT = Regex("(?:\\b(?:rs|inr|usd|eur)\\b\\.?|[₹\$€])\\s*[\\d,]+(?:\\.\\d+)?", RegexOption.IGNORE_CASE)
    private val LETTERS_CODE = Regex("(?<![\\w-])(?=[A-Z0-9]*\\d)(?=[A-Z0-9]*[A-Z])[A-Z0-9]{5,8}(?![\\w-])")

    /** One-time codes, PINs and the like are blanked out. Amounts of money stay. */
    fun hideCodes(text: String): String {
        if (!CODE_WORDS.containsMatchIn(text)) return text
        val kept = AMOUNT.findAll(text).map { it.range }.toList()
        val blank = { m: MatchResult -> if (kept.any { m.range.first in it }) m.value else HIDDEN }
        return LETTERS_CODE.replace(CODE.replace(text, blank), blank)
    }

    /** One line of plain text: no control or text-direction characters, single spaces, not too long. */
    fun clean(text: CharSequence?): String =
        (text ?: "").toString().replace(Regex("[\\p{Cc}\\u200B\\u200E\\u200F\\u202A-\\u202E\\u2060-\\u2069\\uFEFF]+"), " ")
            .replace(Regex("\\s+"), " ").trim().take(MAX_TEXT)

    private val COUNT = Regex("\\s*[(\\[]\\s*\\d+\\s+[^)\\]]*[)\\]]\\s*:?\\s*$")

    /** Are these two headings of one chat? "Ravi" and "Ravi (2 messages)" are; "Ravi" and "Amma" are not. */
    fun sameChat(a: String, b: String): Boolean {
        val (x, y) = listOf(a, b).map { COUNT.replace(it, "").trim() }
        return x.isNotEmpty() && x.equals(y, ignoreCase = true)
    }

    private const val MOST_ANSWER = 1000

    /** What may be sent as an answer: one line of ordinary text. */
    fun validAnswer(text: String): Boolean =
        text.isNotBlank() && text.length <= MOST_ANSWER && text.none { it.isISOControl() }

    /** One message in a chat notification; [from] is null for what the user wrote themselves. */
    data class Message(val from: String?, val text: String, val at: Long)

    /** The messages after [since], oldest first; in a group each one begins with who wrote it. */
    fun messageLines(all: List<Message>, since: Long, group: Boolean, most: Int = 5): List<String> =
        all.filter { it.at > since && it.from != null && it.text.isNotBlank() }.sortedBy { it.at }.takeLast(most)
            .map { if (group && it.from!!.isNotBlank()) "${it.from}: ${it.text}" else it.text }
}

/** Remembers what was already sent, so an app that posts the same notification again is not read twice. */
class Told(private val most: Int = 200) {
    private val said = object : LinkedHashMap<String, Int>() {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Int>?) = size > most
    }
    private val times = object : LinkedHashMap<String, Long>() {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<String, Long>?) = size > most
    }

    /** True the first time this text comes under this notification's key. */
    @Synchronized
    fun isNew(key: String, text: String): Boolean = said.put(key, text.hashCode()) != text.hashCode()

    /** The newest message of this chat that was sent, or [otherwise]. */
    @Synchronized
    fun lastTime(key: String, otherwise: Long): Long = times[key] ?: otherwise

    @Synchronized
    fun sent(key: String, upTo: Long) {
        times[key] = maxOf(upTo, times[key] ?: 0)
    }
}
