"""
Handrolled protocol for communicating with our Android NFC application.
"""
PROTOCOL_VERSION = 0x00

INSTRUCTION_MESSAGE = 0x00  # for typing a message
INSTRUCTION_UNLOCK = 0x01  # for unlocking a vehicle
INSTRUCTION_LOCK = 0x02  # for locking a vehicle

PROTOCOL_HEADER_LENGTH = 2 # version byte + instruction byte


def decode_request(payload, max_message_bytes):
    """
    Decodes the payload from the Android NFC application obtained via phone_nfc.py.
    Returns the instruction and message payload.
    Raises ValueError if payload is invalid.
    """
    if len(payload) < PROTOCOL_HEADER_LENGTH:
        raise ValueError("Missing version or instruction")

    version, instruction = payload[:PROTOCOL_HEADER_LENGTH]
    if version != PROTOCOL_VERSION:
        raise ValueError("Unsupported protocol version 0x%02X" % version)

    data = payload[PROTOCOL_HEADER_LENGTH:]
    if instruction == INSTRUCTION_MESSAGE:
        if len(data) > max_message_bytes:
            raise ValueError("Message exceeds %d bytes" % max_message_bytes)
        return instruction, data.decode("utf-8")

    if instruction in (INSTRUCTION_UNLOCK, INSTRUCTION_LOCK):
        if data:
            raise ValueError("Lock and unlock requests must have an empty payload")
        return instruction, None

    raise ValueError("Unknown instruction 0x%02X" % instruction)
