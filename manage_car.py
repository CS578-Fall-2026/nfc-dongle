"""Send authenticated lock and unlock commands to the configured BLE module."""

import time

import _bleio

DOOR_UUID = _bleio.UUID("49535343-1e4d-4bd9-ba61-23c647249616")

LOCK = 11
UNLOCK = 12
ACK = 0
AUTH_CHALLENGE = 14
AUTH_RESPONSE = 15
AUTH_ACCEPTED = 16
AUTH_REJECTED = 17
AUTH_MODE = 34
COMMAND_REJECTED = 255
CUSTOMER_MODE = 2

WAITING_FOR_MODE = "waiting for mode"
WAITING_FOR_AUTH = "waiting for authentication"
AUTH_COMPLETE = "authenticated"


def advertised_name(data):
    offset = 0
    short_name = None
    while offset < len(data):
        size = data[offset]
        end = offset + size + 1
        if size == 0 or end > len(data):
            break
        name_type = data[offset + 1]
        if name_type in (8, 9):
            try:
                name = data[offset + 2 : end].decode()
            except UnicodeError:
                pass
            else:
                if name_type == 9:
                    return name
                short_name = name
        offset = end
    return short_name


def encode_packet(command, data=b""):
    size = len(data) + 1
    body = bytes((size >> 8, size & 255, command)) + data
    return b"\xaa" + body + bytes((-sum(body) & 255,))


def build_auth_response(challenge, serial, mode, key):
    if len(challenge) < 8:
        raise ValueError("short authentication challenge")
    if mode == CUSTOMER_MODE and not serial:
        raise ValueError(
            "customer authentication needs DEVICE_NAME or an advertised name"
        )
    if key is None or len(key) < 16:
        raise ValueError("configure the required 16-byte authentication key")

    seeds = list(key[:16])
    if mode == CUSTOMER_MODE:
        for key_index, serial_index in ((3, 7), (6, 8), (9, 9)):
            if serial_index < len(serial):
                seeds[key_index] = ord(serial[serial_index])

    challenge = challenge[:8]
    result = bytearray(32)
    for index, value in enumerate(seeds):
        for byte in challenge:
            value = (value * 33 + byte) & 0xFFFFFFFF
        result[2 * index] = value & 255
        result[2 * index + 1] = (value >> 8) & 255
    return bytes(result)


class Controller:
    """Keep one BLE session for a vehicle configured by a config module."""

    def __init__(self, config):
        self.config = config
        self.adapter = _bleio.adapter
        if self.adapter is None:
            raise RuntimeError(
                "This CircuitPython build needs onboard Pico 2 W BLE support"
            )

        self.device_name = config.DEVICE_NAME
        self.device_mac = config.DEVICE_MAC
        if self.device_mac:
            self.device_mac = self.device_mac.replace("-", ":").upper()

        self.conn = None
        self.characteristic = None
        self.notifications = None
        self.buffer = bytearray()
        self.serial = self.device_name
        self.mode = None

    def _find_target(self):
        if not self.device_name and not self.device_mac:
            raise ValueError("configure a device name or MAC address")

        description = "name=%s, MAC=%s" % (
            repr(self.device_name) if self.device_name else "<any>",
            self.device_mac or "<any>",
        )
        print("Scanning for BLE target:", description)

        names = {}
        connectable = set()
        target = None
        self.serial = self.device_name
        try:
            for entry in self.adapter.start_scan(timeout=3, active=True):
                address = entry.address
                if self.device_mac:
                    mac = ":".join(
                        "%02X" % byte for byte in reversed(address.address_bytes)
                    )
                    if mac != self.device_mac:
                        continue

                # The name can arrive in a separate scan response.
                name = advertised_name(entry.advertisement_bytes)
                if name:
                    names[address] = name
                if entry.connectable:
                    connectable.add(address)

                name = names.get(address)
                if address not in connectable or (
                    self.device_name and name != self.device_name
                ):
                    continue

                target = address
                self.serial = name
                if name:
                    break
        finally:
            self.adapter.stop_scan()

        if target is None:
            raise OSError("BLE target not found: " + description)
        return target

    def _connect(self):
        if self.conn is not None and self.conn.connected:
            return

        self.close()
        if not self.adapter.enabled:
            self.adapter.enabled = True
        self.conn = self.adapter.connect(self._find_target(), timeout=5)

        for service in self.conn.discover_remote_services():
            for characteristic in service.characteristics:
                if characteristic.uuid != DOOR_UUID:
                    continue
                self.characteristic = characteristic
                self.notifications = _bleio.CharacteristicBuffer(
                    characteristic, timeout=0.01, buffer_size=1024
                )
                notify = bool(characteristic.properties & _bleio.Characteristic.NOTIFY)
                characteristic.set_cccd(notify=notify, indicate=not notify)
                return
        raise OSError("door characteristic not found")

    def _send(self, command, payload=b""):
        packet = encode_packet(command, payload)
        if len(packet) > self.conn.max_packet_length:
            raise OSError("negotiated BLE MTU too small for authentication")
        self.characteristic.value = packet

    def _take_response(self):
        start = 0
        while start < len(self.buffer) and self.buffer[start] != 0xAA:
            start += 1
        if start:
            self.buffer = self.buffer[start:]

        if len(self.buffer) < 3:
            return None
        size = (self.buffer[1] << 8) | self.buffer[2]
        if not 1 <= size <= 512:
            raise ValueError("invalid packet length")
        end = size + 4
        if len(self.buffer) < end:
            return None

        packet = bytes(self.buffer[:end])
        self.buffer = self.buffer[end:]
        if sum(packet[1:]) & 255:
            raise ValueError("invalid packet checksum")
        return packet[3], packet[4:-1]

    def _receive(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if not self.conn.connected:
                raise OSError("disconnected")
            waiting = self.notifications.in_waiting
            if waiting:
                data = self.notifications.read(waiting)
                if data:
                    self.buffer.extend(data)
            response = self._take_response()
            if response is not None:
                return response
            time.sleep(0.01)
        raise OSError("response timed out")

    def _answer_challenge(self, challenge):
        key = (
            self.config.CUSTOMER_KEY
            if self.mode == CUSTOMER_MODE
            else self.config.DEALER_KEY
        )
        self._send(
            AUTH_RESPONSE, build_auth_response(challenge, self.serial, self.mode, key)
        )

    def _exchange(self, command):
        self._send(command)
        challenge = None
        stage = None
        for _ in range(20):
            response, data = self._receive()

            if response == ACK:
                return
            if response in (AUTH_REJECTED, COMMAND_REJECTED):
                raise OSError("module rejected authentication or command")

            if response == AUTH_CHALLENGE:
                if stage == WAITING_FOR_AUTH:
                    if data != challenge:
                        raise OSError(
                            "authentication challenge changed while response was pending; retry"
                        )
                    continue
                if stage == AUTH_COMPLETE:
                    raise OSError(
                        "module requested authentication again after success; retry"
                    )

                challenge = data
                if stage == WAITING_FOR_MODE:
                    continue
                if self.mode is None:
                    self._send(AUTH_MODE)
                    stage = WAITING_FOR_MODE
                else:
                    self._answer_challenge(challenge)
                    stage = WAITING_FOR_AUTH

            elif response == AUTH_MODE and stage == WAITING_FOR_MODE:
                if not data:
                    raise ValueError("empty mode response")
                self.mode = data[0] & 3
                self._answer_challenge(challenge)
                stage = WAITING_FOR_AUTH

            elif response == AUTH_ACCEPTED and stage == WAITING_FOR_AUTH:
                stage = AUTH_COMPLETE
                self._send(command)

        raise OSError("too many protocol responses")

    def _command(self, command):
        try:
            self._connect()
            self._exchange(command)
        except Exception:
            self.close()
            raise

    def lock(self):
        self._command(LOCK)

    def unlock(self):
        self._command(UNLOCK)

    def close(self):
        notifications, self.notifications = self.notifications, None
        conn, self.conn = self.conn, None
        self.characteristic = None
        self.buffer = bytearray()
        self.mode = None
        try:
            if notifications is not None:
                notifications.deinit()
        finally:
            if conn is not None and conn.connected:
                conn.disconnect()
