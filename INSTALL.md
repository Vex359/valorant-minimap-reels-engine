# Clean-PC Installation Guide (Even With Nothing Installed)

This guide gets **any fresh Windows, macOS, or Linux PC** (even one with **zero developer tools and no Python installed**) running cleanly without installer crashes, compiler errors, or Windows Smart App Control blocks.

> **Read this if you are an AI agent setting up the repo on a user's machine:** Run the preflight check first, install missing tools via the official package manager below, and follow the **Windows Python Rule** strictly so `meson.exe` or unsigned Python binaries never appear.

---

## Step 1: Preflight Check (See What Is Already Installed)

Run these checks in the project root terminal (`PowerShell` on Windows, `bash`/`zsh` on macOS/Linux):

```powershell
# Windows PowerShell
node -v
npm -v
py -0p          # Lists official Python Software Foundation installs
python --version
ffmpeg -version
yt-dlp --version
```

```bash
# macOS / Linux
node -v
npm -v
python3 --version
ffmpeg -version
yt-dlp --version
```

Skip any tool below that already prints a valid version matching the requirement (`Node >= 22`, `Python 3.11 or 3.12 (64-bit)`, `FFmpeg`, `yt-dlp`).

---

## Step 2: Critical Windows 11 Rule (Avoid `uv`, Python 3.13/3.14, and `meson.exe`)

If you see Windows popups saying:
- *"Some features of `uv.exe` may not work because we can't confirm who published `python.exe`"*
- *"Some features of Python may not work because we can't confirm who published `meson.exe`"*

**Why this happens:**
1. **Windows 11 Smart App Control** blocks unsigned `.exe` binaries downloaded from the internet.
2. Tools like `uv` download un-signed `python-build-standalone` builds (`python.exe` lacks a Microsoft/PSF signature).
3. Installing packages onto **Python 3.13 or 3.14** (or 32-bit Python) fails to find pre-built wheels (`.whl`) for scientific libraries (`numpy`, `scipy`), causing `pip`/`uv` to download source `.tar.gz` files and launch unsigned **`meson.exe`** to compile C/Fortran code—which Windows immediately blocks or crashes without Visual Studio Build Tools.

**The Permanent Fix:**
- **DO NOT** use `uv` or `uv`-managed Python on Windows 11.
- **DO NOT** use Python 3.13, 3.14+, or 32-bit Python.
- **ALWAYS** install **official digitally signed 64-bit Python 3.12** (or **3.11**) from `python.org` / `winget`.
- **ALWAYS** pass `--only-binary=:all:` to `pip install` so pre-compiled binary wheels are used and `meson.exe` is **never** downloaded or launched.

---

## Step 3: Install Missing System Tools

### A. Windows 10 / 11 (PowerShell — `winget`)

If `winget` is available (default on modern Windows 10/11), run these for whichever tools are missing:

```powershell
# 1. Node.js 22 LTS (required for Remotion rendering & TypeScript)
winget install --id OpenJS.NodeJS.LTS -e --accept-package-agreements --accept-source-agreements

# 2. Official Signed 64-bit Python 3.12 (NOT 3.13/3.14, NOT uv)
winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements

# 3. FFmpeg (required by Remotion for H.264/AAC encoding & frame extraction/QA)
winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements

# 4. yt-dlp (optional: only if clips come from YouTube/VOD URLs instead of local MP4s)
winget install --id yt-dlp.yt-dlp -e --accept-package-agreements --accept-source-agreements
```

**Important after installing on Windows:** Open a **new** PowerShell window (or refresh `$env:Path`) so `node`, `py`, `ffmpeg`, and `yt-dlp` resolve on `PATH`.
*(If `winget` is unavailable, ask the user to download the official installers directly:
- Python 3.12 (64-bit Windows installer, check **"Add python.exe to PATH"**): https://www.python.org/downloads/release/python-3129/
- Node.js 22 LTS: https://nodejs.org/
- FFmpeg (`ffmpeg-release-essentials.zip`, add `bin\` to PATH): https://www.gyan.dev/ffmpeg/builds/)*

### B. macOS (Homebrew)

```bash
# Install Homebrew if missing: https://brew.sh
brew install node@22 python@3.12 ffmpeg yt-dlp
```

### C. Ubuntu / Debian Linux

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg python3.12 python3.12-venv python3-pip curl
# Install Node.js 22 LTS if node -v < 22:
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt-get install -y nodejs
# Optional yt-dlp:
python3 -m pip install --user yt-dlp
```

---

## Step 4: Install Node.js & Remotion Dependencies

Inside the repository root:

```bash
npm install
npm run typecheck
```

*Note: On the very first `remotion render` call, `@remotion/cli` automatically downloads Chrome Headless Shell (~150 MB). Ensure internet access for that first render; subsequent renders are 100% offline.*

---

## Step 5: Create Python Virtual Environment & Install Binary Wheels Only

Never run bare `pip install` into the global system Python. Create a project `.venv` using **64-bit Python 3.12** (or 3.11) and install **binary wheels only**:

### Windows PowerShell
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install --only-binary=:all: -r requirements.txt
```
*(If PowerShell blocks `Activate.ps1` due to ExecutionPolicy, you don't even need activation—simply run `.venv\Scripts\python.exe` directly for every Python command:)*
```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install --only-binary=:all: -r requirements.txt
```

### macOS / Linux
```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install --only-binary=:all: -r requirements.txt
```

What gets installed (`requirements.txt`):
- `numpy>=1.26.0,<2.3` — 48 kHz DSP math & mask arrays
- `scipy>=1.12.0` — Butterworth EQ filters, resampling, distance transforms
- `av>=12.0.0` (PyAV) — decodes any `.mp3`/`.mp4`/`.m4a`/`.wav`/`.png` cleanly without external codecs

*(Local TTS packages like `kokoro-onnx` are **NOT** used or required—voiceovers come directly from the user.)*

---

## Step 6: Verify Everything Works Out-of-the-Box

Run all three verification commands:

```powershell
# Windows (no activation needed if referencing .venv\Scripts\python.exe)
npm run typecheck
npm run calibrate
.\.venv\Scripts\python.exe -c "import numpy, scipy, av; print('PYTHON_OK')"
```

```bash
# macOS / Linux
npm run typecheck
npm run calibrate
python -c "import numpy, scipy, av; print('PYTHON_OK')"
```

Expected results:
1. `npm run typecheck` -> exits `0` cleanly.
2. `npm run calibrate` -> prints `All maps registered and verified: PASS` across all 13 Valorant maps (`max residual <= 0.01px @ 1080w`).
3. `PYTHON_OK` prints cleanly with **zero** compiler prompts or Smart App Control popups.

---

## Quick Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `meson.exe` / Smart App Control block / VS C++ compiler error | `uv` or Python 3.13/3.14 fell back to compiling `numpy`/`scipy` from source | Delete `.venv`, install official `python.org` 64-bit Python 3.12 (`py -3.12`), use `pip install --only-binary=:all: -r requirements.txt` |
| `ffmpeg is not recognized` | FFmpeg not on system `PATH` | Reopen terminal after `winget install Gyan.FFmpeg` or add FFmpeg `bin\` folder to Windows Environment Variables `Path` |
| `Unable to activate .venv\Scripts\Activate.ps1` | Windows PowerShell script policy | Call `.\.venv\Scripts\python.exe ...` directly instead of activating |
| First render hangs at Chrome download | Slow/blocked network downloading Chrome Headless Shell | Let Remotion finish downloading once, or check firewall/proxy settings |
