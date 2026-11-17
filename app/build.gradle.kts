import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

// Membaca file local.properties
val localProperties = Properties()
val localPropertiesFile = rootProject.file("local.properties")
if (localPropertiesFile.exists()) {
    localProperties.load(localPropertiesFile.inputStream())
}

android {
    namespace = "com.iqbal.skripsi_iqbal"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.iqbal.skripsi_iqbal"
        minSdk = 24
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        // Ambil data dari local.properties
        val aesKey = localProperties.getProperty("AES_SECRET_KEY") ?: "1234567890123456"
        val topic = localProperties.getProperty("MQTT_TOPIC") ?: "skripsi/iqbal/command"
        val mapsKey = localProperties.getProperty("MAPS_API_KEY") ?: "YOUR_API_KEY_HERE"

        // Injeksi ke kode Kotlin via BuildConfig
        buildConfigField("String", "AES_SECRET_KEY", "\"$aesKey\"")
        buildConfigField("String", "MQTT_TOPIC", "\"$topic\"")
        
        // Injeksi ke AndroidManifest.xml
        manifestPlaceholders["MAPS_API_KEY"] = mapsKey
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    buildFeatures {
        viewBinding = true
        buildConfig = true // Wajib aktif agar data bisa terbaca di kode
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.appcompat)
    implementation(libs.material)
    implementation(libs.androidx.cardview)
    implementation(libs.play.services.maps)
    implementation(libs.paho.mqtt)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
}
