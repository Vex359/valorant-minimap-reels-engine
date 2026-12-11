"""
Builds frame-synced high-intensity combat reels + 48kHz stereo audio:
- Urgent Kokoro-82M esports voiceover (am_fenrir @ 1.15x speed, tight cuts)
- 140 BPM Dark Phrygian Cyberpunk / VCT Battle Music (punchy kick, distorted snare,
  16th hi-hats, stereo detuned Reese sawtooth bass, tension stabs, sidechain-ducked under VO)
- Violent Rifle Gunfire Audio (Vandal heavy cracks, Phantom rapid bursts, visceral headshot
  helmet-crunch + sub-bass impact, spatial L/R panning — ZERO chimes or peaceful bells)
- Whip-zoom air rips, pressurized wall slams, and heavy mechanical Spike slam
- Exact frame-locked JSON timelines for both `FnaticLoudPilot` and `TeachingAFakeIntoB`.
"""
import json
import os
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile
from kokoro_onnx import Kokoro

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "public" / "audio"
SFX_DIR = AUDIO_DIR / "sfx"
ROUNDS_DIR = ROOT / "data" / "rounds"
REELS_DIR = ROOT / "data" / "reels"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
SFX_DIR.mkdir(parents=True, exist_ok=True)
ROUNDS_DIR.mkdir(parents=True, exist_ok=True)
REELS_DIR.mkdir(parents=True, exist_ok=True)

HOME = Path(os.environ.get("FACELESS_HOME", Path.home() / ".faceless-shorts"))
KDIR = HOME / "kokoro"
SR = 48000
KOKORO_SR = 24000


def upsample_24k_to_48k(x: np.ndarray) -> np.ndarray:
    return signal.resample_poly(x, 2, 1)


def trim_silence(x: np.ndarray, sr: int, thr: float = 0.01) -> np.ndarray:
    idx = np.where(np.abs(x) > thr)[0]
    if not len(idx):
        return x
    a = max(0, idx[0] - int(0.010 * sr))
    b = min(len(x), idx[-1] + int(0.025 * sr))
    return x[a:b]


def butter_filter(x: np.ndarray, btype: str, cutoff, order: int = 3) -> np.ndarray:
    nyq = SR * 0.5
    norm = [c / nyq for c in cutoff] if isinstance(cutoff, (list, tuple)) else cutoff / nyq
    b, a = signal.butter(order, norm, btype=btype)
    return signal.lfilter(b, a, x)


def stereo_pan(mono: np.ndarray, pan: float) -> np.ndarray:
    """pan in [-1..1]: -1 = full left, 0 = center, +1 = full right"""
    p = np.clip(pan, -0.85, 0.85)
    angle = (p + 1.0) * (np.pi / 4.0)
    left = mono * np.cos(angle)
    right = mono * np.sin(angle)
    return np.stack([left, right], axis=1)


def mix_stereo(buf: np.ndarray, clip_st: np.ndarray, at_sec: float) -> None:
    start = max(0, int(round(at_sec * SR)))
    end = min(len(buf), start + len(clip_st))
    if end > start:
        buf[start:end] += clip_st[: end - start]


# ==============================================================================
# REAL VALORANT WEAPON SAMPLES + HARD TACTICAL COMBAT SFX (ZERO CHIMES / BELLS!)
# ==============================================================================

def load_sfx_bank() -> dict[str, list[np.ndarray]]:
    bank: dict[str, list[np.ndarray]] = {"vandal": [], "phantom": []}
    for weapon in ("vandal", "phantom"):
        for idx in (1, 2, 3):
            p = SFX_DIR / f"{weapon}_tap_{idx}.wav"
            sr, data = wavfile.read(p)
            arr = data.astype(np.float64) / 32768.0
            if arr.ndim == 1:
                arr = np.stack([arr, arr], axis=1)
            bank[weapon].append(arr)
    return bank


SFX_BANK = load_sfx_bank()


def pan_stereo_clip(clip_st: np.ndarray, pan: float, gain: float) -> np.ndarray:
    p = np.clip(pan, -0.80, 0.80)
    # Convert stereo source to balanced stereo panned toward map X position
    mono = clip_st.mean(axis=1)
    side = (clip_st[:, 0] - clip_st[:, 1]) * 0.35
    angle = (p + 1.0) * (np.pi / 4.0)
    left = (mono * np.cos(angle) + side) * gain
    right = (mono * np.sin(angle) - side) * gain
    return np.stack([left, right], axis=1)


def make_vandal_shot(rng: np.random.Generator, pan: float = 0.0, heavy: bool = True) -> np.ndarray:
    idx = int(rng.integers(0, len(SFX_BANK["vandal"])))
    base = SFX_BANK["vandal"][idx]
    gain = (0.64 if heavy else 0.54) * float(rng.uniform(0.93, 1.06))
    return pan_stereo_clip(base, pan, gain)


def make_phantom_shot(rng: np.random.Generator, pan: float = 0.0) -> np.ndarray:
    idx = int(rng.integers(0, len(SFX_BANK["phantom"])))
    base = SFX_BANK["phantom"][idx]
    gain = 0.56 * float(rng.uniform(0.93, 1.06))
    return pan_stereo_clip(base, pan, gain)


def make_headshot_crunch(rng: np.random.Generator, pan: float = 0.0) -> np.ndarray:
    """Visceral armor/helmet shatter crunch + sub-bass kill impact — ZERO musical chimes!"""
    dur = 0.22
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)

    # Gritty metallic crunch burst
    crunch_raw = butter_filter(rng.normal(0, 1, n), "bandpass", [1350, 5600], order=3)
    # Double-transient shatter (0ms + 14ms)
    env = np.exp(-t * 85.0) + 0.7 * np.where(t > 0.014, np.exp(-np.maximum(0, t - 0.014) * 75.0), 0.0)
    crunch = np.tanh(crunch_raw * env * 5.0) * 0.72

    # Chest-thumping sub-bass kill drop (110 -> 36 Hz)
    sub_f = 36.0 + 82.0 * np.exp(-t * 42.0)
    sub = np.sin(2 * np.pi * np.cumsum(sub_f) / SR) * np.exp(-t * 16.0) * 0.88

    mono = np.tanh((crunch + sub) * 1.25) * 0.55
    return stereo_pan(mono, pan)


def make_whip_whoosh(rng: np.random.Generator) -> np.ndarray:
    """Snappy 0.13s aggressive camera whip-zoom air rip"""
    dur = 0.14
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    noise = butter_filter(rng.normal(0, 1, n), "bandpass", [180, 1900], order=2)
    sweep = np.sin(2 * np.pi * np.cumsum(np.linspace(260, 68, n)) / SR)
    env = np.sin(np.pi * (t / dur)) ** 1.3
    mono = np.tanh((noise * 1.4 + sweep * 0.75) * env * 1.8) * 0.34
    # Slight stereo movement L -> R
    left = mono * np.linspace(1.1, 0.7, n)
    right = mono * np.linspace(0.7, 1.1, n)
    return np.stack([left, right], axis=1)


def make_wall_slam(rng: np.random.Generator) -> np.ndarray:
    """Heavy industrial gas/hydro wall slam"""
    dur = 0.28
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    thud = np.sin(2 * np.pi * np.cumsum(45 + 95 * np.exp(-t * 35)) / SR) * np.exp(-t * 13)
    hiss = butter_filter(rng.normal(0, 1, n), "bandpass", [380, 3800], order=2) * np.exp(-t * 11)
    mono = np.tanh((thud * 1.1 + hiss * 1.2) * 1.4) * 0.38
    return stereo_pan(mono, 0.15)


def make_spike_slam(rng: np.random.Generator) -> np.ndarray:
    """Heavy mechanical hydraulic lock + sub-bass ground slam (NO bells or chimes!)"""
    dur = 0.42
    n = int(dur * SR)
    t = np.linspace(0, dur, n, endpoint=False)
    clank = butter_filter(rng.normal(0, 1, n), "bandpass", [800, 4200], order=3) * np.exp(-t * 55.0)
    lock2 = np.where(
        t > 0.08,
        butter_filter(rng.normal(0, 1, n), "bandpass", [500, 2600], order=2)
        * np.exp(-np.maximum(0, t - 0.08) * 45.0),
        0.0,
    )
    sub = np.sin(2 * np.pi * np.cumsum(34 + 90 * np.exp(-t * 28)) / SR) * np.exp(-t * 8.5)
    grit = np.tanh(np.sin(2 * np.pi * 68 * t) * 3.0) * np.exp(-t * 10.0) * 0.4
    mono = np.tanh((clank * 2.4 + lock2 * 1.8 + sub * 1.2 + grit) * 1.3) * 0.54
    return stereo_pan(mono, -0.15)


# ==============================================================================
# 140 BPM DARK CYBERPUNK / VCT BATTLE MUSIC GENERATOR
# ==============================================================================

def make_battle_music(total_dur: float, rng: np.random.Generator) -> np.ndarray:
    """
    140 BPM aggressive D-Phrygian tactical battle beat:
    - Punchy saturated industrial kicks
    - Tight distorted snare cracks on 2 & 4
    - Driving 16th-note metallic hi-hats
    - Stereo detuned Reese / acid sawtooth bassline (D1 - D1 - Eb1 - F1 - D1 - C1)
    - Dark minor-second tension stabs
    """
    n_total = int(np.ceil((total_dur + 1.0) * SR))
    music = np.zeros((n_total, 2), dtype=np.float64)

    bpm = 140.0
    beat_s = 60.0 / bpm          # 0.42857s
    step_s = beat_s / 4.0        # 16th note = 0.10714s
    n_steps = int(total_dur / step_s) + 4

    # Pre-build drum one-shots
    # Kick (0.20s)
    kn = int(0.20 * SR)
    kt = np.linspace(0, 0.20, kn, endpoint=False)
    kf = 46.0 + 125.0 * np.exp(-kt * 62.0)
    kick_mono = np.tanh(np.sin(2 * np.pi * np.cumsum(kf) / SR) * np.exp(-kt * 16.0) * 1.9) * 0.85
    kick_click = butter_filter(rng.normal(0, 1, kn), "bandpass", [1500, 5500], order=2) * np.exp(-kt * 260.0) * 0.45
    kick_st = stereo_pan(kick_mono + kick_click, 0.0)

    # Snare (0.17s)
    sn = int(0.17 * SR)
    st_t = np.linspace(0, 0.17, sn, endpoint=False)
    sn_body = np.sin(2 * np.pi * np.cumsum(165 + 90 * np.exp(-st_t * 70)) / SR) * np.exp(-st_t * 28.0)
    sn_snap = butter_filter(rng.normal(0, 1, sn), "bandpass", [1100, 8500], order=2) * np.exp(-st_t * 24.0)
    snare_st = stereo_pan(np.tanh((sn_body * 0.9 + sn_snap * 1.8) * 1.5) * 0.68, 0.0)

    # Closed & accent 16th hi-hats
    hn = int(0.055 * SR)
    ht = np.linspace(0, 0.055, hn, endpoint=False)
    hat_raw = butter_filter(rng.normal(0, 1, hn), "highpass", 6800, order=3)
    hat_closed = stereo_pan(hat_raw * np.exp(-ht * 95.0) * 0.24, 0.22)
    hat_accent = stereo_pan(hat_raw * np.exp(-ht * 55.0) * 0.38, -0.22)

    # 16-step (1 bar) industrial combat drum pattern:
    # Kick on 0, 3, 6, 10 (syncopated Valorant hype trap/industrial groove)
    # Snare on 4, 12
    kick_steps = {0, 3, 6, 10, 14}
    snare_steps = {4, 12}

    # Phrygian bass sequence per 16th step (Hz): D1=36.71, Eb1=38.89, F1=43.65, G1=49.00, C1=32.70
    bass_riff = [
        36.71, 36.71, 73.42, 36.71,
        38.89, 36.71, 43.65, 36.71,
        36.71, 36.71, 73.42, 49.00,
        43.65, 38.89, 32.70, 36.71,
    ]

    for step in range(n_steps):
        t0 = step * step_s
        s16 = step % 16

        if s16 in kick_steps:
            mix_stereo(music, kick_st, t0)
        if s16 in snare_steps:
            mix_stereo(music, snare_st, t0)

        mix_stereo(music, hat_accent if (s16 % 2 == 0) else hat_closed, t0)

        # Gritty stereo detuned sawtooth bass note per 16th step
        bn = int(step_s * 1.05 * SR)
        bt = np.linspace(0, step_s * 1.05, bn, endpoint=False)
        f0 = bass_riff[s16]
        # Sawtooth + octave grit detuned L/R
        saw_l = 2.0 * ((bt * f0 * 0.994) % 1.0) - 1.0 + 0.5 * (2.0 * ((bt * f0 * 2.004) % 1.0) - 1.0)
        saw_r = 2.0 * ((bt * f0 * 1.006) % 1.0) - 1.0 + 0.5 * (2.0 * ((bt * f0 * 1.996) % 1.0) - 1.0)
        b_env = np.minimum(1.0, bt / 0.006) * np.exp(-bt * 9.5)
        bass_l = np.tanh(butter_filter(saw_l, "lowpass", 420, order=2) * 2.6) * b_env * 0.42
        bass_r = np.tanh(butter_filter(saw_r, "lowpass", 420, order=2) * 2.6) * b_env * 0.42
        mix_stereo(music, np.stack([bass_l, bass_r], axis=1), t0)

        # Dark minor-second brassy tension stab every bar downbeat (step % 16 == 0)
        if s16 == 0:
            stn = int(0.32 * SR)
            stt = np.linspace(0, 0.32, stn, endpoint=False)
            # D3 (146.83 Hz) + Eb3 (155.56 Hz) + A3 (220 Hz) dark Phrygian stab
            stab_l = (
                (2.0 * ((stt * 146.83) % 1.0) - 1.0)
                + 0.75 * (2.0 * ((stt * 155.56) % 1.0) - 1.0)
            )
            stab_r = (
                (2.0 * ((stt * 147.4) % 1.0) - 1.0)
                + 0.75 * (2.0 * ((stt * 220.0) % 1.0) - 1.0)
            )
            st_env = np.minimum(1.0, stt / 0.008) * np.exp(-stt * 7.5)
            stab_l = np.tanh(butter_filter(stab_l, "bandpass", [140, 1800], order=2) * 2.2) * st_env * 0.22
            stab_r = np.tanh(butter_filter(stab_r, "bandpass", [140, 1800], order=2) * 2.2) * st_env * 0.22
            mix_stereo(music, np.stack([stab_l, stab_r], axis=1), t0)

    out = music[: int(round(total_dur * SR))]
    n_out = len(out)
    t_all = np.linspace(0, total_dur, n_out, endpoint=False)
    fade = np.minimum(1.0, t_all / 0.12) * np.minimum(1.0, np.maximum(0.0, (total_dur - t_all) / 0.55))
    return out * fade[:, None]


def round_time_to_edit_time(target_rt: float, remap: list[dict]) -> float | None:
    for i in range(len(remap) - 1):
        a, b = remap[i], remap[i + 1]
        lo, hi = min(a["roundT"], b["roundT"]), max(a["roundT"], b["roundT"])
        if lo <= target_rt <= hi:
            span = b["roundT"] - a["roundT"]
            if abs(span) < 1e-6:
                return a["editT"]
            alpha = (target_rt - a["roundT"]) / span
            return a["editT"] + alpha * (b["editT"] - a["editT"])
    return None


def _spoken_weight(w: str) -> float:
    """Estimates spoken syllable/phoneme weight for crisp word-level pacing."""
    clean = re.sub(r"[^a-zA-Z0-9]", "", w)
    # Expand common spoken numbers/abbreviations for realistic weight
    if re.search(r"\d", clean):
        return max(3.5, len(clean) * 2.4)
    # Count vowel clusters as syllable proxy + consonant onset/coda weight
    syllables = len(re.findall(r"[aeiouy]+", clean.lower())) or 1
    pause_bonus = 2.2 if re.search(r"[,;:—]$", w) else (3.0 if re.search(r"[.?!]$", w) else 0.0)
    return syllables * 2.1 + len(clean) * 0.42 + 1.0 + pause_bonus


def _detect_internal_pauses(mono: np.ndarray, min_pause_s: float = 0.055) -> list[tuple[float, float]]:
    """Finds real acoustic pauses (10ms RMS < 7% of max) inside a spoken Kokoro clip."""
    hop = int(0.01 * SR)
    n = len(mono) // hop
    if n < 5:
        return []
    rms = np.sqrt(np.mean(mono[: n * hop].reshape(n, hop) ** 2, axis=1))
    thr = max(1e-4, float(np.max(rms)) * 0.075)
    quiet = rms < thr
    pauses, st = [], None
    for idx, q in enumerate(quiet):
        if q and st is None:
            st = idx
        elif (not q or idx == n - 1) and st is not None:
            dur = (idx - st) * 0.01
            if dur >= min_pause_s and st > 2 and idx < n - 2:
                pauses.append((st * 0.01, idx * 0.01))
            st = None
    return pauses


def align_sentence_words(seg_audio: np.ndarray, start_t: float, end_t: float, caption_text: str) -> list[dict]:
    """
    Aligns display words inside a single Kokoro spoken sentence using real acoustic
    pause detection + RMS energy valley snapping + syllable/phoneme duration weighting.
    """
    toks = []
    for raw in caption_text.split():
        is_key = raw.startswith("*") and len(raw) > 1
        clean_w = raw[1:] if is_key else raw
        if not re.sub(r"[^a-zA-Z0-9]+", "", clean_w):
            continue
        toks.append((clean_w, is_key))

    if not toks:
        return []

    dur = max(0.1, end_t - start_t)
    pauses = _detect_internal_pauses(seg_audio)

    # Compute cumulative weights and snap major punctuation breaks to real pauses
    weights = [_spoken_weight(w) for w, _ in toks]
    total_w = sum(weights) or 1.0

    # Find phrase boundaries inside toks (words ending in , ; : . ? !)
    break_indices = [
        idx for idx, (w, _) in enumerate(toks[:-1]) if re.search(r"[,;:.?!]$", w)
    ]

    # Map phrase intervals onto [0, dur] snapping to nearest real acoustic pause
    phrase_spans: list[tuple[int, int, float, float]] = []
    used_pauses = set()
    prev_tok = 0
    prev_t = 0.0
    for bi in break_indices:
        frac = sum(weights[: bi + 1]) / total_w
        est_t = frac * dur
        best_p = None
        best_dist = 0.42
        for pi, (ps, pe) in enumerate(pauses):
            if pi in used_pauses:
                continue
            mid = (ps + pe) / 2.0
            if abs(mid - est_t) < best_dist and mid > prev_t + 0.12:
                best_dist = abs(mid - est_t)
                best_p = (pi, ps, pe)
        if best_p is not None:
            pi, ps, pe = best_p
            used_pauses.add(pi)
            phrase_spans.append((prev_tok, bi + 1, prev_t, ps))
            prev_tok = bi + 1
            prev_t = pe
    phrase_spans.append((prev_tok, len(toks), prev_t, dur))

    # Build 10ms RMS curve for micro-valley snapping between adjacent words
    hop = int(0.01 * SR)
    n_hops = max(1, len(seg_audio) // hop)
    rms = np.sqrt(np.mean(seg_audio[: n_hops * hop].reshape(n_hops, hop) ** 2, axis=1))

    out = []
    for t_lo, t_hi, s_lo, s_hi in phrase_spans:
        sub_w = weights[t_lo:t_hi]
        sub_tot = sum(sub_w) or 1.0
        span_t = max(0.08 * (t_hi - t_lo), s_hi - s_lo)
        cur = s_lo
        for k, (w, is_key) in enumerate(toks[t_lo:t_hi]):
            wd = span_t * (sub_w[k] / sub_tot)
            raw_end = cur + wd
            # Snap word end to local RMS dip within +/- 35ms (except last word of phrase)
            if k < (t_hi - t_lo) - 1:
                center_hop = int(round(raw_end / 0.01))
                lo_h = max(1, center_hop - 3)
                hi_h = min(n_hops - 1, center_hop + 4)
                if hi_h > lo_h:
                    dip_h = lo_h + int(np.argmin(rms[lo_h:hi_h]))
                    snapped = dip_h * 0.01
                    if snapped > cur + 0.06 and snapped < s_hi - 0.05:
                        raw_end = snapped
            ws = round(start_t + cur, 3)
            we = round(start_t + max(cur + 0.06, raw_end - 0.015), 3)
            item: dict = {"w": w, "s": ws, "e": we}
            if is_key:
                item["key"] = True
            out.append(item)
            cur = raw_end
    return out


def synthesize_vo_segments(kokoro: Kokoro, segments: list[dict], lead: float = 0.22) -> tuple[np.ndarray, np.ndarray, list[dict], list[dict]]:
    chunks = [np.zeros(int(lead * SR), dtype=np.float64)]
    cur_t = lead
    captions = []
    word_captions = []

    for seg in segments:
        raw24, _ = kokoro.create(seg["tts"], voice="am_fenrir", speed=1.16, lang="en-us")
        trimmed24 = trim_silence(np.asarray(raw24, dtype=np.float64), KOKORO_SR)
        up48 = upsample_24k_to_48k(trimmed24)
        dur = len(up48) / SR
        st = round(cur_t, 3)
        en = round(cur_t + dur, 3)
        captions.append({"startT": st, "endT": en, "text": seg["caption"]})
        word_captions.extend(align_sentence_words(up48, st, en, seg["caption"]))
        chunks.append(up48)
        gap_n = int(seg["gap"] * SR)
        chunks.append(np.zeros(gap_n, dtype=np.float64))
        cur_t += dur + seg["gap"]

    vo_mono = np.concatenate(chunks)
    # Crisp esports broadcast EQ boost around 2.5kHz + gentle compression
    vo_eq = vo_mono + butter_filter(vo_mono, "bandpass", [1800, 4800], order=2) * 0.35
    vo_comp = np.tanh(vo_eq * 1.45)
    peak = np.max(np.abs(vo_comp)) or 1.0
    vo_comp = vo_comp / peak * 0.78

    # Build smooth voice activity envelope for sidechain ducking of battle music
    abs_env = np.abs(vo_comp)
    win = int(0.06 * SR)
    smooth_env = np.convolve(abs_env, np.ones(win) / win, mode="same")
    smooth_env = np.clip(smooth_env / (np.max(smooth_env) * 0.35 + 1e-6), 0.0, 1.0)

    return vo_comp, smooth_env, captions, word_captions


def render_combat_mix(
    name: str,
    vo_mono: np.ndarray,
    vo_env: np.ndarray,
    round_data: dict,
    reel_data: dict,
) -> None:
    rng = np.random.default_rng(1337)
    total_dur = len(vo_mono) / SR
    mix = np.zeros((len(vo_mono), 2), dtype=np.float64)

    # 1. Center voiceover cleanly across L/R
    mix[:, 0] += vo_mono
    mix[:, 1] += vo_mono

    # 2. 140 BPM Battle Music sidechain-ducked under VO (pumps louder in combat gaps!)
    music = make_battle_music(total_dur, rng)[: len(vo_mono)]
    if len(music) < len(vo_mono):
        music = np.pad(music, ((0, len(vo_mono) - len(music)), (0, 0)))
    duck_gain = 0.56 - 0.31 * vo_env  # 0.25 under active voice, 0.56 in action pauses!
    mix += music * duck_gain[:, None]

    remap = reel_data["timeRemap"]
    track_map = {tr["actor"]: tr for tr in round_data["tracks"]}
    # Dynamic per-player rifle loadouts so firefights blend Vandal cracks & Phantom bursts!
    default_loadouts = {
        "a1": "vandal", "a2": "vandal", "a3": "phantom", "a4": "phantom", "a5": "phantom",
        "d1": "vandal", "d2": "phantom", "d3": "phantom", "d4": "phantom", "d5": "vandal",
    }

    # 3. Camera Whip-Zoom air-rip SFX on every fast zoom/pan
    for cam in reel_data["camera"][1:]:
        dur = cam.get("transitionDuration", 0.13)
        mix_stereo(mix, make_whip_whoosh(rng), max(0.0, cam["editT"] - dur * 0.8))

    # 4. Exact Frame-Synced Gunfire, Headshot Crunches, Wall Slams, and Spike Slams!
    for ev in round_data["events"]:
        et = round_time_to_edit_time(ev["t"], remap)
        if et is None or et < 0.05:
            continue

        kind = ev["kind"]
        pan = (ev.get("x", 0.5) - 0.5) * 1.35

        if kind == "wallOn" and ev["t"] > 1.0:
            mix_stereo(mix, make_wall_slam(rng), et)

        elif kind == "gunfire":
            count = ev.get("shots", 4)
            weapon = ev.get("weapon") or default_loadouts.get(ev.get("actor", ""), "phantom")
            spacing = 0.095 if weapon == "vandal" else 0.082
            for i in range(count):
                shot_st = (
                    make_vandal_shot(rng, pan=pan, heavy=False)
                    if weapon == "vandal"
                    else make_phantom_shot(rng, pan=pan)
                )
                mix_stereo(mix, shot_st, et + i * spacing)

        elif kind == "kill":
            headshot = ev.get("headshot", True)
            count = ev.get("shots", 1 if headshot else 3)
            weapon = ev.get("weapon") or default_loadouts.get(ev.get("actor", ""), "vandal")
            spacing = 0.092 if weapon == "vandal" else 0.078
            for i in range(count):
                offset = (i - (count - 1)) * spacing
                is_last = i == count - 1
                shot_st = (
                    make_vandal_shot(rng, pan=pan, heavy=is_last)
                    if weapon == "vandal"
                    else make_phantom_shot(rng, pan=pan)
                )
                mix_stereo(mix, shot_st, max(0.02, et + offset))
            # Brutal headshot armor-shatter crunch right on lethal frame!
            mix_stereo(mix, make_headshot_crunch(rng, pan=pan), et + 0.015)

        elif kind == "spikePlant":
            mix_stereo(mix, make_spike_slam(rng), et)

        elif kind == "flash":
            # Heavy shadow/teleport air-rip + low punch (no bright/calm bells)
            mix_stereo(mix, make_whip_whoosh(rng), max(0.0, et - 0.04))
            mix_stereo(mix, make_wall_slam(rng) * 0.85, et)

    # Master bus soft-clipping limiter for loud, punchy short-form loudness
    master = np.tanh(mix * 1.18) * 0.94
    pcm16 = (np.clip(master, -0.99, 0.99) * 32767).astype(np.int16)
    out_wav = AUDIO_DIR / f"{name}.wav"
    wavfile.write(str(out_wav), SR, pcm16)
    print(f"Mastered 48kHz stereo combat audio -> {out_wav} ({total_dur:.2f}s)")


def build_pilot(kokoro: Kokoro) -> None:
    segments = [
        {
            "tts": "Down eleven three, this brutal A-to-B fake ignited Fanatic's comeback!",
            "caption": "Down *11–3, this brutal A-to-B pivot ignited Fnatic's comeback.",
            "gap": 0.14,
        },
        {
            "tts": "Loud stack four guns on A, leaving Ah-spas isolated on B.",
            "caption": "LOUD stack *four guns on A, leaving *aspas isolated on B.",
            "gap": 0.14,
        },
        {
            "tts": "Too-eez pockets his Harbor wall for a trap.",
            "caption": "*tuyz pockets his Harbor wall for a trap.",
            "gap": 0.12,
        },
        {
            "tts": "Less one-taps Der-keh and walls A, then Too-eez slams High Tide with zero gap!",
            "caption": "Less *one-taps Derke and walls A — then tuyz slams *High *Tide!",
            "gap": 0.15,
        },
        {
            "tts": "No hesitation. Fanatic's four breach straight through the water wall,",
            "caption": "No hesitation — Fnatic's four *breach straight through the wall,",
            "gap": 0.10,
        },
        {
            "tts": "and wipe out all four A defenders in a bloodbath!",
            "caption": "and *wipe *out all four A defenders in a crossfire!",
            "gap": 0.16,
        },
        {
            "tts": "With Ah-spas pinned at Screens, Chronicle and Al-fah-yer sprint across spawn and slam the Spike on B!",
            "caption": "With aspas pinned at A, Chronicle and Alfajer sprint to *slam *B!",
            "gap": 0.95,
        },
    ]

    vo_mono, vo_env, caps, word_caps = synthesize_vo_segments(kokoro, segments, lead=0.18)
    total_dur = round(len(vo_mono) / SR, 2)

    # Load base round data and enrich with intense crossfire gunfire exchanges!
    round_path = ROUNDS_DIR / "fnatic-vs-loud-lockin-r15.json"
    round_data = json.loads(round_path.read_text(encoding="utf-8"))

    round_data["events"] = [
        {"id": "spike-start", "t": 0.0, "kind": "spikeCarry", "actor": "a2", "x": 0.805, "y": 0.720},
        {
            "id": "boaster-b-lurk-wall", "t": 0.0, "endT": 95.0, "kind": "wallOn",
            "actor": "a4", "team": "attacker", "ability": "toxic_screen",
            "x": 0.422, "y": 0.675, "x2": 0.115, "y2": 0.345, "color": "#ef5350"
        },
        {
            "id": "saadhak-mid-turret", "t": 0.0, "endT": 48.8, "kind": "turretOn",
            "actor": "d3", "team": "defender", "abilityIcon": "killjoy_turret",
            "x": 0.425, "y": 0.258, "color": "#3dd9b6"
        },
        # Derke (Vandal) aggressive peek spray vs Less brutal Vandal one-tap!
        {
            "id": "derke-opening-burst", "t": 14.8, "kind": "gunfire",
            "actor": "a1", "targetActor": "d1", "weapon": "vandal", "shots": 2,
            "x": 0.675, "y": 0.455
        },
        {
            "id": "less-kills-derke", "t": 15.8, "kind": "kill",
            "actor": "d1", "victim": "a1", "weapon": "vandal", "headshot": True, "shots": 1,
            "x": 0.675, "y": 0.455
        },
        {
            "id": "less-viper-wall-a", "t": 16.4, "endT": 30.6, "kind": "wallOn",
            "actor": "d1", "team": "defender", "ability": "toxic_screen",
            "x": 0.655, "y": 0.316, "x2": 0.900, "y2": 0.326, "color": "#34d399"
        },
        {
            "id": "tuyz-harbor-wall-a", "t": 31.0, "endT": 47.0, "kind": "wallOn",
            "actor": "d2", "team": "defender", "ability": "high_tide",
            "x": 0.658, "y": 0.320, "x2": 0.900, "y2": 0.324, "color": "#38bdf8"
        },
        {
            "id": "boaster-orb-screens", "t": 36.5, "endT": 50.0, "kind": "smokeOn",
            "actor": "a4", "team": "attacker", "abilityIcon": "viper_poison_cloud",
            "x": 0.820, "y": 0.228, "radius": 0.044, "color": "#ef5350"
        },
        {
            "id": "leo-recon-a", "t": 37.2, "endT": 43.0, "kind": "reconOn",
            "actor": "a5", "team": "attacker", "x": 0.790, "y": 0.265,
            "radius": 0.095, "color": "#f87171"
        },
        # Furious 4v4 A-Site Breach Gunfight Exchanges & Trades (mixed Phantom + Vandal)!
        {
            "id": "breach-spray-alfajer", "t": 40.5, "kind": "gunfire",
            "actor": "a3", "targetActor": "d2", "weapon": "phantom", "shots": 4,
            "x": 0.728, "y": 0.382
        },
        {
            "id": "breach-spray-less", "t": 41.4, "kind": "gunfire",
            "actor": "d1", "targetActor": "a2", "weapon": "vandal", "shots": 3,
            "x": 0.772, "y": 0.288
        },
        {
            "id": "kill-less", "t": 42.8, "kind": "kill",
            "actor": "a2", "victim": "d1", "weapon": "vandal", "headshot": True, "shots": 2,
            "x": 0.772, "y": 0.288
        },
        {
            "id": "kill-boaster", "t": 44.8, "kind": "kill",
            "actor": "d3", "victim": "a4", "weapon": "phantom", "headshot": False, "shots": 3,
            "x": 0.848, "y": 0.285
        },
        {
            "id": "kill-tuyz", "t": 46.2, "kind": "kill",
            "actor": "a3", "victim": "d2", "weapon": "phantom", "headshot": True, "shots": 3,
            "x": 0.695, "y": 0.262
        },
        {
            "id": "kill-leo", "t": 48.2, "kind": "kill",
            "actor": "d4", "victim": "a5", "weapon": "phantom", "headshot": False, "shots": 3,
            "x": 0.855, "y": 0.305
        },
        {
            "id": "kill-saadhak", "t": 50.0, "kind": "kill",
            "actor": "a2", "victim": "d3", "weapon": "vandal", "headshot": True, "shots": 2,
            "x": 0.838, "y": 0.252
        },
        {
            "id": "kill-cauanzin", "t": 53.2, "kind": "kill",
            "actor": "a3", "victim": "d4", "weapon": "phantom", "headshot": True, "shots": 3,
            "x": 0.818, "y": 0.272
        },
        # Aspas suppression shot at A Screens before Chronicle/Alfajer disengage!
        {
            "id": "aspas-op-suppression", "t": 58.5, "kind": "gunfire",
            "actor": "d5", "x": 0.765, "y": 0.172, "x2": 0.775, "y2": 0.440,
            "weapon": "vandal", "shots": 1
        },
        {
            "id": "chronicle-plants-b", "t": 89.8, "kind": "spikePlant",
            "actor": "a2", "x": 0.205, "y": 0.358
        },
    ]
    round_path.write_text(json.dumps(round_data, indent=2), encoding="utf-8")

    # Lock reel keyframes to exact spoken beats!
    c0, c1, c2, c3, c4, c5, c6 = caps

    reel_data = {
        "reelId": "fnatic-vs-loud-lockin-pilot",
        "title": "FNATIC vs. LOUD — The 11–3 A-to-B Breach",
        "subtitle": "VCT LOCK//IN 2023 · Icebox (Patch 6.02) · Round 15",
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "durationSeconds": total_dur,
        "audioSrc": "audio/fnatic-loud-pilot.wav",
        "hidePortraitsInBlueprint": True,
        "timeRemap": [
            {"editT": 0.0, "roundT": 1.0},
            {"editT": c1["endT"], "roundT": 11.5},
            {"editT": c3["startT"], "roundT": 13.8},
            {"editT": round(c3["startT"] + 0.95, 2), "roundT": 16.5},
            {"editT": round(c3["startT"] + 2.55, 2), "roundT": 31.4},
            {"editT": c4["startT"], "roundT": 36.5},
            {"editT": round(c5["startT"] - 0.08, 2), "roundT": 39.8},
            {"editT": round(c5["endT"] + 0.08, 2), "roundT": 54.5},
            {"editT": c6["startT"], "roundT": 58.0},
            {"editT": round(c6["endT"] - 0.55, 2), "roundT": 89.8},
            {"editT": total_dur, "roundT": 94.0},
        ],
        "camera": [
            {"editT": 0.0, "x": 0.49, "y": 0.47, "zoom": 1.05, "transitionDuration": 0},
            # Fast whip-zoom onto Solo Aspas on B!
            {"editT": round(c1["endT"] - 1.35, 2), "x": 0.19, "y": 0.42, "zoom": 1.78, "transitionDuration": 0.13, "easing": "whip"},
            # Fast whip-pan across map to Tuyz on A Rafters!
            {"editT": c2["startT"], "x": 0.76, "y": 0.37, "zoom": 1.88, "transitionDuration": 0.14, "easing": "whip"},
            # Tight punch-in for Less one-tapping Derke!
            {"editT": round(c3["startT"] + 0.55, 2), "x": 0.74, "y": 0.41, "zoom": 2.04, "transitionDuration": 0.11, "easing": "whip"},
            # Blueprint framing on A Site
            {"editT": c4["startT"], "x": 0.77, "y": 0.34, "zoom": 1.92, "transitionDuration": 0.12, "easing": "expo"},
            # Hard combat punch-in on A Site bloodbath!
            {"editT": c5["startT"], "x": 0.78, "y": 0.29, "zoom": 2.10, "transitionDuration": 0.10, "easing": "whip"},
            # Fast whip-zoom OUT to full map to watch cross-spawn sprint!
            {"editT": c6["startT"], "x": 0.49, "y": 0.47, "zoom": 1.06, "transitionDuration": 0.14, "easing": "whip"},
            # Snappy whip-zoom IN on B Site right for the Spike slam!
            {"editT": round(c6["endT"] - 1.15, 2), "x": 0.21, "y": 0.38, "zoom": 1.88, "transitionDuration": 0.13, "easing": "whip"},
        ],
        "shakes": [
            # Extra shakes on wall slams & blueprint breach!
            {"id": "sh-viper-wall", "editT": round(c3["startT"] + 1.05, 2), "duration": 0.20, "intensityPx": 16, "rotationDeg": 0.7, "flashColor": "#34d399"},
            {"id": "sh-harbor-wall", "editT": round(c3["startT"] + 2.55, 2), "duration": 0.24, "intensityPx": 22, "rotationDeg": 0.9, "flashColor": "#38bdf8"},
            {"id": "sh-breach-cut", "editT": c5["startT"], "duration": 0.22, "intensityPx": 24, "rotationDeg": 1.1, "flashColor": "#ef4444"},
        ],
        "visualModes": [
            {
                "startT": round(c4["startT"] - 0.05, 2),
                "endT": round(c5["startT"] - 0.06, 2),
                "mode": "blueprint",
                "dissolveIn": 0.16,
                "dissolveOut": 0.0,
            }
        ],
        "spotlights": [
            {
                "id": "spot-aspas-solo-b",
                "startT": round(c1["endT"] - 1.35, 2),
                "endT": round(c1["endT"] + 0.05, 2),
                "fadeIn": 0.11,
                "fadeOut": 0.11,
                "dimLuma": 0.16,
                "targetActor": "d5",
                "radius": 0.082,
            },
            {
                "id": "spot-tuyz-harbor-a",
                "startT": c2["startT"],
                "endT": c2["endT"],
                "fadeIn": 0.11,
                "fadeOut": 0.11,
                "dimLuma": 0.16,
                "targetActor": "d2",
                "radius": 0.070,
            },
        ],
        "subjectCallouts": [
            {"startT": round(c1["endT"] - 1.35, 2), "endT": c1["endT"], "actor": "d5", "label": "aspas"},
            {"startT": c2["startT"], "endT": c2["endT"], "actor": "d2", "label": "tuyz"},
            {"startT": c3["startT"], "endT": round(c3["startT"] + 1.8, 2), "actor": "d1", "label": "Less"},
            {"startT": c3["startT"], "endT": round(c3["startT"] + 0.95, 2), "actor": "a1", "label": "Derke"},
            {"startT": round(c3["startT"] + 1.9, 2), "endT": c3["endT"], "actor": "d2", "label": "tuyz"},
            {"startT": c6["startT"], "endT": round(c6["startT"] + 1.9, 2), "actor": "d5", "label": "aspas"},
            {"startT": round(c6["startT"] + 1.0, 2), "endT": total_dur, "actor": "a2", "label": "Chronicle"},
            {"startT": round(c6["startT"] + 1.0, 2), "endT": total_dur, "actor": "a3", "label": "Alfajer"},
        ],
        "countBadges": [
            {
                "startT": c1["startT"],
                "endT": round(c1["endT"] - 1.40, 2),
                "badges": [
                    {"x": 0.775, "y": 0.185, "text": "4"},
                    {"x": 0.135, "y": 0.345, "text": "1"},
                    {"x": 0.805, "y": 0.695, "text": "5"},
                ],
            }
        ],
        "blueprintOverlays": [
            {
                "id": "bp-default-diamond",
                "kind": "diamondMarker",
                "startT": c4["startT"],
                "endT": round(c5["startT"] - 0.06, 2),
                "drawDuration": 0.12,
                "points": [[0.785, 0.315]],
                "color": "#ef4444",
            },
            {
                "id": "bp-viper-mint-line",
                "kind": "mintLine",
                "startT": round(c4["startT"] + 0.08, 2),
                "endT": round(c5["startT"] - 0.06, 2),
                "drawDuration": 0.18,
                "points": [[0.655, 0.316], [0.902, 0.324]],
                "color": "#47f2a7",
                "strokeWidthPx": 13,
                "originDot": True,
            },
            {
                "id": "bp-harbor-blue-curve",
                "kind": "blueCurve",
                "startT": round(c4["startT"] + 0.42, 2),
                "endT": round(c5["startT"] - 0.06, 2),
                "drawDuration": 0.22,
                "points": [[0.658, 0.305], [0.735, 0.335], [0.820, 0.330], [0.898, 0.312]],
                "color": "#3b82f6",
                "strokeWidthPx": 4.8,
                "endBadgeIcon": "harbor_high_tide",
            },
            {
                "id": "bp-fnc-arrow-1",
                "kind": "redArrow",
                "startT": round(c4["startT"] + 0.85, 2),
                "endT": round(c5["startT"] - 0.06, 2),
                "drawDuration": 0.16,
                "points": [[0.722, 0.395], [0.726, 0.335], [0.730, 0.275]],
                "color": "#ef4444",
            },
            {
                "id": "bp-fnc-arrow-2",
                "kind": "redArrow",
                "startT": round(c4["startT"] + 0.95, 2),
                "endT": round(c5["startT"] - 0.06, 2),
                "drawDuration": 0.16,
                "points": [[0.768, 0.395], [0.770, 0.340], [0.772, 0.285]],
                "color": "#ef4444",
            },
            {
                "id": "bp-fnc-arrow-3",
                "kind": "redArrow",
                "startT": round(c4["startT"] + 1.05, 2),
                "endT": round(c5["startT"] - 0.06, 2),
                "drawDuration": 0.16,
                "points": [[0.810, 0.392], [0.812, 0.338], [0.810, 0.280]],
                "color": "#ef4444",
            },
            {
                "id": "bp-fnc-arrow-4",
                "kind": "redArrow",
                "startT": round(c4["startT"] + 1.15, 2),
                "endT": round(c5["startT"] - 0.06, 2),
                "drawDuration": 0.16,
                "points": [[0.852, 0.388], [0.848, 0.330], [0.844, 0.270]],
                "color": "#ef4444",
            },
        ],
        "captions": caps,
        "wordCaptions": word_caps,
    }

    (REELS_DIR / "fnatic-vs-loud-lockin-pilot.json").write_text(
        json.dumps(reel_data, indent=2), encoding="utf-8"
    )
    render_combat_mix("fnatic-loud-pilot", vo_mono, vo_env, round_data, reel_data)


def build_teaching(kokoro: Kokoro) -> None:
    segments = [
        {
            "tts": "This fast A fake isolated one defender on B!",
            "caption": "This fast *A *fake isolated one defender on B.",
            "gap": 0.13,
        },
        {
            "tts": "Two attackers pressure A with gunfire and smoke, pulling the rotate over.",
            "caption": "Two pressure A with *gunfire and smoke, pulling the rotate.",
            "gap": 0.13,
        },
        {
            "tts": "Now watch the three pack waiting outside B Main.",
            "caption": "Now watch the *three-man pack outside B Main.",
            "gap": 0.11,
        },
        {
            "tts": "The second that defender leaves, all three burst onto site together!",
            "caption": "The second he leaves, all three *burst onto B together!",
            "gap": 0.14,
        },
        {
            "tts": "The A fake pulled the help. That gave B a clean three-on-one.",
            "caption": "The fake pulled the help — giving B a *three-on-one.",
            "gap": 0.13,
        },
        {
            "tts": "They gun down the solo anchor and slam the Spike before backup arrives!",
            "caption": "They *gun *down the anchor and slam the Spike!",
            "gap": 0.90,
        },
    ]

    vo_mono, vo_env, caps, word_caps = synthesize_vo_segments(kokoro, segments, lead=0.18)
    total_dur = round(len(vo_mono) / SR, 2)

    round_path = ROUNDS_DIR / "teaching-a-fake-into-b.json"
    round_data = json.loads(round_path.read_text(encoding="utf-8"))
    round_data["events"] = [
        {"id": "spike-carry-sage", "t": 0.0, "kind": "spikeCarry", "actor": "a4", "x": 0.415, "y": 0.680},
        # A-Fake suppression gunfire exchange!
        {
            "id": "a-fake-pressure-burst1", "t": 4.1, "kind": "gunfire",
            "actor": "a1", "targetActor": "d4", "weapon": "vandal", "shots": 3,
            "x": 0.768, "y": 0.545
        },
        {
            "id": "a-fake-return-fire", "t": 4.6, "kind": "gunfire",
            "actor": "d4", "targetActor": "a2", "weapon": "phantom", "shots": 3,
            "x": 0.765, "y": 0.305
        },
        {
            "id": "a-fake-smoke", "t": 5.0, "endT": 21.0, "kind": "smokeOn",
            "actor": "a1", "team": "attacker", "abilityIcon": "viper_poison_cloud",
            "x": 0.785, "y": 0.395, "radius": 0.052, "color": "#34d399"
        },
        # B 3-on-1 crossfire & anchor elimination!
        {
            "id": "b-swing-pre-burst", "t": 15.2, "kind": "gunfire",
            "actor": "a5", "targetActor": "d1", "weapon": "phantom", "shots": 3,
            "x": 0.155, "y": 0.455
        },
        {
            "id": "b-anchor-desperate-burst", "t": 23.6, "kind": "gunfire",
            "actor": "d1", "targetActor": "a3", "weapon": "phantom", "shots": 2,
            "x": 0.192, "y": 0.345
        },
        {
            "id": "clear-solo-b", "t": 24.6, "kind": "kill",
            "actor": "a3", "victim": "d1", "weapon": "vandal", "headshot": True, "shots": 2,
            "x": 0.192, "y": 0.345
        },
        {
            "id": "plant-b-site", "t": 26.4, "kind": "spikePlant",
            "actor": "a4", "x": 0.215, "y": 0.368
        },
    ]
    round_path.write_text(json.dumps(round_data, indent=2), encoding="utf-8")

    c0, c1, c2, c3, c4, c5 = caps

    reel_data = {
        "reelId": "teaching-a-fake-into-b",
        "title": "Icebox Playbook — Aggressive A-Fake Into B",
        "subtitle": "Tactical Combat Breakdown",
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "durationSeconds": total_dur,
        "audioSrc": "audio/teaching-a-fake-into-b.wav",
        "hidePortraitsInBlueprint": True,
        "timeRemap": [
            {"editT": 0.0, "roundT": 0.0},
            {"editT": c1["startT"], "roundT": 3.6},
            {"editT": c1["endT"], "roundT": 9.5},
            {"editT": c3["endT"], "roundT": 17.5},
            {"editT": c5["startT"], "roundT": 23.2},
            {"editT": round(c5["endT"] - 0.35, 2), "roundT": 26.5},
            {"editT": total_dur, "roundT": 29.8},
        ],
        "camera": [
            {"editT": 0.0, "x": 0.49, "y": 0.47, "zoom": 1.05, "transitionDuration": 0},
            {"editT": c1["startT"], "x": 0.74, "y": 0.40, "zoom": 1.88, "transitionDuration": 0.13, "easing": "whip"},
            {"editT": c2["startT"], "x": 0.24, "y": 0.48, "zoom": 1.82, "transitionDuration": 0.14, "easing": "whip"},
            {"editT": c4["startT"], "x": 0.44, "y": 0.40, "zoom": 1.28, "transitionDuration": 0.13, "easing": "expo"},
            {"editT": c5["startT"], "x": 0.21, "y": 0.38, "zoom": 1.94, "transitionDuration": 0.11, "easing": "whip"},
        ],
        "shakes": [
            {"id": "sh-afake-fire", "editT": round(c1["startT"] + 0.5, 2), "duration": 0.22, "intensityPx": 18, "rotationDeg": 0.8, "flashColor": "#ef4444"},
            {"id": "sh-bswing", "editT": round(c3["endT"] - 0.5, 2), "duration": 0.20, "intensityPx": 16, "rotationDeg": 0.7},
        ],
        "visualModes": [
            {
                "startT": round(c4["startT"] - 0.04, 2),
                "endT": round(c5["startT"] - 0.05, 2),
                "mode": "blueprint",
                "dissolveIn": 0.15,
                "dissolveOut": 0.0,
            }
        ],
        "spotlights": [
            {
                "id": "spot-solo-b-anchor",
                "startT": round(c0["startT"] + 0.65, 2),
                "endT": c0["endT"],
                "fadeIn": 0.10,
                "fadeOut": 0.10,
                "dimLuma": 0.16,
                "targetActor": "d1",
                "radius": 0.085,
            }
        ],
        "subjectCallouts": [
            {"startT": round(c0["startT"] + 0.65, 2), "endT": c0["endT"], "actor": "d1", "label": "Solo B"},
            {"startT": round(c1["startT"] + 1.5, 2), "endT": c1["endT"], "actor": "d2", "label": "Rotate"},
            {"startT": c2["startT"], "endT": c3["endT"], "actor": "d1", "label": "Solo B"},
        ],
        "countBadges": [
            {
                "startT": c2["startT"],
                "endT": c2["endT"],
                "badges": [
                    {"x": 0.315, "y": 0.605, "text": "3"},
                    {"x": 0.135, "y": 0.340, "text": "1"},
                ],
            }
        ],
        "blueprintOverlays": [
            {
                "id": "teach-smoke-line",
                "kind": "zonePulse",
                "startT": c4["startT"],
                "endT": round(c5["startT"] - 0.05, 2),
                "drawDuration": 0.16,
                "points": [[0.785, 0.395]],
                "color": "#47f2a7",
            },
            {
                "id": "teach-rotation-curve",
                "kind": "blueCurve",
                "startT": round(c4["startT"] + 0.28, 2),
                "endT": round(c5["startT"] - 0.05, 2),
                "drawDuration": 0.24,
                "points": [[0.415, 0.275], [0.545, 0.185], [0.688, 0.240]],
                "color": "#3b82f6",
            },
            {
                "id": "teach-b-arrow-1",
                "kind": "redArrow",
                "startT": round(c4["startT"] + 0.85, 2),
                "endT": round(c5["startT"] - 0.05, 2),
                "drawDuration": 0.16,
                "points": [[0.285, 0.562], [0.112, 0.545], [0.112, 0.415], [0.165, 0.355]],
                "color": "#ef4444",
            },
            {
                "id": "teach-b-arrow-2",
                "kind": "redArrow",
                "startT": round(c4["startT"] + 0.96, 2),
                "endT": round(c5["startT"] - 0.05, 2),
                "drawDuration": 0.16,
                "points": [[0.328, 0.568], [0.125, 0.555], [0.122, 0.425], [0.215, 0.368]],
                "color": "#ef4444",
            },
            {
                "id": "teach-b-arrow-3",
                "kind": "redArrow",
                "startT": round(c4["startT"] + 1.07, 2),
                "endT": round(c5["startT"] - 0.05, 2),
                "drawDuration": 0.16,
                "points": [[0.365, 0.590], [0.175, 0.555], [0.155, 0.435], [0.245, 0.388]],
                "color": "#ef4444",
            },
        ],
        "captions": caps,
        "wordCaptions": word_caps,
    }

    (REELS_DIR / "teaching-a-fake-into-b-reel.json").write_text(
        json.dumps(reel_data, indent=2), encoding="utf-8"
    )
    render_combat_mix("teaching-a-fake-into-b", vo_mono, vo_env, round_data, reel_data)


def build_prx_haven_ace(kokoro: Kokoro) -> None:
    """Builds the 40-50s dramatic PRX vs NRG Haven Round 24 Omen-Ult Ace reel."""
    segments = [
        {
            "tts": "Twelve eleven, Haven match point. Paper Rex just lost four straight rounds and call timeout.",
            "caption": "*12–11, Haven match point — PRX lost *four straight rounds and call *timeout.",
            "gap": 0.16,
        },
        {
            "tts": "Coach Alex calls an illegal Omen lurk as N-R-G stack Mid and C.",
            "caption": "Coach *alecks calls an *illegal Omen lurk as NRG stack Mid and C.",
            "gap": 0.18,
        },
        {
            "tts": "Nobody clears Lobby's corner. For-say-ken creeps silently behind them all.",
            "caption": "*Nobody clears Lobby's corner — *f0rsakeN creeps silently behind them all.",
            "gap": 0.18,
        },
        {
            "tts": "Window explodes! Mah-da deletes Da-vai, as For-say-ken backstabs Ethan!",
            "caption": "Window explodes! mada deletes *d4v41 as *f0rsakeN backstabs Ethan!",
            "gap": 0.16,
        },
        {
            "tts": "Forty five H-P! He swings two rifles, dropping Skuba and Spike-carrier Brock!",
            "caption": "*45 HP! He swings two rifles, dropping *skuba and Spike-carrier *brawk!",
            "gap": 0.24,
        },
        {
            "tts": "Neon sprints to trade, expecting Omen to ult home safe.",
            "caption": "Neon sprints to trade, expecting Omen to *ult *home safe.",
            "gap": 0.18,
        },
        {
            "tts": "Not For-say-ken! He ults backward straight into N-R-G's own spawn!",
            "caption": "Not *f0rsakeN! He ults backward straight into *NRG'S *OWN *SPAWN!",
            "gap": 0.30,
        },
        {
            "tts": "Look at the trap! Mah-da chases a ghost and gets erased!",
            "caption": "Look at the *trap! mada chases a ghost and gets *erased!",
            "gap": 0.18,
        },
        {
            "tts": "Final one vee one — Key-ko holds the Operator at Garden.",
            "caption": "Final *1v1 — keiko holds the *Operator at Garden.",
            "gap": 0.16,
        },
        {
            "tts": "For-say-ken baits the shot, swings clean, and seals a thirteen eleven ACE!",
            "caption": "*f0rsakeN baits the shot, swings clean — sealing a *13–11 *ACE!",
            "gap": 1.15,
        },
    ]

    vo_mono, vo_env, caps, word_caps = synthesize_vo_segments(kokoro, segments, lead=0.18)
    total_dur = round(len(vo_mono) / SR, 2)

    round_path = ROUNDS_DIR / "prx-haven-omen-ace.json"
    round_data = json.loads(round_path.read_text(encoding="utf-8"))
    round_data["events"] = [
        {"id": "spike-start-brawk", "t": 0.0, "kind": "spikeCarry", "actor": "a3", "x": 0.245, "y": 0.645},
        {
            "id": "keiko-viper-wall", "t": 0.0, "endT": 36.5, "kind": "wallOn",
            "actor": "a5", "team": "attacker", "ability": "toxic_screen",
            "x": 0.625, "y": 0.625, "x2": 0.530, "y2": 0.255, "color": "#ef5350"
        },
        {
            "id": "clong-smoke", "t": 0.0, "endT": 12.2, "kind": "smokeOn",
            "actor": "d1", "team": "defender", "abilityIcon": "omen_dark_cover",
            "x": 0.148, "y": 0.545, "radius": 0.044, "color": "#38bdf8"
        },
        {
            "id": "mid-smoke", "t": 2.5, "endT": 16.5, "kind": "smokeOn",
            "actor": "a1", "team": "attacker", "abilityIcon": "omen_dark_cover",
            "x": 0.485, "y": 0.365, "radius": 0.046, "color": "#ef5350"
        },
        {
            "id": "brawk-sova-drone", "t": 7.5, "endT": 13.0, "kind": "reconOn",
            "actor": "a3", "team": "attacker", "abilityIcon": "sova_owl_drone",
            "x": 0.215, "y": 0.395, "radius": 0.085, "color": "#f59e0b"
        },
        # Double contact across Haven: f0rsakeN backstabs Ethan while mada deletes d4v41 at C Window
        {
            "id": "ethan-pre-fire", "t": 14.55, "kind": "gunfire",
            "actor": "a1", "targetActor": "d1", "weapon": "vandal", "shots": 2,
            "x": 0.495, "y": 0.620
        },
        {
            "id": "forsaken-k1-ethan", "t": 15.0, "kind": "kill",
            "actor": "d1", "victim": "a1", "weapon": "phantom", "headshot": True, "shots": 2,
            "x": 0.495, "y": 0.620
        },
        {
            "id": "mada-kills-davai", "t": 15.4, "kind": "kill",
            "actor": "a4", "victim": "d2", "weapon": "vandal", "headshot": True, "shots": 2,
            "x": 0.352, "y": 0.405
        },
        # NRG pinches f0rsakeN into C Lobby corner (45 HP) — he swings out instead!
        {
            "id": "skuba-brawk-suppress", "t": 17.85, "kind": "gunfire",
            "actor": "a2", "targetActor": "d1", "weapon": "vandal", "shots": 3,
            "x": 0.312, "y": 0.692
        },
        {
            "id": "brawk-suppress", "t": 18.10, "kind": "gunfire",
            "actor": "a3", "targetActor": "d1", "weapon": "vandal", "shots": 3,
            "x": 0.280, "y": 0.720
        },
        {
            "id": "forsaken-k2-skuba", "t": 18.8, "kind": "kill",
            "actor": "d1", "victim": "a2", "weapon": "phantom", "headshot": True, "shots": 2,
            "x": 0.305, "y": 0.705
        },
        {
            "id": "forsaken-k3-brawk", "t": 19.6, "kind": "kill",
            "actor": "d1", "victim": "a3", "weapon": "phantom", "headshot": True, "shots": 2,
            "x": 0.285, "y": 0.742
        },
        {
            "id": "spike-drop-brawk", "t": 19.6, "kind": "spikeDrop",
            "actor": "a3", "x": 0.285, "y": 0.742
        },
        # From the Shadows -> Attacker Side Spawn!
        {
            "id": "omen-ult-cast", "t": 21.75, "endT": 22.8, "kind": "flash",
            "actor": "d1", "team": "defender", "ability": "from_the_shadows",
            "x": 0.275, "y": 0.758, "radius": 0.068, "color": "#818cf8"
        },
        {
            "id": "omen-ult-arrive", "t": 22.0, "endT": 23.4, "kind": "flash",
            "actor": "d1", "team": "defender", "ability": "from_the_shadows",
            "x": 0.448, "y": 0.895, "radius": 0.085, "color": "#3dd9b6"
        },
        # mada charges C Lobby blindly -> deleted from Spawn!
        {
            "id": "mada-chase-burst", "t": 27.55, "kind": "gunfire",
            "actor": "a4", "targetActor": "d1", "weapon": "vandal", "shots": 2,
            "x": 0.295, "y": 0.752
        },
        {
            "id": "forsaken-k4-mada", "t": 28.0, "kind": "kill",
            "actor": "d1", "victim": "a4", "weapon": "phantom", "headshot": True, "shots": 1,
            "x": 0.300, "y": 0.755
        },
        # Final 1v1 vs keiko's Operator at A Garden -> 5th kill ACE!
        {
            "id": "keiko-op-whiff", "t": 32.5, "kind": "gunfire",
            "actor": "a5", "targetActor": "d1", "weapon": "vandal", "shots": 1,
            "x": 0.565, "y": 0.722
        },
        {
            "id": "forsaken-k5-keiko-ace", "t": 34.2, "kind": "kill",
            "actor": "d1", "victim": "a5", "weapon": "phantom", "headshot": True, "shots": 2,
            "x": 0.565, "y": 0.722
        },
    ]
    round_path.write_text(json.dumps(round_data, indent=2), encoding="utf-8")

    c0, c1, c2, c3, c4, c5, c6, c7, c8, c9 = caps

    remap = [
        {"editT": 0.0, "roundT": 0.0},
        {"editT": c1["startT"], "roundT": 2.5},
        {"editT": c2["startT"], "roundT": 8.5},
        {"editT": c3["startT"], "roundT": 12.2},
        {"editT": c4["startT"], "roundT": 16.2},
        {"editT": c5["startT"], "roundT": 20.6},
        {"editT": c6["startT"], "roundT": 21.65},
        {"editT": c7["startT"], "roundT": 24.4},
        {"editT": c8["startT"], "roundT": 29.2},
        {"editT": round(c9["endT"] - 0.55, 2), "roundT": 34.3},
        {"editT": total_dur, "roundT": 37.0},
    ]

    def et_at(rt: float) -> float:
        res = round_time_to_edit_time(rt, remap)
        return round(res if res is not None else 0.0, 2)

    reel_data = {
        "reelId": "prx-haven-omen-ace",
        "title": "PRX f0rsakeN — 1000-IQ Spawn Ult Ace",
        "subtitle": "Masters Santiago · Round 24",
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "durationSeconds": total_dur,
        "audioSrc": "audio/prx-haven-omen-ace.wav",
        "hidePortraitsInBlueprint": True,
        "timeRemap": remap,
        "camera": [
            {"editT": 0.0, "x": 0.44, "y": 0.52, "zoom": 1.04, "transitionDuration": 0},
            {"editT": c1["startT"], "x": 0.28, "y": 0.64, "zoom": 1.56, "transitionDuration": 0.14, "easing": "whip"},
            {"editT": c2["startT"], "x": 0.27, "y": 0.71, "zoom": 1.88, "transitionDuration": 0.12, "easing": "whip"},
            {"editT": c3["startT"], "x": 0.41, "y": 0.54, "zoom": 1.58, "transitionDuration": 0.13, "easing": "whip"},
            {"editT": c4["startT"], "x": 0.33, "y": 0.72, "zoom": 1.98, "transitionDuration": 0.12, "easing": "whip"},
            {"editT": c5["startT"], "x": 0.42, "y": 0.54, "zoom": 1.12, "transitionDuration": 0.14, "easing": "expo"},
            {"editT": c6["startT"], "x": 0.40, "y": 0.56, "zoom": 1.18, "transitionDuration": 0.13, "easing": "whip"},
            {"editT": c7["startT"], "x": 0.34, "y": 0.78, "zoom": 1.72, "transitionDuration": 0.13, "easing": "whip"},
            {"editT": c8["startT"], "x": 0.50, "y": 0.76, "zoom": 1.92, "transitionDuration": 0.12, "easing": "whip"},
        ],
        "shakes": [
            {"id": "sh-k1", "editT": et_at(15.0), "duration": 0.20, "intensityPx": 18, "rotationDeg": 0.8},
            {"id": "sh-davai", "editT": et_at(15.4), "duration": 0.18, "intensityPx": 16, "rotationDeg": 0.7, "flashColor": "#ef4444"},
            {"id": "sh-k2", "editT": et_at(18.8), "duration": 0.22, "intensityPx": 20, "rotationDeg": 0.9},
            {"id": "sh-k3-drop", "editT": et_at(19.6), "duration": 0.26, "intensityPx": 24, "rotationDeg": 1.1, "flashColor": "#ef4444"},
            {"id": "sh-ult-slam", "editT": et_at(22.0), "duration": 0.30, "intensityPx": 26, "rotationDeg": 1.2, "flashColor": "#818cf8"},
            {"id": "sh-k4-mada", "editT": et_at(28.0), "duration": 0.24, "intensityPx": 22, "rotationDeg": 1.0, "flashColor": "#3dd9b6"},
            {"id": "sh-k5-ace", "editT": et_at(34.2), "duration": 0.34, "intensityPx": 28, "rotationDeg": 1.3, "flashColor": "#facc15"},
        ],
        "visualModes": [
            {
                "startT": round(c5["startT"] - 0.04, 2),
                "endT": round(c7["startT"] - 0.04, 2),
                "mode": "blueprint",
                "dissolveIn": 0.14,
                "dissolveOut": 0.12,
            }
        ],
        "spotlights": [
            {
                "id": "spot-lurk-corner",
                "startT": c2["startT"],
                "endT": c2["endT"],
                "fadeIn": 0.10,
                "fadeOut": 0.10,
                "dimLuma": 0.16,
                "targetActor": "d1",
                "radius": 0.088,
            },
            {
                "id": "spot-spawn-1v1",
                "startT": c8["startT"],
                "endT": round(c8["endT"] + 0.6, 2),
                "fadeIn": 0.10,
                "fadeOut": 0.10,
                "dimLuma": 0.18,
                "targetActor": "a5",
                "radius": 0.085,
            },
        ],
        "subjectCallouts": [
            {"startT": c1["startT"], "endT": c2["endT"], "actor": "d1", "label": "Deep Lurk"},
            {"startT": c4["startT"], "endT": c4["endT"], "actor": "d1", "label": "45 HP"},
            {"startT": c6["startT"], "endT": c7["endT"], "actor": "d1", "label": "Spawn Ult"},
            {"startT": c8["startT"], "endT": round(c9["endT"] - 0.3, 2), "actor": "a5", "label": "Operator"},
        ],
        "countBadges": [
            {
                "startT": c1["startT"],
                "endT": c1["endT"],
                "badges": [
                    {"x": 0.28, "y": 0.61, "text": "4"},
                    {"x": 0.14, "y": 0.57, "text": "1"},
                ],
            }
        ],
        "blueprintOverlays": [
            {
                "id": "expected-safe-ult",
                "kind": "redArrow",
                "startT": round(c5["startT"] + 0.18, 2),
                "endT": round(c7["startT"] - 0.04, 2),
                "drawDuration": 0.30,
                "points": [[0.275, 0.758], [0.220, 0.460], [0.560, 0.165]],
                "color": "#ef4444",
                "dashed": True,
            },
            {
                "id": "actual-spawn-ult",
                "kind": "blueCurve",
                "startT": round(c6["startT"] + 0.15, 2),
                "endT": round(c7["startT"] - 0.04, 2),
                "drawDuration": 0.28,
                "points": [[0.275, 0.758], [0.355, 0.875], [0.448, 0.895]],
                "color": "#38bdf8",
                "endBadgeIcon": "omen_from_the_shadows",
            },
            {
                "id": "spawn-trap-pulse",
                "kind": "zonePulse",
                "startT": round(c6["startT"] + 0.48, 2),
                "endT": round(c7["startT"] - 0.04, 2),
                "drawDuration": 0.22,
                "points": [[0.448, 0.895]],
                "color": "#3dd9b6",
            },
            {
                "id": "mada-trap-chase",
                "kind": "redArrow",
                "startT": round(c5["startT"] + 0.55, 2),
                "endT": round(c7["startT"] - 0.04, 2),
                "drawDuration": 0.26,
                "points": [[0.230, 0.405], [0.145, 0.520], [0.165, 0.720], [0.300, 0.755]],
                "color": "#ef4444",
            },
        ],
        "captions": caps,
        "wordCaptions": word_caps,
    }

    (REELS_DIR / "prx-haven-omen-ace-reel.json").write_text(
        json.dumps(reel_data, indent=2), encoding="utf-8"
    )
    render_combat_mix("prx-haven-omen-ace", vo_mono, vo_env, round_data, reel_data)


def make_phonk_music(total_dur: float, drop_t: float, rng: np.random.Generator) -> np.ndarray:
    """
    136 BPM Aggressive Memphis / Drift Phonk instrumental synced to `drop_t`:
    - 0 .. drop_t: Iconic 808 Memphis cowbell riff + filtered thump + accelerating snare buildup + pre-drop inhale
    - drop_t .. end: Massive waveshaped Phonk 808 sub-bass + slamming kick + trap clap/snare + full cowbell lead
    """
    n_total = int(np.ceil((total_dur + 0.8) * SR))
    music = np.zeros((n_total, 2), dtype=np.float64)

    bpm = 136.0
    beat_s = 60.0 / bpm         # 0.441176s
    step_s = beat_s / 4.0       # 16th note = 0.110294s
    n_steps = int(total_dur / step_s) + 4

    # Punchy Phonk Kick
    kn = int(0.22 * SR)
    kt = np.linspace(0, 0.22, kn, endpoint=False)
    kf = 48.0 + 145.0 * np.exp(-kt * 68.0)
    kick_body = np.tanh(np.sin(2 * np.pi * np.cumsum(kf) / SR) * np.exp(-kt * 14.0) * 2.1) * 0.92
    kick_click = butter_filter(rng.normal(0, 1, kn), "bandpass", [1600, 5800], order=2) * np.exp(-kt * 240.0) * 0.45
    kick_st = stereo_pan(kick_body + kick_click, 0.0)

    # Crunchy Memphis Snare + Clap
    sn = int(0.18 * SR)
    st_t = np.linspace(0, 0.18, sn, endpoint=False)
    sn_body = np.sin(2 * np.pi * np.cumsum(175 + 95 * np.exp(-st_t * 65)) / SR) * np.exp(-st_t * 25.0)
    sn_noise = butter_filter(rng.normal(0, 1, sn), "bandpass", [1200, 9200], order=2) * np.exp(-st_t * 20.0)
    snare_st = stereo_pan(np.tanh((sn_body * 0.85 + sn_noise * 2.0) * 1.65) * 0.72, 0.0)

    # Trap Hi-Hats
    hn = int(0.048 * SR)
    ht = np.linspace(0, 0.048, hn, endpoint=False)
    hat_raw = butter_filter(rng.normal(0, 1, hn), "highpass", 7400, order=3)
    hat_c = stereo_pan(hat_raw * np.exp(-ht * 110.0) * 0.26, 0.24)
    hat_o = stereo_pan(hat_raw * np.exp(-ht * 45.0) * 0.40, -0.24)

    # Memphis 808 Cowbell synthesizer helper (classic ~1.481 inharmonic dual-square oscillator!)
    def make_cowbell(freq: float, dur: float = 0.22) -> np.ndarray:
        cn = int(dur * SR)
        ct = np.linspace(0, dur, cn, endpoint=False)
        osc1 = np.sign(np.sin(2 * np.pi * freq * ct))
        osc2 = np.sign(np.sin(2 * np.pi * (freq * 1.481) * ct))
        raw = osc1 * 0.65 + osc2 * 0.50
        bp = butter_filter(raw, "bandpass", [max(250, freq * 0.9), min(6500, freq * 5.2)], order=2)
        env = np.minimum(1.0, ct / 0.003) * np.exp(-ct * 13.5)
        sig = np.tanh(bp * 2.4) * env * 0.34
        return np.stack([sig * 1.05, sig * 0.95], axis=1)

    # F#m dark Phrygian Memphis cowbell hook (16-step pattern)
    # Roots around F#4 (369.99), A4 (440.0), G4 (392.0), D4 (293.66), C#4 (277.18), B3 (246.94)
    cowbell_seq = {
        0: 369.99, 2: 369.99, 4: 440.00, 6: 392.00,
        8: 369.99, 10: 293.66, 12: 277.18, 14: 293.66,
    }
    # Distorted Phonk 808 sub bassline after drop_t (Hz: F#1=46.25, D1=36.71, C#1=34.65, B0=30.87)
    bass_808 = {
        0: (46.25, 0.42), 3: (46.25, 0.22), 6: (36.71, 0.32),
        8: (46.25, 0.32), 10: (34.65, 0.24), 12: (30.87, 0.32), 14: (34.65, 0.22),
    }

    kick_steps_pre = {0, 8}
    kick_steps_drop = {0, 3, 6, 10, 12}
    snare_steps = {4, 12}

    drop_step = int(round(drop_t / step_s))
    suck_start = drop_t - 0.36

    for step in range(n_steps):
        t0 = step * step_s
        s16 = step % 16

        if t0 < suck_start:
            # PRE-DROP BUILDUP
            if step >= drop_step - 24:
                # Last 1.5 bars: escalating snare buildup roll (every step, double in final bar!)
                roll_gain = 0.25 + 0.55 * ((t0 - (drop_t - 24 * step_s)) / max(0.1, 24 * step_s))
                mix_stereo(music, snare_st * roll_gain, t0)
                if step >= drop_step - 12:
                    mix_stereo(music, snare_st * (roll_gain * 0.78), t0 + step_s * 0.5)
            else:
                if s16 in kick_steps_pre:
                    mix_stereo(music, kick_st * 0.62, t0)
                if s16 in snare_steps:
                    mix_stereo(music, snare_st * 0.58, t0)
                if s16 % 2 == 0:
                    mix_stereo(music, hat_c * 0.65, t0)

            if s16 in cowbell_seq and step < drop_step - 8:
                mix_stereo(music, make_cowbell(cowbell_seq[s16]) * 0.72, t0)

        elif t0 >= drop_t - 0.005:
            # NUCLEAR PHONK BEAT DROP!
            if s16 in kick_steps_drop:
                mix_stereo(music, kick_st * 1.15, t0)
            if s16 in snare_steps:
                mix_stereo(music, snare_st * 1.08, t0)

            mix_stereo(music, hat_o if s16 in {2, 10} else hat_c, t0)
            if s16 in {7, 15}:
                mix_stereo(music, hat_c * 0.72, t0 + step_s * 0.5)

            if s16 in cowbell_seq:
                mix_stereo(music, make_cowbell(cowbell_seq[s16], dur=0.25) * 1.12, t0)

            if s16 in bass_808:
                f0, bdur = bass_808[s16]
                bn = int(bdur * SR)
                bt = np.linspace(0, bdur, bn, endpoint=False)
                pf = f0 + (f0 * 2.2) * np.exp(-bt * 42.0)
                sub = np.sin(2 * np.pi * np.cumsum(pf) / SR)
                env = np.minimum(1.0, bt / 0.004) * np.exp(-bt * 4.5)
                b_sat = np.tanh(sub * 3.8) * env * 0.66
                mix_stereo(music, stereo_pan(b_sat, 0.0), t0)

    # Reverse tension riser & sub drop impact right into `drop_t`
    r_dur = 1.65
    rn = int(r_dur * SR)
    rt = np.linspace(0, r_dur, rn, endpoint=False)
    riser_noise = butter_filter(rng.normal(0, 1, rn), "bandpass", [600, 4600], order=2) * (rt / r_dur) ** 2.4 * 0.45
    riser_sweep = np.sin(2 * np.pi * np.cumsum(np.linspace(140, 920, rn)) / SR) * (rt / r_dur) ** 2.2 * 0.22
    mix_stereo(music, stereo_pan(np.tanh(riser_noise + riser_sweep), 0.0), max(0.0, suck_start - 1.35))

    # Drop slam boom
    dn = int(0.55 * SR)
    dt = np.linspace(0, 0.55, dn, endpoint=False)
    slam = np.tanh(np.sin(2 * np.pi * np.cumsum(38 + 110 * np.exp(-dt * 28)) / SR) * 2.5) * np.exp(-dt * 5.2) * 0.75
    mix_stereo(music, stereo_pan(slam, 0.0), drop_t)

    out = music[: int(round(total_dur * SR))]
    t_all = np.linspace(0, total_dur, len(out), endpoint=False)
    fade = np.minimum(1.0, t_all / 0.08) * np.minimum(1.0, np.maximum(0.0, (total_dur - t_all) / 0.45))
    return out * fade[:, None]


def build_prx_split_ace(kokoro: Kokoro) -> None:
    """
    Builds PRX vs EDG Split R4 (f0rsakeN 1v5 3 HP Yoru Ace):
    - 0.00 .. 14.10s: Fast pixel-accurate minimap/blueprint explanation + Kokoro VO
      with real trending Phonk ("Kordhell - Murder In My Mind") lowered cleanly behind VO
    - 14.10 .. 29.66s: EXACT real song beat drop -> full normal Phonk volume + dark-filtered
      gameplay-only Ace clip (zero text overlays)
    """
    phonk_wav = Path(r"C:\Users\Admin\.gemini\antigravity\brain\90a512f3-b534-478d-9baa-1d447e70af2f\scratch\phonk\murder.wav")
    p_sr, p_raw = wavfile.read(str(phonk_wav))
    p_f = p_raw.astype(np.float64) / 32768.0
    if p_f.ndim == 1:
        p_f = np.stack([p_f, p_f], axis=1)
    if p_sr != SR:
        p_f = signal.resample_poly(p_f, SR, p_sr, axis=0)

    # Kordhell drop hits at 17.010s -> slicing from 2.910s aligns exact beat drop @ 14.100s!
    song_offset_s = 2.910
    drop_t = 14.100

    segments = [
        {
            "tts": "Down three zero on Split, PRX lose four on A, leaving For-say-ken in a hopeless one vee five!",
            "caption": "Down *3–0 on Split — *f0rsakeN is trapped in a *1v5!",
            "gap": 0.14,
        },
        {
            "tts": "With just a Stinger, he shreds Haodong and Smoggy in Screens, then steals a Vandal!",
            "caption": "With just a *Stinger, he melts two and steals a *Vandal!",
            "gap": 0.14,
        },
        {
            "tts": "Dropped to three H-P as three push together — watch this Ace!",
            "caption": "Dropped to *3 *HP — *WATCH *THIS *ACE!",
            "gap": 0.14,
        },
    ]

    vo_raw, _, caps, word_caps = synthesize_vo_segments(kokoro, segments, lead=0.14)

    cut_wav = Path(r"C:\Users\Admin\.gemini\antigravity\brain\90a512f3-b534-478d-9baa-1d447e70af2f\scratch\ace_cut_audio.wav")
    cut_sr, cut_raw = wavfile.read(str(cut_wav))
    cut_f = cut_raw.astype(np.float64) / 32768.0
    if cut_sr != SR:
        cut_f = signal.resample_poly(cut_f, SR, cut_sr, axis=0)
    clip_dur = len(cut_f) / SR
    total_dur = round(drop_t + clip_dur, 2)

    target_n = int(round(total_dur * SR))
    max_vo_n = int(round((drop_t - 0.08) * SR))
    if len(vo_raw) > max_vo_n:
        vo_raw = vo_raw[:max_vo_n]
    vo_mono = np.pad(vo_raw, (0, max(0, target_n - len(vo_raw))))[:target_n]

    abs_env = np.abs(vo_mono)
    win = int(0.06 * SR)
    vo_env = np.convolve(abs_env, np.ones(win) / win, mode="same")
    vo_env = np.clip(vo_env / (np.max(vo_env) * 0.35 + 1e-6), 0.0, 1.0)

    round_path = ROUNDS_DIR / "prx-split-yoru-ace.json"
    round_data = json.loads(round_path.read_text(encoding="utf-8"))
    round_data["events"] = [
        {"id": "d4v41-down", "t": 0.15, "kind": "kill", "actor": "d4", "victim": "a4", "weapon": "vandal", "headshot": True, "shots": 1, "x": 0.770, "y": 0.470},
        {"id": "something-down", "t": 0.15, "kind": "kill", "actor": "d5", "victim": "a5", "weapon": "vandal", "headshot": True, "shots": 1, "x": 0.700, "y": 0.485},
        {"id": "viper-toxic-wall", "t": 0.0, "endT": 18.0, "kind": "wallOn", "actor": "d5", "team": "defender", "ability": "toxic_screen", "x": 0.650, "y": 0.350, "x2": 0.875, "y2": 0.460, "color": "#3dd9b6"},
        {"id": "rafters-smoke", "t": 0.0, "endT": 12.0, "kind": "smokeOn", "actor": "a3", "team": "attacker", "abilityIcon": "omen_dark_cover", "x": 0.765, "y": 0.335, "radius": 0.042, "color": "#ef5350"},
        {"id": "screens-smoke", "t": 0.0, "endT": 8.0, "kind": "smokeOn", "actor": "d1", "team": "defender", "abilityIcon": "omen_dark_cover", "x": 0.795, "y": 0.225, "radius": 0.040, "color": "#3dd9b6"},
        {"id": "mindfreak-down", "t": 1.8, "kind": "kill", "actor": "d4", "victim": "a3", "weapon": "vandal", "headshot": True, "shots": 2, "x": 0.755, "y": 0.455},
        {"id": "monyet-down", "t": 4.0, "kind": "kill", "actor": "d3", "victim": "a2", "weapon": "vandal", "headshot": True, "shots": 2, "x": 0.795, "y": 0.375},
        {"id": "stinger-burst", "t": 8.2, "kind": "gunfire", "actor": "a1", "targetActor": "d1", "weapon": "phantom", "shots": 5, "x": 0.835, "y": 0.228},
        {"id": "k1-haodong", "t": 8.5, "kind": "kill", "actor": "a1", "victim": "d1", "weapon": "phantom", "headshot": True, "shots": 2, "x": 0.835, "y": 0.228},
        {"id": "k2-smoggy", "t": 9.0, "kind": "kill", "actor": "a1", "victim": "d2", "weapon": "phantom", "headshot": True, "shots": 2, "x": 0.832, "y": 0.242},
        {"id": "k3-nobody", "t": 12.5, "kind": "kill", "actor": "a1", "victim": "d3", "weapon": "vandal", "headshot": True, "shots": 2, "x": 0.865, "y": 0.335},
        {"id": "edg-tag-to-3hp", "t": 14.3, "kind": "gunfire", "actor": "d4", "targetActor": "a1", "weapon": "phantom", "shots": 3, "x": 0.880, "y": 0.268},
        {"id": "k4-zmjjkk", "t": 14.8, "kind": "kill", "actor": "a1", "victim": "d4", "weapon": "vandal", "headshot": True, "shots": 1, "x": 0.855, "y": 0.330},
        {"id": "k5-chichoo-ace", "t": 16.8, "kind": "kill", "actor": "a1", "victim": "d5", "weapon": "vandal", "headshot": True, "shots": 2, "x": 0.860, "y": 0.345},
    ]
    round_path.write_text(json.dumps(round_data, indent=2), encoding="utf-8")

    c0, c1, c2 = caps
    remap = [
        {"editT": 0.0, "roundT": 0.0},
        {"editT": c0["endT"], "roundT": 5.5},
        {"editT": c1["endT"], "roundT": 10.6},
        {"editT": round(drop_t - 0.15, 2), "roundT": 17.5},
        {"editT": total_dur, "roundT": 18.0},
    ]

    def et_at(rt: float) -> float:
        res = round_time_to_edit_time(rt, remap)
        return round(res if res is not None else 0.0, 2)

    reel_data = {
        "reelId": "prx-split-yoru-ace",
        "title": "PRX f0rsakeN — 3 HP 1v5 Yoru Ace",
        "subtitle": "Masters Madrid · Split R4",
        "fps": 30,
        "width": 1080,
        "height": 1920,
        "durationSeconds": total_dur,
        "audioSrc": "audio/prx-split-yoru-ace.wav",
        "hidePortraitsInBlueprint": True,
        "timeRemap": remap,
        "camera": [
            {"editT": 0.0, "x": 0.80, "y": 0.34, "zoom": 1.82, "transitionDuration": 0},
            {"editT": c1["startT"], "x": 0.84, "y": 0.25, "zoom": 2.35, "transitionDuration": 0.13, "easing": "whip"},
            {"editT": c2["startT"], "x": 0.84, "y": 0.29, "zoom": 2.15, "transitionDuration": 0.12, "easing": "whip"},
        ],
        "shakes": [
            {"id": "sh-stinger1", "editT": et_at(8.5), "duration": 0.18, "intensityPx": 16, "rotationDeg": 0.7},
            {"id": "sh-stinger2", "editT": et_at(9.0), "duration": 0.20, "intensityPx": 18, "rotationDeg": 0.8},
            {"id": "sh-ace-map", "editT": et_at(16.8), "duration": 0.22, "intensityPx": 20, "rotationDeg": 0.9, "flashColor": "#facc15"},
            {"id": "sh-beat-drop", "editT": round(drop_t, 2), "duration": 0.34, "intensityPx": 28, "rotationDeg": 1.2, "flashColor": "#ef4444"},
            {"id": "sh-clip-k4", "editT": round(drop_t + 7.2, 2), "duration": 0.20, "intensityPx": 18, "rotationDeg": 0.8},
            {"id": "sh-clip-ace", "editT": round(drop_t + 9.5, 2), "duration": 0.32, "intensityPx": 24, "rotationDeg": 1.1, "flashColor": "#facc15"},
        ],
        "visualModes": [
            {
                "startT": round(c2["startT"] - 0.04, 2),
                "endT": round(drop_t, 2),
                "mode": "blueprint",
                "dissolveIn": 0.14,
                "dissolveOut": 0.0,
            }
        ],
        "spotlights": [
            {
                "id": "spot-1v5-corner",
                "startT": round(c0["startT"] + 1.8, 2),
                "endT": c0["endT"],
                "fadeIn": 0.10,
                "fadeOut": 0.10,
                "dimLuma": 0.16,
                "targetActor": "a1",
                "radius": 0.085,
            }
        ],
        "subjectCallouts": [
            {"startT": round(c0["startT"] + 1.8, 2), "endT": c0["endT"], "actor": "a1", "label": "1v5 Stinger"},
            {"startT": c1["startT"], "endT": c1["endT"], "actor": "a1", "label": "2K -> Vandal"},
        ],
        "countBadges": [
            {
                "startT": round(c0["startT"] + 1.8, 2),
                "endT": c0["endT"],
                "badges": [
                    {"x": 0.915, "y": 0.225, "text": "1"},
                    {"x": 0.785, "y": 0.285, "text": "5"},
                ],
            }
        ],
        "blueprintOverlays": [
            {"id": "edg-pinch-1", "kind": "redArrow", "startT": c2["startT"], "endT": round(drop_t, 2), "drawDuration": 0.20, "points": [[0.825, 0.335], [0.865, 0.335], [0.875, 0.275]], "color": "#3dd9b6"},
            {"id": "edg-pinch-2", "kind": "redArrow", "startT": round(c2["startT"] + 0.18, 2), "endT": round(drop_t, 2), "drawDuration": 0.20, "points": [[0.805, 0.355], [0.855, 0.330], [0.875, 0.280]], "color": "#3dd9b6"},
            {"id": "edg-pinch-3", "kind": "redArrow", "startT": round(c2["startT"] + 0.36, 2), "endT": round(drop_t, 2), "drawDuration": 0.20, "points": [[0.815, 0.375], [0.860, 0.345], [0.880, 0.285]], "color": "#3dd9b6"},
            {"id": "yoru-3hp-zone", "kind": "zonePulse", "startT": round(c2["startT"] + 0.55, 2), "endT": round(drop_t, 2), "drawDuration": 0.22, "points": [[0.880, 0.268]], "color": "#ef5350"},
        ],
        "captions": caps,
        "wordCaptions": word_caps,
        "clipCutaway": {
            "startT": round(drop_t, 3),
            "src": "video/prx-split-ace-clip.mp4",
            "bpm": 124,
        },
    }

    (REELS_DIR / "prx-split-yoru-ace-reel.json").write_text(
        json.dumps(reel_data, indent=2), encoding="utf-8"
    )

    # Slice real Phonk track from `song_offset_s` so real beat drop sits dead on `drop_t`!
    s0 = int(round(song_offset_s * SR))
    phonk = p_f[s0 : s0 + target_n]
    if len(phonk) < target_n:
        phonk = np.pad(phonk, ((0, target_n - len(phonk)), (0, 0)))
    # Normalize phonk smoothly without crushing dynamics; tail fade-out on last 0.6s
    t_arr = np.linspace(0, total_dur, target_n, endpoint=False)
    tail_fade = np.minimum(1.0, np.maximum(0.0, (total_dur - t_arr) / 0.55))
    intro_fade = np.minimum(1.0, t_arr / 0.12)

    # Lower Phonk cleanly while explaining (0.16 under voice / 0.26 in gaps), then ramp right at drop_t to 0.85 normal volume!
    drop_ramp = np.clip((t_arr - (drop_t - 0.04)) / 0.06, 0.0, 1.0)
    pre_gain = 0.25 - 0.09 * vo_env
    phonk_gain = (pre_gain * (1.0 - drop_ramp) + 0.85 * drop_ramp) * tail_fade * intro_fade

    rng = np.random.default_rng(777)
    mix = np.zeros((target_n, 2), dtype=np.float64)
    mix[:, 0] += vo_mono * 0.96
    mix[:, 1] += vo_mono * 0.96
    mix += phonk * phonk_gain[:, None]

    # Blend captured in-game gunshots & crowd hype cleanly from drop_t (HPF > 220 Hz so Kordhell 808 bass slams clean!)
    cut_hp = np.stack([
        butter_filter(cut_f[:, 0], "highpass", 220.0, order=2),
        butter_filter(cut_f[:, 1], "highpass", 220.0, order=2),
    ], axis=1)
    cut_peak = np.max(np.abs(cut_hp)) or 1.0
    cut_hp = (cut_hp / cut_peak) * 0.44
    mix_stereo(mix, cut_hp, drop_t)

    # Minimap gunfire & whip SFX during Part 1 explanation (< drop_t)
    remap = reel_data["timeRemap"]
    for cam in reel_data["camera"][1:]:
        dur = cam.get("transitionDuration", 0.12)
        mix_stereo(mix, make_whip_whoosh(rng), max(0.0, cam["editT"] - dur * 0.8))

    for ev in round_data["events"]:
        et = round_time_to_edit_time(ev["t"], remap)
        if et is None or et < 0.05 or et >= drop_t - 0.15:
            continue
        kind = ev["kind"]
        pan = (ev.get("x", 0.5) - 0.5) * 1.2
        if kind == "gunfire":
            for i in range(ev.get("shots", 3)):
                st = make_phantom_shot(rng, pan=pan) if ev.get("weapon") == "phantom" else make_vandal_shot(rng, pan=pan)
                mix_stereo(mix, st, et + i * 0.075)
        elif kind == "kill":
            wep = ev.get("weapon", "vandal")
            for i in range(ev.get("shots", 2)):
                st = make_phantom_shot(rng, pan=pan) if wep == "phantom" else make_vandal_shot(rng, pan=pan, heavy=(i == ev.get("shots", 2) - 1))
                mix_stereo(mix, st, max(0.02, et + (i - 1) * 0.075))
            mix_stereo(mix, make_headshot_crunch(rng, pan=pan), et + 0.015)

    # Gentle soft limiter so full-volume Kordhell 808 + voice stay punchy without clipping
    pk = np.max(np.abs(mix)) or 1.0
    if pk > 0.96:
        mix = np.tanh(mix * (0.98 / pk) * 1.15) * 0.94
    pcm16 = (np.clip(mix, -0.99, 0.99) * 32767).astype(np.int16)
    out_wav = AUDIO_DIR / "prx-split-yoru-ace.wav"
    wavfile.write(str(out_wav), SR, pcm16)
    print(f"Mastered 48kHz Real Phonk (Kordhell) + Ace mix -> {out_wav} ({total_dur:.2f}s, drop @ {drop_t:.2f}s)")


def main() -> None:
    targets = set(sys.argv[1:]) or {"pilot", "teaching", "haven", "split"}
    kokoro = Kokoro(str(KDIR / "kokoro-v1.0.onnx"), str(KDIR / "voices-v1.0.bin"))
    if "pilot" in targets:
        build_pilot(kokoro)
    if "teaching" in targets:
        build_teaching(kokoro)
    if "haven" in targets:
        build_prx_haven_ace(kokoro)
    if "split" in targets:
        build_prx_split_ace(kokoro)


if __name__ == "__main__":
    main()
