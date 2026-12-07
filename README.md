# NFC dongle

> "My laptop keyboard is fried. I can't type my LUKS password anymore. What am I to do?"\
> ~~"Build Bluetooth into your initramfs"~~ *NO! Why would I want to do that?!*\
> "Obviously, the solution is something that can type my password like a keyboard; for example: a keyboard."\
> "But... why do I have to type my complex password myself?"

Enter: the NFC dongle. A Raspberri Pi Pico 2 W + CircuitPython + PN532 and you've now got a little dongle to transfer passwords (or really any string) directly from your phone to your computer with NFC - as long as you've got a free USB port.

**Killer feature:** the Pico types the password as if it were a *proper* USB keyboard! Thus, if you can plug in a USB keyboard, you can plug in the Pico. So it works on LUKS right out of the box by virtue of, well, being able to use a USB keyboard! :)

The current setup in this project expects you to pass messages using a proprietary protocol that our hacked up Android app can speak. You can find both in this repository.

Semester project for CS 578 Wireless Networks.

As an additional little feature at the suggestion of my friend, it can also unlock and lock your car, thanks to [our rival UCSD](https://www.kpbs.org/news/public-safety/2026/07/30/ucsd-researchers-discover-flaw-in-karr-anti-theft-system-affecting-millions-of-socal-drivers). This feature is currently **untested** as-is (because we tested it on MicroPython and it DID work, but we had to port it to CircuitPython for this project and found that CircuitPython is really, really lacking in BLE support for the Pico 2 W).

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

Check the underside of the Pico for the pin labels. With the Pico's USB connector oriented up and chip side up, the left column counts 1 to 20 from top to bottom and the right column counts 21 to 40 from bottom to top. Thus, GP4 and GP5 are pins 6 and 7 (unforunate numbers - I'm sorry I didn't intend this) and 3V3(OUT) is pin 36 and GND is pin 38, respectively.

Enable I2C mode on PN532, which for the little red one I have is 1 ON and switch 2 OFF. Your module may differ, so, unforunately, you might have to actually read the board.

## Installation

### Installing CircuitPython on the Pico

1. Download the CircuitPython `.uf2` for the Pico 2 W from [CircutPython's official site](https://circuitpython.org/board/raspberry_pi_pico2_w/). Ensure that you use the **11.0 beta** which contains the `hmac` library that this program needs.
    - For car management, you will need a modified version of the CircuitPython 11.0 beta **Zephyr** release (because standard apparently doesn't support the Pico 2 W's Bluetooth radio). You can find one [Tyeth's fork of CircuitPython on GitHub](https://github.com/tyeth/zephyr/tree/cyw43-shared-bus-ble) BUT you will need to ALSO modify that to enable the `hmac` inclusion because apparently CircuitPython only enabled it for the standard release for whatever reason.
2. Hold BOOTSEL and plug the Pico in. A drive named RP2350 should appear.
3. Copy the `.uf2` onto that drive. The drive should eventually remount as CIRCUITPY.

### Loading the program onto the Pico

Copy `code.py`, `phone_nfc.py`, `protocol.py`, `protocol_v1.py`, `protocol_const.py` and the `lib` folder to the root of CIRCUITPY. Once completed, re-plug the Pico into the computer. The program should then start.

To view the console log for the Pico, you can install the Python command line tool `mpremote`, then run the command `mpremote repl`. You can alternatively start the program by using `Ctrl-C` then `Ctrl-D` in the shell that `mpremote repl` creates.

## Usage

1. Load a message onto the Android app
2. Focus a text field on your target computer in which the Pico is plugged
3. Tap your phone onto the plugged Pico's NFC reader
4. Watch it type!

The Pico types the message using a US keyboard layout. To send another message, you must first remove the phone from the reader.

Due to our proprietary protocol's chunking limitations, the text limit is 63,742 UTF-8 bytes in plain mode, or 63,686 bytes in encrypted mode. Assuming ASCII characters, in word count, this is roughly 10,000 to 12,000 words. If your password is literally a novella, you may want to send your password in multiple discrete messages.
