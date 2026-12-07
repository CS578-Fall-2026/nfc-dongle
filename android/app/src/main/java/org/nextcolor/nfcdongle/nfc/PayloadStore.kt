package org.nextcolor.nfcdongle.nfc

import org.nextcolor.nfcdongle.Protocol.CHUNK_BODY_BYTES

/**
 * Stores pending requests from the user until our NFC dongle
 * sends a READ command to consume the payload. The entire payload
 * may be larger than what the NFC chip can handle, so we allow
 * the READs to consume the payload in chunks.
 */
object PayloadStore {
    @Volatile
    var isAppInForeground = false

    @Volatile
    private var armedPayload: ByteArray? = null

    var onConsumed: (() -> Unit)? = null

    @Synchronized
    fun arm(payload: ByteArray) {
        armedPayload = payload.copyOf()
    }

    @Synchronized
    fun disarm() {
        armedPayload = null
    }

    @Synchronized
    fun isArmed(): Boolean = armedPayload != null

    @Synchronized
    fun markPayloadConsumed() {
        if (armedPayload == null) return
        armedPayload = null
        onConsumed?.invoke()
    }

    @Synchronized
    fun readChunk(chunkIndex: Int): ByteArray? {
        // reject reads while the app is not foregrounded
        if (!isAppInForeground) return null

        // reject premature reads when the user hasn't actually pressed "Send"
        val payload = armedPayload ?: return null

        // calculate chunk count and reject reads for
        // chunks that do not actually exist
        val chunkCount = (payload.size + CHUNK_BODY_BYTES - 1) / CHUNK_BODY_BYTES
        if (chunkIndex !in 0 until chunkCount) return null

        // slice chunks by byte size, which is 249 per payload
        // due to overhead from the NFC chip and the Android
        // smart card ISO standard regardless of encrypted,
        // decrypted (the dongle collects all the packets
        // and joins them. Being UTF-8 aware or encrypting each
        // packet doesn't matter - the dongle will have the entire
        // payload already assuming it all gets there in one piece).
        val start = chunkIndex * CHUNK_BODY_BYTES
        val end = minOf(start + CHUNK_BODY_BYTES, payload.size)
        val body = payload.copyOfRange(start, end)

        // calcualte the number of chunks remaining to send
        // along with our chunked payload to the NFC dongle
        val remainingChunks = chunkCount - chunkIndex - 1
        return byteArrayOf(remainingChunks.toByte()) + body
    }
}
