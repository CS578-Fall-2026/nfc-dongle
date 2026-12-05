"""
Mint protocol v1 keys. Run on a PC with CPython; do not copy to CIRCUITPY.
"""
import secrets

print(secrets.token_hex(32))  # Encryption key
print(secrets.token_hex(32))  # Authentication key i.e. a preshared key architecture with replay protection and HMAC