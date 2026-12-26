"""External 433 MHz temperature/humidity sensors via M5Stack Cap CC1101 (offline).

Packet formats follow the descriptions in the rtl_433 project.

Cap wiring as used by the open ZeroSub project: CC1101 on spidev0.1, data on
GPIO15, antenna switch GPIO14 + CC1101 GDO2, power GPIO26 + ext_5v_out.
"""
import threading
import time
import traceback
from datetime import timedelta

SPI_BUS, SPI_CS = 0, 1
GPIO_CHIP = "/dev/gpiochip0"
PIN_GDO0, PIN_SW0, PIN_POWER = 15, 14, 26
EXT5V = "/sys/class/leds/ext_5v_out/brightness"
FREQ_HZ, FREQ_WH31, XTAL_HZ = 433920000, 868350000, 26000000

# name shown in the UI -> (protocols, number of channels)
SENSORS = {
    "Off": ((), 0),
    "Hama EWS-800": (("ews", "nexus"), 4),           # protocol not confirmed
    "AcuRite 06044M": (("acurite",), 3),             # Tower format assumed
    "Oregon THGR810/THGN132N": (("oregon",), 3),
    "La Crosse TX141TH": (("lacrosse",), 3),
    "Ecowitt WN31/WH31 (868)": (("wh31",), 8),       # FSK, 868.35 MHz
    "Ecowitt WN31/WH31 (433)": (("wh31_433",), 8),   # FSK, 433.92 MHz
    "Prologue / Nexus": (("prologue", "nexus"), 4),
    "FanJu FJ3378/FJ3390": (("prologue", "nexus", "ews"), 3),  # not confirmed
    "EWS/S3318P": (("ews",), 4),
}
ALIASES = {"Nexus 433": "Prologue / Nexus",
           "Ecowitt WN31/WH31": "Ecowitt WN31/WH31 (868)"}
# PPM: (short gap, long gap, end-of-frame gap), us
PPM = {"nexus": (1000, 2000, 3000), "ews": (2000, 4000, 6000), "prologue": (2000, 4000, 7000)}
# PWM: (short pulse = 0, long pulse = 1, end-of-frame gap), us
PWM = {"acurite": (220, 408, 1500), "lacrosse": (208, 417, 1700)}


def crc4(data):
    rem = 0
    for byte in data:
        rem ^= byte
        for _ in range(8):
            rem = ((rem << 1) ^ 0x30 if rem & 0x80 else rem << 1) & 0xFF
    return rem >> 4


def crc8(data, poly=0x31):
    rem = 0
    for byte in data:
        rem ^= byte
        for _ in range(8):
            rem = ((rem << 1) ^ poly if rem & 0x80 else rem << 1) & 0xFF
    return rem


def lfsr_digest8_reflect(data, gen=0x31, key=0xF4):
    total = 0
    for byte in reversed(data):
        for i in range(8):
            if (byte >> i) & 1:
                total ^= key
            key = ((key << 1) ^ gen if key & 0x80 else key << 1) & 0xFF
    return total


def _result(proto, sid, ch, temp, hum):
    if not -50 <= temp <= 70 or (hum is not None and not 1 <= hum <= 100):
        return None
    return f"{proto}:{sid}:{ch}", ch, round(temp, 1), hum


def decode_bits(proto, bits):
    """bits: '0101...' -> (sensor_id, channel, temp_c, humidity) or None."""
    n = len(bits)
    if proto == "nexus" and n == 36 and bits[24:28] == "1111":
        t = int(bits[12:24], 2)
        t = t - 4096 if t & 0x800 else t
        return _result(proto, int(bits[:8], 2), int(bits[10:12], 2) + 1, t / 10, int(bits[28:36], 2))
    if proto == "prologue" and n in (36, 37) and bits[:4] in ("1001", "0101"):
        t = int(bits[16:28], 2)
        t = t - 4096 if t & 0x800 else t
        return _result(proto, int(bits[4:12], 2), int(bits[14:16], 2) + 1, t / 10, int(bits[28:36], 2))
    if proto == "ews" and n == 42 and bits[:2] == "00":
        b = int(bits[2:], 2).to_bytes(5, "big")
        if (crc4(b[:4]) ^ (b[4] >> 4)) != (b[4] & 0x0F):
            return None
        raw = ((b[2] & 0x0F) << 8) | (b[2] & 0xF0) | (b[1] & 0x0F)
        return _result(proto, b[0], ((b[1] >> 4) & 3) + 1, ((raw - 900) * 0.1 - 32) / 1.8,
                       ((b[3] & 0x0F) << 4) | (b[3] >> 4))
    if proto == "acurite" and 56 <= n <= 58:
        b = int(bits[:56], 2).to_bytes(7, "big")
        ch = {0: 3, 2: 2, 3: 1}.get(b[0] >> 6)
        if (ch is None or sum(b[:6]) & 0xFF != b[6] or b[2] & 0x3F != 0x04
                or any(bin(x).count("1") & 1 for x in b[2:6])):
            return None
        raw = ((b[4] & 0x7F) << 7) | (b[5] & 0x7F)
        return _result(proto, ((b[0] & 0x3F) << 8) | b[1], ch, (raw - 1000) / 10, b[3] & 0x7F)
    if proto == "lacrosse" and n in (40, 41):
        b = int(bits[:40], 2).to_bytes(5, "big")
        if not b[0] or lfsr_digest8_reflect(b[:4]) != b[4]:
            return None
        raw = ((b[1] & 0x0F) << 8) | b[2]
        return _result(proto, b[0], ((b[1] >> 4) & 3) + 1, (raw - 500) / 10, b[3])
    return None


def decode_oregon(bits):
    """bits from the Manchester slicer -> result or None (v2.1 and v3)."""
    payload = None
    for sync in ("0101010110011001", "1010101010011001"):  # v2.1: doubled bits
        i = bits.find(sync)
        if i >= 0:
            raw, out = bits[i + 16:], []
            for k in range(0, len(raw) - 1, 2):
                if raw[k] == raw[k + 1]:
                    break
                out.append(raw[k + 1])
            payload = "".join(out)
            break
    if payload is None:  # v3
        i = bits.find("0000000000000101")
        if i < 0:
            return None
        payload = bits[i + 16:]
    # nibbles are sent LSB first
    nib = [int(payload[k:k + 4][::-1], 2) for k in range(0, len(payload) - 3, 4)]
    if len(nib) < 14:
        return None
    sid = (nib[0] << 12) | (nib[1] << 8) | (nib[2] << 4) | nib[3]
    has_hum = sid in (0x1D20, 0x1D30, 0xF8B4) or sid & 0xF0FF == 0xF024
    if not has_hum and sid != 0xEC40:
        return None
    end = 15 if has_hum else 12
    if len(nib) < end + 2 or sum(nib[:end]) & 0xFF != nib[end] | (nib[end + 1] << 4):
        return None
    if max(nib[8], nib[9], nib[10]) > 9:
        return None
    temp = (nib[10] * 100 + nib[9] * 10 + nib[8]) / 10
    if nib[11] & 0x08:
        temp = -temp
    hum = nib[13] * 10 + nib[12] if has_hum else None
    ch = 3 if nib[4] == 4 else nib[4]
    return _result("oregon", nib[5] | (nib[6] << 4), ch, temp, hum)


def decode_wh31(p):
    """7-byte FIFO packet after sync 2DD4."""
    if len(p) < 7 or p[0] not in (0x30, 0x37) or crc8(p[:6]) or sum(p[:6]) & 0xFF != p[6]:
        return None
    raw = ((p[2] & 0x03) << 8) | p[3]
    return _result("wh31", p[1], ((p[2] >> 4) & 7) + 1, (raw - 400) / 10, p[4])


class Decoder:
    """Feed (pulse_us, gap_us). Weakly checked formats must repeat within 3 s."""

    def __init__(self, protocols):
        self.protocols = protocols
        self.bits = {p: "" for p in protocols}
        self.man, self.since = "0", 0
        self.seen = {}

    def _confirm(self, proto, res, now):
        if not res or proto in ("acurite", "lacrosse", "oregon"):
            return res
        last = self.seen.get(res)
        self.seen = {k: t for k, t in self.seen.items() if now - t < 3}
        self.seen[res] = now
        return res if last is not None and now - last < 3 else None

    def feed(self, pulse, gap, now):
        found = None
        for p in self.protocols:
            if p == "oregon":
                found = self._manchester(pulse, gap) or found
                continue
            bits = self.bits[p]
            if p in PPM:
                short, long_, end = PPM[p]
                ok = 150 <= pulse <= 1000
                if ok and abs(gap - short) <= short * 0.3:
                    self.bits[p] = (bits + "0")[-64:]
                    continue
                if ok and abs(gap - long_) <= long_ * 0.25:
                    self.bits[p] = (bits + "1")[-64:]
                    continue
                done = ok and gap > end
            else:
                short, long_, end = PWM[p]
                mid = (short + long_) / 2
                if short * 0.6 <= pulse <= long_ * 1.25:
                    bits = (bits + ("0" if pulse < mid else "1"))[-64:]
                    if gap <= end:
                        self.bits[p] = bits
                        continue
                    done = True
                elif pulse > long_ * 1.3:  # sync pulse
                    done = True
                else:
                    bits, done = "", False
            self.bits[p] = ""
            if done and len(bits) >= 36:
                found = self._confirm(p, decode_bits(p, bits), now) or found
        return found

    def _manchester(self, pulse, gap, short=440):
        def add(bit):
            self.man = (self.man + bit)[-256:]
            self.since = 0
        if pulse > short * 2.6 or pulse < short * 0.4:
            bits, self.man, self.since = self.man, "0", 0
            return decode_oregon(bits) if len(bits) > 60 else None
        if pulse + self.since > short * 1.5:
            add("1")
        else:
            self.since += pulse
        if gap > 2400:
            bits, self.man, self.since = self.man, "0", 0
            return decode_oregon(bits) if len(bits) > 60 else None
        if gap + self.since > short * 1.5:
            add("0")
        else:
            self.since += gap
        return None


class Cap1101:
    """Minimal CC1101 receive-only driver (asynchronous OOK on GDO0)."""

    def __init__(self):
        self.spi = self.power = self.sw0 = self.rx = None
        self.ext5v_was_off = False

    def open(self):
        """True only if a CC1101 answers. Missing modules/hardware -> False."""
        try:
            import gpiod
            import spidev
            self.gpiod = gpiod
            try:
                with open(EXT5V) as f:
                    self.ext5v_was_off = int(f.read()) == 0
                if self.ext5v_was_off:
                    with open(EXT5V, "w") as f:
                        f.write("1")
            except (OSError, ValueError):
                pass
            self.power = self._output(PIN_POWER, 1)
            time.sleep(0.1)
            self.spi = spidev.SpiDev()
            self.spi.open(SPI_BUS, SPI_CS)
            self.spi.max_speed_hz, self.spi.mode = 500000, 0
            part = self.spi.xfer2([0xF0, 0])[1]
            version = self.spi.xfer2([0xF1, 0])[1]
            if part == 0x00 and version in (0x04, 0x14, 0x17):
                return True
        except Exception:
            pass
        self.close()
        return False

    def _output(self, pin, value):
        g = self.gpiod
        if hasattr(g, "request_lines"):  # libgpiod 2
            val = g.line.Value.ACTIVE if value else g.line.Value.INACTIVE
            return g.request_lines(GPIO_CHIP, consumer="env-pro", config={
                pin: g.LineSettings(direction=g.line.Direction.OUTPUT, output_value=val)})
        chip = g.Chip(GPIO_CHIP)
        line = chip.get_line(pin)
        line.request(consumer="env-pro", type=g.LINE_REQ_DIR_OUT, default_vals=[value])
        return line

    def configure(self, fsk, freq=FREQ_HZ):
        """(Re)tune the radio. GPIO lines are requested once and reused."""
        if self.sw0 is None:
            self.sw0 = self._output(PIN_SW0, 1)  # high for 433 and 868 MHz
        self.spi.xfer2([0x30])  # reset
        time.sleep(0.01)
        word = (freq << 16) // XTAL_HZ
        regs = {0x0B: 0x06, 0x0D: word >> 16, 0x0E: (word >> 8) & 0xFF, 0x0F: word & 0xFF,
                0x18: 0x18, 0x1B: 0x07, 0x1C: 0x00, 0x1D: 0x91}
        if fsk:  # packet mode: the chip finds sync 2DD4 and fills the FIFO
            regs.update({0x02: 0x2E, 0x04: 0x2D, 0x05: 0xD4, 0x06: 7,
                         0x07: 0x00, 0x08: 0x00, 0x10: 0x69, 0x11: 0x5C, 0x12: 0x02,
                         0x15: 0x47, 0x17: 0x3C, 0x19: 0x16, 0x21: 0x56})
        else:  # asynchronous OOK on GDO0
            regs.update({0x02: 0x0D, 0x08: 0x32, 0x10: 0x17, 0x11: 0x32,
                         0x12: 0x30, 0x19: 0x18, 0x21: 0xB6})
        regs[0x00] = 0x6F if freq > 650000000 else 0x2F  # GDO2: antenna switch
        for addr, value in regs.items():
            self.spi.xfer2([addr, value])
        self.spi.xfer2([0x34])  # receive
        g = self.gpiod
        if not fsk and self.rx is None:
            if hasattr(g, "request_lines"):
                self.rx = g.request_lines(GPIO_CHIP, consumer="env-pro", event_buffer_size=1024,
                                          config={PIN_GDO0: g.LineSettings(edge_detection=g.line.Edge.BOTH)})
            else:
                self.rx = g.Chip(GPIO_CHIP).get_line(PIN_GDO0)
                self.rx.request(consumer="env-pro", type=g.LINE_REQ_EV_BOTH_EDGES)

    def packet(self):
        """7 bytes from the RX FIFO, or None."""
        count = self.spi.xfer2([0xFB, 0])[1]
        if count & 0x80:  # overflow: flush and restart
            for strobe in (0x36, 0x3A, 0x34):
                self.spi.xfer2([strobe])
        elif count >= 7:
            return bytes(self.spi.xfer2([0xFF] + [0] * 7)[1:])
        return None

    def edges(self):
        """Wait up to 0.5 s, return [(timestamp_us, is_rising), ...]."""
        g = self.gpiod
        if hasattr(g, "request_lines"):
            if not self.rx.wait_edge_events(timedelta(seconds=0.5)):
                return []
            return [(e.timestamp_ns // 1000, e.event_type == e.Type.RISING_EDGE)
                    for e in self.rx.read_edge_events()]
        if not self.rx.event_wait(nsec=500000000):
            return []
        e = self.rx.event_read()
        return [(e.sec * 1000000 + e.nsec // 1000, e.type == g.LineEvent.RISING_EDGE)]

    def pulses(self, running):
        rise = fall = None
        while running():
            time.sleep(0.02)  # batch edges, leave CPU time for the UI
            for ts, rising in self.edges():
                if rising:
                    if rise is not None and fall is not None:
                        yield fall - rise, ts - fall
                    rise, fall = ts, None
                else:
                    fall = ts

    def close(self):
        if self.spi:
            try:
                self.spi.xfer2([0x36])  # idle
                self.spi.close()
            except OSError:
                pass
        for line in (self.rx, self.sw0, self.power):
            if line:
                line.release()
        self.spi = self.power = self.sw0 = self.rx = None


class ExtSensor:
    """Background listener. reading = (temp_c, humidity, time, channel) or None."""

    def __init__(self):
        self.cap = Cap1101()
        self.present = None  # None = not probed yet
        self.thread = None
        self.stop_flag = threading.Event()
        self.reading = None
        self.error = None

    def probe(self):
        if self.present is None:
            self.present = self.cap.open()
        return self.present

    def select(self, name, channel=0):
        self.stop()
        self.reading = self.error = None
        protocols = SENSORS.get(name, ((), 0))[0]
        if protocols and self.probe():
            self.stop_flag = threading.Event()
            self.thread = threading.Thread(target=self._run, daemon=True,
                                           args=(protocols, channel, self.stop_flag))
            self.thread.start()

    def _run(self, protocols, channel, stop):
        locked = []

        def accept(res):
            if not res or stop.is_set():
                return
            sid, ch, temp, hum = res
            if channel and ch != channel:
                return
            if not locked:  # stick to the first sensor heard
                locked.append(sid)
            if locked[0] == sid:
                self.reading = (temp, hum, time.monotonic(), ch)

        try:
            fsk = protocols[0].startswith("wh31")
            self.cap.configure(fsk, FREQ_WH31 if protocols == ("wh31",) else FREQ_HZ)
            if fsk:
                while not stop.wait(0.05):
                    packet = self.cap.packet()
                    if packet:
                        accept(decode_wh31(packet))
            else:
                decoder = Decoder(protocols)
                for pulse, gap in self.cap.pulses(lambda: not stop.is_set()):
                    accept(decoder.feed(pulse, gap, time.monotonic()))
        except Exception:
            self.error = traceback.format_exc()
            try:
                with open("/tmp/cp0-env-pro-radio.log", "a") as f:
                    f.write(self.error)
            except OSError:
                pass

    def stop(self):
        if self.thread:
            self.stop_flag.set()
            self.thread.join(timeout=3)
            self.thread = None

    def close(self):
        self.stop()
        self.cap.close()

    def fresh(self, max_age=600):
        r = self.reading
        return r if r and time.monotonic() - r[2] < max_age else None


def capture(seconds, path):
    """Save raw 'pulse gap' pairs so an exact decoder can be written."""
    cap = Cap1101()
    if not cap.open():
        print("Cap CC1101 not found")
        return 1
    try:
        cap.configure(False)
        end = time.monotonic() + seconds
        with open(path, "w") as f:
            for pulse, gap in cap.pulses(lambda: time.monotonic() < end):
                if 100 <= pulse <= 3000:
                    f.write(f"{pulse} {gap}\n")
        print("Saved", path)
        return 0
    finally:
        cap.close()
