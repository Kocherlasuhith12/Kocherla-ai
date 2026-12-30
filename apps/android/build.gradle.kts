plugins {
    id("com.android.application") version "8.7.3" apply false
    id("org.jetbrains.kotlin.android") version "2.0.21" apply false
}

// Build output outside the OneDrive-synced project folder (like the desktop app's Tauri build).
val outRoot = System.getenv("LOCALAPPDATA")?.let { file("$it/KocherlaAI/build/android") }
if (outRoot != null) {
    allprojects {
        layout.buildDirectory.set(File(outRoot, name))
    }
}
