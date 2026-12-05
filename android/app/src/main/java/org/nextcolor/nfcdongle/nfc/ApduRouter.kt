package org.nextcolor.nfcdongle.nfc

import org.nextcolor.nfcdongle.Protocol

object ApduRouter {
    fun handle(apdu: ByteArray): ByteArray {
        if (apdu.size < 4) return Protocol.SW_INS_NOT_SUPPORTED

        if (apdu[0] == 0x00.toByte() && apdu[1] == 0xA4.toByte()) {
            return if (selectsOurAid(apdu)) Protocol.SW_OK else Protocol.SW_FILE_NOT_FOUND
        }

        if (apdu[0] == 0x80.toByte() && apdu[1] == 0xCA.toByte()) {
            val payload = PayloadStore.takePayload() ?: return Protocol.SW_NOT_READY
            return payload + Protocol.SW_OK
        }

        return Protocol.SW_INS_NOT_SUPPORTED
    }

    private fun selectsOurAid(apdu: ByteArray): Boolean {
        if (apdu.size < 5) return false
        val aidLen = apdu[4].toInt() and 0xFF
        val aidStart = 5
        if (aidStart + aidLen > apdu.size) return false
        val aid = apdu.copyOfRange(aidStart, aidStart + aidLen)
        return aid.contentEquals(Protocol.AID)
    }
}