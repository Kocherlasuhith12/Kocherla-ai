package ai.kocherla.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ShopTest {
    @Test
    fun searchLinksAreBuiltFromTheFixedList() {
        assertEquals("https://www.swiggy.com/search?query=chicken+biryani",
            Shop.searchUrl(Shop.STORES.getValue("swiggy"), " chicken biryani "))
        assertEquals("https://blinkit.com/s/?q=milk", Shop.searchUrl(Shop.STORES.getValue("blinkit"), "milk"))
        assertEquals("https://www.zeptonow.com/search?query=brown+bread",
            Shop.searchUrl(Shop.STORES.getValue("zepto"), "brown bread"))
        assertEquals("https://www.swiggy.com/instamart/search?custom_back=true&query=eggs",
            Shop.searchUrl(Shop.STORES.getValue("instamart"), "eggs"))
    }

    @Test
    fun theWordsCannotChangeTheLink() {
        val url = Shop.searchUrl(Shop.STORES.getValue("swiggy"), "x&query=y#/../evil?z=1")!!
        assertTrue(url.startsWith("https://www.swiggy.com/search?query="))
        assertFalse(url.substringAfter("query=").contains(Regex("[&#/?=]")))
        // Telugu and Hindi words are sent as UTF-8
        assertEquals("https://www.swiggy.com/search?query=%E0%B0%AA%E0%B0%BE%E0%B0%B2%E0%B1%81",
            Shop.searchUrl(Shop.STORES.getValue("swiggy"), "పాలు"))
    }

    @Test
    fun noLinkWithoutWordsOrForZomato() {
        assertNull(Shop.searchUrl(Shop.STORES.getValue("swiggy"), "  "))
        assertNull(Shop.searchUrl(Shop.STORES.getValue("zomato"), "pizza"))
    }

    @Test
    fun instamartOpensItsTabWhenTheAppTakesNoSearchLink() {
        assertEquals("https://www.swiggy.com/instamart", Shop.STORES.getValue("instamart").appLink)
        assertNull(Shop.STORES.getValue("swiggy").appLink)
        for (s in Shop.STORES.values) {
            assertTrue(s.web.startsWith("https://") && (s.appLink?.startsWith("https://") ?: true))
        }
    }

    @Test
    fun wordsAreChecked() {
        assertTrue(Shop.validQuery(""))
        assertTrue(Shop.validQuery("chicken biryani"))
        assertFalse(Shop.validQuery("   "))
        assertFalse(Shop.validQuery("milk\nbread"))
        assertFalse(Shop.validQuery("x".repeat(81)))
    }
}
