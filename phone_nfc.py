"""
API for interacting with Android NFC applications.
"""
import time

# android protocol for selecting an app to respond with an nfc message
_SELECT_APP = bytes([
    0x00, 0xA4, 0x04, 0x00, 0x06,
    0xF0, 0x01, 0x02, 0x03, 0x04, 0x05,
    0x00,
])

# android protocol for reading the app's message
_READ_MESSAGE = bytes([
    0x80, 0xCA, 0x00, 0x00, 0x00,
])

# ISO 7816-4 protocol format
# ends with 90 00 as success bytes
SUCCESS = bytes([
    0x90,
    0x00
])

# pn532 allows up to 258 bytes for response
# 256 bytes for the data, plus 2 bytes for the status
# android allows you to request 256 bytes of data
# then the android app will append the 90 00 status bytes
# The 258-byte limit refers to the phone's reply. This read setting also
# counts the PN532 exchange status byte and uses a smaller buffer.
PN532_RESPONSE_LENGTH = 253

# -2 for the status bytes, -2 for the version and instruction bytes
# code.py subtracts the version and instruction bytes after this step.
MAX_APDU_PAYLOAD_BYTES = (
    PN532_RESPONSE_LENGTH
    - 1  # pn532 driver status byte
    - len(SUCCESS)  # apdu status bytes
)


# smart card protocol for reply
def _send_apdu(pn532, command):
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
    if not response:
        raise ValueError("No response from the phone")
    if response[0] != 0x00:
        raise ValueError("PN532 exchange failed (status 0x%02X)" % response[0])
    if len(response) < 1 + len(SUCCESS):
        raise ValueError("Phone reply is missing APDU status")
    if response[-2:] != SUCCESS:
        raise ValueError("Phone returned APDU status %r" % bytes(response[-2:]))
    
    # drop the pn532 exchange status byte and the final 90 00 status bytes
    # so we get our domain's message payload
    return bytes(response[1:-2])


def read_phone_payload(pn532):
    """
    Read the payload from the Android NFC application.
    """
    # select the android nfc application
    _send_apdu(pn532, _SELECT_APP)
    # request the saved message
    return _send_apdu(pn532, _READ_MESSAGE)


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
    """
    Wait for a phone to be removed from the PN532.
    Used as busy loop while Pico waits for a phone to be removed
    once the phone's demands have been fulfilled (e.g. typed 
    whatever falsehoods they wanted to type out like 'rag sucks'
    which is objectivley false).
    Basically a debounce so we don't keep typing the same message.
    Returns when the phone is no longer detected.
    """
    while pn532.read_passive_target(card_baud=0x00, timeout=0.5) is not None:
        time.sleep(0.2)
