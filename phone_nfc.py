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

# byte to indicate the number of remaining chunks in the total payload
# on the android side
MAX_CHUNK_BODY_BYTES = MAX_APDU_PAYLOAD_BYTES - 1

class PhoneTimeout(ValueError):
    """Special error for when phone fails to respond to PN532 handshake."""


class NoPhoneRequest(ValueError):
    """Triggered when the phone has no pending request."""

class PhoneReadFailed(ValueError):
    """Triggered when the phone fails to respond to the read request."""

class PhoneExchangeError(ValueError):
    """Triggered by the PN532 getting cooked, but is possibly recoverable."""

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
        raise PhoneTimeout("%s: no response from the PN532" % operation)

    # pn532 response time out
    if response[0] == 0x01:
        raise PhoneTimeout("%s: pn532 timed out before any phone response (0x01)" % operation)

    # pn532 rf protocol error, parity error, bit collision
    if response[0] in (0x03, 0x06, 0x0B):
        raise PhoneExchangeError(
            "%s: pn532 exchange failed (0x%02X)" % (operation, response[0])
        )

    # some other pn532 error that we don't
    # want to handle because it's probably bad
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


def _read_message_command(p1=0):
    """
    ISO 7816-4 command for reading the app's message.
    With optional proprietary parameter for our protocol that
    lets us request the app for the next chunk.
    """
    return bytes([0x80, 0xCA, p1 & 0xFF, 0x00, 0x00])

def _ack_message_command(p1=0):
    """
    Custom command for telling the app that it is either sucessful
    (p1 is 0) or in the future respond with an error (p1 is 1 indicating
    there is a body present and thus it should read that to get the error).
    """
    return bytes([0x80, 0xCC, p1 & 0xFF, 0x00, 0x00])


def _send_ack(pn532):
    """
    Tell the Android app that the PN532 successfully read the entire
    payload. This could probably be extended to respond with errors
    and such.
    """
    _ = _send_apdu(pn532, _ack_message_command(), "ACK request")


def _attempt_read_message(pn532, chunk_index):
    """
    Attempt to read the message from the phone with multiple attempts
    Returns the payload of the response.
    """
    for attempt in range(ATTEMPTS):
        try:
            # attempt to select the app
            _send_apdu(pn532, SELECT_APP, "Select app")
            # attempt to read the request
            payload = _send_apdu(pn532, _read_message_command(chunk_index), "Read request")

            if not payload:
                raise PhoneReadFailed("Invalid payload")

            # return the remaining chunks and the payload
            return payload[0], payload[1:]

        except (PhoneTimeout, PhoneExchangeError):
            # raise error on too many attempts
            if attempt == ATTEMPTS - 1:
                raise PhoneReadFailed("Failed to read message after %d attempts" % ATTEMPTS)
            # check if the phone is even still present
            if pn532.read_passive_target(card_baud=0x00, timeout=0.5) is None:
                raise PhoneReadFailed("Phone did not answer")

    # not sure this is reacable because the loop path above looks
    # exhaustive to me. either it returns or throws an error. but
    # basedpyright is complaining
    raise PhoneReadFailed("Failed to read phone for unknown reason")


# retry protocol for ACPU reads
# P1 requests a specific chunk
# on chunk failure, it requests the chunk index

def read_phone_payload(pn532):
    """
    Read the payload from the Android NFC application.
    """
    expected_remaining = None # number of chunks to read, from descending order
    chunk_index = 0 # chunk number to request from the phone

    bodies = []

    while True:
        remaining, payload = _attempt_read_message(pn532, chunk_index)

        if expected_remaining is not None and remaining != expected_remaining:
            raise ValueError(
                "phone responded with unexpected chunk count: got %d, expected %d"
                % (remaining, expected_remaining)
            )

        bodies.append(payload)
        if remaining == 0:
            message = b"".join(bodies)
            bodies.clear() # try to free up memory as fast as possible

            try:
                _send_ack(pn532)
            except (ValueError, RuntimeError) as err:
                # Best effort ACK. just swallow the error since it isn't
                # a dealbreaker that the phone didn't get the ACK, we
                # have the entire payload already.
                # _send_ack sends ValueError and the PN532 driver sends RuntimeError
                # not sure about anything deeper than that
                print("Failed to send the ACK reply: ", err)

            return message

        expected_remaining = remaining - 1
        chunk_index += 1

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
