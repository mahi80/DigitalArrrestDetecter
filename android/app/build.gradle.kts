plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.dadetector.guard"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.dadetector.guard"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a", "x86_64") }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    sourceSets["main"].apply {
        // UniFFI Kotlin bindings are generated into the repo (scripts/build_bindings.sh)
        java.srcDir("../../bindings/kotlin")
        // libdad_core.so per ABI, produced by scripts/build_android.sh (cargo-ndk)
        jniLibs.srcDir("src/main/jniLibs")
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }

    packaging { jniLibs { useLegacyPackaging = false } }
}

dependencies {
    // Only runtime dependency: JNA, used by the UniFFI bindings to call the Rust core.
    // No AndroidX / Compose / coroutines - keeps the APK and RAM footprint small.
    implementation("net.java.dev.jna:jna:5.17.0@aar")
}
