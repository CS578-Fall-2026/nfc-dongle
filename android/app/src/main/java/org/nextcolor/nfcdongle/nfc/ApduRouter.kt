package org.nextcolor.nfcdongle.nfc

import org.nextcolor.nfcdongle.Protocol

/***
 * Router to interpret APDU commands handed down from NFC to Android,
 * which hands it down to us. Dispatches APDU commands to two functions:
 * - either Android handed us a SELECT command (specified by Android itself)
 *   which will tell us if an NFC command wants to talk to our app
 * - or Android handed us a READ command, which is ours and which we can interpret
 *   to our heart's content.
 */
object ApduRouter {
    private const val ISO_COMMAND_CLASS = 0x00
    private const val DONGLE_COMMAND_CLASS = 0x80
    private const val SELECT_APP = 0xA4
    private const val READ_MESSAGE = 0xCA
    private const val ACK_MESSAGE = 0xCC

    fun handle(apdu: ByteArray): ByteArray {
        if (apdu.size < 4) return Protocol.SW_INS_NOT_SUPPORTED

        val commandClass = apdu[0].toUByte().toInt()
        val instruction = apdu[1].toUByte().toInt()

        return when {
            commandClass == ISO_COMMAND_CLASS && instruction == SELECT_APP ->
                selectApp(apdu)

            commandClass == DONGLE_COMMAND_CLASS && instruction == READ_MESSAGE ->
                readMessage(apdu)

            commandClass == DONGLE_COMMAND_CLASS && instruction == ACK_MESSAGE ->
                ackMessage(apdu)

            else -> Protocol.SW_INS_NOT_SUPPORTED
        }
    }

    // technically Android would only ever send us comamnds from an AID that
    // belongs to us but just to be sure we can validate it
    private fun selectApp(apdu: ByteArray): ByteArray =
        if (selectAppAid(apdu)) Protocol.SW_OK else Protocol.SW_FILE_NOT_FOUND

    private fun readMessage(apdu: ByteArray): ByteArray {
        val chunkIndex = apdu[2].toUByte().toInt()

        val chunk = PayloadStore.readChunk(chunkIndex)
            ?: return Protocol.SW_NOT_READY

        return chunk + Protocol.SW_OK
    }

    private fun ackMessage(apdu: ByteArray): ByteArray {
        val successStatus = apdu[2].toUByte().toInt()

        return when (successStatus) {
            // all is well on the western front
            0x00 -> {
                PayloadStore.markPayloadConsumed()
                Protocol.SW_OK
            }
            // something went horribly wrong and we should read the message body
            // TODO: in the future handle errors like this
            0x01 -> {
                Protocol.SW_OK
            }
            // the NFC dongle has no clue what the heck it's doing
            else -> Protocol.SW_INS_NOT_SUPPORTED
        }
    }

    private fun selectAppAid(apdu: ByteArray): Boolean {
        // select structure: cla, ins, p1, p2, aid length (lc), aid bytes
        val aidLengthOffset = 4
        val aidStart = aidLengthOffset + 1
        if (apdu.size < aidStart) return false

        val aidLength = apdu[aidLengthOffset].toUByte().toInt()
        val aidEnd = aidStart + aidLength

        // reject invalid apdu commands
        if (aidEnd > apdu.size) return false

        val requestedAid = apdu.copyOfRange(aidStart, aidEnd)
        return requestedAid.contentEquals(Protocol.AID)
    }
}
