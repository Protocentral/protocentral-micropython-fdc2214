ProtoCentral FDC2214 capacitance-to-digital converter breakout board
====================================================================

MicroPython driver for the [ProtoCentral FDC2214 breakout board](https://protocentral.com/), a 4-channel, 28-bit capacitance-to-digital converter from Texas Instruments.

The FDC2214 measures capacitance by sensing the resonant frequency of an external LC tank attached to each channel. This makes it well suited to:

- Proximity / touch sensing
- Gesture detection
- Liquid level sensing (contact and non-contact)
- Material analysis (e.g. fluid identification)
- Metal / thickness detection
- Position / displacement sensing

This driver is ported from, and kept in lockstep with, the [ProtoCentral FDC2214 Arduino library](https://github.com/Protocentral/protocentral_fdc2214_arduino) — the register map and conversion math are the single source of truth.

## Install

```bash
mpremote mip install github:Protocentral/protocentral-micropython-fdc2214
```

Or on a Wi-Fi-connected board:

```python
import mip
mip.install("github:Protocentral/protocentral-micropython-fdc2214")
```

## Hardware Setup

The ProtoCentral breakout pulls the ADDR pin HIGH on-board, so the default I2C address is `0x2B`. Tying ADDR to GND selects `0x2A`. The easiest way to wire it is a Qwiic / STEMMA QT cable to your board's Qwiic port — that carries all four I²C lines.

| FDC2214 pin | Board connection    | Function       |
|:-----------:|:-------------------:|:--------------:|
| GND         | GND                 | Ground         |
| VCC         | 3.3V                | Power          |
| SDA         | SDA                 | I²C data       |
| SCL         | SCL                 | I²C clock      |
| ADDR        | GND or VDD          | Address select |
| INTB        | (optional) any GPIO | Data-ready IRQ |

Each `INxA / INxB` pair connects to your sensor LC tank. Refer to the datasheet for tank design guidelines.

## Quick start

```python
from machine import Pin, I2C
from protocentral_fdc2214 import FDC2214

i2c = I2C(0, scl=Pin(7), sda=Pin(6), freq=400000)   # set pins for your board
fdc = FDC2214(i2c)            # raises OSError if not detected
fdc.configure_defaults()      # max resolution, high-freq path, mid drive current
fdc.start()                   # wake from sleep, begin conversions

print(fdc.read_raw_channel(0))                  # 28-bit raw
print(fdc.read_frequency_hz(0))                 # sensor resonant frequency, Hz
print(fdc.read_capacitance_pf(0, 18.0))         # pF, given an 18 µH tank inductor
```

The `inductance_uH` argument must match the inductor fitted to that channel on your breakout (ProtoCentral ships 18 µH by default).

## API summary

| Method                                          | Purpose                                         |
|-------------------------------------------------|-------------------------------------------------|
| `FDC2214(i2c, address=0x2B)`                    | Construct; verifies Manufacturer/Device ID      |
| `configure_defaults()`                          | Sensible defaults for capacitive sensing        |
| `set_reference_count`, `set_settle_count`       | Per-channel timing                              |
| `set_clock_dividers`, `set_drive_current`       | Per-channel input path and tank drive           |
| `set_autoscan`, `set_deglitch`                  | Sequencing and noise filter                     |
| `start()` / `stop()`                            | Wake / put device to sleep                      |
| `read_raw_channel(ch)`                          | 28-bit raw data                                 |
| `read_frequency_hz(ch)`                         | Sensor frequency in Hz                          |
| `read_capacitance_pf(ch, inductance_uH)`        | Capacitance in pF given inductance in µH        |
| `read_status()` / `is_data_ready(ch)`           | Conversion status                               |
| `read_register`, `write_register`               | Raw register access                             |

For an external reference clock, call `set_reference_clock_external(True)` and `set_reference_clock_hz(<hz>)` so frequency conversion uses the right reference.

## Examples

| Example                       | What it shows                                                      |
|-------------------------------|--------------------------------------------------------------------|
| `fdc2214_simpletest.py`       | Single-channel read on CH0: raw, frequency, capacitance            |
| `fdc2214_4channel_scan.py`    | All 4 channels via autoscan                                        |
| `fdc2214_proximity.py`        | Auto-baseline + threshold trip for proximity/touch                 |

Copy the driver to the board and run an example with `mpremote`:

```bash
mpremote fs cp protocentral_fdc2214.py :
mpremote run examples/fdc2214_simpletest.py
```

## Tested on

Raspberry Pi Pico (RP2040) and ESP32. Requires MicroPython v1.20+.

## License

Software MIT, documentation CC BY-SA 4.0 — see [`LICENSE.md`](LICENSE.md).
