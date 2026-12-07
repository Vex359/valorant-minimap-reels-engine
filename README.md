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

## What the Engine Renders

- **Pure Top-Down Minimap & Tactical Blueprint (`SVG`):** Verified **Patch 6.02 Icebox** layout (`minimap.svg` + multi-layer `blueprint.svg`) with sequential `mintLine`, `blueCurve`, and `redArrow` overlays.
- **Dynamic Combat Visuals:** Muzzle flashes, glowing bullet tracers, armor sparks, shooter recoil kicks, radial kill shatters, permanent `X` death markers, and a live Valorant-style killfeed.
- **Snappy Camera & Trauma Shakes:** `0.10–0.14s` whip-snap camera zooms, feathered spotlights, crimson impact vignettes, and `*highlighted` phone-safe captions.
- **48 kHz Combat Audio:** Local Kokoro-82M voiceover, sidechained **140 BPM dark battle beat**, spatially panned Vandal/Phantom shots, headshot crunches, and mechanical spike slams.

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
public/assets/        # Cached Valorant-API icons + Icebox 6.02 minimap.svg & blueprint.svg
public/audio/         # Mastered 48kHz stereo combat audio mixes
src/engine/           # 3-point affine registration, coordinate space, timeline & shake solvers
src/components/       # Remotion minimap, blueprint, gunfire, markers, spotlight & HUD layers
tools/                # Asset fetcher, SVG builder, landmark calibrator, audio mixer, QA sheet
docs/                 # Production Guide PDF
```

---

## Legal Notice

Created under Riot Games' "Legal Jibber Jabber" policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.
