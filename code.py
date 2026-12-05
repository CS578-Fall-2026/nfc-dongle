import time

import board
import busio
import usb_hid
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keyboard_layout_us import KeyboardLayoutUS
from adafruit_pn532.i2c import PN532_I2C

from phone_nfc import (
    MAX_APDU_PAYLOAD_BYTES,
    read_phone_payload,
    wait_for_phone,
    wait_for_phone_removed,
)
from protocol import INSTRUCTION_UNLOCK, PROTOCOL_HEADER_LENGTH, decode_request

# remove version and instruction bytes from the APDU payload.
MAX_MESSAGE_BYTES = MAX_APDU_PAYLOAD_BYTES - PROTOCOL_HEADER_LENGTH


def type_message(message):
    print("Typing message...")
    keyboard = Keyboard(usb_hid.devices)
    layout = KeyboardLayoutUS(keyboard)
    layout.write(message)
    print("Message typed.")


def main():
    # connect Pico gp5 slot to the pn532 clock pin (SCL) and gp4 slot to its data pin (SDA).
    # which are what the pn532 should be physically connected to so we can get the pn532's
    # clock (on gp5) and data (on gp4) signals.
    i2c = busio.I2C(board.GP5, board.GP4)
    pn532 = PN532_I2C(i2c)
    pn532.SAM_configuration()

    while True:
        print("Dongle ready to receive phone commands.")

        phone_uid = wait_for_phone(pn532)
        print("Phone detected:", ":".join("%02X" % byte for byte in phone_uid))
        
        # i'm not sure why we need this sleep but this was what my teammate included
        # i guess to make the user hold the phone still for a bit?
        time.sleep(0.5)

        try:
            payload = read_phone_payload(pn532)
            instruction, message = decode_request(payload, MAX_MESSAGE_BYTES)
            if message is not None:
                # types keystrokes to the computer's focused text field
                # assuming that the computer has a text field focused of course.
                # android app will need to translate the \n to a newline byte
                # in which the library we use will automatically type for smashing enter
                type_message(message)
            elif instruction == INSTRUCTION_UNLOCK:
                print("TODO: unlock vehicle.")
            else:
                print("TODO: lock vehicle.")
        except (ValueError, RuntimeError, OSError) as error:
            print("Could not process phone request:", error)

        # debounce so we don't keep typing the same message.
        print("Awaitng phone to be Removed.")
        wait_for_phone_removed(pn532)


main()
