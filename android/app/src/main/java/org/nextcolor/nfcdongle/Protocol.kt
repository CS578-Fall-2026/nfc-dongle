package org.nextcolor.nfcdongle

import java.nio.ByteBuffer
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.IvParameterSpec
import javax.crypto.spec.SecretKeySpec

/**
 * proprietary protocol for nfc transfer
 */
object Protocol {
    const val VERSION: Byte = 0x00
    const val SECURE_VERSION: Byte = 0x01
    const val INSTRUCTION_MESSAGE: Byte = 0x00
    const val INSTRUCTION_UNLOCK: Byte = 0x01
    const val INSTRUCTION_LOCK: Byte = 0x02

    // AID here is the app's AID we all know and love
    // and SHOULD be the same as the AID written in [protocol.py]
    // and in the AndroidManifest.xml
    val AID = byteArrayOf(
        // 0xF0 is 240 which is funky because Kotlin's byte is signed (-128 to 127)
        // so a little conversion is needed to preserve it
        0xF0.toByte(), 0x01, 0x02, 0x03, 0x04, 0x05,
    )

    // the PN532 with the overhead from Android HCE can accept
    // 250 bytes from our Android application, but we allocate
    // the very first byte for chunking purposes.
    // One byte allows us to index up to a maximum of 256 chunks
    const val CHUNK_BODY_BYTES = 249
    private const val MAX_PAYLOAD_BYTES = 256 * CHUNK_BODY_BYTES

    // We sacrifice two bytes from the total payload size just for
    // the protocol version and instruction
    const val MAX_MESSAGE_BYTES = MAX_PAYLOAD_BYTES - 2

    // AES-256-CTR encryption protocol bytes
    private const val IV_BYTES = 16
    private const val MAC_BYTES = 32
    private const val KEY_BYTES = 32

    // Due to the overhead of the AES-256-CTR bytes, secure
    // messages are slightly smaller than regular messages
    const val MAX_SECURE_MESSAGE_BYTES =
        MAX_PAYLOAD_BYTES - 1 - IV_BYTES - Long.SIZE_BYTES - 1 - MAC_BYTES

    private val random = SecureRandom()

    // Byte flags for responses to the NFC dongle when the Android
    // app is having a little trouble understanding what the heck
    // the dongle is trying to tell it
    val SW_OK = byteArrayOf(0x90.toByte(), 0x00)
    val SW_FILE_NOT_FOUND = byteArrayOf(0x6A.toByte(), 0x82.toByte())
    val SW_NOT_READY = byteArrayOf(0x6A.toByte(), 0x82.toByte())
    val SW_INS_NOT_SUPPORTED = byteArrayOf(0x6D.toByte(), 0x00)

    fun encodeMessagePayload(utf8Message: ByteArray): ByteArray =
        encodePlainRequest(INSTRUCTION_MESSAGE, utf8Message)

    fun encodePlainRequest(instruction: Byte, message: ByteArray): ByteArray {
        require(message.size <= MAX_MESSAGE_BYTES)
        return byteArrayOf(VERSION, instruction) + message
    }

    fun decodeKey(text: String): ByteArray? =
        text.toByteArray(Charsets.UTF_8).takeIf { it.size == KEY_BYTES }

    fun encodeSecureRequest(
        instruction: Byte,
        message: ByteArray,
        counter: Long,
        encryptionKey: ByteArray,
        authenticationKey: ByteArray,
    ): ByteArray {
        require(message.size <= MAX_SECURE_MESSAGE_BYTES)
        require(counter >= 0)
        val iv = ByteArray(IV_BYTES).also(random::nextBytes)
        val plaintext = ByteBuffer.allocate(Long.SIZE_BYTES + 1 + message.size)
            .putLong(counter)
            .put(instruction)
            .put(message)
            .array()
        val cipher = Cipher.getInstance("AES/CTR/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, SecretKeySpec(encryptionKey, "AES"), IvParameterSpec(iv))
        val authenticatedData = byteArrayOf(SECURE_VERSION) + iv + cipher.doFinal(plaintext)
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(authenticationKey, "HmacSHA256"))
        return authenticatedData + mac.doFinal(authenticatedData)
    }
}
