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
import javax.crypto.Cipher
import javax.crypto.spec.SecretKeySpec
import kotlin.concurrent.thread

class MainActivity : AppCompatActivity(), OnMapReadyCallback {

    private lateinit var binding: ActivityMainBinding
    private var googleMap: GoogleMap? = null
    private var mqttClient: MqttClient? = null

    private val MQTT_BROKER_URL = "tcp://broker.hivemq.com:1883"
    private val CLIENT_ID = "Android_Iqbal_" + System.currentTimeMillis()
    
    // AMAN: Mengambil nilai dari local.properties via BuildConfig
    // Jika merah/error, silakan klik "Sync Project with Gradle Files"
    private val TOPIC_COMMAND = BuildConfig.MQTT_TOPIC
    private val SECRET_KEY = BuildConfig.AES_SECRET_KEY

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.mapView.onCreate(savedInstanceState)
        binding.mapView.getMapAsync(this)

        setupMqtt()
        setupClickListeners()
    }

    private fun setupClickListeners() {
        binding.btnEngineKill.setOnClickListener { eksekusiPerintah("ENGINE_KILL") }
        binding.btnEngineStart.setOnClickListener { eksekusiPerintah("ENGINE_START") }
        binding.btnVoiceCommand.setOnClickListener {
            Toast.makeText(this, "Fitur Perintah Suara Aktif!", Toast.LENGTH_SHORT).show()
        }
        binding.btnOpenNavigation.setOnClickListener {
            val motorPos = LatLng(-6.175392, 106.827153)
            val gmmIntentUri = Uri.parse("google.navigation:q=${motorPos.latitude},${motorPos.longitude}")
            val mapIntent = Intent(Intent.ACTION_VIEW, gmmIntentUri)
            mapIntent.setPackage("com.google.android.apps.maps")
            startActivity(mapIntent)
        }
    }

    private fun setupMqtt() {
        thread { 
            try {
                mqttClient = MqttClient(MQTT_BROKER_URL, CLIENT_ID, MemoryPersistence())
                val options = MqttConnectOptions()
                options.isCleanSession = true

                mqttClient?.setCallback(object : MqttCallback {
                    override fun connectionLost(cause: Throwable?) {
                        runOnUiThread {
                            binding.tvConnectionStatus.text = "🔴 OFFLINE"
                            binding.tvConnectionStatus.setTextColor(ContextCompat.getColor(this@MainActivity, android.R.color.holo_red_dark))
                        }
                    }
                    override fun messageArrived(topic: String?, message: MqttMessage?) {
                        Log.d("MQTT", "Pesan: ${message.toString()}")
                    }
                    override fun deliveryComplete(token: IMqttDeliveryToken?) {}
                })

                mqttClient?.connect(options)
                runOnUiThread {
                    binding.tvConnectionStatus.text = "🟢 ONLINE (MQTT)"
                    binding.tvConnectionStatus.setTextColor(ContextCompat.getColor(this@MainActivity, android.R.color.holo_green_dark))
                }
            } catch (e: Exception) {
                e.printStackTrace()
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
                    val message = MqttMessage(payload.toByteArray())
                    mqttClient?.publish(TOPIC_COMMAND, message)
                    runOnUiThread { Toast.makeText(this, "Sinyal Terkirim!", Toast.LENGTH_SHORT).show() }
                }
            } catch (e: Exception) { e.printStackTrace() }
        }
    }

    private fun updateUIStatus(command: String) {
        if (command == "ENGINE_KILL") {
            binding.tvStatusMesin.text = "MESIN MATI"
            binding.tvStatusMesin.setTextColor(ContextCompat.getColor(this, android.R.color.holo_red_dark))
        } else {
            binding.tvStatusMesin.text = "MESIN NYALA"
            binding.tvStatusMesin.setTextColor(ContextCompat.getColor(this, android.R.color.holo_green_dark))
        }
    }

    override fun onMapReady(map: GoogleMap) {
        googleMap = map
        val motorPos = LatLng(-6.175392, 106.827153)
        googleMap?.addMarker(MarkerOptions().position(motorPos).title("Lokasi Motor"))
        googleMap?.moveCamera(CameraUpdateFactory.newLatLngZoom(motorPos, 15f))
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
