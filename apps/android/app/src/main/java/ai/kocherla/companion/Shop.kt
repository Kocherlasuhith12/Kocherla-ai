package ai.kocherla.companion

import java.net.URLEncoder

/**
 * The food and grocery apps KOCHERLA can open on a search ("order biryani on Swiggy"). The PC sends
 * only the store's name and the words; the link is built here, from this fixed list, so the PC can
 * never make the phone open a link of its own. Nothing is added to a cart, ordered or paid: the
 * user does that in the store's app, and its checkout opens the UPI app (PhonePe or another), where
 * the user's fingerprint or UPI PIN approves the payment.
 */
object Shop {
    /**
     * [search] is the store's public search page ("{q}" = the words); null when it has none (Zomato).
     * [appLink] is a page inside the app to open when the app does not take the search link: Swiggy's
     * app opens its Instamart tab for "/instamart", but has no link for an Instamart search
     * (checked on a phone with Swiggy's app, 2026-12-31).
     */
    class Store(val pkg: String, val search: String?, val web: String, val appLink: String? = null)

    val STORES = mapOf(
        "swiggy" to Store("in.swiggy.android", "https://www.swiggy.com/search?query={q}", "https://www.swiggy.com/"),
        "instamart" to Store("in.swiggy.android", "https://www.swiggy.com/instamart/search?custom_back=true&query={q}",
            "https://www.swiggy.com/instamart", appLink = "https://www.swiggy.com/instamart"),
        "zomato" to Store("com.application.zomato", null, "https://www.zomato.com/"),
        "blinkit" to Store("com.grofers.customerapp", "https://blinkit.com/s/?q={q}", "https://blinkit.com/"),
        // Zepto's app opens www.zeptonow.com links itself, on its search (checked on a phone, 2026-12-31)
        "zepto" to Store("com.zeptoconsumerapp", "https://www.zeptonow.com/search?query={q}",
            "https://www.zeptonow.com/"),
    )

    private val CONTROL = Regex("[\\x00-\\x1f\\x7f]")

    /** Empty, or 1 to 80 characters with no control characters, as checked on the PC. */
    fun validQuery(q: String) = q.isEmpty() || (q.length <= 80 && q.isNotBlank() && !CONTROL.containsMatchIn(q))

    /** The search page for the words, or null: no words, or a store without a search link. */
    fun searchUrl(s: Store, query: String): String? {
        val q = query.trim()
        if (q.isEmpty() || s.search == null) return null
        return s.search.replace("{q}", URLEncoder.encode(q, "UTF-8"))
    }
}
