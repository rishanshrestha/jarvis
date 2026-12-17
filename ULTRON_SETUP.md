# ULTRON laptop server and Android client

The laptop runs the shared assistant API and stores conversation history in
`Data/ChatLog.json`. The Termux client sends chat requests to that API while
keeping voice input/output and supported phone actions on Android.

## Configure the laptop

1. Connect the laptop and phone to the same trusted Wi-Fi network.
2. Generate a random API token in PowerShell:

   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

3. Add the generated value to the laptop's `.env` file:

   ```dotenv
   ULTRON_API_TOKEN=your-generated-token
   ```

4. Run the same command again to generate a different, separate token for the
   ESP32 and add it as well:

   ```dotenv
   ESP32_API_TOKEN=another-random-token
   ```

   The ESP32 token only authorizes heartbeat updates; do not put the laptop's
   `ULTRON_API_TOKEN` in the board firmware.

5. Start the server from the project directory:

   ```powershell
   python Server.py
   ```

   The server prints the laptop's private LAN address. It will not start if the
   token is missing or shorter than 32 characters.

## Configure the Android client

In the Termux copy of `.env`, use the address printed by the laptop and the same
token:

```dotenv
ULTRON_SERVER_URL=http://192.168.1.20:8000
ULTRON_API_TOKEN=your-generated-token
```

Replace the example address with the laptop's actual LAN address. Start the
client with `python TermuxJarvis.py`. Phone-local voice and supported hardware
actions continue to run on Android; other assistant requests use the laptop's
shared AI and conversation history. The browser mobile UI asks for the token
when it first calls the API in a tab.

## Configure the ESP32 DevKit V1

The firmware currently sends telemetry only; no peripherals were specified,
so it does not expose control actions.

1. Use Arduino IDE with the Espressif ESP32 board package, or build with the
   included PlatformIO configuration for the `esp32dev` board.
2. Copy `firmware/esp32/arduino_secrets.h.example` to
   `firmware/esp32/arduino_secrets.h`. Fill in the Wi-Fi credentials, laptop
   LAN URL, and the separate `ESP32_API_TOKEN`. The real secrets header is
   git-ignored.
3. From the repository root, set a PlatformIO package directory on a drive with
   enough free space and run the build:

   ```powershell
   $env:PLATFORMIO_CORE_DIR = "D:\.platformio"
   .\.venv\Scripts\pio.exe run -d firmware\esp32
   ```

   Add `-t upload` to flash the board. The Arduino IDE can also compile and
   upload the sketch. It posts uptime, Wi-Fi signal strength, free heap, and
   firmware version every 30 seconds.
4. Check the authenticated laptop endpoint `/api/devices/esp32/status` to see
   the latest reading and whether the board has checked in within 90 seconds:

   ```powershell
   curl.exe -H "Authorization: Bearer <ULTRON_API_TOKEN>" `
     "http://192.168.1.20:8000/api/devices/esp32/status"
   ```

   Replace the example address and token with your configured values.

## Network and action limits

The server binds to the laptop's private LAN address and requires a bearer
token for every `/api/` endpoint. Do not configure router port forwarding or
use this HTTP setup on public/untrusted Wi-Fi: the token is not encrypted in
transit. Use a properly configured private VPN and HTTPS before connecting
outside a trusted LAN.

The assistant does not bypass device security, expose unrestricted shell
access, or run model-generated Python automatically. Generated code is shown
for review. Phone actions remain limited to the Termux integrations already
implemented in the client.
