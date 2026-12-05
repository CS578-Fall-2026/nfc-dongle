# NFC dongle

CircuitPython on a Raspberry Pi Pico 2 W. It reads requests from an Android NFC app and types messages as a USB keyboard.

## Parts

- Raspberry Pi Pico 2 W
- PN532 module
- Four jumper wires
- USB cable from the Pico to a computer

## Wiring

| Pico label | Pico pin number | PN532 pin |
| --- | --- | --- |
| 3V3(OUT) | 36 | VCC |
| GND | 38 | GND |
| GP4 | 6 | SDA |
| GP5 | 7 | SCL |

The labels are printed on the underside of the Pico. Hold the Pico with the USB connector at the top and the chip side up. The left column counts 1 to 20 from top to bottom, so GP4 and GP5 are pins 6 and 7. The right column counts 21 to 40 from bottom to top, so 3V3(OUT) is pin 36 and GND is pin 38.

Set the mode switches on the PN532 module for I2C. On most modules that means switch 1 ON and switch 2 OFF. If the board prints the settings, follow what it says for I2C.

## Installing CircuitPython

1. Download the CircuitPython `.uf2` for the Pico 2 W from https://circuitpython.org/board/raspberry_pi_pico2_w/.
2. Hold BOOTSEL and plug the Pico in. A drive named RP2350 appears.
3. Copy the `.uf2` onto that drive. The drive comes back as CIRCUITPY.

## Copying the program

Copy `code.py`, `phone_nfc.py`, `protocol.py`, and the `lib` folder to the root of CIRCUITPY. The `lib` folder contains the Adafruit HID, PN532, and BusDevice libraries.

## Running

Focus a text field on the computer, then tap the Android phone on the reader. The Pico types the message using a US keyboard layout. Remove the phone before sending another message.

The Android app's successful `READ_MESSAGE` reply contains a version byte (`00`), an instruction byte (`00` for text), the UTF-8 text, and the APDU status `90 00`. For example, `00 00 68 69 90 00` types `hi`. The text limit is 248 bytes with the current reader setting. Instructions `01` and `02` are reserved for unlock and lock and currently only print a diagnostic.
