# Try the StackChan 1.6.2 speech workaround on Windows

This community trial is for an M5Stack StackChan (CoreS3, ESP32-S3, 16 MB) with mid-word cutouts in AI.AGENT on the official StackChan-UserDemo 1.6.2. If a current official release already sounds fine, keep it. A useful comparison is to play music and try **SETUP → Hardware Test → Microphone → Record Test** before changing firmware. [Original listening results](https://github.com/m5stack/StackChan/issues/54#issuecomment-7233153737) · [한국어 설명서](windows-audio-trial.ko.md)

The helper reads your own unit and reproduces the 80 ms trial app from its byte-verified factory application. It prefers WebSocket, waits for a decode queue slot and uses eight I2S DMA descriptors. It overwrites the inactive app slot, verifies the written app, and changes the boot selection last. The original running app stays in its slot. The generated app matches the image listened to on one unit. The general installer has been exercised on simulated flash, including both slot layouts and an interrupted app write. A second physical unit has yet to be verified.

### 1. Install the PC tools

Open **Windows PowerShell**. Run `py -3.12 --version`. If needed, install Python with `winget install --id Python.Python.3.12 -e` or use the Python Windows installer, open a new PowerShell window and check again. Then run the following in order. Stop at an error. [Python for Windows](https://www.python.org/downloads/windows/)

```powershell
$work = Join-Path $env:LOCALAPPDATA 'StackChan-Audio-162'
New-Item -ItemType Directory -Force -Path $work | Out-Null
Set-Location $work
py -3.12 -m venv .venv
$python = Join-Path $work '.venv\Scripts\python.exe'
& $python -m pip install "esptool==4.13.0"
& $python -m esptool version
$url = 'https://raw.githubusercontent.com/pkh31337/StackChan/67917339d54e48fe5ece6fe6481bdb53c889e1fe/community/audio_trial_162.py'
Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile .\audio_trial_162.py
$expected = '7348fdca65cc904fcd5d57fcddc8546abfb4848e850e389095a486ce687d2d2c'
if ((Get-FileHash .\audio_trial_162.py -Algorithm SHA256).Hash -ne $expected) { throw 'Script checksum mismatch' }
& $python .\audio_trial_162.py --help
```

### 2. Identify the USB port

Connect a **data-capable USB-C cable to the base**. In **Device Manager → Ports (COM & LPT)**, find the port that disappears when you unplug and reappears when you reconnect. Close programs that have it open (e.g. M5Burner, PuTTY, Arduino Serial Monitor). Change the example port below to yours. If the tool cannot connect, hold **RST** beside the microSD slot for about three seconds, release when the adjacent LED turns green, then check the COM number again. [M5Stack download-mode photos](https://docs.m5stack.com/en/StackChan/#download-mode)

```powershell
$port = 'COM7'
$backup = Join-Path $work 'my-device-before-audio-trial'
```

### 3. Back up, then install

Keep USB connected. Run the first command by itself. It reads the entire 16 MiB, verifies it against the device and restarts. Continue only if it prints **Eligible. Stock 1.6.2 is in ota_0** or **ota_1**.

```powershell
& $python .\audio_trial_162.py backup $port $backup
```

Keep **device-flash.bin** and **backup.json** together and private. The backup can contain Wi-Fi and device settings. Use a fresh folder for a new backup. The tool rejects a different chip, protected flash, incompatible partition table, unknown OTA history or a different build with the same version label. For an unconfirmed stock boot, let normal startup finish before backing up again.

```powershell
& $python .\audio_trial_162.py install $port $backup
```

Wait for **Trial selected in ota_…** and the restart. The inactive version it replaced is preserved in your full backup. The version on the screen still reads 1.6.2. Trial app SHA-256: `6393677dcd22405cc5d2e7bda96a18a8ffbc1f8096d63bc714f04b92b1fa724c`.

### 4. Compare and return to stock

Use the same network, model, voice and prompt twice. For example, say “Tell me a short story about a train, in five sentences.” Count missing syllables during speech separately from time to first sound. Check wake-up, reconnect, music and local microphone playback. AI.AGENT may apply an official OTA during startup. If that happens, assess the new release first.

To roll back, reconnect the **same unit** and use the **same backup**. In a new PowerShell window, set `$work`, `$python`, `$port`, and `$backup` as above and `Set-Location $work`.

```powershell
& $python .\audio_trial_162.py rollback $port $backup
```

**Original boot selection restored** means the unit will boot the preserved official app. The trial stays in the inactive slot until replaced by an update. If the cable disconnects while writing the inactive app, the original selection is still in effect. Reconnect, check the COM number and run rollback. For an unreliable USB link, append `--baud 115200`. If the tool rejects a changed app or unknown OTA selection, leave the flash as it is and use the manufacturer's recovery guidance. M5Burner can reinstall the official **StackChan-UserDemo** package and may require you to reconfigure the unit. Never feed it a backup or an app-only image as a full package. [M5Stack firmware recovery](https://docs.m5stack.com/en/StackChan/)
