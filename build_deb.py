#!/usr/bin/env python3
import io
import os
import tarfile
import time

PKG_NAME = "cp0-env-pro"
VERSION = "2.3.1"
ARCH = "arm64"
OUT_DEB = f"{PKG_NAME}_{VERSION}_{ARCH}.deb"

CONTROL = f"""Package: {PKG_NAME}
Version: {VERSION}
Section: utils
Priority: optional
Architecture: {ARCH}
Maintainer: CardputerZero Community <dev@cardputer.cc>
Depends: python3, python3-pil, python3-smbus, i2c-tools
Description: ENV-Pro (BME688) Native Framebuffer GUI Air Quality & Weather Monitor
 Full graphical 320x170 dashboard rendered directly to /dev/fb_lcd via Pillow,
 with automatic I2C bus & Grove port detection (Cap CC1101 & side Grove port).
"""

def add_tar_file(tar, arcname, data_bytes, mode=0o644):
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data_bytes)
    info.mode = mode
    info.mtime = int(time.time())
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    tar.addfile(info, io.BytesIO(data_bytes))

def add_tar_dir(tar, arcname, mode=0o755):
    info = tarfile.TarInfo(name=arcname)
    info.type = tarfile.DIRTYPE
    info.mode = mode
    info.mtime = int(time.time())
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    tar.addfile(info)

def ar_member(name, payload):
    header = (
        f"{name:<16}"
        f"{int(time.time()):<12}"
        f"{0:<6}"
        f"{0:<6}"
        f"{100644:<8}"
        f"{len(payload):<10}"
        f"`\n"
    ).encode("ascii")
    padded = payload + (b"\n" if len(payload) % 2 == 1 else b"")
    return header + padded

def main():
    with open("src/cp0-env-pro", "rb") as f:
        app_bytes = f.read()
    with open("packaging/cp0-env-pro.desktop", "rb") as f:
        desktop_bytes = f.read()
    with open("assets/cp0-env-pro-96.png", "rb") as f:
        icon_bytes = f.read()

    control_buf = io.BytesIO()
    with tarfile.open(fileobj=control_buf, mode="w:gz") as tar:
        add_tar_file(tar, "./control", CONTROL.encode("utf-8"), 0o644)

    data_buf = io.BytesIO()
    with tarfile.open(fileobj=data_buf, mode="w:gz") as tar:
        for d in [
            "./usr",
            "./usr/bin",
            "./usr/share",
            "./usr/share/APPLaunch",
            "./usr/share/APPLaunch/applications",
            "./usr/share/APPLaunch/share",
            "./usr/share/APPLaunch/share/images",
        ]:
            add_tar_dir(tar, d, 0o755)
        add_tar_file(tar, "./usr/bin/cp0-env-pro", app_bytes, 0o755)
        add_tar_file(tar, "./usr/share/APPLaunch/applications/cp0-env-pro.desktop", desktop_bytes, 0o644)
        add_tar_file(tar, "./usr/share/APPLaunch/share/images/cp0-env-pro.png", icon_bytes, 0o644)

    with open(OUT_DEB, "wb") as f:
        f.write(b"!<arch>\n")
        f.write(ar_member("debian-binary", b"2.0\n"))
        f.write(ar_member("control.tar.gz", control_buf.getvalue()))
        f.write(ar_member("data.tar.gz", data_buf.getvalue()))

    print(f"Built {OUT_DEB} ({os.path.getsize(OUT_DEB)} bytes)")

if __name__ == "__main__":
    main()
