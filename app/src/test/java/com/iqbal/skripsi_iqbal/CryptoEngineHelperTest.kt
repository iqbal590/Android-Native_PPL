package com.iqbal.skripsi_iqbal

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class CryptoEngineHelperTest {

    private val aesKey = "IqbalSkripsi128!"
    private val hmacKey = "IqbalHmacSecret256!"

    @Test
    fun encryptDecryptRoundTripAndRandomIv() {
        val p1 = CryptoEngineHelper.buildEncryptedCommand("123456", "ENGINE_KILL", aesKey, hmacKey, nonce = "nonce001")
        val p2 = CryptoEngineHelper.buildEncryptedCommand("123456", "ENGINE_KILL", aesKey, hmacKey, nonce = "nonce002")

        assertNotEquals("Each encryption must generate a fresh random IV", p1.iv, p2.iv)
        assertNotEquals("Ciphertext must differ due to CBC IV + nonce", p1.ciphertext, p2.ciphertext)

        val decrypted = CryptoEngineHelper.decryptCommandPacket(p1, aesKey, hmacKey)
        assertNotNull(decrypted)
        assertTrue(decrypted!!.contains("\"command\":\"ENGINE_KILL\""))
        assertTrue(decrypted.contains("\"nonce\":\"nonce001\""))
    }

    @Test
    fun tamperedCiphertextFailsHmacVerification() {
        val packet = CryptoEngineHelper.buildEncryptedCommand("123456", "ENGINE_START", aesKey, hmacKey, nonce = "nonce003")
        val tampered = packet.copy(ciphertext = "AAAA" + packet.ciphertext.drop(4))

        val decrypted = CryptoEngineHelper.decryptCommandPacket(tampered, aesKey, hmacKey)
        assertNull("Tampered ciphertext must fail HMAC before decryption", decrypted)
    }

    @Test
    fun base64HelperMatchesExpectedLengthAndRoundTrip() {
        val raw = "SmartVehicleSecurity-IoT".toByteArray(Charsets.UTF_8)
        val encoded = CryptoEngineHelper.encodeBase64(raw)
        val decoded = CryptoEngineHelper.decodeBase64(encoded)
        assertEquals(raw.toList(), decoded.toList())
    }
}
