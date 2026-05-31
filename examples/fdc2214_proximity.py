# SPDX-License-Identifier: MIT
# Proximity / presence demo: establish a baseline frequency on CH0, then report
# the shift as something approaches the sensor electrode. Frequency drops as
# capacitance rises, so we watch for a negative delta beyond a threshold.

import time
from machine import Pin, I2C
from protocentral_fdc2214 import FDC2214

i2c = I2C(0, scl=Pin(7), sda=Pin(6), freq=400000)

fdc = FDC2214(i2c)
fdc.configure_defaults()
fdc.start()

# Baseline: average a few readings with nothing near the sensor.
time.sleep(0.5)
samples = []
for _ in range(20):
    samples.append(fdc.read_frequency_hz(0))
    time.sleep(0.02)
baseline = sum(samples) / len(samples)
print("baseline f = {:.1f} Hz".format(baseline))

THRESHOLD_HZ = baseline * 0.0005   # 0.05% shift; tune for your electrode

while True:
    f = fdc.read_frequency_hz(0)
    delta = f - baseline
    near = delta < -THRESHOLD_HZ
    print("f={:12.1f} Hz  delta={:+10.1f} Hz  {}".format(
        f, delta, "** NEAR **" if near else ""))
    time.sleep(0.1)
