<img width="320" height="170" alt="screen_20261226_072359" src="https://github.com/user-attachments/assets/82288102-7e3d-44b5-be42-70e41a3dac71" />
# ENV Pro for M5Stack CardputerZero (v2.9.0)

Native framebuffer (`320x170`) graphical environmental monitor, altimeter, and VOC air quality dashboard built for **M5Stack CardputerZero** and the **M5Stack Unit ENV-Pro** (Bosch BME688 sensor).

## Features

- **Native Framebuffer UI (`/dev/fb_lcd`)**: Fast, dependency-light rendering via `Pillow` with zero X11 overhead and instant return to `APPLaunch` on exit.
- **Live Top Header Readouts**: Displays real-time barometric altitude (`ALT XXXm`) right next to the active clean-air calibration baseline (`CAL XXXk`).
- **Dual-Port Grove Auto-Detection**: Automatically scans all I2C buses and switches the Grove multiplexer so Unit ENV-Pro works out of the box on both the **Cap CC1101 Grove port** and the **side CardputerZero Grove port**.
- **Smart 5V Power Control**: Automatically enables the 5V external power rail (`ext_5v_out` / `grove_5v_out`) on launch and turns it off on exit to preserve battery life.
- **Configurable VOC Audio Alarm (`ALM = 40%` default)**:
  - Press `[5]` (`5:Alm40`) to adjust the Indoor Air Quality alert threshold (`5%`–`95%`) using `[4]` (`-5%`) and `[6]` (`+5%`), then press `[5]` (`5:OK!`) again to confirm and activate.
  - Plays audible alerts directly through the internal **ES8389-Audio** speaker (`plughw:1,0` / `sndio`).
- **Five Interactive Views (`[4]` key)**:
  1. `4:Dash` — 4-card overview: **TEMP**, **HUMIDITY** (with dew point), **AIR QUALITY** (IAQ % & gas resistance in kΩ), and **PRESSURE / ALT**.
  2. `4:Temp` — Full-screen temperature trend graph with automatic `Min / Max` scaling.
  3. `4:Air` — Full-screen 0–100% IAQ history graph with red threshold marker line.
  4. `4:Alt` — Full-screen barometric altitude trend graph.

## Offline use and forecast (`4:Fcst`)

- The BME688 driver is bundled (`vendor/bme680`, MIT). Nothing is downloaded at runtime.
- History: `~/.env_pro_wx_hist.json` (every 5 min, 6 h). City: `~/.env_pro_wx_cfg.json`.
- Forecast needs 10 min of data; `ESTIMATING` until 1 h. It is a pressure-trend heuristic.
- `5`/`A` opens city setup: `4`/`6` or arrows pick a city, `-`/`+` change height by 10 m, digits type it, `Enter` saves.
  While typing, `4`-`8` are digits. To start with 4-8, type a leading `0` (`0500`).

## Screens and external sensors (M5Stack Cap CC1101)

- Order: Fcst (main), Graphs (6 h external temperature and humidity; hidden without Cap or with sensor Off), Dash, Temp, Air, Alt.
- Needs `python3-spidev`, `python3-libgpiod`, SPI0. Without the Cap nothing external is shown.
- On Fcst `8` opens sensor setup: `4`/`6` model (first: Off), `7` channel, `5`/`Enter` save. Saved as default.
- 433.92 MHz OOK; Ecowitt WN31/WH31 uses FSK: choose the 868.35 or 433.92 MHz entry.
- Formats follow rtl_433 descriptions. Hama EWS-800 and FanJu are unconfirmed; to record an OOK signal:
  `cp0-env-pro --capture 180`.
- Logs: `/tmp/cp0-env-pro-{crash,fault,radio}.log`.
<img width="320" height="170" alt="screen_20261226_072506" src="https://github.com/user-attachments/assets/edb03ffb-fd98-47b9-9e2c-80b851899f67" />
<img width="320" height="170" alt="screen_20261226_072501" src="https://github.com/user-attachments/assets/d47d5b7d-c9e7-4a4b-8979-493ac1da2470" />
<img width="320" height="170" alt="screen_20261226_072456" src="https://github.com/user-attachments/assets/5efbb1b7-89b4-43b6-aebe-829ecc7eef63" />
<img width="320" height="170" alt="screen_20261226_072449" src="https://github.com/user-attachments/assets/90c3b9e5-07a4-4860-b0ea-fd9b2a5c91e9" />
<img width="320" height="170" alt="screen_20261226_072443" src="https://github.com/user-attachments/assets/4c39f57d-686d-44fc-b4e1-52cfad8b1b9f" />
<img width="320" height="170" alt="screen_20261226_072423" src="https://github.com/user-attachments/assets/e5bfd486-2020-48ed-9f09-680c347a6f07" />
<img width="320" height="170" alt="screen_20261226_072410" src="https://github.com/user-attachments/assets/e851ed8a-a651-4c5d-a201-28176fc7cf3a" />
<img width="320" height="170" alt="screen_20261226_072359" src="https://github.com/user-attachments/assets/c93af44f-2245-4258-98bd-8e8780e3eff2" />

## Hardware Controls

| Physical Key | Soft-Key Label | Action |
| :--- | :--- | :--- |
| **`4`** / `G` / `→` | `4:Dash` / `4:Temp` / `4:Air` / `4:Alt` | Switch between the 4 display views |
| **`5`** / `A` | `5:Alm40` -> `5:OK!` | Open alarm threshold setup (`[4]` -5%, `[6]` +5%, `[7]` Mute) and press `[5]` again to activate |
| **`6`** / `L` | `6:Log` / `6:Rec` | Toggle timestamped CSV logging to `~/env_pro_log.csv` |
| **`7`** / `C` / `R` | `7:Cal` / `7:5V!` | Calibrate current clean-air baseline (`CAL XXXk`) or retry 5V & I2C scan |
| **`8`** / `ESC` / `Q` | `ESC` | Exit immediately to APPLaunch and power off 5V rail |

## Building the `.deb` Package

```bash
python3 build_deb.py
sudo dpkg -i cp0-env-pro_2.9.0_arm64.deb
```

## License

MIT License — see [LICENSE](LICENSE) for details.
