package com.iqbal.skripsi_iqbal

import android.content.Context
import android.content.Intent
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.Uri
import android.os.Bundle
import android.text.InputType
import android.util.Log
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.widget.doOnTextChanged
import com.iqbal.skripsi_iqbal.databinding.ActivityMainBinding
import okhttp3.OkHttpClient
import org.eclipse.paho.client.mqttv3.IMqttDeliveryToken
import org.eclipse.paho.client.mqttv3.MqttCallbackExtended
import org.eclipse.paho.client.mqttv3.MqttClient
import org.eclipse.paho.client.mqttv3.MqttConnectOptions
import org.eclipse.paho.client.mqttv3.MqttMessage
import org.eclipse.paho.client.mqttv3.persist.MemoryPersistence
import org.json.JSONObject
import org.osmdroid.config.Configuration
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.overlay.Marker
import retrofit2.Call
import retrofit2.Callback
import retrofit2.Response
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private var mqttClient: MqttClient? = null
    private var nominatimApi: NominatimApi? = null
    private var backendApi: BackendApi? = null
    private var httpClient: OkHttpClient? = null
    private var vehicleMarker: Marker? = null
    private var connectivityManager: ConnectivityManager? = null
    private var networkCallback: ConnectivityManager.NetworkCallback? = null

    private var currentLat = -7.6469
    private var currentLon = 112.9075
    private var currentEngineState = "MATI"
    private var currentAlarmState = "AMAN"
    private var currentNetworkLabel = "OFFLINE"

    private val clientId = "Android_Iqbal_" + System.currentTimeMillis()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        Configuration.getInstance().apply {
            load(applicationContext, getSharedPreferences("osmdroid", MODE_PRIVATE))
            userAgentValue = packageName
        }

        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)
        window.statusBarColor = ContextCompat.getColor(this, android.R.color.black)

        if (savedInstanceState != null) {
            currentEngineState = savedInstanceState.getString(KEY_ENGINE_STATE, "MATI")
            currentAlarmState = savedInstanceState.getString(KEY_ALARM_STATE, "AMAN")
            binding.tvSensorMetrics.text = savedInstanceState.getString(
                KEY_SENSOR_METRICS,
                binding.tvSensorMetrics.text.toString()
            )
            binding.tvAiSummary.text = savedInstanceState.getString(
                KEY_AI_SUMMARY,
                binding.tvAiSummary.text.toString()
            )
            applyVehicleStatusUi(currentEngineState, currentAlarmState)
        }

        setupApis()
        setupMap()
        setupNetworkMonitor()
        setupMqtt()
        setupClickListeners()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putString(KEY_ENGINE_STATE, currentEngineState)
        outState.putString(KEY_ALARM_STATE, currentAlarmState)
        outState.putString(KEY_SENSOR_METRICS, binding.tvSensorMetrics.text.toString())
        outState.putString(KEY_AI_SUMMARY, binding.tvAiSummary.text.toString())
    }

    private fun getSavedBackendUrl(): String {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        return prefs.getString(PREF_BACKEND_URL, BuildConfig.BACKEND_BASE_URL)
            ?.takeIf { it.isNotBlank() }
            ?: BuildConfig.BACKEND_BASE_URL
    }

    private fun getSavedDeviceId(): String {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        return prefs.getString(PREF_DEVICE_ID, BuildConfig.VEHICLE_DEVICE_ID)
            ?.takeIf { it.isNotBlank() }
            ?: BuildConfig.VEHICLE_DEVICE_ID
    }

    private fun setupApis() {
        httpClient = OkHttpClient.Builder()
            .connectTimeout(10, TimeUnit.SECONDS)
            .readTimeout(12, TimeUnit.SECONDS)
            .writeTimeout(10, TimeUnit.SECONDS)
            .build()

        nominatimApi = Retrofit.Builder()
            .baseUrl("https://nominatim.openstreetmap.org/")
            .client(httpClient!!)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(NominatimApi::class.java)

        rebuildBackendApi(getSavedBackendUrl())
    }

    private fun rebuildBackendApi(rawUrl: String) {
        val clean = rawUrl.trim().let { if (it.endsWith("/")) it else "$it/" }
        backendApi = try {
            Retrofit.Builder()
                .baseUrl(clean)
                .client(httpClient!!)
                .addConverterFactory(GsonConverterFactory.create())
                .build()
                .create(BackendApi::class.java)
        } catch (e: Exception) {
            Log.e("BACKEND_URL", "Invalid backend URL: $clean", e)
            null
        }
    }

    private fun setupMap() {
        val motorPos = GeoPoint(currentLat, currentLon)
        binding.mapView.apply {
            setTileSource(TileSourceFactory.MAPNIK)
            setMultiTouchControls(true)
            controller.setZoom(15.0)
            controller.setCenter(motorPos)
        }

        vehicleMarker = Marker(binding.mapView).apply {
            position = motorPos
            setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM)
            title = "Lokasi Kendaraan"
        }
        binding.mapView.overlays.add(vehicleMarker)
        fetchAddress(currentLat, currentLon)
    }

    private fun updateMapLocation(lat: Double, lon: Double) {
        currentLat = lat
        currentLon = lon
        val pos = GeoPoint(lat, lon)
        vehicleMarker?.position = pos
        binding.mapView.controller.animateTo(pos)
        binding.mapView.invalidate()
        fetchAddress(lat, lon)
    }

    private fun setupClickListeners() {
        binding.etPinSecurity.doOnTextChanged { _, _, _, _ ->
            binding.etPinSecurity.error = null
        }
        binding.btnEngineKill.setOnClickListener { eksekusiPerintah("ENGINE_KILL") }
        binding.btnEngineStart.setOnClickListener { eksekusiPerintah("ENGINE_START") }
        binding.btnAnalyzeAi.setOnClickListener { requestAiAnomalyAnalysis() }
        binding.btnSyncStatus.setOnClickListener { syncDeviceStatusFromBackend() }
        binding.btnServerSettings.setOnClickListener { showServerSettingsDialog() }

        binding.btnOpenNavigation.setOnClickListener {
            val gmmIntentUri = Uri.parse("google.navigation:q=$currentLat,$currentLon")
            val mapIntent = Intent(Intent.ACTION_VIEW, gmmIntentUri)
            mapIntent.setPackage("com.google.android.apps.maps")
            if (mapIntent.resolveActivity(packageManager) != null) {
                startActivity(mapIntent)
            } else {
                startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("geo:$currentLat,$currentLon?q=$currentLat,$currentLon")))
            }
        }
    }

    private fun showServerSettingsDialog() {
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 24, 48, 12)
        }
        val etUrl = EditText(this).apply {
            hint = "https://xxx.trycloudflare.com/"
            inputType = InputType.TYPE_TEXT_VARIATION_URI
            setText(getSavedBackendUrl())
        }
        val etDevice = EditText(this).apply {
            hint = "Device ID (mis. esp32-motor-01)"
            setText(getSavedDeviceId())
        }
        container.addView(etUrl)
        container.addView(etDevice)

        AlertDialog.Builder(this)
            .setTitle("Pengaturan Server & Perangkat")
            .setMessage("Masukkan URL HTTPS publik (Cloudflare Tunnel / Render) agar berjalan di WiFi & Data Seluler tanpa rebuild APK.")
            .setView(container)
            .setPositiveButton("Simpan") { _, _ ->
                val newUrl = etUrl.text.toString().trim()
                val newDev = etDevice.text.toString().trim()
                if (!newUrl.startsWith("https://") && !newUrl.startsWith("http://")) {
                    Toast.makeText(this, "URL harus diawali https:// atau http://", Toast.LENGTH_LONG).show()
                    return@setPositiveButton
                }
                getSharedPreferences(PREFS_NAME, MODE_PRIVATE).edit()
                    .putString(PREF_BACKEND_URL, newUrl)
                    .putString(PREF_DEVICE_ID, newDev.ifEmpty { BuildConfig.VEHICLE_DEVICE_ID })
                    .apply()
                rebuildBackendApi(newUrl)
                Toast.makeText(this, "Server disimpan! Sinkronisasi...", Toast.LENGTH_SHORT).show()
                syncDeviceStatusFromBackend()
            }
            .setNegativeButton("Batal", null)
            .show()
    }

    /**
     * Memantau perpindahan jaringan antara WiFi dan Data Seluler (4G/5G)
     * agar koneksi MQTT & API otomatis pulih saat berpindah jaringan.
     */
    private fun setupNetworkMonitor() {
        connectivityManager = getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        updateTransportBadge()

        val request = NetworkRequest.Builder()
            .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .build()

        networkCallback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                runOnUiThread { updateTransportBadge() }
                if (mqttClient?.isConnected != true) {
                    setupMqtt()
                }
            }

            override fun onCapabilitiesChanged(network: Network, networkCapabilities: NetworkCapabilities) {
                runOnUiThread { updateTransportBadge() }
            }

            override fun onLost(network: Network) {
                runOnUiThread {
                    currentNetworkLabel = "OFFLINE"
                    binding.tvConnectionStatus.text = "🔴 OFFLINE"
                    binding.tvConnectionStatus.setTextColor(ContextCompat.getColor(this@MainActivity, android.R.color.holo_red_light))
                }
            }
        }
        connectivityManager?.registerNetworkCallback(request, networkCallback!!)
    }

    private fun updateTransportBadge() {
        val cm = connectivityManager ?: return
        val caps = cm.getNetworkCapabilities(cm.activeNetwork)
        currentNetworkLabel = when {
            caps == null -> "OFFLINE"
            caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "WiFi"
            caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "Seluler"
            else -> "Online"
        }
        val mqttReady = mqttClient?.isConnected == true
        if (currentNetworkLabel == "OFFLINE") {
            binding.tvConnectionStatus.text = "🔴 OFFLINE"
            binding.tvConnectionStatus.setTextColor(ContextCompat.getColor(this, android.R.color.holo_red_light))
        } else if (mqttReady) {
            binding.tvConnectionStatus.text = "🟢 ONLINE ($currentNetworkLabel)"
            binding.tvConnectionStatus.setTextColor(ContextCompat.getColor(this, android.R.color.holo_green_light))
        } else {
            binding.tvConnectionStatus.text = "🟡 CONNECT ($currentNetworkLabel)"
            binding.tvConnectionStatus.setTextColor(ContextCompat.getColor(this, android.R.color.holo_orange_light))
        }
    }

    private fun setupMqtt() {
        thread {
            try {
                if (mqttClient == null) {
                    mqttClient = MqttClient(BuildConfig.MQTT_BROKER_URL, clientId, MemoryPersistence())
                    mqttClient?.setCallback(object : MqttCallbackExtended {
                        override fun connectComplete(reconnect: Boolean, serverURI: String?) {
                            try {
                                mqttClient?.subscribe(BuildConfig.MQTT_TOPIC_STATUS, 1)
                            } catch (e: Exception) {
                                Log.e("MQTT_SUB", e.message ?: "Subscribe error")
                            }
                            runOnUiThread { updateTransportBadge() }
                        }

                        override fun connectionLost(cause: Throwable?) {
                            runOnUiThread { updateTransportBadge() }
                        }

                        override fun messageArrived(topic: String?, message: MqttMessage?) {
                            val raw = message?.toString() ?: return
                            handleIncomingTelemetryStatus(raw)
                        }

                        override fun deliveryComplete(token: IMqttDeliveryToken?) {}
                    })
                }
                if (mqttClient?.isConnected == true) return@thread

                val options = MqttConnectOptions().apply {
                    isCleanSession = true
                    isAutomaticReconnect = true
                    keepAliveInterval = 25
                    connectionTimeout = 10
                }
                mqttClient?.connect(options)
                mqttClient?.subscribe(BuildConfig.MQTT_TOPIC_STATUS, 1)
                runOnUiThread { updateTransportBadge() }
            } catch (e: Exception) {
                Log.e("MQTT_CONN", e.message ?: "Connection failed")
                runOnUiThread { updateTransportBadge() }
            }
        }
    }

    private fun handleIncomingTelemetryStatus(rawJson: String) {
        try {
            val json = JSONObject(rawJson)
            val engine = json.optString("engine_state", currentEngineState)
            val status = json.optString("status", "")
            val vibeRaw = json.optInt("vibration_raw", -1)
            val alarm = if (status == "VIBRATION_ALERT" || vibeRaw >= 1800) "GETARAN!" else "AMAN"

            runOnUiThread {
                applyVehicleStatusUi(engine, alarm)
                if (vibeRaw >= 0) {
                    binding.tvSensorMetrics.text = "Getaran SW-420: $vibeRaw | Status MQTT: $status"
                }
                if (status == "INVALID_HMAC" || status == "REPLAY_BLOCKED") {
                    Toast.makeText(this, "Keamanan Perangkat: $status", Toast.LENGTH_LONG).show()
                }
            }
        } catch (e: Exception) {
            Log.w("MQTT_PARSE", "Non-JSON status message: $rawJson")
        }
    }

    private fun eksekusiPerintah(command: String) {
        val pin = binding.etPinSecurity.text.toString().trim()
        if (pin.length < 4) {
            binding.etPinSecurity.error = "PIN minimal 4 digit!"
            return
        }
        binding.etPinSecurity.error = null
        val packet = CryptoEngineHelper.buildEncryptedCommand(
            pin = pin,
            command = command,
            aesKey = BuildConfig.AES_SECRET_KEY,
            hmacKey = BuildConfig.HMAC_SECRET_KEY
        )
        kirimMqtt(packet.toJson(), command)
    }

    private fun kirimMqtt(payload: String, command: String) {
        thread {
            try {
                if (mqttClient?.isConnected != true) {
                    runOnUiThread {
                        Toast.makeText(this, "MQTT belum terhubung ($currentNetworkLabel). Mencoba reconnect...", Toast.LENGTH_SHORT).show()
                    }
                    setupMqtt()
                    return@thread
                }
                val msg = MqttMessage(payload.toByteArray(Charsets.UTF_8)).apply { qos = 1 }
                mqttClient?.publish(BuildConfig.MQTT_TOPIC, msg)
                runOnUiThread {
                    val nextEngine = if (command == "ENGINE_KILL") "MATI" else "NYALA"
                    applyVehicleStatusUi(nextEngine, currentAlarmState)
                    Toast.makeText(this, "Perintah AES-CBC + HMAC terkirim ($currentNetworkLabel)!", Toast.LENGTH_SHORT).show()
                }
            } catch (e: Exception) {
                runOnUiThread {
                    Toast.makeText(this, "Gagal kirim MQTT: ${e.message}", Toast.LENGTH_SHORT).show()
                }
            }
        }
    }

    private fun applyVehicleStatusUi(engineState: String, alarmState: String) {
        currentEngineState = engineState
        currentAlarmState = alarmState

        binding.tvStatusMesin.text = engineState
        binding.tvStatusMesin.setTextColor(
            ContextCompat.getColor(
                this,
                if (engineState == "MATI") android.R.color.holo_red_dark else android.R.color.holo_green_dark
            )
        )

        binding.tvStatusSensor.text = alarmState
        binding.tvStatusSensor.setTextColor(
            ContextCompat.getColor(
                this,
                if (alarmState == "AMAN") android.R.color.holo_green_dark else android.R.color.holo_red_dark
            )
        )
    }

    private fun fetchAddress(lat: Double, lon: Double) {
        nominatimApi?.getAddress(lat = lat, lon = lon)?.enqueue(object : Callback<GeocodingResponse> {
            override fun onResponse(call: Call<GeocodingResponse>, response: Response<GeocodingResponse>) {
                if (response.isSuccessful) {
                    binding.tvAlamatLokasi.text = response.body()?.displayName ?: "Alamat tidak ditemukan"
                } else {
                    binding.tvAlamatLokasi.text = "Error API Alamat: ${response.code()}"
                }
            }

            override fun onFailure(call: Call<GeocodingResponse>, t: Throwable) {
                binding.tvAlamatLokasi.text = "Gagal memuat alamat (cek koneksi internet)"
                Log.e("API_ERROR", t.message ?: "Unknown error")
            }
        })
    }

    private fun syncDeviceStatusFromBackend() {
        val currentUrl = getSavedBackendUrl()
        if (currentUrl.contains("your-backend-domain.example.com")) {
            Toast.makeText(this, "URL Server belum diatur! Tekan ⚙️ SERVER di kanan atas.", Toast.LENGTH_LONG).show()
            return
        }
        val api = backendApi
        if (api == null) {
            Toast.makeText(this, "URL server belum valid. Buka ⚙️ Server", Toast.LENGTH_SHORT).show()
            return
        }
        api.getDeviceStatus(getSavedDeviceId()).enqueue(object : Callback<DeviceStatusResponse> {
            override fun onResponse(call: Call<DeviceStatusResponse>, response: Response<DeviceStatusResponse>) {
                if (!response.isSuccessful) {
                    Toast.makeText(this@MainActivity, "Sinkron gagal (HTTP ${response.code()})", Toast.LENGTH_SHORT).show()
                    return
                }
                val body = response.body() ?: return
                val latest = body.latestTelemetry
                if (latest != null) {
                    val alarm = if (latest.vibrationDetected) "GETARAN!" else "AMAN"
                    applyVehicleStatusUi(latest.engineState, alarm)
                    binding.tvSensorMetrics.text =
                        "Getaran SW-420: ${latest.vibrationRaw} | Baterai: ${latest.batteryMv} mV | Sinyal: ${latest.rssiDbm} dBm"
                    updateMapLocation(latest.latitude, latest.longitude)
                    Toast.makeText(this@MainActivity, "Status tersinkron (${body.deviceId})", Toast.LENGTH_SHORT).show()
                } else {
                    Toast.makeText(this@MainActivity, "Terhubung (${body.deviceId}), belum ada data sensor", Toast.LENGTH_SHORT).show()
                }
            }

            override fun onFailure(call: Call<DeviceStatusResponse>, t: Throwable) {
                Toast.makeText(this@MainActivity, "Backend tidak terjangkau: ${t.localizedMessage}", Toast.LENGTH_SHORT).show()
            }
        })
    }

    private fun requestAiAnomalyAnalysis() {
        val currentUrl = getSavedBackendUrl()
        if (currentUrl.contains("your-backend-domain.example.com")) {
            binding.tvAiSummary.text = "URL Server belum diatur. Tekan tombol ⚙️ SERVER di kanan atas untuk mengisi URL backend."
            Toast.makeText(this, "URL Server belum diatur! Tekan ⚙️ SERVER di kanan atas.", Toast.LENGTH_LONG).show()
            return
        }
        val api = backendApi
        if (api == null) {
            Toast.makeText(this, "URL server belum valid. Buka ⚙️ Server", Toast.LENGTH_SHORT).show()
            return
        }
        binding.tvAiSummary.text = "Menganalisis data sensor via server perantara..."
        api.analyzeSensor(AiAnalyzeRequestDto(deviceId = getSavedDeviceId()))
            .enqueue(object : Callback<AiAnalyzeResponseDto> {
                override fun onResponse(call: Call<AiAnalyzeResponseDto>, response: Response<AiAnalyzeResponseDto>) {
                    if (!response.isSuccessful) {
                        binding.tvAiSummary.text = "Analisis AI gagal (HTTP ${response.code()})."
                        return
                    }
                    val ai = response.body() ?: return
                    binding.tvAiSummary.text =
                        "[${ai.riskLevel} | ${(ai.confidence * 100).toInt()}%] ${ai.explanation} (Sumber: ${ai.aiProvider})"

                    if (ai.requiresHumanConfirmation) {
                        showHumanInTheLoopDialog(ai)
                    }
                }

                override fun onFailure(call: Call<AiAnalyzeResponseDto>, t: Throwable) {
                    binding.tvAiSummary.text = "Gagal menghubungi server AI: ${t.localizedMessage}"
                }
            })
    }

    private fun showHumanInTheLoopDialog(ai: AiAnalyzeResponseDto) {
        AlertDialog.Builder(this)
            .setTitle("Konfirmasi Keamanan (${ai.riskLevel})")
            .setMessage(
                "${ai.explanation}\n\nRekomendasi: ${ai.recommendedAction}\n" +
                    "Sistem tidak memutus mesin otomatis. Jalankan ENGINE KILL sekarang?"
            )
            .setPositiveButton("Ya, Putus Mesin") { _, _ ->
                submitHumanDecision(ai.analysisId, "APPROVED_ENGINE_KILL")
                eksekusiPerintah("ENGINE_KILL")
            }
            .setNegativeButton("Abaikan") { _, _ ->
                submitHumanDecision(ai.analysisId, "DISMISSED")
            }
            .show()
    }

    private fun submitHumanDecision(analysisId: Int, decision: String) {
        backendApi?.confirmDecision(analysisId, HumanDecisionRequestDto(decision = decision))
            ?.enqueue(object : Callback<Map<String, Any>> {
                override fun onResponse(call: Call<Map<String, Any>>, response: Response<Map<String, Any>>) {}
                override fun onFailure(call: Call<Map<String, Any>>, t: Throwable) {}
            })
    }

    override fun onResume() {
        super.onResume()
        binding.mapView.onResume()
    }

    override fun onPause() {
        super.onPause()
        binding.mapView.onPause()
    }

    override fun onDestroy() {
        super.onDestroy()
        networkCallback?.let {
            try {
                connectivityManager?.unregisterNetworkCallback(it)
            } catch (_: Exception) {}
        }
        binding.mapView.onDetach()
        try {
            mqttClient?.disconnect()
        } catch (_: Exception) {}
    }

    companion object {
        private const val PREFS_NAME = "iot_prefs"
        private const val PREF_BACKEND_URL = "backend_base_url"
        private const val PREF_DEVICE_ID = "vehicle_device_id"
        private const val KEY_ENGINE_STATE = "engine_state"
        private const val KEY_ALARM_STATE = "alarm_state"
        private const val KEY_SENSOR_METRICS = "sensor_metrics"
        private const val KEY_AI_SUMMARY = "ai_summary"
    }
}
