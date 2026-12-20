package com.iqbal.skripsi_iqbal

import java.security.MessageDigest
import java.security.SecureRandom
import java.util.UUID
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.IvParameterSpec
import javax.crypto.spec.SecretKeySpec

/**
 * Pure JVM-compatible cryptographic helper implementing the proposal's security stack:
 * AES-128-CBC (PKCS5Padding) + random 16-byte IV + HMAC-SHA-256 (Encrypt-then-MAC) + Nonce.
 */
object CryptoEngineHelper {

    private val secureRandom = SecureRandom()
    private const val BASE64_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

    data class EncryptedCommandPacket(
        val iv: String,
        val ciphertext: String,
        val hmac: String
    ) {
        fun toJson(): String {
            return """{"iv":"$iv","ciphertext":"$ciphertext","hmac":"$hmac"}"""
        }
    }

    fun generateNonce(): String = UUID.randomUUID().toString().replace("-", "").take(16)

    fun buildEncryptedCommand(
        pin: String,
        command: String,
        aesKey: String,
        hmacKey: String,
        nonce: String = generateNonce(),
        timestampSeconds: Long = System.currentTimeMillis() / 1000L
    ): EncryptedCommandPacket {
        require(aesKey.toByteArray(Charsets.UTF_8).size == 16) {
            "AES-128 key must be exactly 16 bytes"
        }
        val plainJson = """{"pin":"${escapeJson(pin)}","command":"${escapeJson(command)}","nonce":"${escapeJson(nonce)}","timestamp":$timestampSeconds}"""

        val ivBytes = ByteArray(16)
        secureRandom.nextBytes(ivBytes)

        val keySpec = SecretKeySpec(aesKey.toByteArray(Charsets.UTF_8), "AES")
        val cipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
        cipher.init(Cipher.ENCRYPT_MODE, keySpec, IvParameterSpec(ivBytes))
        val cipherBytes = cipher.doFinal(plainJson.toByteArray(Charsets.UTF_8))

        val ivB64 = encodeBase64(ivBytes)
        val cipherB64 = encodeBase64(cipherBytes)
        val macHex = computeHmacSha256("$ivB64:$cipherB64", hmacKey)
        return EncryptedCommandPacket(iv = ivB64, ciphertext = cipherB64, hmac = macHex)
    }

    fun decryptCommandPacket(
        packet: EncryptedCommandPacket,
        aesKey: String,
        hmacKey: String
    ): String? {
        val expectedHmac = computeHmacSha256("${packet.iv}:${packet.ciphertext}", hmacKey)
        if (!MessageDigest.isEqual(expectedHmac.toByteArray(Charsets.UTF_8), packet.hmac.toByteArray(Charsets.UTF_8))) {
            return null
        }
        val ivBytes = decodeBase64(packet.iv)
        val cipherBytes = decodeBase64(packet.ciphertext)
        val keySpec = SecretKeySpec(aesKey.toByteArray(Charsets.UTF_8), "AES")
        val cipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
        cipher.init(Cipher.DECRYPT_MODE, keySpec, IvParameterSpec(ivBytes))
        return String(cipher.doFinal(cipherBytes), Charsets.UTF_8)
    }

    fun computeHmacSha256(message: String, secretKey: String): String {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(secretKey.toByteArray(Charsets.UTF_8), "HmacSHA256"))
        val digest = mac.doFinal(message.toByteArray(Charsets.UTF_8))
        return digest.joinToString("") { "%02x".format(it) }
    }

    fun sha256Hex(input: String): String {
        val digest = MessageDigest.getInstance("SHA-256").digest(input.toByteArray(Charsets.UTF_8))
        return digest.joinToString("") { "%02x".format(it) }
    }

    private fun escapeJson(value: String): String {
        return value.replace("\\", "\\\\").replace("\"", "\\\"")
    }

    fun encodeBase64(input: ByteArray): String {
        val out = StringBuilder(((input.size + 2) / 3) * 4)
        var i = 0
        while (i < input.size) {
            val b0 = input[i].toInt() and 0xFF
            val b1 = if (i + 1 < input.size) input[i + 1].toInt() and 0xFF else -1
            val b2 = if (i + 2 < input.size) input[i + 2].toInt() and 0xFF else -1

            out.append(BASE64_CHARS[b0 shr 2])
            out.append(BASE64_CHARS[((b0 and 0x03) shl 4) or (if (b1 >= 0) b1 shr 4 else 0)])
            out.append(if (b1 >= 0) BASE64_CHARS[((b1 and 0x0F) shl 2) or (if (b2 >= 0) b2 shr 6 else 0)] else '=')
            out.append(if (b2 >= 0) BASE64_CHARS[b2 and 0x3F] else '=')
            i += 3
        }
        return out.toString()
    }

    fun decodeBase64(input: String): ByteArray {
        val clean = input.trim()
        if (clean.isEmpty()) return ByteArray(0)
        val padding = clean.takeLastWhile { it == '=' }.length
        val out = ByteArray((clean.length * 3) / 4 - padding)
        var outIdx = 0
        var i = 0
        while (i < clean.length) {
            val c0 = BASE64_CHARS.indexOf(clean[i])
            val c1 = BASE64_CHARS.indexOf(clean[i + 1])
            val c2 = if (clean[i + 2] == '=') 0 else BASE64_CHARS.indexOf(clean[i + 2])
            val c3 = if (clean[i + 3] == '=') 0 else BASE64_CHARS.indexOf(clean[i + 3])

            val triple = (c0 shl 18) or (c1 shl 12) or (c2 shl 6) or c3
            out[outIdx++] = ((triple shr 16) and 0xFF).toByte()
            if (clean[i + 2] != '=' && outIdx < out.size) {
                out[outIdx++] = ((triple shr 8) and 0xFF).toByte()
            }
            if (clean[i + 3] != '=' && outIdx < out.size) {
                out[outIdx++] = (triple and 0xFF).toByte()
            }
            i += 4
        }
        return out
    }
}
