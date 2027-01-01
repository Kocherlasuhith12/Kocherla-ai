plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "ai.kocherla.companion"
    compileSdk = 35
    buildToolsVersion = "35.0.0"

    defaultConfig {
        applicationId = "ai.kocherla.companion"
        minSdk = 26
        targetSdk = 35
        versionCode = 10
        versionName = "0.8.0"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        buildConfig = true
    }
}

dependencies {
    // Apache-2.0: WebSocket + TLS client, and QR code scanning (ZXing) for pairing.
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.journeyapps:zxing-android-embedded:4.3.0")
    // zxing-android-embedded calls ContextCompat/ActivityCompat (camera permission) but does not declare
    // androidx.core, so without it the scanner crashes the moment it opens. Apache-2.0.
    implementation("androidx.core:core:1.13.1")
    testImplementation("junit:junit:4.13.2")
}
