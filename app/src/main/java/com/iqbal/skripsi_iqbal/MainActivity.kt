package com.iqbal.skripsi_iqbal

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.util.Base64
import android.util.Log
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.google.android.gms.maps.CameraUpdateFactory
import com.google.android.gms.maps.GoogleMap
import com.google.android.gms.maps.OnMapReadyCallback
import com.google.android.gms.maps.model.LatLng
import com.google.android.gms.maps.model.MarkerOptions
import com.iqbal.skripsi_iqbal.databinding.ActivityMainBinding
import org.eclipse.paho.client.mqttv3.*
import org.eclipse.paho.client.mqttv3.persist.MemoryPersistence
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import javax.crypto.Cipher
import javax.crypto.spec.SecretKeySpec
import kotlin.concurrent.thread

class MainActivity : AppCompatActivity(), OnMapReadyCallback {

    private lateinit var binding: ActivityMainBinding
    private var googleMap: GoogleMap? = null
    private var mqttClient: MqttClient? = null
    private var nominatimApi: NominatimApi? = null

    private val MQTT_BROKER_URL = "tcp://broker.hivemq.com:1883"
    private val CLIENT_ID = "Android_Iqbal_" + System.currentTimeMillis()
    
    private val TOPIC_COMMAND = BuildConfig.MQTT_TOPIC
    private val SECRET_KEY = BuildConfig.AES_SECRET_KEY

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        // Status Bar Hitam agar senada dengan Header
        window.statusBarColor = ContextCompat.getColor(this, android.R.color.black)

        // 1. Inisialisasi API Eksternal (Retrofit)
        val retrofit = Retrofit.Builder()
            .baseUrl("https://nominatim.openstreetmap.org/")
            .addConverterFactory(GsonConverterFactory.create())
            .build()
        nominatimApi = retrofit.create(NominatimApi::class.java)

        // 2. Inisialisasi Maps & MQTT
        binding.mapView.onCreate(savedInstanceState)
        binding.mapView.getMapAsync(this)
        setupMqtt()
        setupClickListeners()
    }

    private fun setupClickListeners() {
        binding.btnEngineKill.setOnClickListener { eksekusiPerintah("ENGINE_KILL") }
        binding.btnEngineStart.setOnClickListener { eksekusiPerintah("ENGINE_START") }
        
        binding.btnOpenNavigation.setOnClickListener {
            val latitude = -6.175392
            val longitude = 106.827153
            val gmmIntentUri = Uri.parse("google.navigation:q=$latitude,$longitude")
            val mapIntent = Intent(Intent.ACTION_VIEW, gmmIntentUri)
            mapIntent.setPackage("com.google.android.apps.maps")
            startActivity(mapIntent)
        }
    }

    private fun fetchAddress(lat: Double, lon: Double) {
        // Opsi 1: Integrasi API Eksternal
        nominatimApi?.getAddress(lat = lat, lon = lon)?.enqueue(object : retrofit2.Callback<GeocodingResponse> {
            override fun onResponse(call: retrofit2.Call<GeocodingResponse>, response: retrofit2.Response<GeocodingResponse>) {
                if (response.isSuccessful) {
                    val address = response.body()?.displayName ?: "Alamat tidak ditemukan"
                    binding.tvAlamatLokasi.text = address
                } else {
                    binding.tvAlamatLokasi.text = "Error API: ${response.code()}"
                }
            }

            override fun onFailure(call: retrofit2.Call<GeocodingResponse>, t: Throwable) {
                binding.tvAlamatLokasi.text = "Gagal memuat alamat (Koneksi bermasalah)"
                Log.e("API_ERROR", t.message ?: "Unknown error")
            }
        })
    }

    private fun setupMqtt() {
        thread {
            try {
                mqttClient = MqttClient(MQTT_BROKER_URL, CLIENT_ID, MemoryPersistence())
                val options = MqttConnectOptions()
                options.isCleanSession = true
                mqttClient?.connect(options)
                runOnUiThread {
                    binding.tvConnectionStatus.text = "🟢 ONLINE"
                    binding.tvConnectionStatus.setTextColor(ContextCompat.getColor(this, android.R.color.holo_green_dark))
                }
            } catch (e: Exception) {
                runOnUiThread { binding.tvConnectionStatus.text = "🔴 ERROR CONN" }
            }
        }
    }

    private fun eksekusiPerintah(command: String) {
        val pin = binding.etPinSecurity.text.toString().trim()
        if (pin.isEmpty()) {
            binding.etPinSecurity.error = "PIN wajib diisi!"
            return
        }
        val rawPayload = "$pin#$command"
        val ciphertext = encryptAES(rawPayload, SECRET_KEY)
        if (ciphertext != null) {
            kirimMqtt(ciphertext)
            updateUIStatus(command)
        }
    }

    private fun kirimMqtt(payload: String) {
        thread {
            try {
                if (mqttClient?.isConnected == true) {
                    mqttClient?.publish(TOPIC_COMMAND, MqttMessage(payload.toByteArray()))
                    runOnUiThread { Toast.makeText(this, "Perintah Terkirim!", Toast.LENGTH_SHORT).show() }
                }
            } catch (e: Exception) { e.printStackTrace() }
        }
    }

    private fun updateUIStatus(command: String) {
        if (command == "ENGINE_KILL") {
            binding.tvStatusMesin.text = "MATI"
            binding.tvStatusMesin.setTextColor(ContextCompat.getColor(this, android.R.color.holo_red_dark))
        } else {
            binding.tvStatusMesin.text = "NYALA"
            binding.tvStatusMesin.setTextColor(ContextCompat.getColor(this, android.R.color.holo_green_dark))
        }
    }

    override fun onMapReady(map: GoogleMap) {
        googleMap = map
        val motorPos = LatLng(-6.175392, 106.827153)
        googleMap?.addMarker(MarkerOptions().position(motorPos).title("Lokasi Motor"))
        googleMap?.moveCamera(CameraUpdateFactory.newLatLngZoom(motorPos, 15f))
        
        // Panggil API saat map siap
        fetchAddress(motorPos.latitude, motorPos.longitude)
    }

    private fun encryptAES(plainText: String, secretKey: String): String? {
        return try {
            val keySpec = SecretKeySpec(secretKey.toByteArray(), "AES")
            val cipher = Cipher.getInstance("AES/ECB/PKCS5Padding")
            cipher.init(Cipher.ENCRYPT_MODE, keySpec)
            Base64.encodeToString(cipher.doFinal(plainText.toByteArray()), Base64.NO_WRAP)
        } catch (e: Exception) { null }
    }

    override fun onResume() { super.onResume(); binding.mapView.onResume() }
    override fun onPause() { super.onPause(); binding.mapView.onPause() }
    override fun onDestroy() { 
        super.onDestroy()
        binding.mapView.onDestroy()
        try { mqttClient?.disconnect() } catch (e: Exception) {}
    }
    override fun onLowMemory() { super.onLowMemory(); binding.mapView.onLowMemory() }
}
