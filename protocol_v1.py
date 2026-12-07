"""
So-called "secure" protocol version 0x01 via AES-CTR + HMAC + replay protection.
"""

import hmac

import aesio

from protocol_const import (
    INSTRUCTION_LOCK,
    INSTRUCTION_MESSAGE,
    INSTRUCTION_UNLOCK,
)

# demo keys for testing, very secure keys, very secure storage
ENCRYPTION_KEY = b"rent-a-girlfriend_=_peak_fiction"
AUTHENTICATION_KEY = b"i_stole_elaina's_brooch_whoopses"

IV_LENGTH = 16
COUNTER_LENGTH = 8
MAC_LENGTH = (
    32  # technically we don't truncate it since it's already 32 but for future use
)

_last_accepted_counter = -1  # for replay protection


# techincally i think this could also do encrypt since
# CTR is reversible but the Pico doesn't need to encrypt
def _decrypt(ciphertext, iv):
    """
    Decrypt the ciphertext using the encryption key and IV provided over NFC.
    """
    cipher = aesio.AES(ENCRYPTION_KEY, aesio.MODE_CTR, iv)

    plaintext = bytearray(len(ciphertext))
    cipher.decrypt_into(ciphertext, plaintext)

    return bytes(plaintext)


def _compute_mac(data):
    """
    Consumes raw data payload from NFC: protocol version, IV, ciphertext
    Returns 32 byte long HMAC-SHA256 digest of the data.
    """
    return hmac.new(AUTHENTICATION_KEY, data, "sha256").digest()[:MAC_LENGTH]


def decode_request(payload):
    """
    Verifies and decodes a request payload from NFC.
    Returns the instruction and message payload.
    Raises ValueError if the authentication fails.
    """
    global _last_accepted_counter

    if len(payload) < 1 + IV_LENGTH + COUNTER_LENGTH + 1 + MAC_LENGTH:
        raise ValueError("Payload too short")

    received_mac = payload[-MAC_LENGTH:]
    expected_mac = _compute_mac(payload[:-MAC_LENGTH])

    if not hmac.compare_digest(received_mac, expected_mac):
        raise ValueError("Authentication failed")

    iv = payload[1 : IV_LENGTH + 1]  # 16 bytes long
    ciphertext = payload[IV_LENGTH + 1 : -MAC_LENGTH]

    plaintext = _decrypt(ciphertext, iv)

    # android's ByteBuffer uses big endian by default so might as well too
    counter = int.from_bytes(
        plaintext[:COUNTER_LENGTH], "big"
    )  # first 8 bytes are the counter
    instruction = plaintext[COUNTER_LENGTH]  # 9th byte is the instruction
    message = plaintext[COUNTER_LENGTH + 1 :]  # rest is the message

    if counter <= _last_accepted_counter:
        raise ValueError("Replay detected")

    if instruction not in (INSTRUCTION_MESSAGE, INSTRUCTION_UNLOCK, INSTRUCTION_LOCK):
        raise ValueError("Invalid instruction")

    # validate string messages before updating the counter
    # the car unlock stuff shouldn't require utf-8 since they're just raw bytes
    if instruction == INSTRUCTION_MESSAGE:
        message = message.decode("utf-8")
    else:
        message = None

    _last_accepted_counter = counter

    return instruction, message
