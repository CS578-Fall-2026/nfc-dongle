"""
Constants shared by protocol.py (0x00) and protocol_v1.py (0x01).
"""
PROTOCOL_VERSION = 0x00

INSTRUCTION_MESSAGE = 0x00  # for typing a message
INSTRUCTION_UNLOCK = 0x01  # for unlocking a vehicle
INSTRUCTION_LOCK = 0x02  # for locking a vehicle

PROTOCOL_HEADER_LENGTH = 2 # version byte + instruction byte