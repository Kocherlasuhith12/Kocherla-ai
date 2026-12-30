package ai.kocherla.companion

import org.junit.Test

/** The QR scanner (zxing-android-embedded) needs androidx.core at run time but does not declare it. */
class ScannerDepsTest {
    @Test
    fun scannerRuntimeClassesArePresent() {
        val loader = javaClass.classLoader
        for (name in listOf(
            "com.journeyapps.barcodescanner.CaptureManager",
            "androidx.core.content.ContextCompat",
            "androidx.core.app.ActivityCompat",
        )) {
            Class.forName(name, false, loader)
        }
    }
}
