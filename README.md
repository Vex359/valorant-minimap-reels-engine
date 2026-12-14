# Valorant VCT Minimap Animation Engine

A **3-Part Viral Hook + Minimap Animation + Climax Clip** vertical video engine (`1080 × 1920 @ 30fps`) built for high-retention **Valorant pro round Shorts/Reels (~60s)** powered by **clip hooks**, **static minimap animation**, **your voiceover**, and **trending no-lyric instrumental music**.

## Example Output

> **PRX vs EDG · Breeze Round 6 (ZmjjKK Sheriff + Blade Storm Ace)** — **Part 1** 4.2s viral clip hook (`"HOW DID KANGKANG SURVIVE THIS?!"` + `"EXPLANATION INCOMING..."` with clip audio over blurred backdrop) -> **Part 2** 30s minimap/Blueprint animated explainer (`inlineClips` + Hype captions) -> **Part 3** 30s full clip showcase.

[![Watch EDG vs PRX Breeze R6 Output](docs/edg-prx-breeze-preview.gif)](docs/edg-prx-breeze-r6-demo.mp4)

**[▶ Watch Full Output Video with Audio (`docs/edg-prx-breeze-r6-demo.mp4`)](docs/edg-prx-breeze-r6-demo.mp4)** *(click the preview or link above, then click **View raw** on GitHub to play/download the 7.1 MB MP4 with sound)*

---

## How the 3-Part Format & Inputs Work

1. **Part 1 (`0s – ~4.2s` Viral Gameplay Hook):** `tools/find-viral-hooks.py` surfaces the top open-loop climax/multi-kill moment right from the round clip. Renders centered `16:9` over a blurred ambient backdrop with the **clip's own audio**, bold hook text **above** (e.g., `"WHY THIS PLAY WAS CRAZY ASF"`), and **`"EXPLANATION INCOMING..."` below** — rewinding before the round ends.
2. **Part 2 (`~4s – ~34s` Animated Tactical Explainer):** Static-calibrated top-down minimap + Blueprint breakdown, `inlineClips` for 3D aerials, PeakCut Hype captions synced to your voiceover, and ducked hype beat + Valorant Vandal/Phantom SFX.
3. **Part 3 (`~34s – ~64s` Full Climax Clip):** Beat drop into the full round clip at normal music volume with a darkish cinematic grade and zero text overlays above/below.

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
npm run render:breeze     # EDG vs PRX Breeze R6 ZmjjKK Ace (3-Part Hook -> Explainer -> Full Clip)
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
public/assets/        # Cached 30 agents, 123 abilities, and all 13 pixel-accurate maps
public/audio/         # Mastered 48kHz stereo mixes + real Valorant Standard Vandal/Phantom SFX
public/fonts/         # Anton-Regular.ttf (PeakCut Hype captions)
src/engine/           # 3-point affine registration, coordinates, whip camera & trauma shake solvers
src/components/       # HookClipLayer, MinimapReel, Blueprint, Utility, Gunfire, ReelThumbnail & HUD layers
tools/                # track-from-minimap.py, find-viral-hooks.py, snap-and-route-tracks.py, mix-user-reel.py, qa-sheet.py, calibrate-landmarks.py
```

---

## Legal Notice

Created under Riot Games' "Legal Jibber Jabber" policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.
