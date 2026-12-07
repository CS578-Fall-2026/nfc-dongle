"""
Handrolled protocol for communicating with our Android NFC application.
"""

from protocol_const import (
    INSTRUCTION_LOCK,
    INSTRUCTION_MESSAGE,
    INSTRUCTION_UNLOCK,
    PROTOCOL_HEADER_LENGTH,
    PROTOCOL_VERSION,
    PROTOCOL_VERSION_V1,
)
from protocol_v1 import decode_request as decode_request_v1


def decode_request(payload):
    """
    Decodes the payload from the Android NFC application obtained via phone_nfc.py.
    Returns the instruction and message payload.
    Raises ValueError if payload is invalid.
    """
    if len(payload) < PROTOCOL_HEADER_LENGTH:
        raise ValueError("Missing version or instruction")

    if payload[0] == PROTOCOL_VERSION_V1:
        return decode_request_v1(payload)

    version, instruction = payload[:PROTOCOL_HEADER_LENGTH]
    if version != PROTOCOL_VERSION:
        raise ValueError("Unsupported protocol version 0x%02X" % version)

    data = payload[PROTOCOL_HEADER_LENGTH:]
    if instruction == INSTRUCTION_MESSAGE:
        return instruction, data.decode("utf-8")

    if instruction in (INSTRUCTION_UNLOCK, INSTRUCTION_LOCK):
        if data:
            raise ValueError("Lock and unlock requests must have an empty payload")
        return instruction, None

    raise ValueError("Unknown instruction 0x%02X" % instruction)
