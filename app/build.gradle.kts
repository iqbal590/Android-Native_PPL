import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

// Membaca local.properties untuk keamanan API Key & Secret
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

        // Ambil data dari local.properties (tanpa menyimpan secret di Git)
        val aesKey = localProperties.getProperty("AES_SECRET_KEY") ?: "IqbalSkripsi128!"
        val hmacKey = localProperties.getProperty("HMAC_SECRET_KEY") ?: "IqbalHmacSecret256!"
        val mqttBroker = localProperties.getProperty("MQTT_BROKER_URL") ?: "tcp://broker.hivemq.com:1883"
        val topicCmd = localProperties.getProperty("MQTT_TOPIC") ?: "skripsi/iqbal/command"
        val topicStatus = localProperties.getProperty("MQTT_TOPIC_STATUS") ?: "vehicle/telemetry/status"
        val backendUrl = localProperties.getProperty("BACKEND_BASE_URL") ?: "https://your-backend-domain.example.com/"
        val deviceId = localProperties.getProperty("VEHICLE_DEVICE_ID") ?: "esp32-motor-01"
        val mapsKey = localProperties.getProperty("MAPS_API_KEY") ?: "YOUR_API_KEY_HERE"

        // Injeksi ke kode Kotlin via BuildConfig
        buildConfigField("String", "AES_SECRET_KEY", "\"$aesKey\"")
        buildConfigField("String", "HMAC_SECRET_KEY", "\"$hmacKey\"")
        buildConfigField("String", "MQTT_BROKER_URL", "\"$mqttBroker\"")
        buildConfigField("String", "MQTT_TOPIC", "\"$topicCmd\"")
        buildConfigField("String", "MQTT_TOPIC_STATUS", "\"$topicStatus\"")
        buildConfigField("String", "BACKEND_BASE_URL", "\"$backendUrl\"")
        buildConfigField("String", "VEHICLE_DEVICE_ID", "\"$deviceId\"")
        
        // Injeksi ke AndroidManifest.xml
        manifestPlaceholders["MAPS_API_KEY"] = mapsKey
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    buildFeatures {
        compose = true
        viewBinding = true
        buildConfig = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.appcompat)
    implementation(libs.material)
    implementation(libs.androidx.cardview)
    
    // osmdroid (OpenStreetMap) - Alternatif Google Maps
    implementation("org.osmdroid:osmdroid-android:6.1.18")

    implementation(libs.paho.mqtt)

    // Retrofit untuk API Eksternal
    implementation("com.squareup.retrofit2:retrofit:2.9.0")
    implementation("com.squareup.retrofit2:converter-gson:2.9.0")

    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    debugImplementation(libs.androidx.compose.ui.tooling)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
}
