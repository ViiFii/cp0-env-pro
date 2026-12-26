#!/usr/bin/env python3
import io, os, tarfile, time

PKG_NAME = "cp0-env-pro"
VERSION = "2.9.0"
ARCH = "arm64"
OUT_DEB = f"{PKG_NAME}_{VERSION}_{ARCH}.deb"

CONTROL = f"""Package: {PKG_NAME}
Version: {VERSION}
Section: utils
Priority: optional
Architecture: {ARCH}
Maintainer: CardputerZero Community <dev@cardputer.cc>
Depends: python3, python3-pil, python3-smbus | python3-smbus2, i2c-tools, alsa-utils, fonts-dejavu-core\nRecommends: python3-spidev, python3-libgpiod
Description: ENV-Pro (BME688) Native Framebuffer GUI Air Quality, Altitude & Weather Monitor
 Full graphical 320x170 dashboard rendered directly to /dev/fb_lcd via Pillow,
 featuring live Altitude readout (ALT XXXm), configurable IAQ alarm threshold (default 40%),
 dual Grove port auto-detection, and ES8389 speaker audio alert.
"""

def add_tar_file(tar, arcname, data_bytes, mode=0o644):
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data_bytes)
    info.mode = mode
    info.mtime = int(time.time())
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    tar.addfile(info, io.BytesIO(data_bytes))

def add_tar_dir(tar, arcname, mode=0o755):
    info = tarfile.TarInfo(name=arcname)
    info.type = tarfile.DIRTYPE
    info.mode = mode
    info.mtime = int(time.time())
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    tar.addfile(info)

def ar_member(name, payload):
    hdr = f"{name:<16}{int(time.time()):<12}{0:<6}{0:<6}{100644:<8}{len(payload):<10}`\n".encode("ascii")
    return hdr + payload + (b"\n" if len(payload) % 2 == 1 else b"")

with open("src/cp0-env-pro", "rb") as f:
    app_bytes = f.read()
with open("packaging/cp0-env-pro.desktop", "rb") as f:
    desktop_bytes = f.read()
with open("assets/cp0-env-pro-96.png", "rb") as f:
    icon_bytes = f.read()

c_buf = io.BytesIO()
with tarfile.open(fileobj=c_buf, mode="w:gz") as tar:
    add_tar_file(tar, "./control", CONTROL.encode("utf-8"), 0o644)

d_buf = io.BytesIO()
with tarfile.open(fileobj=d_buf, mode="w:gz") as tar:
    for d in ["./usr", "./usr/bin", "./usr/share", "./usr/share/APPLaunch",
              "./usr/share/APPLaunch/applications", "./usr/share/APPLaunch/share",
              "./usr/share/APPLaunch/share/images"]:
        add_tar_dir(tar, d, 0o755)
    add_tar_file(tar, "./usr/bin/cp0-env-pro", app_bytes, 0o755)
    for d in ["./usr/lib", "./usr/lib/cp0-env-pro", "./usr/lib/cp0-env-pro/bme680"]:
        add_tar_dir(tar, d, 0o755)
    with open("src/lib/ext_sensor.py", "rb") as f:
        add_tar_file(tar, "./usr/lib/cp0-env-pro/ext_sensor.py", f.read(), 0o644)
    for n in ["__init__.py", "constants.py", "LICENSE"]:
        with open(f"vendor/bme680/{n}", "rb") as f:
            add_tar_file(tar, f"./usr/lib/cp0-env-pro/bme680/{n}", f.read(), 0o644)
    add_tar_file(tar, "./usr/share/APPLaunch/applications/cp0-env-pro.desktop", desktop_bytes, 0o644)
    add_tar_file(tar, "./usr/share/APPLaunch/share/images/cp0-env-pro.png", icon_bytes, 0o644)

with open(OUT_DEB, "wb") as f:
    f.write(b"!<arch>\n")
    f.write(ar_member("debian-binary", b"2.0\n"))
    f.write(ar_member("control.tar.gz", c_buf.getvalue()))
    f.write(ar_member("data.tar.gz", d_buf.getvalue()))

print("Built:", OUT_DEB)
