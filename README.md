# ENV Pro for M5Stack CardputerZero

A native framebuffer (`320x170`) graphical air quality, VOC, and weather monitoring application built specifically for **M5Stack CardputerZero** and the **M5Stack Unit ENV-Pro** (Bosch BME688) sensor.

## Features

- **Native Framebuffer UI (`/dev/fb_lcd`)**: Crisp `320x170` dark dashboard rendered directly via Pillow (`PIL`) with zero X11/Wayland overhead.
- **Dual Grove Port Auto-Detection**: Automatically scans all `/dev/i2c-*` buses and switches the Grove multiplexer (`grove_fun`) so Unit ENV-Pro works out of the box on both the **Cap CC1101 Grove port** and the **side CardputerZero Grove port**.
- **Automatic 5V Power Management**: Enables `ext_5v_out` and `grove_5v_out` on startup and shuts them down cleanly on exit to preserve battery life.
- **Three Interactive Views**:
  1. **Dashboard**: Real-time temperature, relative humidity, barometric pressure, barometric altitude, Indoor Air Quality (`IAQ %`) score, raw gas resistance (`kΩ`), and live sparklines.
  2. **Temperature Trend Graph**: Full-screen line chart with automatic min/max scaling.
  3. **Air Quality / VOC Graph**: Full-screen `0–100%` IAQ history chart.
- **Hardware-Aligned Soft-Key Bar**: Bottom on-screen pills aligned directly above physical keys `[4]`, `[5]`, `[6]`, `[7]`, and `[8]` (`+ ESC`).

## Controls

| Physical Key | Soft-Key Label | Action |
| :--- | :--- | :--- |
| **`4`** (or `G`, `Tab`, `←`/`→`) | `4:Dash` / `4:Temp` / `4:Air` | Switch between Dashboard, Temperature Graph, and Air Quality Graph |
| **`5`** (or `A`) | `5:Alm` / `5:Mute` | Toggle audible & visual VOC alert (`IAQ < 40%`) |
| **`6`** (or `L`) | `6:Log` / `6:Rec` | Toggle CSV logging to `~/env_pro_log.csv` |
| **`7`** (or `C`, `R`) | `7:Cal` / `7:5V!` | Calibrate current clean-air baseline (or retry 5V & rescan I2C) |
| **`8`** or **`ESC`** (or `Q`) | `ESC` | Exit back to APPLaunch and turn off 5V Grove power |

## Hardware Requirements

- **M5Stack CardputerZero** (Raspberry Pi CM0)
- **M5Stack Unit ENV-Pro** (Bosch BME688, I2C address `0x77` / `0x76`) connected to either the Cap CC1101 Grove port or the side Grove port.

## Building the `.deb` Package

Run the included build script on Linux/macOS/Windows (Python 3 required):

```bash
python3 build_deb.py
```

This generates `cp0-env-pro_2.3.1_arm64.deb` compliant with the **CardputerZero Store** package guidelines.

## Installation

Install the `.deb` package on CardputerZero:

```bash
sudo dpkg -i cp0-env-pro_2.3.1_arm64.deb
```

Or install directly from the **CardputerZero Store** on your device.

## License

MIT License — see [LICENSE](LICENSE) for details.
