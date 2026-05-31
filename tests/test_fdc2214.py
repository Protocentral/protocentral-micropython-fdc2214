# SPDX-License-Identifier: MIT
# Mocked-bus unit tests for the FDC2214 MicroPython driver.
# Runs on desktop CPython: `python -m pytest` (or just `python tests/test_fdc2214.py`).
#
# A FakeI2C emulates machine.I2C's readfrom_mem/writeto_mem against a 16-bit
# big-endian register file, so we can assert config words and conversion math
# without hardware.

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import protocentral_fdc2214 as drv
from protocentral_fdc2214 import (
    FDC2214, MANUFACTURER_ID, DEVICE_ID, FIN_SEL_HIGH_FREQ,
)


class FakeI2C:
    def __init__(self):
        self.regs = {}
        # preload IDs so is_connected() passes
        self._store(0x7E, MANUFACTURER_ID)
        self._store(0x7F, DEVICE_ID)
        self.writes = []  # (reg, value) history

    def _store(self, reg, value):
        self.regs[reg] = bytes([(value >> 8) & 0xFF, value & 0xFF])

    def readfrom_mem(self, addr, reg, n):
        return self.regs.get(reg, b"\x00\x00")[:n]

    def writeto_mem(self, addr, reg, buf):
        value = (buf[0] << 8) | buf[1]
        self.regs[reg] = bytes(buf)
        self.writes.append((reg, value))


def test_detects_device():
    fdc = FDC2214(FakeI2C())
    assert fdc.manufacturer_id() == MANUFACTURER_ID
    assert fdc.device_id() == DEVICE_ID


def test_missing_device_raises():
    bus = FakeI2C()
    bus._store(0x7F, 0x0000)  # wrong device id
    try:
        FDC2214(bus)
        assert False, "expected OSError"
    except OSError:
        pass


def test_configure_defaults_writes_expected_words():
    bus = FakeI2C()
    fdc = FDC2214(bus)
    bus.writes.clear()
    fdc.configure_defaults()
    w = dict(bus.writes)
    # per-channel reference count max, settle, clock dividers, drive
    assert w[0x08] == 0xFFFF                     # RCOUNT_CH0
    assert w[0x10] == 0x000A                     # SETTLECOUNT_CH0
    assert w[0x14] == (FIN_SEL_HIGH_FREQ | 1)    # CLOCK_DIV_CH0
    assert w[0x1E] == (0x0F << 11)               # DRIVE_CURRENT_CH0
    assert w[0x19] == 0x0000                     # ERROR_CONFIG
    assert w[0x1B] == (0x0000 | 0x0208 | 0x0005) # MUX_CONFIG
    assert w[0x1A] == (0x1001 | 0x2000)          # CONFIG with SLEEP_EN


def test_start_clears_sleep():
    bus = FakeI2C()
    fdc = FDC2214(bus)
    fdc.configure_defaults()
    bus.writes.clear()
    fdc.start()
    reg, val = bus.writes[-1]
    assert reg == 0x1A
    assert (val & 0x2000) == 0  # SLEEP_EN cleared


def test_frequency_and_capacitance_math():
    bus = FakeI2C()
    fdc = FDC2214(bus)
    fdc.configure_defaults()  # CH0 clock div = HIGH_FREQ | 1 -> fin_divider 2, fref_div 1
    # Pick a raw value and store it in DATA_MSB/LSB for CH0.
    raw = 0x0800000  # 2^23
    bus._store(0x00, (raw >> 16) & 0x0FFF)  # MSB (12 data bits)
    bus._store(0x01, raw & 0xFFFF)          # LSB
    f = fdc.read_frequency_hz(0)
    expected_f = (raw / 268435456.0) * drv.INTERNAL_OSC_HZ * 2.0
    assert math.isclose(f, expected_f, rel_tol=1e-9)
    c = fdc.read_capacitance_pf(0, 18.0)
    L = 18.0e-6
    expected_c = (1.0 / (L * (2 * math.pi * f) ** 2)) * 1e12
    assert math.isclose(c, expected_c, rel_tol=1e-9)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
    print("ALL PASSED")
