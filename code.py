import board
import busio
import usb_hid
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keyboard_layout_us import KeyboardLayoutUS
from adafruit_pn532.i2c import PN532_I2C

from car_initializer import control_vehicle
from phone_nfc import (
    NoPhoneRequest,
    read_phone_payload,
    wait_for_phone,
    wait_for_phone_removed,
)
from protocol import decode_request
from protocol_const import (
    INSTRUCTION_LOCK,
    INSTRUCTION_MESSAGE,
    INSTRUCTION_UNLOCK,
    PROTOCOL_VERSION,
    PROTOCOL_VERSION_V1,
)

INSTRUCTION_NAMES = {
    INSTRUCTION_MESSAGE: "type message",
    INSTRUCTION_UNLOCK: "unlock vehicle",
    INSTRUCTION_LOCK: "lock vehicle",
}

PROTOCOL_NAMES = {
    PROTOCOL_VERSION: "plain",
    PROTOCOL_VERSION_V1: "super duper secure",
}


def type_message(message):
    """
    Types the message into the computer's focused text field.
    Expected input is a UTF-8 encoded string.
    """
    print("Typing message...")
    keyboard = Keyboard(usb_hid.devices)
    layout = KeyboardLayoutUS(keyboard)
    layout.write(message)
    print("Message typed.")


def main():
    # connect Pico gp5 slot to the pn532 clock pin (SCL) and gp4 slot to its data pin (SDA).
    # which are what the pn532 should be physically connected to so we can get the pn532's
    # clock (on gp5) and data (on gp4) signals.
    i2c = board.I2C0() if hasattr(board, "I2C0") else busio.I2C(board.GP5, board.GP4)
    pn532 = PN532_I2C(i2c)
    pn532.SAM_configuration()

    print("Dongle ready to receive phone commands.")

    while True:
        phone_uid = wait_for_phone(pn532)

        try:
            payload = read_phone_payload(pn532)

            # log the phone's uid
            print(
                "Phone request received:", ":".join("%02X" % byte for byte in phone_uid)
            )
            instruction, message = decode_request(payload)

            # log the protocol and instruction
            protocol_name = PROTOCOL_NAMES[payload[0]]
            instruction_name = INSTRUCTION_NAMES[instruction]
            print("protocol: %s, instruction: %s" % (protocol_name, instruction_name))

            if message is not None:
                # types keystrokes to the computer's focused text field
                # assuming that the computer has a text field focused of course.
                # android app will need to translate the \n to a newline byte
                # in which the library we use will automatically type for smashing enter
                type_message(message)
            else:
                # zephyr firmware should in theory allow us to use the BLE
                # on the Pico 2 W. the standard circuitpython firmware does not.
                control_vehicle(instruction)

        except NoPhoneRequest:
            pass
        except (ImportError, ValueError, RuntimeError, OSError) as error:
            print("Could not process phone request:", error)

        wait_for_phone_removed(pn532)


main()
