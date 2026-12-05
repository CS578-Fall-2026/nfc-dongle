package org.nextcolor.nfcdongle.nfc

import android.nfc.cardemulation.HostApduService
import android.os.Bundle

class DongleHceService : HostApduService() {
    override fun processCommandApdu(commandApdu: ByteArray, extras: Bundle?): ByteArray =
        ApduRouter.handle(commandApdu)

    override fun onDeactivated(reason: Int) {}
}