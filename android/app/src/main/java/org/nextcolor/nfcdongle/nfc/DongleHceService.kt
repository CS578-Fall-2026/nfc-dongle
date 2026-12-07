package org.nextcolor.nfcdongle.nfc

import android.nfc.cardemulation.HostApduService
import android.os.Bundle

/***
 * Entrypoint for our Android app to communciate with Android's
 * host card emulation service, forwarding it to our domain level stuff
 */
class DongleHceService : HostApduService() {
    override fun processCommandApdu(commandApdu: ByteArray, extras: Bundle?): ByteArray =
        ApduRouter.handle(commandApdu)

    override fun onDeactivated(reason: Int) {}
}
