# AI Agent Setup & Production Instructions

This manual tells an AI agent **everything from zero**—how to install every tool on a brand-new PC (even one without Python, Node.js, or FFmpeg), how to extract exact minimap movement from a full-round VCT clip, how to ask the user for their voiceover, and how to render **1080×1920 @ 30fps pure animated Valorant VCT tactical shorts**.

---

## 0. Non-Negotiable Production Rules (READ FIRST)

Follow these five rules on **every** video you create:

1. **3-Part Viral Retention Format (~55–65s Total Short):**
   - **Part 1 (`0.00s` to `~3.8–4.8s` — Viral Hook via `hookClip`):** Run `tools/find-viral-hooks.py` to pull the highest-tension multi-kill / 1vX clutch / ability highlight straight from the clip (**cut open-loop BEFORE the final kill/outcome**). Renders centered `16:9` over a blurred ambient backdrop using **the clip's own audio** (+ rising beat intro), bold centered hook text **above** the clip (e.g. `"WHY THIS PLAY WAS *CRAZY ASF"`), and **`"EXPLANATION INCOMING..."` below** — ending with a rewind/whoosh flash into Part 2.
   - **Part 2 (`~4.0s` to `~32–34s` — Tactical Minimap Explainer):** Rewinds to round start (`timeRemap` starts right after `hookClip.endT + 0.12`). Static top-down minimap + Blueprint tactical explanation with **short 1.4–2.4s `inlineClips` inserts** for 3D/vertical moments while your voiceover (`<= 30s`) + PeakCut Hype captions keep rolling. *(Note: if the user gives a full `~60s` narration covering the whole round with no Part 3 cutaway, pass `--allow-long-vo` to `mix-user-reel.py`.)*
   - **Part 3 (`~32–34s` to `~60s` — Full Climax Clip Showcase via `clipCutaway`):** Beat-drop impact flash into the full round clip with a moody darkish filter and **no text above or below**, while music ramps up to normal full volume (`~0.80`)!
2. **Whole-Round Video Clip with STATIC/FIXED Minimap Is Mandatory Input:**
   The user **MUST provide a video clip (or VOD URL + timestamps) covering the entire round** with a **static / fixed-orientation minimap** (Observer HUD / non-rotating top-left minimap).
   - **STATIC MINIMAPS ONLY — NO rotating minimaps:** If the clip uses a rotating (`1P`) player minimap (where the minimap spins with the player's camera), **STOP and reject the clip**. Ask the user for a broadcast/Observer clip or a recording with **Minimap Rotate = Fixed / Off** so player coordinates can be extracted without orientation ambiguity.
   - **Never guess or invent player paths from memory or a text summary.**
   - If the user asks you to make a short *without* giving you the full-round static-minimap clip, **STOP and ask the user to provide one first** so you can read the exact in-game minimap and killfeed frame-by-frame.
3. **Ask the User for Voiceover — NO Local TTS:**
   **Never** use Kokoro or any local/AI text-to-speech engine to generate narration.
   - First extract the exact round play-by-play, decide the tight pacing, and write the **spoken script** for the user.
   - **Present the script to the user and ask them to record/send their voiceover file** (`.wav`, `.mp3`, `.m4a`, etc.). Wait until they provide the voiceover audio before mixing and rendering.
4. **ALWAYS Source Real Hype Beat Instrumental Music — NEVER Generate/Synthesize Your Own:**
   Find and download a **real, trending, energetic no-lyric hype-up beat instrumental** (hard trap/electronic/hybrid esports beat — e.g. via `yt-dlp`) on your own.
   - **NEVER synthesize or generate music locally** with Python/oscillators/DSP. Always find and download a real hype beat track.
   - **NO phonk tracks.**
   - **NO tracks with singing or rap vocals** (lyrics clash with the user's voiceover).
   - **NO peaceful bells, soft chimes, or calm spa audio.** Layer crisp Valorant Standard Vandal & Phantom gunfire, headshot crunches, whip-zoom whooshes, and mechanical slams from `public/audio/sfx/`.
5. **Zero Out-of-Bounds / Wall-Walking Players:**
   Every authored `data/rounds/<roundId>.json` **MUST** pass `python tools/snap-and-route-tracks.py data/rounds/<roundId>.json` so every player's waypoints snap inside playable map pixels and wall-crossing segments automatically A*-route inside corridors.

---

## 1. Clean-PC From-Scratch Installation (Even Without Python Installed)

> **See [INSTALL.md](INSTALL.md) for detailed OS troubleshooting.** Follow these steps in order if the user's machine is blank or missing tools:

### Step 1A: Check What Is Already Installed
Run in PowerShell (`Windows`) or shell (`macOS`/`Linux`):
```powershell
node -v
npm -v
py -0p          # Windows: lists official python.org installs
python --version
ffmpeg -version
yt-dlp --version
```

### Step 1B: Critical Windows Rule (`uv` & `meson.exe` Warning)
- **NEVER use `uv` or `uv`-downloaded Python builds on Windows 11.** Windows Smart App Control blocks `uv`'s unsigned `python.exe`.
- **NEVER use Python 3.13 / 3.14+ or 32-bit Python.** `numpy`/`scipy` fall back to compiling from source via **`meson.exe`**, which Windows Smart App Control blocks or fails without C/Fortran compilers.
- **ALWAYS** install **official digitally signed 64-bit Python 3.12** (or **3.11**) and pass **`--only-binary=:all:`** to `pip install`.

### Step 1C: Install Missing Prerequisites
**On Windows (PowerShell via `winget`):**
```powershell
winget install --id OpenJS.NodeJS.LTS -e --accept-package-agreements --accept-source-agreements
winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements
winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements
winget install --id yt-dlp.yt-dlp -e --accept-package-agreements --accept-source-agreements
```
*(Restart the shell or refresh `$env:Path` so `node`, `py`, `ffmpeg`, and `yt-dlp` resolve.)*

**On macOS (`brew`):** `brew install node@22 python@3.12 ffmpeg yt-dlp`
**On Ubuntu/Debian:** Install `ffmpeg`, `python3.12`, `python3.12-venv`, `nodejs` (v22+), and `yt-dlp`.

### Step 1D: Install Node Dependencies & Python Binary-Only Venv
```powershell
# 1. Node + Remotion dependencies
npm install
npm run typecheck

# 2. Isolated 64-bit Python 3.12 venv + pre-built binary wheels ONLY (no source compiling!)
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install --upgrade pip
.\.venv\Scripts\pip.exe install --only-binary=:all: -r requirements.txt
```
*(macOS/Linux: use `python3.12 -m venv .venv && ./.venv/bin/pip install --upgrade pip && ./.venv/bin/pip install --only-binary=:all: -r requirements.txt`.)*

### Step 1E: Verify Calibration & Tools
```powershell
npm run typecheck
npm run calibrate
.\.venv\Scripts\python.exe -c "import numpy, scipy, av; print('PYTHON_OK')"
```
Expected `npm run calibrate` output: `All maps registered and verified: PASS` (all 13 maps `< 0.01px` residual). Note that the very first `remotion render` run downloads Remotion's headless Chrome shell automatically (~150 MB).

---

## 2. Repository Structure & Built-In Assets

```text
├── INSTALL.md                         # Clean-PC installation & Windows Smart App Control guide
├── setup_instructions.md              # This AI agent manual
├── README.md                          # User-facing overview & prompt instructions
├── requirements.txt                   # Binary-only Python deps: numpy, scipy, av
├── package.json                       # Scripts: studio, typecheck, calibrate, render:*
├── data/
│   ├── rounds/*.json                  # Factual round timelines (tracks, utility, gunfire, kills, spike)
│   └── reels/*.json                   # Edit timelines (timeRemap, camera, shakes, spotlights, blueprint, captions)
├── public/
│   ├── fonts/Anton-Regular.ttf        # PeakCut "Hype" uppercase caption font
│   ├── assets/
│   │   ├── agents/                    # 28 cached Valorant agent portraits + manifest.json
│   │   ├── abilities/                 # 114 cached ability PNGs + manifest.json
│   │   └── maps/                      # Pixel-accurate 2048x2048 maps for ALL 13 Valorant maps!
│   │       ├── registry.json          # Master index + calibrated site/landmark coordinates
│   │       └── <mapId>/               # minimap.png, blueprint.png, manifest.json (callouts & landmarks)
│   └── audio/
│       ├── sfx/                       # Real Valorant Standard Vandal & Phantom one-shot WAV bank
│       └── *.wav                      # 48kHz mastered output WAVs
├── src/
│   ├── types/schema.ts                # TypeScript definitions for RoundData & ReelEditData
│   ├── engine/
│   │   ├── coordinates.ts             # 1080x1920 vertical canvas focus (540, 830) & camera math
│   │   ├── registration.ts            # 3-landmark 2x3 affine observer-to-map solver
│   │   └── timeline.ts                # timeRemap, keyframe interpolation, whip-snap camera, trauma shakes
│   ├── components/
│   │   ├── MinimapReel.tsx            # Master 3-part Remotion composition (Part 1 Hook -> Part 2 Minimap -> Part 3 Clip)
│   │   ├── HookClipLayer.tsx          # Part 1 blurred-bg centered hook clip + above/below Hype typography
│   │   ├── ReelThumbnail.tsx          # Reusable 1080x1920 <Still> high-CTR Reel/Shorts cover generator
│   │   ├── BaseMapLayer.tsx           # Renders public/assets/maps/<mapId>/minimap.png + site badges
│   │   ├── BlueprintLayer.tsx         # Tactical blueprint + sequential mintLine / blueCurve / redArrow
│   │   ├── UtilityLayer.tsx           # Smokes, Viper/Harbor walls, Sage barriers, mollies, recon, turrets
│   │   ├── SpikeAndEventsLayer.tsx    # Spike carry / drop (explicit spikeDrop event required!) / plant
│   │   ├── AgentMarkersLayer.tsx      # Agent tokens, team rings, heading cones, recoil kick, kill X
│   │   ├── GunfireAndCombatLayer.tsx  # Muzzle flashes, bullet tracers, armor sparks, kill crosshairs
│   │   ├── SpotlightLayer.tsx         # Radial dim spotlight (~16% luma outside) + count badges
│   │   └── CaptionsAndHudLayer.tsx    # Scoreboard header, live killfeed, PeakCut Hype captions
│   ├── Root.tsx                       # Registers Remotion <Composition> entries
│   └── index.ts
└── tools/
    ├── fetch-assets.py                # Refreshes cached /v1/agents portraits & abilities
    ├── build-all-maps.py              # Builds all Valorant minimaps/blueprints from riot /v1/maps
    ├── calibrate-landmarks.py         # Verifies 3-landmark registration across all 13 maps
    ├── track-from-minimap.py          # Static CV minimap extractor (FFT wall align, ZNCC icons, Death X + --write-round)
    ├── find-viral-hooks.py            # Scores & surfaces top 3 open-loop Part-1 viral hook candidates + preview strip
    ├── snap-and-route-tracks.py       # Snaps waypoints to walkable pixels & A*-routes around walls (0 OOB!)
    ├── mix-user-reel.py               # Mixes Part 1 clip audio + Part 2 VO/SFX/captions + Part 3 beat-drop audio
    └── qa-sheet.py                    # Builds timestamped phone-size contact_sheet.jpg via FFmpeg
```

### Pre-Built Maps (`public/assets/maps/<mapId>/`)
All 13 current Valorant maps are already measured pixel-for-pixel, oriented **Attackers at Bottom / Defenders at Top**, and ready to use directly by `meta.mapId`:
- `abyss`, `ascent`, `bind`, `breeze`, `corrode`, `fracture`, `haven`, `icebox`, `lotus`, `pearl`, `split`, `summit`, `sunset`

Always inspect `public/assets/maps/<mapId>/manifest.json` before placing waypoints to see exact `sites` and `callouts` (`x, y` in `[0..1]`). *(If Riot releases a future new map, run `python tools/build-all-maps.py` and `npm run calibrate`.)*

---

## 3. End-to-End Workflow: Turning a Whole-Round Clip + User Voiceover Into a VCT Animated Short

### Step 1: Collect the Whole-Round Clip
- Confirm you have the **entire round clip** (local video file or YouTube/VOD URL + round timestamps). If not provided, **ask the user before continuing**.
- Extract 1–2 fps frames + tight minimap & killfeed crops using FFmpeg:
  ```powershell
  ffmpeg -y -i "<whole_round_clip.mp4>" -vf "fps=1,crop=300:260:30:10,drawtext=text='%{n}':x=6:y=6:fontsize=18:fontcolor=yellow:box=1:boxcolor=black@0.8,tile=6x6" -frames:v 1 -update 1 mm_sheet.jpg
  ffmpeg -y -i "<whole_round_clip.mp4>" -vf "fps=1,crop=320:260:960:40,drawtext=text='%{pts\:hms}':x=6:y=6:fontsize=18:fontcolor=yellow:box=1:boxcolor=black@0.8,tile=6x6" -frames:v 1 -update 1 kf_sheet.jpg
  ```
  *(Adjust crop coordinates for 1080p/1440p captures as needed.)*

### Step 2: Extract Exact Coordinates via Static CV Tracker & Guarantee Zero Out-of-Bounds
1. **STATIC / FIXED MINIMAPS ONLY — NEVER accept rotating minimaps, and NEVER guess positions purely by eye.** First run the automated Computer-Vision minimap tracker (`tools/track-from-minimap.py`), which strictly requires a **static / fixed-orientation (`0°`/`180°`) top-left minimap** (and exits with an error if the clip only has a rotating 1P minimap):
   ```powershell
   .\.venv\Scripts\python.exe tools/track-from-minimap.py `
     --video "<whole_round_clip.mp4>" `
     --map <mapId> `
     --attackers <agent1,agent2,agent3,agent4,agent5> `
     --defenders <agent1,agent2,agent3,agent4,agent5> `
     --fps 1 `
     --out scratch/cv_track
   ```
   - If `track-from-minimap.py` exits with `ERROR: Static/fixed minimap required`, **DO NOT guess coordinates from a rotating minimap** — tell the user a static/fixed minimap clip is required and ask for one.
   - Open `scratch/cv_track/verify_align.png` *(static minimap alignment onto canonical geometry)* plus `scratch/cv_track/verify_detections.png` *(tracked player dots and yellow Red-team / cyan Blue-team Death `X` markers)*, and inspect `scratch/cv_track/tracks_detected.json` (`assignedTracks`, `deathClusters`).
2. Read `public/assets/maps/<mapId>/manifest.json` and author `data/rounds/<roundId>.json` combining the CV-verified `[x, y]` waypoints & death spots with your `kf_sheet.jpg` / `mm_sheet.jpg` utility (`smokeOn`, `wallOn`, `mollyOn`, `reconOn`, `turretOn`, `barrierOn`, `flash`), `gunfire`, `kill`, `spikeCarry`, `spikeDrop` *(emit explicit `spikeDrop` on carrier death so the dropped Spike stays visible!)*, and `spikePlant`.
3. **(Optional re-pin)** If you already drafted `data/rounds/<roundId>.json`, pin verified CV Death `X` coordinates directly before routing:
   ```powershell
   .\.venv\Scripts\python.exe tools/track-from-minimap.py --video "<whole_round_clip.mp4>" --map <mapId> --round data/rounds/<roundId>.json --write-round --out scratch/cv_track
   ```
4. Ensure all 10 agents exist in `public/assets/agents/` (run `.\.venv\Scripts\python.exe tools/fetch-assets.py` if Riot adds a new agent like `hush` or `miks`).
5. **Tip for exact coordinates on noisy minimaps:** If `verify_detections.png` has red/utility clutter, overlay a `0.05`/`0.1` coordinate grid onto cropped `verify_align` minimap frames at key kill timestamps so you can confirm exact `[x, y]` positions directly against `public/assets/maps/<mapId>/manifest.json`.
6. **MANDATORY — Prepare lightweight seek-safe clip for Remotion (`-g 15 -bf 0`):** Always run `track-from-minimap.py` on the original high-res source video, then transcode a `1280×720 @ 30fps` copy with short keyframes (`-g 15 -bf 0`) into `public/video/<roundId>-clip.mp4`:
   ```powershell
   ffmpeg -y -i "<whole_round_clip.mp4>" -vf "scale=1280:720,fps=30" -c:v libx264 -preset fast -crf 22 -g 15 -bf 0 -c:a aac -b:a 128k -movflags +faststart public/video/<roundId>-clip.mp4
   ```
   *(Short `-g 15` keyframe spacing guarantees Remotion `<OffthreadVideo>` never hits sparse-GOP seek errors at `hookClip.clipOffsetS` or `inlineClips`!)*
7. **MANDATORY — Prevent players from walking outside the map:**
   ```powershell
   .\.venv\Scripts\python.exe tools/snap-and-route-tracks.py data/rounds/<roundId>.json
   ```
   Wait until it reports snapped waypoints & routed wall-crossing segments, guaranteeing 100% of player movement stays strictly inside walkable floor.

### Step 2B: Surface the Best Part-1 Viral Hook (`tools/find-viral-hooks.py`)
1. Run the multi-signal hook detector to score kill bursts, 1vX / trigger-discipline proximity, audio firearm transients, 3D VFX bursts, and anti-spoiler open-loop windows:
   ```powershell
   .\.venv\Scripts\python.exe tools/find-viral-hooks.py `
     --video public/video/<roundId>-clip.mp4 `
     --tracks scratch/cv_track/tracks_detected.json `
     --round data/rounds/<roundId>.json `
     --hook-dur 4.2 `
     --out scratch/hooks
   ```
2. Open `scratch/hooks/hook_candidates.jpg` and inspect the Top 3 candidate strips visually:
   - Pick the most explosive or curiosity-inducing `3.8s–4.8s` window that **cuts BEFORE the final kill/defuse outcome** (*open loop*).
   - Write a scroll-stopping `topText` (rendered above the blurred-backdrop centered clip, e.g. `"WHY THIS PLAY WAS *CRAZY ASF"` or `"0 SHOTS FIRED IN *1v3?!"`) and set `bottomText` to `"EXPLANATION INCOMING..."`.

### Step 3: Draft Script & Ask the User for Voiceover (NO Local TTS)
1. Write a punchy `<= 30s` narration script **starting at Part 2** (since Part 1 plays the hook clip's own audio!) synced to the round's key tactical beats (include PeakCut `*gold` emphasis markers on key numbers/names/terms, e.g. `"Down *12–11, *f0rsakeN lurks *behind the push!"`).
2. **Send the exact script + estimated target pacing to the user and ask them to record and supply their voiceover file** (`.wav`, `.mp3`, `.m4a`). When you receive the voiceover, detect real acoustic silence gaps (`>= 0.24s`) to emit explicit `{ "startT", "endT", "caption" }` entries in `scratch/<roundId>_script.json`:
   ```json
   [
     { "startT": 0.10, "endT": 2.40, "caption": "Down *12–11, PRX call an *illegal Omen lurk." },
     { "startT": 2.65, "endT": 5.90, "caption": "Nobody clears the corner — *f0rsakeN creeps behind them all!" }
   ]
   ```

### Step 4: Author `data/reels/<roundId>-reel.json` & Mix 3-Part Audio
1. Build `data/reels/<roundId>-reel.json` following `ReelEditData` in [schema.ts](src/types/schema.ts):
   - **`hookClip` (Part 1, `0.0s – ~4.2s`):** `{ startT: 0.0, endT: 4.2, src, clipOffsetS, topText, bottomText: "EXPLANATION INCOMING..." }`.
   - **Part 2 Timeline Offset (`hookEnd + 0.12s`, e.g. `4.32s`):** Start `timeRemap`, `camera`, `shakes`, `visualModes`, `inlineClips`, `spotlights`, and `blueprintOverlays` right at `hookClip.endT + 0.12`, capping Part 2 duration at `<= 30.0s` before `clipCutaway.startT`! *(Note: `mix-user-reel.py` automatically shifts `vo_0s` and `captions`/`wordCaptions` onto `hookClip.endT + 0.12` so you write `script.json` from `0.0s` relative to the VO!)*
   - **Inline 3D/Action Clip Inserts (`inlineClips`):** Add tight `1.4–2.4s` `{ id, startT, endT, src, clipOffsetS }` cuts whenever Part 2 VO describes a vertical/3D event while **PeakCut Hype captions continue smoothly underneath**.
   - **Fast whip-snap `camera`** (`transitionDuration: 0.11–0.14`, `easing: "whip"` / `"expo"`), **trauma `shakes`**, **Blueprint Mode** (`mintLine` / `blueCurve` / `redArrow` / `zonePulse`), and **`spotlights`**.
2. **Always find a real hype-up beat instrumental online — NEVER generate or synthesize music locally.** Search & download a trending, hard-hitting **NO-LYRIC** hype beat track on your own (zero vocals/lyrics, NO phonk, NO calm chimes) using `yt-dlp`, and inspect the drop window to verify zero vocals.
3. Mix all 3 parts cleanly with `tools/mix-user-reel.py` (uses PyAV + NumPy/SciPy — zero TTS, zero `meson.exe`):
   ```powershell
   .\.venv\Scripts\python.exe tools/mix-user-reel.py `
     --round data/rounds/<roundId>.json `
     --reel data/reels/<roundId>-reel.json `
     --vo path/to/user_voiceover.wav `
     --music path/to/trending_no_lyric_instrumental.wav `
     --script path/to/script_segments.json `
     --clip-audio public/video/<clip>.mp4 `
     --music-offset 0.0
   ```
   *(Pass `--allow-long-vo` if the user deliberately supplies a full-round `~60s` VO with interleaved `inlineClips` and no Part 3 cutaway; pass `--vo-includes-hook` if their VO already starts talking over Part 1 at `0.0s`.)*

### Step 5: Register, Render, & Visually + Aurally QA
1. Register `<Composition id="..." ... />` in [src/Root.tsx](src/Root.tsx) and add a `"render:<name>"` script to [package.json](package.json).
2. Run:
   ```powershell
   npm run typecheck
   npm run calibrate
   npm run render:<name>
   ```
3. **Mandatory QA Verification before finishing:**
   - Generate contact sheet: `.\.venv\Scripts\python.exe tools/qa-sheet.py renders/<reelId>.mp4 scratch/qa_<name>`
   - Extract full-res `1080×1920` frames of spotlights, Blueprint diagrams, and combat kills and inspect visually (confirming zero OOB dots, zero cropped text, crisp PeakCut Hype captions, and clean Blueprint camera framing).
   - Run `ffmpeg -i renders/<reelId>.mp4 -af volumedetect -vn -f null NUL` and verify punchy loudness (`mean_volume` roughly `-16 dB` to `-11 dB`, zero clipping `max_volume <= -0.5 dB`).
