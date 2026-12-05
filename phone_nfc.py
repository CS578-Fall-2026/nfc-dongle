"""
API for interacting with Android NFC applications.
"""
import time

# android protocol for selecting an app to respond with an nfc message
SELECT_APP = bytes([
    0x00, 0xA4, 0x04, 0x00, 0x06,
    0xF0, 0x01, 0x02, 0x03, 0x04, 0x05,
    0x00,
])

# android protocol for reading the app's message
READ_MESSAGE = bytes([
    0x80, 0xCA, 0x00, 0x00, 0x00,
])

# ISO 7816-4 protocol format
# ends with 90 00 as success bytes
SUCCESS = bytes([
    0x90,
    0x00
])

# Returned when the app cannot be selected or has no pending request.
NOT_FOUND = bytes([0x6A, 0x82])

# maximum attempt count for when the phone does not respond to the pn532 handshake
ATTEMPTS = 3

# pn532 allows up to 258 bytes for response
# 256 bytes for the data, plus 2 bytes for the status
# android allows you to request 256 bytes of data
# then the android app will append the 90 00 status bytes
# The 258-byte limit refers to the phone's reply. This read setting also
# counts the PN532 exchange status byte and uses a smaller buffer.
PN532_RESPONSE_LENGTH = 253

# -2 for the status bytes
MAX_APDU_PAYLOAD_BYTES = (
    PN532_RESPONSE_LENGTH
    - 1  # pn532 driver status byte
    - len(SUCCESS)  # apdu status bytes
)


class PhoneTimeout(ValueError):
    """Special error for when phone fails to respond to PN532 handshake."""


class NoPhoneRequest(ValueError):
    """Triggered when the phone has no pending request."""


# smart card protocol for responding to the nfc app
def _send_apdu(pn532, command, operation):
    """
    Send an ISO 7816-4 APDU command to the NFC application.
    Returns the application's payload of the response, stripped
    of the annoying driver stuff.
    """
    response = pn532.call_function(
        0x40,
        params=b"\x01" + command,
        response_length=PN532_RESPONSE_LENGTH,
        timeout=2,
    )

    # pn532 status checks
    if not response:
        raise ValueError("%s: no response from the PN532" % operation)

    if response[0] == 0x01:
        raise PhoneTimeout("%s: pn532 timed out before any phone response (0x01)" % operation)

    if response[0] != 0x00:
        raise ValueError("%s: pn532 exchange failed (0x%02X)" % (operation, response[0]))

    if len(response) < 1 + len(SUCCESS):
        raise ValueError("%s: phone reply is missing apdu status" % operation)

    # apdu status checks
    status = bytes(response[-2:])
    if status == NOT_FOUND:
        raise NoPhoneRequest(operation)

    if status != SUCCESS:
        raise ValueError("%s: phone returned APDU status %02X%02X" % (operation, status[0], status[1]))

    # drop the pn532 exchange status byte and the final 90 00 status bytes
    # so we get our domain's message payload
    return bytes(response[1:-2])


def read_phone_payload(pn532):
    """
    Read the payload from the Android NFC application.
    """
    for attempt in range(ATTEMPTS):
        try:
            # attempt to select the app
            _send_apdu(pn532, SELECT_APP, "Select app")
            # attempt to read the request
            return _send_apdu(pn532, READ_MESSAGE, "Read request")
        except PhoneTimeout:
            # if the phone did not answer, try again
            if attempt or pn532.read_passive_target(card_baud=0x00, timeout=0.5) is None:
                raise


def wait_for_phone(pn532):
    """
    Wait for a phone to be detected by the PN532.
    Used as busy loop while Pico waits for a phone to be detected.
    Returns the phone's UID.
    """
    while True:
        uid = pn532.read_passive_target(card_baud=0x00, timeout=0.5)
        if uid is not None:
            return uid


def wait_for_phone_removed(pn532):
    """Require two consecutive missed polls before accepting another tap."""
    missed_polls = 0
    while missed_polls < 2:
        if pn532.read_passive_target(card_baud=0x00, timeout=0.5) is None:
            missed_polls += 1
        else:
            missed_polls = 0
        if missed_polls < 2:
            time.sleep(0.2)
