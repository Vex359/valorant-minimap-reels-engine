# AI Agent Setup & Production Instructions

This document tells another AI agent everything needed to set up, operate, extend, and render **1080×1920 @ 30fps** pure top-down Valorant Minimap Reels from this repository.

> **Core Rule:** Zero gameplay footage. Every frame is pure top-down SVG minimap + tactical blueprint animation driven by JSON timelines and Remotion. Audio must be punchy and combat-driven (battle music, rifle gunfire, headshot crunches, whip-zooms, mechanical spike slams) — **never** use bell chimes or calm/peaceful sound effects.

---

## 1. Environment Prerequisites & First-Time Setup

### Required System Tools
1. **Node.js 22+** and `npm`
2. **FFmpeg** on `PATH` (used by Remotion for H.264/AAC encoding and `tools/qa-sheet.py`)
3. **Python 3.10+**

### Install Node Dependencies
```bash
npm install
npm run typecheck
```
*(Note: On the first Remotion render, `@remotion/cli` automatically downloads Chrome Headless Shell.)*

### Install Python Audio Dependencies & Kokoro-82M Voice Models
`tools/build-combat-reels.py` synthesizes local neural voiceover + 48 kHz stereo battle music + rifle gunfire without paid APIs.

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux:       source .venv/bin/activate
pip install -r requirements.txt
```

Download the Kokoro-82M ONNX voice files once into `~/.faceless-shorts/kokoro/` (or set `FACELESS_HOME=/custom/path` so models live at `$FACELESS_HOME/kokoro/`):
- `kokoro-v1.0.onnx` (~310 MB): `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx`
- `voices-v1.0.bin` (~27 MB): `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin`

### Verify Existing Setup Out-of-the-Box
All cached agent/ability icons (`public/assets/`), Icebox Patch `6.02` SVGs, and pre-mixed WAV audio (`public/audio/`) are included in the repo. Run:
```bash
npm run typecheck
npm run calibrate
npm run render:pilot
```
Expected `npm run calibrate` result: `Registration Status: PASS` (verification landmark error `< 0.003`).

---

## 2. Repository Map

```text
├── docs/
│   └── Valorant_Minimap_Reel_Production_Guide.pdf   # Original format & visual specification
├── data/
│   ├── rounds/*.json            # Factual round timelines (tracks, headings, utility, gunfire, kills, spike)
│   └── reels/*.json             # Edit timelines (timeRemap, whip camera, shakes, spotlights, blueprint, captions)
├── public/
│   ├── fonts/                   # Anton-Regular.ttf (PeakCut Hype subtitle font)
│   ├── assets/
│   │   ├── agents/              # Cached /v1/agents portraits + manifest.json
│   │   ├── abilities/           # Cached ability icons + manifest.json
│   │   └── maps/                # Pixel-accurate 2048x2048 maps for ALL 13 Valorant maps!
│   │       ├── registry.json    # Master index of all 13 maps + A/B/C site coordinates
│   │       └── <mapId>/         # minimap.png, blueprint.png, manifest.json (all callouts + landmarks)
│   └── audio/
│       ├── sfx/                 # Real Valorant Standard Vandal & Phantom one-shot WAV bank
│       └── *.wav                # 48kHz stereo mastered VO + 140 BPM battle music + combat SFX
├── src/
│   ├── types/schema.ts          # Full TypeScript schema for RoundData & ReelEditData
│   ├── engine/
│   │   ├── coordinates.ts       # 1080x1920 viewport focus (540, 830), world transform + shake CSS
│   │   ├── registration.ts      # 3-landmark 2x3 affine solver + verification checker
│   │   └── timeline.ts          # timeRemap, waypoint interpolation, whip-snap camera, trauma shake
│   ├── components/
│   │   ├── MinimapReel.tsx          # Master Remotion composition
│   │   ├── BaseMapLayer.tsx         # Renders minimap.svg
│   │   ├── BlueprintLayer.tsx       # Dissolves blueprint.svg + mintLine / blueCurve / redArrow overlays
│   │   ├── UtilityLayer.tsx         # Smokes, Viper/Harbor walls, Sage barriers, mollies, recon, turrets
│   │   ├── SpikeAndEventsLayer.tsx  # Spike carry / drop / pulsing plant marker
│   │   ├── AgentMarkersLayer.tsx    # 58px agent portraits, team rings, heading wedges, recoil kick, kill X
│   │   ├── GunfireAndCombatLayer.tsx# Muzzle flashes, bullet tracers, armor sparks, lethal kill shatters
│   │   ├── SpotlightLayer.tsx       # Feathered radial spotlight (~16-19% outside luma) + count digits
│   │   └── CaptionsAndHudLayer.tsx  # Top scoreboard, live killfeed stack, edge flash, *accent captions
│   ├── Root.tsx                 # Registers Remotion <Composition> entries
│   └── index.ts
├── tools/
│   ├── fetch-assets.py          # Pulls/refreshes Valorant-API agent & ability PNGs
│   ├── build-all-maps.py        # Builds pixel-accurate 2048x2048 minimap, blueprint & manifest for ALL Valorant maps
│   ├── calibrate-landmarks.py   # Validates 3-point affine registration across all 13 maps in registry.json
│   ├── build-combat-reels.py    # Synthesizes Kokoro VO, 140 BPM battle beat, gunfire SFX & synced JSONs
│   └── qa-sheet.py              # Builds timestamped phone-size contact_sheet.jpg via FFmpeg
├── renders/                     # Output directory for rendered .mp4 files (gitignored)
├── package.json
├── requirements.txt
└── setup_instructions.md
```

---

## 3. How to Build a New Video (Agent Workflow)

A user may give you **any** of these 3 input types:
1. **A pro match/round reference** (e.g., *"PRX vs EG Lotus R11"* or a YouTube/VLR link + timestamp) — look up roster/agents/round facts (`vlr.gg` or VOD minimap frames), trace positions, write the script.
2. **A script or rough tactical beats** (e.g., callouts + agent names + what happens per beat) — map callouts directly onto normalized `[0..1]` map coordinates.
3. **A VOD/screen recording** — extract frames with `ffmpeg` (`fps=1` or `fps=2`), crop the observer minimap corner, register 3 non-collinear landmarks against `minimap.svg`, and log player paths & event timestamps.

### Step 1: Just Pick the Needed Map (All 13 Maps Ready!)
**Every current Valorant map is already built, oriented (Attackers at Bottom, Defenders at Top), and measured down to every pixel** from Riot's official `1024×1024` `/v1/maps` geometry (`0.00–0.01 px` calibration residual).

You do **not** need to trace or rebuild maps—just pick the needed `mapId` in `round.meta.mapId`:
- `abyss`, `ascent`, `bind`, `breeze`, `corrode`, `fracture`, `haven`, `icebox`, `lotus`, `pearl`, `split`, `summit`, `sunset`

**Before placing any waypoints, read `public/assets/maps/<mapId>/manifest.json`** (and optionally inspect `public/assets/maps/<mapId>/minimap.png`). It contains:
- Exact `activeBounds` (`[minX, minY, maxX, maxY]`)
- Exact `sites` (`A`, `B`, `C` coordinates)
- Every official Riot `callouts` entry (`{ label, x, y, onPlayablePixel }`) pre-projected into the exact `[0..1]` space of `minimap.png` and `blueprint.png`!

If Riot ever releases a **brand-new map** or updates a map in a future patch, simply run:
```bash
python tools/build-all-maps.py
npm run calibrate
```
If new agents are released that aren't in `public/assets/agents/`, add them to `TARGET_AGENTS` in `tools/fetch-assets.py` and run `python tools/fetch-assets.py`.

### Step 2: Author `data/rounds/<slug>.json` (`RoundData`)
Follow `src/types/schema.ts`:
- **Coordinates:** Normalized `[0..1]` across the `1000×1000` map viewBox (`[0,0]` top-left, `[1,1]` bottom-right).
- **Heading:** Degrees (`0` = East/Right, `-90` = North/Up, `90` = South/Down, `180` = West/Left).
- **Corridor waypoints:** Add intermediate waypoints at turns/stops in `tracks[].keys` so interpolated markers stay inside corridors instead of cutting through walls.
- **Combat events:**
  - `gunfire`: `{ kind: "gunfire", t, actor, targetActor (or x2/y2), weapon: "vandal"|"phantom", shots: 2..5, x, y }` — drives muzzle flashes, glowing tracers, recoil kicks, and synced rifle audio.
  - `kill`: `{ kind: "kill", t, actor, victim, headshot: true|false, shots, x, y }` — triggers lethal tracer burst, explosive red shatter, permanent `X` death marker, live killfeed toast, screen shake, crimson edge flash, and headshot crunch audio.
  - `wallOn`, `smokeOn`, `reconOn`, `turretOn`, `barrierOn`, `mollyOn`, `flash`, `spikeCarry`, `spikeDrop`, `spikePickup`, `spikePlant`.

### Step 3: Synthesize Voiceover + Battle Audio First (`tools/build-combat-reels.py`)
**Always generate the voiceover before locking edit keyframes** so every camera snap and caption matches spoken words:
- Use `kokoro` voice `am_fenrir` at `speed=1.16` (or similar crisp, urgent cadence) with tight gaps (`0.10–0.16s`).
- Mix at `48 kHz` stereo with:
  - **140 BPM dark battle music** sidechain-ducked under VO (`0.25` gain while speaking, `0.56` in action gaps).
  - **Whip-zoom air rips** aligned to `camera` transitions.
  - **Spatial Vandal/Phantom shots + headshot crunches** mapped via `round_time_to_edit_time(ev["t"], timeRemap)`.
  - **Heavy mechanical spike slam** on `spikePlant` — **never** bells or chimes.

### Step 4: Lock `data/reels/<slug>-reel.json` (`ReelEditData`)
- **`timeRemap`**: Map `editT` $\to$ `roundT` (fast-forward dead rotations, slow down key duels).
- **`camera`**: Use `zoom: 1.0–1.05` for full overview and `zoom: 1.75–2.08` for site punch-ins. Use `transitionDuration: 0.10–0.14` with `"easing": "whip"` or `"expo"` for snappy movement.
- **`shakes`**: Add explicit trauma shakes on wall slams, breach cuts, etc. (`kill` and `spikePlant` auto-inject hard shakes).
- **`blueprintOverlays`**: Reveal tactical overlays sequentially (`mintLine`, `blueCurve`, `redArrow`, `zonePulse`, `diamondMarker`) with fast `drawDuration` (`0.12–0.24s`).
- **`captions` & `wordCaptions`**: `tools/build-combat-reels.py` automatically outputs `wordCaptions` (`[{w, s, e, key?}]`) aligned to the Kokoro audio using acoustic pauses + RMS-valley snapping. Wrap key words in `*word` to give them `#FFD700` gold emphasis; `CaptionsAndHudLayer.tsx` renders them in PeakCut's **Hype** style (`Anton` uppercase, max 2 words at a time, zero box, `#FF3C3C` active pop `0.94 -> 1.14 -> 1.09`).

### Step 5: Register in `src/Root.tsx`, Render, and Run Visual + Audio QA
1. Import the new round + reel JSON in `src/Root.tsx` and add a `<Composition id="..." ... />`.
2. Add a render script in `package.json` or run:
   ```bash
   npm run typecheck
   npx remotion render src/index.ts <CompositionId> renders/<output>.mp4 --codec=h264 --crf=18
   ```
3. **Mandatory QA before handing off:**
   ```bash
   python tools/qa-sheet.py renders/<output>.mp4 /tmp/qa_check
   ffmpeg -i renders/<output>.mp4 -af volumedetect -f null -
   ```
   Inspect `/tmp/qa_check/contact_sheet.jpg` (plus key full-res stills via `npx remotion still`) to verify:
   - Markers stay inside walkable corridors and match the voiceover beat.
   - No collisions between portraits, count badges, top HUD, killfeed, or bottom captions.
   - `mean_volume` sits cleanly around `-14 dB` to `-16 dB` with zero clipping (`max_volume <= -0.5 dB`).
