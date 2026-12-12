# Valorant VCT Minimap Animation Engine

A hybrid **Minimap Animation + Tactical Short** vertical video engine (`1080 × 1920 @ 30fps`) designed to explain **crazy VCT pro Valorant rounds in ~60 seconds** (`<= 30s` animated breakdown with smart 3D inline clip moments + `~30s` full round clip attached at the end), powered by **your voiceover** and **trending no-lyric instrumental music**.

## Example Output

> **PRX vs EDG · Breeze Round 6 (ZmjjKK Sheriff + Blade Storm Ace)** — 30s animated explainer (`static minimap` -> `Blueprint` -> `inline 3D updraft insert` -> `A Main ace finish`) + 30s attached full clip with Beat-synced Valorant Vandal/Phantom combat mix & PeakCut Hype captions.

[![Watch EDG vs PRX Breeze R6 Output](docs/edg-prx-breeze-preview.gif)](docs/edg-prx-breeze-r6-demo.mp4)

**[▶ Watch Full Output Video with Audio (`docs/edg-prx-breeze-r6-demo.mp4`)](docs/edg-prx-breeze-r6-demo.mp4)** *(click the preview or link above, then click **View raw** on GitHub to play/download the 7.1 MB MP4 with sound)*

---

## How the Format & Inputs Work

1. **Part 1 (`0s – <=30s` Animated Explainer):** Crisp pixel-accurate top-down minimap + Blueprint breakdown, automatically jumping for 1.5–2.5s into real clip snippets (`inlineClips`) whenever your voiceover describes a **3D / aerial / crucial moment** (e.g., an agent updrafting mid-air), while PeakCut Hype captions keep rolling. Music stays lowered under your voice.
2. **Part 2 (`~30s – ~60s` Full Clip Showcase):** Hands off cleanly into the full ~30s round clip at the end (darkish cinematic grade, zero text overlays above/below, trending no-lyric music at normal volume).

### What You Provide the AI Agent
1. **A Video Clip of the Whole Round (Static Minimap Only)** *(Required)*
   Give the AI agent a video file (`.mp4`/`.mkv`/`.mov`) or VOD link + timestamps covering the **entire round** with a **static / fixed-orientation minimap** (Observer HUD or Minimap Rotate = Fixed/Off). **Rotating 1P minimaps are NOT accepted** and are automatically rejected by `tools/track-from-minimap.py` so player paths remain unambiguous and A*-routed inside playable corridors (`0` out-of-bounds movement).
2. **Your Voiceover Recording** *(Required — No Local/AI TTS)*
   The agent drafts a `<= 30s` narration script first and asks you to send your voiceover recording (`.wav`, `.mp3`, or `.m4a`).
3. **Music Preference (Optional)**
   By default, the agent sources **trending high-energy no-lyric instrumental music** (no vocals, **no phonk**, no calm bells/chimes), lowered under your voice and normal-volume on the ending clip.

> **For AI Agents & Fresh PCs:**
> - **Brand-new PC (even with no Python, Node, or FFmpeg installed)?** Follow [INSTALL.md](INSTALL.md) from start to finish (includes automated `winget` / `brew` / `apt` setup and avoids Windows 11 Smart App Control `uv` / `meson.exe` issues).
> - **Full AI production workflow:** Read [setup_instructions.md](setup_instructions.md).

---

## Ready-to-Use Maps (All 13 Current Valorant Maps)

Every current Valorant map is **already measured pixel-by-pixel** (`2048×2048`) from Riot's official geometry, oriented Attackers-at-Bottom, and verified (`<= 0.01px` registration residual) in `public/assets/maps/<mapId>/`:

`abyss` · `ascent` · `bind` · `breeze` · `corrode` · `fracture` · `haven` · `icebox` · `lotus` · `pearl` · `split` · `summit` · `sunset`

Plus automatic **`snap-and-route-tracks.py`** A* walkable corridor routing ensures players stay inside the map and never walk through walls.

---

## What the Engine Renders

- **Pure Top-Down Minimap & Blueprint Style:** Crisp 2048px Riot-calibrated minimaps and dark Blueprint schematics with sequential `mintLine`, `blueCurve`, and `redArrow` overlays.
- **Violent Gunfire & Combat Visuals:** Muzzle flashes, bullet tracers, armor sparks, shooter recoil kicks, lethal kill crosshairs, permanent `X` markers, trauma shakes, and a live killfeed.
- **Snappy Motion & PeakCut Hype Captions:** `0.11–0.14s` whip-snap camera zooms, feathered spotlights, `Anton` uppercase Hype captions (1–2 words pop in crimson `#FF3C3C` and gold `*` highlights, no box).
- **48 kHz User-Voiceover Combat Mix (`tools/mix-user-reel.py`):** Your voiceover + sidechain-ducked trending instrumental music + real Valorant **Standard Vandal & Phantom** shots, headshot crunches, whip-zoom whooshes, and mechanical slams.

---

## Quick Start (Once Tools Are Installed via [INSTALL.md](INSTALL.md))

```powershell
# 1. Install Node deps & create clean Python 3.12 binary-wheel venv
npm install
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install --upgrade pip
.\.venv\Scripts\pip.exe install --only-binary=:all: -r requirements.txt

# 2. Verify TypeScript & 13-map calibration
npm run typecheck
npm run calibrate

# 3. Preview or render included animated examples
npm run studio
npm run render:breeze     # EDG vs PRX Breeze R6 ZmjjKK Ace (Hybrid 30s explainer + 30s clip)
npm run render:haven      # PRX vs NRG Haven R24 Omen Spawn-Ult Ace
npm run render:pilot      # FNATIC vs LOUD LOCK//IN Icebox R15
npm run render:teaching   # Icebox A-Fake-Into-B Playbook
```

---

## Project Structure

```text
INSTALL.md            # From-zero installation guide for blank PCs (Windows/macOS/Linux + Python 3.12 binary fix)
setup_instructions.md # Mandatory production rules & workflow for AI agents
data/rounds/          # Factual round timelines (A*-verified waypoints, utility, gunfire, kills, spike)
data/reels/           # Edit timelines (timeRemap, whip-zoom camera, shakes, spotlights, captions)
public/assets/        # Cached 28 agents, 114 abilities, and all 13 pixel-accurate maps
public/audio/         # Mastered 48kHz stereo mixes + real Valorant Standard Vandal/Phantom SFX
public/fonts/         # Anton-Regular.ttf (PeakCut Hype captions)
src/engine/           # 3-point affine registration, coordinates, whip camera & trauma shake solvers
src/components/       # Minimap, blueprint, utility, gunfire, markers, spotlight & HUD layers
tools/                # track-from-minimap.py, snap-and-route-tracks.py, mix-user-reel.py, qa-sheet.py, calibrate-landmarks.py, build-all-maps.py
```

---

## Legal Notice

Created under Riot Games' "Legal Jibber Jabber" policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.
