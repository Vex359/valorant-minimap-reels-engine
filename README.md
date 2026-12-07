# Valorant Minimap Reels Engine

A pure top-down **SVG + JSON + Remotion** vertical shorts engine (`1080 × 1920 @ 30fps`) built for high-intensity Valorant tactical breakdowns — **zero gameplay footage**, just crisp animated minimaps, blueprint diagrams, gunfire tracers, screen shakes, live killfeeds, voiceover, and battle music.

---

## How to Prompt the AI Agent to Make a Video

You **do not** need to write JSON, coordinates, or keyframes yourself. Just give the AI agent any of these **3 simple inputs**:

1. **A Pro Match or Round**
   > *"Make a 30s minimap short of PRX vs EG on Lotus Round 11 — explain how the flank broke the hold."*
2. **A Simple Script or Rough Beats (with Valorant Callouts)**
   > *"Map: Icebox. 2 attackers fake A with a Viper smoke, pull the Mid defender over, then 3 attackers burst B Main onto the solo anchor and plant."*
   *(Just name the map, teams/agents, and what happens — no coordinates needed.)*
3. **A VOD Link or Gameplay/Minimap Recording**
   > *"Watch this clip from `04:10` to `04:55` and turn the play into a 25s minimap breakdown."*

> **For AI Agents:** See [setup_instructions.md](setup_instructions.md) for full environment setup, audio synthesis, asset calibration, and timeline rules.

---

## Ready-to-Use Maps (All 13 Current Valorant Maps)

Every map in Valorant right now is **already measured pixel-by-pixel** from Riot's official geometry, oriented Attackers-at-Bottom, and ready to pick directly (`minimap.png`, `blueprint.png`, and exact callout coordinates in `public/assets/maps/<mapId>/manifest.json`):

`abyss` · `ascent` · `bind` · `breeze` · `corrode` · `fracture` · `haven` · `icebox` · `lotus` · `pearl` · `split` · `summit` · `sunset`

Just pick the map you want in your prompt — no extra map setup needed.

---

## What the Engine Renders

- **Pixel-Accurate Minimaps & Blueprints:** All 13 maps (`2048×2048`) derived pixel-for-pixel from Riot's official map geometry, with sequential `mintLine`, `blueCurve`, and `redArrow` overlays.
- **Dynamic Combat Visuals:** Muzzle flashes, glowing bullet tracers, armor sparks, shooter recoil kicks, radial kill shatters, permanent `X` death markers, and a live Valorant-style killfeed.
- **Snappy Camera, Trauma Shakes & Hype Subtitles:** `0.10–0.14s` whip-snap camera zooms, feathered spotlights, crimson impact vignettes, and PeakCut **Hype** subtitles (`Anton` uppercase, 1–2 word pop, zero box).
- **48 kHz Combat Audio:** Local Kokoro-82M voiceover, sidechained **140 BPM dark battle beat**, real Valorant **Standard Vandal & Phantom** gunfire, headshot crunches, and mechanical spike slams.

---

## Quick Start

```bash
# 1. Install dependencies
npm install
npm run typecheck

# 2. Verify 3-landmark map registration
npm run calibrate

# 3. Preview & scrub timelines in Remotion Studio
npm run studio

# 4. Render included 1080x1920 H.264 MP4 shorts
npm run render:pilot      # FNATIC vs. LOUD LOCK//IN Icebox R15
npm run render:teaching   # Icebox A-Fake-Into-B Playbook
```

### Regenerating Audio (Optional)
Pre-mixed `48 kHz` WAV files are already included in `public/audio/`. To re-synthesize voiceover, battle music, and gunfire SFX locally:
```bash
pip install -r requirements.txt
python tools/build-combat-reels.py
```
*(Requires Kokoro-82M ONNX models in `~/.faceless-shorts/kokoro/` — see [setup_instructions.md](setup_instructions.md).)*

---

## Project Structure

```text
data/rounds/          # Factual round timelines (player waypoints, utility, gunfire, kills, spike)
data/reels/           # Edit timelines (timeRemap, whip-zoom camera, shakes, spotlights, captions)
public/assets/        # Cached Valorant-API icons + pixel-accurate maps (all 13 Valorant maps)
public/audio/         # Mastered 48kHz stereo combat audio + real Valorant Vandal/Phantom SFX
public/fonts/         # Anton font for PeakCut Hype subtitles
src/engine/           # 3-point affine registration, coordinate space, timeline & shake solvers
src/components/       # Remotion minimap, blueprint, gunfire, markers, spotlight & HUD layers
tools/                # Asset fetcher, 13-map pixel builder, landmark calibrator, audio mixer, QA sheet
docs/                 # Production Guide PDF
```

---

## Legal Notice

Created under Riot Games' "Legal Jibber Jabber" policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.
