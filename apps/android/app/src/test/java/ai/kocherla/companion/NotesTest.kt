package ai.kocherla.companion

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NotesTest {
    private val h = Notes.HIDDEN

    @Test fun codesAreBlankedOut() {
        for ((text, want) in listOf(
            "Your OTP is 482913. Do not share it." to "Your OTP is $h. Do not share it.",
            "482913 is your WhatsApp code" to "$h is your WhatsApp code",
            "G-482913 is your Google verification code." to "$h is your Google verification code.",
            "Your code is 482-913" to "Your code is $h",
            "Use 48 29 as" to "Use 48 29 as",
            "OTP 7741 for Rs 2,500 at Sample Store" to "OTP $h for Rs 2,500 at Sample Store",
            "OTP 7741 for ₹2500.00 at Sample Store" to "OTP $h for ₹2500.00 at Sample Store",
            "Sign-in code: AB12CD" to "Sign-in code: $h",
            "మీ ఓటీపీ 482913" to "మీ ఓటీపీ $h",
            "आपका ओटीपी 482913 है" to "आपका ओटीपी $h है",
            "Sample Bank\nOTP\n482913" to "Sample Bank\nOTP\n$h",
        )) assertEquals(want, Notes.hideCodes(text))
    }

    @Test fun ordinaryNumbersStay() {
        for (t in listOf("Meet me at 1800 near gate 245", "Rs 2500 was paid to Sample Store", "Your parcel 482913 is out for delivery",
            "New message", "")) assertEquals(t, Notes.hideCodes(t))
    }

    @Test fun textIsOneCleanLine() {
        assertEquals("Hello there", Notes.clean(" Hello\n\t there\u200e "))
        assertEquals("", Notes.clean(null))
        assertEquals(600, Notes.clean("x".repeat(5000)).length)
    }

    @Test fun onlyNewMessagesFromOthers() {
        val all = listOf(Notes.Message("Ravi", "first", 10), Notes.Message(null, "my own answer", 20),
            Notes.Message("Ravi", "second", 30), Notes.Message("Amma", "third", 25))
        assertEquals(listOf("first", "third", "second"), Notes.messageLines(all, 0, group = false))
        assertEquals(listOf("Amma: third", "Ravi: second"), Notes.messageLines(all, 10, group = true))
        assertEquals(listOf("second"), Notes.messageLines(all, 25, group = false))
        assertEquals(emptyList<String>(), Notes.messageLines(all, 30, group = false))
        assertEquals(2, Notes.messageLines(all, 0, group = false, most = 2).size)
    }

    @Test fun anAnswerGoesToTheSameChatOnly() {
        for ((a, b) in listOf("Ravi" to "Ravi", "Ravi (2 messages)" to "Ravi", "Ravi" to "ravi (5 new messages):", "Family [3 messages]" to "Family",
            "Ravi (2)" to "Ravi (2)")) assertTrue("$a / $b", Notes.sameChat(a, b))
        for ((a, b) in listOf("Ravi" to "Amma", "Ravi" to "Ravi Kumar", "Ravi (2)" to "Ravi", "" to "", "Ravi" to "")) assertFalse("$a / $b", Notes.sameChat(a, b))
    }

    @Test fun anAnswerIsOneLineOfText() {
        for (t in listOf("Yes, I'm on my way.", "సరే", "👍", "x".repeat(1000))) assertTrue(Notes.validAnswer(t))
        for (t in listOf("", "  ", "a\nb", "a\u0000", "x".repeat(1001))) assertFalse(Notes.validAnswer(t))
    }

    @Test fun theSameNotificationIsToldOnce() {
        val t = Told(most = 3)
        assertTrue(t.isNew("a", "x"))
        assertFalse(t.isNew("a", "x"))
        assertTrue(t.isNew("a", "y"))
        assertEquals(5L, t.lastTime("c", 5))
        t.sent("c", 9)
        t.sent("c", 7)
        assertEquals(9L, t.lastTime("c", 5))
        for (i in 1..5) t.isNew("k$i", "x")
        assertTrue(t.isNew("a", "y")) // long ago: forgotten, so the list does not grow for ever
    }
}
