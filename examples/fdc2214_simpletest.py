# SPDX-License-Identifier: MIT
# Single-channel FDC2214 read: raw, frequency, capacitance.
# Wire the breakout to the board's Qwiic port. Set scl/sda for your board.

import time
from machine import Pin, I2C
from protocentral_fdc2214 import FDC2214

# RP2040 (e.g. SparkFun Thing Plus RP2040): I2C0 on the Qwiic bus.
i2c = I2C(0, scl=Pin(6), sda=Pin(5), freq=400000)

fdc = FDC2214(i2c)            # raises OSError if not detected
fdc.configure_defaults()
fdc.start()

INDUCTANCE_UH = 18.0          # the LC-tank inductor fitted on your breakout

while True:
    raw = fdc.read_raw_channel(0)
    freq = fdc.read_frequency_hz(0)
    cap = fdc.read_capacitance_pf(0, INDUCTANCE_UH)
    print("CH0  raw={:>10}  f={:>12.1f} Hz  C={:.4f} pF".format(raw, freq, cap))
    time.sleep(0.5)
