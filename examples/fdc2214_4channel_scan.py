# SPDX-License-Identifier: MIT
# Continuous 4-channel scan using the FDC2214 autoscan (round-robin) mode.

import time
from machine import Pin, I2C
from protocentral_fdc2214 import FDC2214, RR_SEQ_ALL

i2c = I2C(0, scl=Pin(7), sda=Pin(6), freq=400000)

fdc = FDC2214(i2c)
fdc.configure_defaults()
fdc.set_autoscan(True, RR_SEQ_ALL)   # cycle CH0->CH1->CH2->CH3
fdc.start()

INDUCTANCE_UH = 18.0

while True:
    caps = [fdc.read_capacitance_pf(ch, INDUCTANCE_UH) for ch in range(4)]
    print("  ".join("CH{}={:8.4f}pF".format(ch, caps[ch]) for ch in range(4)))
    time.sleep(0.5)
