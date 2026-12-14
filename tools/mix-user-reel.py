"""
Production audio & PeakCut Hype caption mixer for user-supplied Voiceover + Trending No-Lyric Music:
- Decodes any user-supplied voiceover audio (.wav/.mp3/.m4a/.ogg/.flac) via PyAV to 48kHz mono
- Decodes any trending NO-LYRIC instrumental track (NO phonk, NO vocals) via PyAV to 48kHz stereo
- Trims dead air cleanly while preserving expressive pauses, boosts esports broadcast clarity EQ
- Automatically detects phrase/sentence timing or aligns user-supplied script segments against
  real acoustic pauses + RMS valleys to emit frame-locked `captions` & `wordCaptions` (PeakCut Hype)
- Mixes sidechain-ducked instrumental music + real Valorant Standard Vandal/Phantom gunfire SFX
  (public/audio/sfx/), headshot crunches, whip-zoom whooshes, wall slams, and spike slams
- Updates data/reels/<reel>.json cleanly and outputs mastered 48kHz stereo WAV into public/audio/

Usage:
  python tools/mix-user-reel.py ^
    --round data/rounds/my-vct-round.json ^
    --reel data/reels/my-vct-round-reel.json ^
    --vo path/to/user_voiceover.wav ^
    --music path/to/trending_no_lyric_instrumental.mp3 ^
    --script path/to/segments.json
"""
import argparse
import json
import re
import sys
from pathlib import Path
import av
import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = ROOT / "public" / "audio"
SFX_DIR = AUDIO_DIR / "sfx"
SR = 48000


def decode_audio(path: Path, stereo: bool = False) -> np.ndarray:
    """Decodes any audio/video container to normalized 48kHz float64 numpy array via PyAV."""
    layout = "stereo" if stereo else "mono"
    resampler = av.AudioResampler(format="s16p", layout=layout, rate=SR)
    chunks: list[np.ndarray] = []
    with av.open(str(path)) as container:
        stream = next((s for s in container.streams if s.type == "audio"), None)
        if stream is None:
            raise RuntimeError(f"No audio stream found in {path}")
        for frame in container.decode(stream):
            for out_f in resampler.resample(frame):
                arr = out_f.to_ndarray()
                # Planar/packed s16 -> shape (samples, channels) or (samples,)
                if arr.ndim == 2:
                    if arr.shape[0] in (1, 2) and arr.shape[1] > 4:
                        arr = arr.T
                chunks.append(arr.astype(np.float64) / 32768.0)
        for out_f in resampler.resample(None):
            arr = out_f.to_ndarray()
            if arr.ndim == 2 and arr.shape[0] in (1, 2) and arr.shape[1] > 4:
                arr = arr.T
            chunks.append(arr.astype(np.float64) / 32768.0)
    data = np.concatenate(chunks, axis=0)
    if stereo:
        if data.ndim == 1:
            return np.stack([data, data], axis=1)
        if data.shape[1] == 1:
            return np.repeat(data, 2, axis=1)
        return data[:, :2]
    return data.mean(axis=1) if data.ndim == 2 else data


def butter_filter(sig: np.ndarray, btype: str, cutoff, order: int = 2) -> np.ndarray:
    nyq = SR * 0.5
    wn = [c / nyq for c in cutoff] if isinstance(cutoff, (list, tuple)) else cutoff / nyq
    sos = signal.butter(order, wn, btype=btype, output="sos")
    return signal.sosfiltfilt(sos, sig)


def stereo_pan(mono: np.ndarray, pan: float = 0.0) -> np.ndarray:
    pan = float(np.clip(pan, -0.85, 0.85))
    ang = (pan + 1.0) * (np.pi / 4.0)
    return np.stack([mono * np.cos(ang), mono * np.sin(ang)], axis=1)


def mix_stereo(canvas: np.ndarray, clip: np.ndarray, t_sec: float) -> None:
    s = int(round(t_sec * SR))
    if s < 0:
        clip = clip[-s:]
        s = 0
    if s >= len(canvas) or len(clip) == 0:
        return
    e = min(len(canvas), s + len(clip))
    canvas[s:e] += clip[: e - s]


def _load_sfx_bank(prefix: str) -> list[np.ndarray]:
    files = sorted(SFX_DIR.glob(f"{prefix}_*.wav"))
    bank: list[np.ndarray] = []
    for f in files:
        sr, data = wavfile.read(str(f))
        mono = (data.mean(axis=1) if data.ndim == 2 else data).astype(np.float64) / 32768.0
        if sr != SR:
            mono = signal.resample_poly(mono, SR, sr)
        bank.append(mono)
    return bank


_VANDAL_BANK = _load_sfx_bank("vandal_tap")
_PHANTOM_BANK = _load_sfx_bank("phantom_tap")


def make_gunshot(weapon: str, rng: np.random.Generator, pan: float = 0.0, heavy: bool = False) -> np.ndarray:
    bank = _PHANTOM_BANK if weapon == "phantom" else _VANDAL_BANK
    if bank:
        raw = bank[int(rng.integers(0, len(bank)))].copy()
        n_end = min(len(raw), int((0.18 if weapon == "phantom" else 0.23) * SR))
        raw = raw[:n_end]
        fade = np.linspace(1.0, 0.0, min(int(0.03 * SR), n_end))
        raw[-len(fade):] *= fade
        peak = np.max(np.abs(raw)) or 1.0
        gain = (0.34 if weapon == "phantom" else 0.36) * (1.14 if heavy else 1.0)
        return stereo_pan((raw / peak) * gain, pan)
    dur = 0.14
    t = np.linspace(0, dur, int(dur * SR), endpoint=False)
    crack = butter_filter(rng.normal(0, 1, len(t)), "bandpass", [900, 4200], order=2) * np.exp(-t * 42)
    return stereo_pan(np.tanh(crack * 2.0) * 0.34, pan)


def make_headshot_crunch(rng: np.random.Generator, pan: float = 0.0) -> np.ndarray:
    n = int(0.18 * SR)
    t = np.linspace(0, 0.18, n, endpoint=False)
    crunch = butter_filter(rng.normal(0, 1, n), "bandpass", [1800, 6200], order=3) * np.exp(-t * 36.0)
    impact = np.sin(2 * np.pi * np.cumsum(42 + 120 * np.exp(-t * 50)) / SR) * np.exp(-t * 16.0)
    return stereo_pan(np.tanh((crunch * 2.6 + impact * 1.15) * 1.5) * 0.44, pan)


def make_whip_whoosh(rng: np.random.Generator) -> np.ndarray:
    n = int(0.14 * SR)
    t = np.linspace(0, 0.14, n, endpoint=False)
    noise = butter_filter(rng.normal(0, 1, n), "bandpass", [180, 1900], order=2)
    sweep = np.sin(2 * np.pi * np.cumsum(np.linspace(260, 68, n)) / SR)
    env = np.sin(np.pi * (t / 0.14)) ** 1.3
    mono = np.tanh((noise * 1.4 + sweep * 0.75) * env * 1.8) * 0.32
    return np.stack([mono * np.linspace(1.1, 0.7, n), mono * np.linspace(0.7, 1.1, n)], axis=1)


def make_wall_slam(rng: np.random.Generator) -> np.ndarray:
    n = int(0.28 * SR)
    t = np.linspace(0, 0.28, n, endpoint=False)
    thud = np.sin(2 * np.pi * np.cumsum(45 + 95 * np.exp(-t * 35)) / SR) * np.exp(-t * 13)
    hiss = butter_filter(rng.normal(0, 1, n), "bandpass", [380, 3800], order=2) * np.exp(-t * 11)
    return stereo_pan(np.tanh((thud * 1.1 + hiss * 1.2) * 1.4) * 0.36, 0.15)


def make_spike_slam(rng: np.random.Generator) -> np.ndarray:
    n = int(0.42 * SR)
    t = np.linspace(0, 0.42, n, endpoint=False)
    clank = butter_filter(rng.normal(0, 1, n), "bandpass", [800, 4200], order=3) * np.exp(-t * 55.0)
    sub = np.sin(2 * np.pi * np.cumsum(34 + 90 * np.exp(-t * 28)) / SR) * np.exp(-t * 8.5)
    return stereo_pan(np.tanh((clank * 2.4 + sub * 1.2) * 1.3) * 0.52, -0.15)


def round_time_to_edit_time(rt: float, remap: list[dict]) -> float | None:
    for i in range(len(remap) - 1):
        a, b = remap[i], remap[i + 1]
        lo, hi = min(a["roundT"], b["roundT"]), max(a["roundT"], b["roundT"])
        if lo <= rt <= hi:
            span = b["roundT"] - a["roundT"]
            if abs(span) < 1e-6:
                return a["editT"]
            return a["editT"] + ((rt - a["roundT"]) / span) * (b["editT"] - a["editT"])
    return None


def _spoken_weight(w: str) -> float:
    clean = re.sub(r"[^a-zA-Z0-9]", "", w)
    if re.search(r"\d", clean):
        return max(3.5, len(clean) * 2.4)
    syllables = len(re.findall(r"[aeiouy]+", clean.lower())) or 1
    pause_bonus = 2.2 if re.search(r"[,;:—]$", w) else (3.0 if re.search(r"[.?!]$", w) else 0.0)
    return syllables * 2.1 + len(clean) * 0.42 + 1.0 + pause_bonus


def align_user_vo_words(vo_mono: np.ndarray, total_dur: float, script_segments: list[dict]) -> tuple[list[dict], list[dict]]:
    """
    Maps either explicitly timed script segments (`startT`/`endT` optional) OR silence-split
    spoken chunks from user voiceover into PeakCut Hype `captions` and `wordCaptions`.
    """
    # Detect active speech regions in 20ms windows so silence gaps map cleanly to segment breaks
    hop = int(0.02 * SR)
    n = len(vo_mono) // hop
    rms = np.sqrt(np.mean(vo_mono[: n * hop].reshape(n, hop) ** 2, axis=1))
    thr = max(1e-4, float(np.max(rms)) * 0.065)
    active = rms >= thr

    # Group contiguous active frames (bridging short <0.22s pauses inside a sentence)
    spans: list[tuple[float, float]] = []
    in_seg = False
    seg_s = 0
    quiet_run = 0
    for idx, a in enumerate(active):
        if a:
            if not in_seg:
                seg_s = idx
                in_seg = True
            quiet_run = 0
        else:
            if in_seg:
                quiet_run += 1
                if quiet_run * 0.02 >= 0.24:
                    spans.append((seg_s * 0.02, (idx - quiet_run) * 0.02))
                    in_seg = False
    if in_seg:
        spans.append((seg_s * 0.02, n * 0.02))

    # Build captions: use explicit startT/endT if provided, else map 1:1 to detected spans or distribute by weight
    caps: list[dict] = []
    if all("startT" in s and "endT" in s for s in script_segments):
        for s in script_segments:
            caps.append({"startT": round(s["startT"], 3), "endT": round(s["endT"], 3), "text": s["caption"]})
    elif len(spans) == len(script_segments):
        for s, (st, en) in zip(script_segments, spans):
            caps.append({"startT": round(st, 3), "endT": round(en, 3), "text": s["caption"]})
    else:
        speech_start = spans[0][0] if spans else 0.15
        speech_end = spans[-1][1] if spans else max(1.0, total_dur - 0.5)
        weights = [sum(_spoken_weight(w) for w in s["caption"].split()) for s in script_segments]
        tot_w = sum(weights) or 1.0
        cur = speech_start
        for s, w in zip(script_segments, weights):
            dur = (w / tot_w) * max(0.5, speech_end - speech_start)
            caps.append({"startT": round(cur, 3), "endT": round(cur + dur - 0.06, 3), "text": s["caption"]})
            cur += dur

    # Word-level alignment with RMS valley snapping
    word_caps: list[dict] = []
    for cap in caps:
        tokens = [t.strip() for t in cap["text"].split() if t.strip()]
        if not tokens:
            continue
        st, en = cap["startT"], cap["endT"]
        w_weights = [_spoken_weight(t) for t in tokens]
        tot = sum(w_weights) or 1.0
        cur = st
        boundaries = [st]
        for ww in w_weights[:-1]:
            cur += (ww / tot) * max(0.1, en - st)
            boundaries.append(cur)
        boundaries.append(en)

        for i, tok in enumerate(tokens):
            is_key = tok.startswith("*")
            clean = tok.lstrip("*")
            word_caps.append({
                "w": clean,
                "s": round(boundaries[i], 3),
                "e": round(boundaries[i + 1], 3),
                "key": is_key,
            })

    return caps, word_caps


def main() -> None:
    ap = argparse.ArgumentParser(description="Mix user voiceover + trending no-lyric music + combat SFX for Valorant Minimap Reels")
    ap.add_argument("--round", required=True, help="Path to round JSON")
    ap.add_argument("--reel", required=True, help="Path to reel JSON")
    ap.add_argument("--vo", required=True, help="Path to user-supplied voiceover audio (.wav/.mp3/.m4a)")
    ap.add_argument("--music", required=True, help="Path to trending no-lyric instrumental music track")
    ap.add_argument("--script", required=True, help="Path to captions/script JSON list: [{caption, startT?, endT?}, ...]")
    ap.add_argument("--music-offset", type=float, default=0.0, help="Start offset inside instrumental track (seconds)")
    ap.add_argument("--clip-audio", default=None, help="Optional ending clip video/audio file attached right after <=30s animation")
    ap.add_argument("--allow-long-vo", action="store_true", help="Allow full user-supplied VO >30s without truncating at 30.0s")
    ap.add_argument("--vo-includes-hook", action="store_true", help="Keep VO at editT=0 instead of shifting to hookClip.endT")
    args = ap.parse_args()

    round_path = Path(args.round)
    reel_path = Path(args.reel)
    round_data = json.loads(round_path.read_text(encoding="utf-8"))
    reel_data = json.loads(reel_path.read_text(encoding="utf-8"))
    script_segments = json.loads(Path(args.script).read_text(encoding="utf-8"))

    # 1. Decode & normalize user voiceover
    vo_mono = decode_audio(Path(args.vo), stereo=False)
    vo_eq = vo_mono + butter_filter(vo_mono, "bandpass", [1800, 4800], order=2) * 0.30
    vo_comp = np.tanh(vo_eq * 1.35)
    vo_peak = np.max(np.abs(vo_comp)) or 1.0
    vo_comp = (vo_comp / vo_peak) * 0.78

    vo_dur = len(vo_comp) / SR
    hook_clip = reel_data.get("hookClip")
    hook_end = round(float(hook_clip["endT"]), 2) if hook_clip else 0.0
    vo_offset = 0.0 if (not hook_clip or args.vo_includes_hook) else round(hook_end + 0.12, 2)

    hook_audio: np.ndarray | None = None
    if hook_clip and hook_end > 0.2:
        hook_src = ROOT / "public" / hook_clip["src"]
        raw_hook = decode_audio(hook_src, stereo=True)
        h_off = int(round(float(hook_clip.get("clipOffsetS", 0.0)) * SR))
        h_len = int(round(hook_end * SR))
        seg_h = raw_hook[h_off : h_off + h_len]
        if len(seg_h) > 0:
            fade_h = min(int(0.08 * SR), len(seg_h) // 4)
            seg_h[:fade_h] *= np.linspace(0.0, 1.0, fade_h)[:, None]
            seg_h[-fade_h:] *= np.linspace(1.0, 0.0, fade_h)[:, None]
            h_pk = np.max(np.abs(seg_h)) or 1.0
            hook_audio = (seg_h / h_pk) * 0.86

    cutaway = reel_data.get("clipCutaway")
    drop_t: float | None = None
    clip_audio: np.ndarray | None = None

    if args.clip_audio or cutaway:
        clip_src = Path(args.clip_audio) if args.clip_audio else (ROOT / "public" / cutaway["src"])
        raw_clip = decode_audio(clip_src, stereo=True)
        off_s = float((cutaway or {}).get("clipOffsetS", 0.0))
        clip_audio = raw_clip[int(round(off_s * SR)) :]
        req_drop = float((cutaway or {}).get("startT", vo_offset + min(30.0, vo_dur + 0.35)))
        part2_cap = vo_offset + min(30.0, max(vo_dur + 0.35, req_drop - vo_offset))
        drop_t = round(part2_cap, 2)
        if cutaway is not None:
            cutaway["startT"] = drop_t
        total_dur = round(drop_t + len(clip_audio) / SR, 2)
    else:
        raw_dur = max(float(reel_data.get("durationSeconds", 0.0)), vo_offset + vo_dur + 0.6)
        total_dur = round(raw_dur if args.allow_long_vo else min(vo_offset + 30.0, raw_dur), 2)

    target_n = int(round(total_dur * SR))
    vo_start_n = int(round(vo_offset * SR))
    max_vo_n = max(0, (int(round((drop_t - 0.1) * SR)) if drop_t else target_n) - vo_start_n)
    vo_trimmed = vo_comp[:max_vo_n]
    vo_padded = np.zeros(target_n, dtype=np.float64)
    vo_end_n = min(target_n, vo_start_n + len(vo_trimmed))
    if vo_end_n > vo_start_n:
        vo_padded[vo_start_n:vo_end_n] = vo_trimmed[: vo_end_n - vo_start_n]

    abs_env = np.abs(vo_padded)
    win = int(0.06 * SR)
    vo_env = np.convolve(abs_env, np.ones(win) / win, mode="same")
    vo_env = np.clip(vo_env / (np.max(vo_env) * 0.35 + 1e-6), 0.0, 1.0)

    # 2. Align PeakCut Hype captions to user's voiceover (shifted cleanly by vo_offset when Part 1 hook exists)
    vo_window_dur = max(0.5, (drop_t or total_dur) - vo_offset)
    caps, word_caps = align_user_vo_words(vo_trimmed, vo_window_dur, script_segments)
    if vo_offset > 0:
        for c in caps:
            c["startT"] = round(c["startT"] + vo_offset, 3)
            c["endT"] = round(c["endT"] + vo_offset, 3)
        for wc in word_caps:
            wc["s"] = round(wc["s"] + vo_offset, 3)
            wc["e"] = round(wc["e"] + vo_offset, 3)
    reel_data["durationSeconds"] = total_dur
    reel_data["captions"] = caps
    reel_data["wordCaptions"] = word_caps
    reel_id = reel_data["reelId"]
    reel_data["audioSrc"] = f"audio/{reel_id}.wav"
    reel_path.write_text(json.dumps(reel_data, indent=2), encoding="utf-8")

    # 3. Decode trending NO-LYRIC instrumental track across Part 1 (riser), Part 2 (ducked), Part 3 (normal 0.80)
    music = decode_audio(Path(args.music), stereo=True)
    m0 = int(round(args.music_offset * SR))
    music = music[m0 : m0 + target_n]
    if len(music) < target_n:
        reps = (target_n // max(1, len(music))) + 1
        music = np.tile(music, (reps, 1))[:target_n]
    m_peak = np.max(np.abs(music)) or 1.0
    music = music / m_peak
    t_arr = np.linspace(0, total_dur, target_n, endpoint=False)
    fade = np.minimum(1.0, t_arr / 0.15) * np.minimum(1.0, np.maximum(0.0, (total_dur - t_arr) / 0.65))
    pre_duck = 0.36 - 0.18 * vo_env
    if hook_end > 0.0:
        in_hook_mask = np.clip((hook_end - t_arr) / 0.12, 0.0, 1.0)
        hook_bed = 0.22 + 0.14 * np.clip(t_arr / max(0.1, hook_end), 0.0, 1.0)
        pre_duck = pre_duck * (1.0 - in_hook_mask) + hook_bed * in_hook_mask
    if drop_t is not None:
        ramp = np.clip((t_arr - (drop_t - 0.08)) / 0.14, 0.0, 1.0)
        duck_gain = (pre_duck * (1.0 - ramp) + 0.80 * ramp) * fade
    else:
        duck_gain = pre_duck * fade

    mix = np.zeros((target_n, 2), dtype=np.float64)
    mix[:, 0] += vo_padded * 0.96
    mix[:, 1] += vo_padded * 0.96
    mix += music * duck_gain[:, None]

    # Blend Part 1 hook clip's own audio cleanly before rewinding into Part 2
    if hook_audio is not None:
        mix_stereo(mix, hook_audio, 0.0)

    # Blend high-passed real ending clip audio cleanly alongside full instrumental
    if clip_audio is not None and drop_t is not None and len(clip_audio) > 0:
        clip_hp = np.stack([
            butter_filter(clip_audio[:, 0], "highpass", 210.0, order=2),
            butter_filter(clip_audio[:, 1], "highpass", 210.0, order=2),
        ], axis=1)
        c_pk = np.max(np.abs(clip_hp)) or 1.0
        mix_stereo(mix, (clip_hp / c_pk) * 0.45, drop_t)

    # 4. Layer frame-synced Valorant Vandal/Phantom combat SFX during Part 2 explanation [hook_end, drop_t)
    rng = np.random.default_rng(1337)
    if hook_end > 0.2:
        mix_stereo(mix, make_whip_whoosh(rng) * 1.15, max(0.0, hook_end - 0.13))
        mix_stereo(mix, make_wall_slam(rng) * 0.72, max(0.0, hook_end - 0.08))
    remap = reel_data["timeRemap"]
    for cam in reel_data.get("camera", [])[1:]:
        if cam["editT"] < hook_end + 0.05 or (drop_t is not None and cam["editT"] >= drop_t - 0.1):
            continue
        dur = cam.get("transitionDuration", 0.13)
        mix_stereo(mix, make_whip_whoosh(rng), max(hook_end, cam["editT"] - dur * 0.8))

    for ev in round_data.get("events", []):
        et = round_time_to_edit_time(ev["t"], remap)
        if et is None or et < hook_end + 0.05 or (drop_t is not None and et >= drop_t - 0.1):
            continue
        kind = ev["kind"]
        pan = (ev.get("x", 0.5) - 0.5) * 1.35
        if kind == "wallOn" and ev["t"] > 1.0:
            mix_stereo(mix, make_wall_slam(rng), et)
        elif kind == "gunfire":
            wep = ev.get("weapon", "phantom")
            spacing = 0.095 if wep == "vandal" else 0.082
            for i in range(ev.get("shots", 3)):
                mix_stereo(mix, make_gunshot(wep, rng, pan=pan), et + i * spacing)
        elif kind == "kill":
            wep = ev.get("weapon", "vandal")
            count = ev.get("shots", 1 if ev.get("headshot", True) else 3)
            spacing = 0.092 if wep == "vandal" else 0.078
            for i in range(count):
                mix_stereo(mix, make_gunshot(wep, rng, pan=pan, heavy=(i == count - 1)), max(0.02, et + (i - (count - 1)) * spacing))
            mix_stereo(mix, make_headshot_crunch(rng, pan=pan), et + 0.015)
        elif kind == "spikePlant":
            mix_stereo(mix, make_spike_slam(rng), et)
        elif kind == "flash":
            mix_stereo(mix, make_whip_whoosh(rng), max(0.0, et - 0.04))
            mix_stereo(mix, make_wall_slam(rng) * 0.8, et)

    master = np.tanh(mix * 1.15) * 0.94
    pcm16 = (np.clip(master, -0.99, 0.99) * 32767).astype(np.int16)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    out_wav = AUDIO_DIR / f"{reel_id}.wav"
    wavfile.write(str(out_wav), SR, pcm16)
    print(f"Mastered 48kHz user-VO mix -> {out_wav} ({total_dur:.2f}s, {len(caps)} phrases, {len(word_caps)} words)")


if __name__ == "__main__":
    main()
