Current controller1.2.146 guarded continuous Dell verification and exact indexed preparation: [implementation, qualification and live measurements](Notes/Clip-Preparation-And-Continuous-Guard-2026-12-14.txt). Pi1thread/final acceptance, Dell3 primary workers; normal claims and guarded continuous verification active.

Earlier controller1.2.145 guarded continuous Dell verification: [admission, accepted-result custody and supervised qualification](Notes/Continuous-Dell-Verification-2026-12-14.txt). The initial supervised measurement is documented in the current notes.

Earlier controller1.2.144 ready-result priority and bounded native admission grace: [implementation and qualification](Notes/Ready-Dell-Result-Priority-2026-12-13.txt). Pi1thread/final acceptance, Dell3 workers; normal claims active and verification pilot grants closed.

Broader live qualification: [eight protected acceptances, December13](Notes/Dell-Broader-Live-Verification-2026-12-13.txt). Bounded pilot finished; normal claims active and offload grants revoked.

Earlier input reuse/deferred-verification qualification: [December13 results](Notes/Verifier-Input-Reuse-2026-12-13.txt). Controller1.2.142, Dell wrapper1.1.9, three workers, Pi1thread/final acceptance; production offload remains disabled pending broader live measurement.

Earlier Dell wrapper1.1.8 / monitor1.1.3 and qualified live pilot: Notes/Dell-Proposal-Rollout-2026-12-10.txt. Pi controller1.2.139 unchanged; three Dell workers, Torch/CV1 and proposal2, every Pi RPC1, cache8MiB.

Earlier controller1.2.140 deployment and Pi/Dell preparation comparison: Notes/Pi-Dell-Exact-Preparation-2026-12-10.txt. Broader private Dell verification shadow: Notes/Dell-Shadow-Verification-2026-12-10.txt. Private handoff qualification: Notes/Dell-Offload-Handoff-Qualification-2026-12-10.txt. Protected verifier setup: Notes/Protected-Dell-Verifier-2026-12-10.txt. Earlier scoring investigation: Notes/Catio-Post-Replay-2026-12-09.txt. Earlier frame-cache pilot: Notes/Frame-Cache-Pilot-2026-12-09.txt. System background: Notes/Current-System-2026-12-07.txt. Older examples and dated experimental notes are historical.
Completed overnight scoring audit: Notes/Overnight-Scoring-Audit-2026-12-10.txt. Setup and baseline: Notes/Scoring-Overnight-2026-12-09.txt.

# BlinkDRS Controller

The Raspberry Pi controller for the BlinkDRS project. It downloads and catalogs Blink clips, provides the API used by the BlinkDRS Windows application, and handles camera controls and Live View. The original browser dashboard remains available as a legacy interface.

Built because Blink doesn't have a desktop app and the official cameras don't expose a local API.

![Blink DVR dashboard](img/img.jpg)
---

## ⚠️ Important Warnings — Read These First

- **A Blink subscription is REQUIRED.** Blink's free tier doesn't store clips on their servers, which means there's nothing for this script to download. You need either the **Blink Plus Plan** (~$10/month, unlimited cameras) or **Blink Basic Plan** (~$3/month per camera). A 30-day free trial is available — start there to test before committing.

- **Live View is implemented for BlinkDRS, but it uses Blink's unofficial cloud protocol.** The Pi Controller receives Blink's MPEG-TS stream, decodes video for the Windows application, and provides incoming camera audio. Blink or BlinkPy changes may require corresponding controller changes.

- **No authentication on the web dashboard.** Anyone on your local network can access it. Don't expose port 5000 to the internet without adding authentication or putting it behind a VPN.

- **Your Blink password is stored locally** in `config/credentials.json` so the app can refresh tokens automatically. This file must never be shared or committed to a public repo. It's already in `.gitignore`.

- **The unofficial `blinkpy` API can break.** This was built against `blinkpy` 0.26. Future Blink server changes or `blinkpy` updates may require code adjustments. If something stops working, check the [`blinkpy` repo](https://github.com/fronzbot/blinkpy) for recent breaking changes.

- **This is unofficial.** It uses Blink's API in ways Amazon hasn't sanctioned. Amazon could change their API at any time, or theoretically flag accounts using third-party tools. Use at your own risk.

---

## Features

- Auto-downloads motion clips from Blink's cloud to a local folder
- Three-pane web dashboard: controls left, video preview center, clip list right
- ARM / DISARM the whole system or individual cameras
- Date range filter with calendar picker (Today, Yesterday, Last 7/30 days, custom)
- Filename search, combines with date filter
- Live thumbnail capture per camera
- Loop playback toggle
- Dark UI, vanilla JS, no frameworks

The current Pi Controller also supports the separate BlinkDRS Windows
application through `controller_api.py`, including health and device status,
recorded clips, Live View video and incoming audio, system/camera controls, and
revisioned status events. The browser dashboard remains legacy functionality.

---

## Requirements

| Need | Version | Notes |
|---|---|---|
| Operating system | Windows 10 or 11 | The `.bat` files are Windows-specific. Linux/macOS users can adapt the Python scripts. |
| Python | 3.9 or newer | 3.12 or 3.13 recommended. Get from [python.org](https://www.python.org/downloads/). |
| Blink subscription | Plus or Basic | 30-day free trial works for testing. |
| Disk space | A few GB | Each clip is roughly 1-2 MB. 1000 clips ≈ 1.5 GB. |
| Network | Local | Cameras connect to Blink's cloud as normal; this PC pulls clips down to disk. |

---

## Step-by-Step Installation

### 1. Install Python

Download from [python.org/downloads](https://www.python.org/downloads/). During the installer:

- ✅ Check **"Add python.exe to PATH"** at the bottom of the first screen
- ✅ Use the default install location

Verify it worked. Open Command Prompt (cmd) and run:

```bat
python --version
```

You should see `Python 3.12.x` or similar. If it says "command not found" or shows an old version, the PATH didn't get set. Reinstall and make sure that checkbox is checked.

### 2. Get the Code

Clone this repo (if you have Git installed):

```bat
git clone https://github.com/DSutterfield/BlinkDRS-Controller.git C:\Users\YOUR_NAME\source\repos\BlinkDRS-Controller
```

Or download the ZIP from GitHub and extract to `C:\BlinkDVR`.

### 3. Set Up the Python Environment

A virtual environment isolates this project's libraries from your system Python.

```bat
cd /d C:\BlinkDVR
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

You should see `(venv)` appear in your prompt after activating. The `pip install` step pulls down ~15 MB of libraries and takes under a minute.

### 4. Configure Settings

Copy the example settings file and edit it:

```bat
copy config\settings.ini.example config\settings.ini
notepad config\settings.ini
```

Set in settings.ini

username — your Blink account email 
output_dir — where you want clips saved (defaults to C:\BlinkDVR - SHARED\clips\ inside the project folder; change to a different drive if you want separation, e.g., H:\blinkDVR\clips\)

The other settings have sensible defaults; leave them alone unless you want to change polling frequency or retention.

### 5. First Login (One-Time Setup)

This walks through Blink's 2FA flow and saves OAuth tokens so future runs are silent:

```bat
python first_login.py
```

You'll be prompted for:
1. Your Blink email
2. Your Blink password (won't echo as you type — that's normal)
3. The 2FA code Blink emails or texts to you

After success you'll see your camera list. A `config/credentials.json` file is created. **Don't share or commit this file** — it contains tokens that can access your Blink account.

### 6. Test Run

Verify everything works by starting both processes manually:

**In one cmd window:**
```bat
cd /d C:\BlinkDVR
venv\Scripts\activate
python blink_dvr.py
```

**In a second cmd window:**
```bat
cd /d C:\BlinkDVR
venv\Scripts\activate
python web_app.py
```

Open `http://localhost:5000` in your browser. You should see the dashboard with your cameras.

Trigger motion on a camera. Within ~90 seconds you should see a new clip appear in the right panel. If that works, you're done — close both windows and proceed.

### 7. Easy Startup with `start_blink.bat`

Instead of manually opening two cmd windows every time, use the launcher:

Double-click `start_blink.bat` in File Explorer. It:
- Starts the clip poller in a minimized window
- Starts the web server in a minimized window
- Waits 4 seconds then opens the dashboard in your browser

To stop everything: close the two minimized cmd windows in your taskbar.

---

## Auto-Start with Windows

You have two options, in increasing order of "set it and forget it":

### Option A: Start Menu Shortcut (Easy, Manual Click)

1. Right-click `start_blink.bat` → **Show more options** → **Send to** → **Desktop (create shortcut)**
2. Right-click the new desktop shortcut → **Cut**
3. Open File Explorer, paste this path in the address bar:
```
   %APPDATA%\Microsoft\Windows\Start Menu\Programs
```
4. Right-click in the folder → **Paste**

Now "Blink DVR" appears in your Start menu. Click it to launch.

### Option B: Auto-Start When You Log Into Windows

1. Press `Win+R`, type `shell:startup`, press Enter
2. A Startup folder opens
3. Right-click → **New** → **Shortcut**
4. Browse to `C:\BlinkDVR\start_blink.bat`
5. Name it "Blink DVR"

Every time you log into Windows, both processes spin up automatically and the dashboard opens in your browser.

### Option C: Run as a Background Service (Most Robust)

For true 24/7 operation that works even when no user is logged in, use **Task Scheduler**:

1. Press `Win+R`, type `taskschd.msc`, press Enter
2. Click **Create Basic Task** in the right panel
3. Name: `Blink DVR`
4. Trigger: `When the computer starts` (or `When I log on` if you prefer)
5. Action: `Start a program`
6. Program: `C:\BlinkDVR\start_blink.bat`
7. Finish

For maximum robustness, after creating it: right-click the task → Properties → **General** tab → check "Run whether user is logged on or not."

---

## Using the Dashboard

Open `http://localhost:5000` from the PC, or `http://YOUR_PC_IP:5000` from any other device on the same WiFi (find your PC's IP with `ipconfig`).

### Left Panel — Controls

- **ARM / DISARM** buttons — toggle the whole sync module on/off
- **⋮ Settings** menu — toggle video playback looping
- **Camera tiles** — show current thumbnail and motion-enabled state
- **Click a thumbnail** to capture a fresh image (takes ~10 seconds)
- **ON/OFF button** per camera — toggle motion detection for just that camera
- **Refresh All Thumbnails** — captures fresh images for every camera at once (battery-cost on Outdoor models)

### Center Panel — Video Preview

- Click any clip in the right panel to play it here
- Video fills the entire panel, scales to fit
- Loops by default (toggle in ⋮ Settings)
- Controls (play/pause/seek/volume) appear when you hover

### Right Panel — Clip List

- All downloaded clips, newest first
- **Search box** — type and press Enter to filter by filename
- **Date filter** — calendar popup with presets and custom range
- **Filters combine** — search AND date both apply at once
- **Refresh List** — re-reads files from disk (use this if a new clip just downloaded)

---

## Command-Line Tools

For automation or scripting beyond the web UI:

```bat
python arm_control.py status
python arm_control.py arm
python arm_control.py disarm
python arm_control.py enable "Camera Name"
python arm_control.py disable "Camera Name"
```

You can chain these in batch files for scenes — e.g., a "bedtime" batch that arms everything except the bedroom camera, or a Task Scheduler entry that arms at 11 PM and disarms at 6 AM.

---

## Troubleshooting

### `pip install` fails with Python version errors

Your Python is older than 3.9. Upgrade per Step 1, then:

```bat
rmdir /s /q venv
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### The dashboard loads but shows "Loading..." forever

`web_app.py` isn't running, or it crashed. Check the cmd window you started it in for errors.

### No clips are downloading

Check in this order:

1. Is `blink_dvr.py` running? Look for its cmd window in your taskbar.
2. Is your Blink subscription active? Check the Blink phone app.
3. Is the system armed? Run `python arm_control.py status` to verify.
4. Are individual cameras enabled? Same status command shows per-camera state.
5. Does the Blink phone app's Clip Roll show recent clips? If yes but local doesn't, there's a script issue. If no, Blink isn't recording.
6. Check the poller log: `C:\BlinkDVR\logs\blink_dvr.log`

### "BlinkTwoFARequiredError"

Your saved tokens expired. Delete `config/credentials.json` and re-run `python first_login.py`.

### Mini cameras work in app but not in script

Indoor Mini cameras are a different device class than Outdoor cameras and their settings can differ. Make sure motion is enabled on each Mini specifically:

```bat
python arm_control.py status
python arm_control.py enable "Mini - white"
```

### Multiple Python processes running

If `tasklist | findstr python` shows more than 2 processes, you've accidentally started extra copies. Kill them all and restart:

```bat
taskkill /F /IM python.exe
start_blink.bat
```

### Port 5000 already in use

Another app is using port 5000. Either close that app, or edit `web_app.py` and change `port=5000` to `port=5001` (or any free port).

---

## Architecture

```
Blink cameras ⇄ Blink Cloud ⇄ BlinkPy / blink_dvr.py
                                      │
                         clips + SQLite catalog
                                      │
                             controller_api.py
                                      │ HTTP/SSE
                                      ▼
                              BlinkDRS for Windows
```

`blink_dvr.py` owns the long-lived Blink session, clip poller, and embedded
Controller API. Live View is bridged through `liveview_bridge.py`. The legacy
`web_app.py` browser dashboard can still run independently, but it is not the
primary BlinkDRS interface.

---

## File Reference

| File | What It Does |
|---|---|
| `blink_dvr.py` | The clip-downloader poller. Runs continuously. |
| `controller_api.py` | API used by BlinkDRS for clips, status, settings, and Live View. |
| `liveview_bridge.py` | Bridges Blink Live View into decoded video frames and incoming audio. |
| `web_app.py` | Flask web server for the dashboard. |
| `first_login.py` | One-time interactive 2FA login. |
| `arm_control.py` | CLI tool for system / camera arm-disarm. |
| `templates/index.html` | The dashboard UI (single-page). |
| `config/settings.ini.example` | Example config; copy to `settings.ini` and edit. |
| `config/credentials.json` | Auto-generated by `first_login.py`. NEVER share. |
| `requirements.txt` | Python dependencies. |
| `start_blink.bat` | Launcher for the whole system. |
| `enable_all.bat` / `disable_all.bat` | Bulk camera motion toggles. |
| `clips/` (or wherever you point `output_dir`) | Downloaded MP4s. |
| `static/thumbs/` | Cached camera thumbnails. |
| `logs/blink_dvr.log` | Rotating log file from the poller. |

---

## Roadmap

The authoritative project plan is `ROADMAP.md` in the BlinkDRS Windows
repository, reviewed November 30. Three PC analysis slots and Pi standby are
deployed; local Live View recording and automatic catalog refresh are already
implemented. Cloud v4 intake is restored. See Notes/Checkpoint-2026-11-30.md.

Non-identification follow-ups are Live View delivery-gap/saved-media timing
diagnostics, optional broader camera startup/Stop/restart checks, and measured
motion smoothness/latency work. Direct capture remains on hold; the isolated
trials did not establish Cloud-independent local camera streaming. Two-way talk
remains deferred research. Leave audio/video drift alone unless Dan reports a
discrepancy, and preserve three PC slots, standby and the three excluded flags.

---

## Credits

- Built on top of the excellent [`blinkpy`](https://github.com/fronzbot/blinkpy) library by Kevin Fronczak. Without it, accessing Blink's API would be a far bigger project.
- Original Blink protocol reverse engineering by [MattTW](https://github.com/MattTW/BlinkMonitorProtocol).
- Flask for the web framework, doing what it always does — getting out of the way.

---

## License

Released under the **MIT License** — do whatever you want with this code: use it, modify it, redistribute it, sell it. No warranty, no obligation, no copyright restrictions on your use.

```
MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

If you don't want to bother with a LICENSE file separately, this is fine inline. If you want a separate `LICENSE` file (which is GitHub's convention and shows the license badge nicely), copy the text from "MIT License" through the end into a file called `LICENSE` (no extension) in your repo root.

## Project identity and deployment

- Repository and Visual Studio solution: `BlinkDRS-Controller`.
- Windows companion application: `BlinkDRS`.
- Pi checkout: `/home/dan/BlinkDRS-Controller`.
- Service: `blink-dvr.service`; its working directory and Python launcher use the Pi checkout above.
- Archive storage remains configured separately from the controller checkout.

Dell wrapper1.1.7 bounded preparation/validation overlap: Notes/Pi-Doorway-2026-12-10.txt. Controller1.2.139 unchanged. December10 Dell cache comparison is separate.

Dell pre-Pi/cache profiling: Notes/Dell-PrePi-Profile-2026-12-10.txt. Cache8MiB retained after exact-output paired comparisons; focused proposal profiling is separate.

Focused Dell proposal1/2 qualification: Notes/Dell-Proposal-Profile-2026-12-10.txt. All three full packets identical; paired compute12.9%faster at two proposal threads. Production handover/pilot is separate.

Weekend audit and bounded live verifier pilot (December13): see [audit](Notes/Weekend-Audit-2026-12-13.txt) and [pilot](Notes/Dell-Live-Verification-Pilot-2026-12-13.txt). Pi retains final acceptance; pilot grants are revoked.

Dell input/analysis profiling: [three exact original-packet matches and next targets](Notes/Dell-Analysis-Profile-2026-12-14.txt). Production settings unchanged.

SSD input comparison: [nine exact packet matches; modest gain held private](Notes/Dell-SSD-Input-Comparison-2026-12-14.txt).

SSD batch comparison: [nine exact packets and ordered inputs; batch4 slower, batch2 retained](Notes/Dell-SSD-Batch-Comparison-2026-12-14.txt).

Windows execution-speed comparison: [same-clip QoS measurements and safeguards](Notes/Dell-Windows-QoS-Comparison-2026-12-14.txt).

Detail-backbone comparison: [conservative compilation, exact recognition and startup costs](Notes/Dell-Detail-Backbone-Comparison-2026-12-14.txt).

SSD reuse investigation: [passive exact-input repetition and output checks](Notes/Dell-SSD-Repetition-Probe-2026-12-14.txt).

Dell thread qualification: [matched timing controls, numerical differences and performance-gated replay](Notes/Dell-Thread-Qualification-2026-12-14.txt).

Dell wait-policy correction: [passive waiting was already enabled; redundant test stopped safely](Notes/Dell-Thread-Wait-2026-12-14.txt).

Dell proposal contention: [four-arm timing and recognition checks](Notes/Dell-Proposal-Contention-2026-12-14.txt).

Dell fixed-core pairs: [four-round timing and qualification](Notes/Dell-Core-Pairs-2026-12-15.txt).

Dell unrestricted decoders: [five-arm affinity comparison and qualification](Notes/Dell-Free-Decoders-2026-12-15.txt).
