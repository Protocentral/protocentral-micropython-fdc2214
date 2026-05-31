# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: Copyright (c) 2026 Ashwin Whitchurch, ProtoCentral Electronics
#
# MicroPython driver for the ProtoCentral FDC2214 4-channel, 28-bit
# capacitance-to-digital converter breakout (LC-resonant).
#
# Ported from the ProtoCentral Arduino library (single source of truth):
#   https://github.com/Protocentral/protocentral_fdc2214_arduino
#
# The FDC2214 measures capacitance by sensing the resonant frequency of an
# external LC tank attached to each channel. You must know the tank inductance
# (in microhenries) to convert a frequency reading into picofarads.

import time

# ----------------------------------------------------------------- I2C addresses
FDC2214_I2C_ADDR_0 = 0x2A  # ADDR pin tied to GND
FDC2214_I2C_ADDR_1 = 0x2B  # ADDR pin tied to VDD (ProtoCentral board default)

# ----------------------------------------------------------------- register map
_REG_DATA_MSB_CH0 = 0x00
_REG_DATA_LSB_CH0 = 0x01
_REG_RCOUNT_CH0 = 0x08
_REG_OFFSET_CH0 = 0x0C
_REG_SETTLECOUNT_CH0 = 0x10
_REG_CLOCK_DIV_CH0 = 0x14
_REG_STATUS = 0x18
_REG_ERROR_CONFIG = 0x19
_REG_CONFIG = 0x1A
_REG_MUX_CONFIG = 0x1B
_REG_RESET_DEV = 0x1C
_REG_DRIVE_CURRENT_CH0 = 0x1E
_REG_MANUFACTURER_ID = 0x7E
_REG_DEVICE_ID = 0x7F

MANUFACTURER_ID = 0x5449  # "TI"
DEVICE_ID = 0x3055        # FDC2214 / FDC2212 (28-bit)

# ----------------------------------------------------------------- STATUS bits
_STATUS_CH_UNREAD = (0x0008, 0x0004, 0x0002, 0x0001)  # CH0..CH3

# ----------------------------------------------------------------- data masks
_DATA_MASK_28BIT = 0x0FFFFFFF

# ----------------------------------------------------------------- MUX_CONFIG
AUTOSCAN_DISABLED = 0x0000
AUTOSCAN_ENABLED = 0x8000
RR_SEQ_CH0_CH1 = 0x0000
RR_SEQ_CH0_CH1_CH2 = 0x2000
RR_SEQ_ALL = 0x4000
_MUX_RESERVED = 0x0208
DEGLITCH_1MHZ = 0x0001
DEGLITCH_3_3MHZ = 0x0004
DEGLITCH_10MHZ = 0x0005
DEGLITCH_33MHZ = 0x0007

# ----------------------------------------------------------------- CONFIG
_CONFIG_SLEEP_EN = 0x2000
_CONFIG_REF_CLK_EXT = 0x0400
_CONFIG_HIGH_CURRENT = 0x0080
_CONFIG_RESERVED = 0x1001  # datasheet-required reserved bits

# ----------------------------------------------------------------- CLOCK_DIVIDERS
FIN_SEL_LOW_FREQ = 0x1000   # sensor < 8.75 MHz, divider = 1
FIN_SEL_HIGH_FREQ = 0x2000  # sensor 0.01 - 10 MHz, divider = 2

# ----------------------------------------------------------------- reference osc
INTERNAL_OSC_HZ = 43400000.0

_TWO_PI = 6.283185307179586


class FDC2214:
    """Driver for the ProtoCentral FDC2214 capacitance-to-digital breakout.

    Example:
        from machine import Pin, I2C
        from protocentral_fdc2214 import FDC2214
        i2c = I2C(0, scl=Pin(7), sda=Pin(6))
        fdc = FDC2214(i2c)
        fdc.configure_defaults()
        fdc.start()
        print(fdc.read_capacitance_pf(0, inductance_uH=18.0))
    """

    def __init__(self, i2c, address=FDC2214_I2C_ADDR_1):
        self.i2c = i2c
        self.address = address
        self._f_ref_hz = INTERNAL_OSC_HZ
        # cached per-channel CLOCK_DIVIDERS so frequency conversion knows the divider
        self._clock_div = [FIN_SEL_HIGH_FREQ | 0x0001] * 4
        self._config = 0
        self._mux_config = 0
        self._buf2 = bytearray(2)  # reused for register I/O
        if not self.is_connected():
            raise OSError("FDC2214 not found at 0x%02X" % address)

    # ------------------------------------------------------------- raw register I/O
    def read_register(self, reg):
        """Read a 16-bit big-endian register."""
        data = self.i2c.readfrom_mem(self.address, reg, 2)
        return (data[0] << 8) | data[1]

    def write_register(self, reg, value):
        """Write a 16-bit big-endian register."""
        self._buf2[0] = (value >> 8) & 0xFF
        self._buf2[1] = value & 0xFF
        self.i2c.writeto_mem(self.address, reg, self._buf2)

    # ------------------------------------------------------------- lifecycle
    def is_connected(self):
        try:
            return (self.read_register(_REG_MANUFACTURER_ID) == MANUFACTURER_ID and
                    self.read_register(_REG_DEVICE_ID) == DEVICE_ID)
        except OSError:
            return False

    def reset(self):
        self.write_register(_REG_RESET_DEV, 0x8000)  # bit15 soft reset, auto-clears
        time.sleep_ms(2) if hasattr(time, "sleep_ms") else time.sleep(0.002)

    def device_id(self):
        return self.read_register(_REG_DEVICE_ID)

    def manufacturer_id(self):
        return self.read_register(_REG_MANUFACTURER_ID)

    # ------------------------------------------------------------- per-channel config
    def set_reference_count(self, ch, rcount):
        self.write_register(_REG_RCOUNT_CH0 + ch, rcount & 0xFFFF)

    def set_settle_count(self, ch, scount):
        self.write_register(_REG_SETTLECOUNT_CH0 + ch, scount & 0xFFFF)

    def set_offset(self, ch, offset):
        self.write_register(_REG_OFFSET_CH0 + ch, offset & 0xFFFF)

    def set_clock_dividers(self, ch, fin_sel, fref_div):
        # bits[13:12] CHx_FIN_SEL, bits[9:0] CHx_FREF_DIVIDER (>=1)
        if fref_div == 0:
            fref_div = 1
        v = (fin_sel & 0x3000) | (fref_div & 0x03FF)
        self._clock_div[ch] = v
        self.write_register(_REG_CLOCK_DIV_CH0 + ch, v)

    def set_drive_current(self, ch, idrive_5bit):
        # bits[15:11] IDRIVE (0..31)
        v = (idrive_5bit & 0x1F) << 11
        self.write_register(_REG_DRIVE_CURRENT_CH0 + ch, v)

    # ------------------------------------------------------------- device-wide config
    def set_active_channel(self, ch):
        self._config &= ~0xC000
        self._config |= (ch & 0x03) << 14
        self._write_config()

    def set_autoscan(self, enable, rr_sequence=RR_SEQ_ALL):
        self._mux_config &= ~(0x8000 | 0x6000)
        if enable:
            self._mux_config |= AUTOSCAN_ENABLED | (rr_sequence & 0x6000)
        self._write_mux_config()

    def set_deglitch(self, deglitch_field):
        self._mux_config &= ~0x0007
        self._mux_config |= (deglitch_field & 0x0007)
        self._write_mux_config()

    def set_reference_clock_external(self, external):
        if external:
            self._config |= _CONFIG_REF_CLK_EXT
        else:
            self._config &= ~_CONFIG_REF_CLK_EXT
        self._write_config()

    def set_high_current_drive(self, enable):
        if enable:
            self._config |= _CONFIG_HIGH_CURRENT
        else:
            self._config &= ~_CONFIG_HIGH_CURRENT
        self._write_config()

    def set_reference_clock_hz(self, hz):
        if hz > 0:
            self._f_ref_hz = float(hz)

    # ------------------------------------------------------------- defaults
    def configure_defaults(self):
        """Sensible config for general-purpose capacitive sensing.

        Max reference count for resolution, generous settle, high-freq input
        path (sensor up to 10 MHz), reference divider 1, mid-range drive.
        Leaves the device asleep; call start() to begin conversions.
        """
        for ch in range(4):
            self.set_reference_count(ch, 0xFFFF)
            self.set_settle_count(ch, 0x000A)
            self.set_offset(ch, 0x0000)
            self.set_clock_dividers(ch, FIN_SEL_HIGH_FREQ, 0x0001)
            self.set_drive_current(ch, 0x0F)
        self.write_register(_REG_ERROR_CONFIG, 0x0000)
        self._mux_config = AUTOSCAN_DISABLED | _MUX_RESERVED | DEGLITCH_10MHZ
        self._write_mux_config()
        self._config = _CONFIG_RESERVED | _CONFIG_SLEEP_EN  # ACTIVE_CH0 = 0x0000
        self._write_config()
        return True

    def start(self):
        self._config &= ~_CONFIG_SLEEP_EN
        self._write_config()

    def stop(self):
        self._config |= _CONFIG_SLEEP_EN
        self._write_config()

    # ------------------------------------------------------------- data access
    def is_data_ready(self, ch):
        return (self.read_status() & _STATUS_CH_UNREAD[ch]) != 0

    def read_raw_channel(self, ch):
        """28-bit raw conversion result for a channel (0 if not ready / error)."""
        msb = self.read_register(_REG_DATA_MSB_CH0 + ch * 2)
        lsb = self.read_register(_REG_DATA_LSB_CH0 + ch * 2)
        raw = ((msb & 0x0FFF) << 16) | lsb
        return raw & _DATA_MASK_28BIT

    def read_frequency_hz(self, ch):
        """Sensor resonant frequency in Hz: (raw/2^28) * (f_ref/fref_div) * fin_divider."""
        raw = self.read_raw_channel(ch)
        if raw == 0:
            return 0.0
        cdiv = self._clock_div[ch]
        fref_div = cdiv & 0x03FF
        if fref_div == 0:
            fref_div = 1
        ch_fin_divider = 2.0 if (cdiv & 0x3000) == FIN_SEL_HIGH_FREQ else 1.0
        f_ref = self._f_ref_hz / fref_div
        return (raw / 268435456.0) * f_ref * ch_fin_divider

    def read_capacitance_pf(self, ch, inductance_uH):
        """Capacitance in pF from the resonant frequency and known tank inductance.

        C = 1 / (L * (2*pi*f)^2). Returns 0.0 on an invalid reading.
        """
        f = self.read_frequency_hz(ch)
        if f <= 0.0 or inductance_uH <= 0.0:
            return 0.0
        L = inductance_uH * 1e-6
        w = _TWO_PI * f
        return (1.0 / (L * w * w)) * 1e12

    # ------------------------------------------------------------- status
    def read_status(self):
        return self.read_register(_REG_STATUS)

    def read_error_config(self):
        return self.read_register(_REG_ERROR_CONFIG)

    # ------------------------------------------------------------- private
    def _write_config(self):
        self.write_register(_REG_CONFIG, self._config)

    def _write_mux_config(self):
        self.write_register(_REG_MUX_CONFIG, self._mux_config)
