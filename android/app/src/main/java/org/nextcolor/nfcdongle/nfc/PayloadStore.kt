package org.nextcolor.nfcdongle.nfc

/**
 * holds pending request until the reader's READ command consumes it.
 */
object PayloadStore {
    @Volatile
    var hostVisible = false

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
    fun takePayload(): ByteArray? {
        if (!hostVisible) return null
        val payload = armedPayload ?: return null
        armedPayload = null
        onConsumed?.invoke()
        return payload
    }
}
