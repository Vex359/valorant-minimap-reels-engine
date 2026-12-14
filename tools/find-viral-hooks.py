"""
Automated Viral Hook Detector (`tools/find-viral-hooks.py`):
Scans a full-round Valorant clip (+ optional CV tracks / round JSON) to surface the top
3.5s - 5.0s Part-1 Hook windows optimized for maximum scroll-stop retention and open-loop
curiosity (cutting right before the final kill/round-win payoff).

Signals scored per 0.5s grid:
  1. Multi-kill & killfeed ROI burst density
  2. 1vX clutch & close-proximity trigger-discipline tension (from tracks_detected.json / round.json)
  3. Audio firearm transient cracks (1.8-6.2 kHz) & energy surge
  4. Center viewport motion + ability VFX energy (ignores static buy phase / dull wall holding)
  5. Anti-spoiler penalty on the final round-winning shot / ROUND WIN banner

Outputs:
  - <out_dir>/hook_candidates.json
  - <out_dir>/hook_candidates.jpg (start / mid / end frame strip for each top candidate)

Usage:
  python tools/find-viral-hooks.py ^
    --video path/to/clip.mp4 ^
    --tracks scratch/cv_track/tracks_detected.json ^
    --hook-dur 4.2 ^
    --out scratch/hooks
"""
import argparse
import json
import math
from pathlib import Path
import av
import numpy as np
from scipy import signal

SR = 48000


def _decode_mono_audio(path: Path) -> tuple[np.ndarray, float]:
    resampler = av.AudioResampler(format="s16p", layout="mono", rate=SR)
    chunks: list[np.ndarray] = []
    dur = 0.0
    with av.open(str(path)) as c:
        astream = next((s for s in c.streams if s.type == "audio"), None)
        vstream = next((s for s in c.streams if s.type == "video"), None)
        if vstream is not None and vstream.duration and vstream.time_base:
            dur = float(vstream.duration * vstream.time_base)
        if astream is None:
            return np.zeros(int(max(1.0, dur) * SR), dtype=np.float64), dur
        for fr in c.decode(astream):
            for of in resampler.resample(fr):
                arr = of.to_ndarray()
                if arr.ndim == 2:
                    arr = arr.mean(axis=0) if arr.shape[0] <= 2 else arr.mean(axis=1)
                chunks.append(arr.astype(np.float64) / 32768.0)
        for of in resampler.resample(None):
            arr = of.to_ndarray()
            if arr.ndim == 2:
                arr = arr.mean(axis=0) if arr.shape[0] <= 2 else arr.mean(axis=1)
            chunks.append(arr.astype(np.float64) / 32768.0)
    data = np.concatenate(chunks) if chunks else np.zeros(SR, dtype=np.float64)
    return data, max(dur, len(data) / SR)


def compute_audio_timeline(audio: np.ndarray, total_dur: float, step_s: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    """Computes per-bin RMS loudness and 1.8-6.2 kHz gunshot/impact transient spikes."""
    n_bins = max(2, int(math.floor(total_dur / step_s)))
    sos = signal.butter(2, [1800 / (SR * 0.5), 6200 / (SR * 0.5)], btype="bandpass", output="sos")
    hf = signal.sosfiltfilt(sos, audio) if len(audio) > 64 else audio

    rms_arr = np.zeros(n_bins, dtype=np.float64)
    hf_arr = np.zeros(n_bins, dtype=np.float64)
    win = int(step_s * SR)
    for i in range(n_bins):
        s, e = i * win, min(len(audio), (i + 1) * win)
        if e <= s:
            continue
        seg = audio[s:e]
        hseg = hf[s:e]
        rms_arr[i] = float(np.sqrt(np.mean(seg * seg)))
        hf_arr[i] = float(np.percentile(np.abs(hseg), 99))

    rms_norm = rms_arr / (float(np.percentile(rms_arr, 95)) + 1e-6)
    hf_norm = hf_arr / (float(np.percentile(hf_arr, 95)) + 1e-6)
    return np.clip(rms_norm, 0.0, 1.5), np.clip(hf_norm, 0.0, 1.5)


def sample_visual_signals(
    video_path: Path, n_bins: int, step_s: float = 0.5
) -> tuple[np.ndarray, np.ndarray, list[tuple[float, np.ndarray]]]:
    """Samples tiny frames at 2 fps to measure center motion/VFX and top-right killfeed ROI jumps."""
    motion = np.zeros(n_bins, dtype=np.float64)
    kf_burst = np.zeros(n_bins, dtype=np.float64)
    small_frames: list[tuple[float, np.ndarray]] = []

    prev_center: np.ndarray | None = None
    prev_kf: np.ndarray | None = None
    next_t = 0.0

    with av.open(str(video_path)) as c:
        vs = c.streams.video[0]
        for fr in c.decode(vs):
            t = float(fr.pts * fr.time_base) if fr.pts is not None else 0.0
            if t + 1e-4 < next_t:
                continue
            rgb_small = fr.reformat(width=320, height=180, format="rgb24").to_ndarray(format="rgb24")
            small_frames.append((t, rgb_small))

            b_idx = min(n_bins - 1, int(t / step_s))
            f = rgb_small.astype(np.float32)
            # Center 60% motion + saturated ability VFX
            center = f[25:145, 50:270]
            sat = np.max(center, axis=2) - np.min(center, axis=2)
            vfx_energy = float(np.mean(sat > 70.0))
            if prev_center is not None:
                mot = float(np.mean(np.abs(center - prev_center))) / 255.0
                motion[b_idx] = max(motion[b_idx], mot * 3.5 + vfx_energy * 0.9)
            prev_center = center

            # Top-right killfeed banner (high contrast red/teal horizontal bars)
            kf_roi = f[10:48, 228:318]
            chroma_kf = np.max(kf_roi, axis=2) - np.min(kf_roi, axis=2)
            red_teal = float(np.mean(chroma_kf > 65.0))
            if prev_kf is not None:
                kd = float(np.mean(np.abs(kf_roi - prev_kf))) / 255.0
                kf_burst[b_idx] = max(kf_burst[b_idx], kd * 3.0 + red_teal * 1.4)
            prev_kf = kf_roi
            next_t = t + step_s - 0.02

    m_scale = float(np.percentile(motion, 95)) + 1e-6
    k_scale = float(np.percentile(kf_burst, 95)) + 1e-6
    return np.clip(motion / m_scale, 0.0, 1.5), np.clip(kf_burst / k_scale, 0.0, 1.5), small_frames


def load_tactical_signals(
    n_bins: int,
    step_s: float,
    tracks_path: Path | None,
    round_path: Path | None,
) -> tuple[np.ndarray, np.ndarray, float | None]:
    """Extracts per-bin kill density, close-proximity discipline score, and last kill timestamp."""
    kill_bins = np.zeros(n_bins, dtype=np.float64)
    prox_bins = np.zeros(n_bins, dtype=np.float64)
    last_kill_t: float | None = None

    if round_path and round_path.exists():
        rd = json.loads(round_path.read_text(encoding="utf-8"))
        kills = [float(ev["t"]) for ev in rd.get("events", []) if ev.get("kind") == "kill" and float(ev["t"]) > 0.5]
        for kt in kills:
            idx = min(n_bins - 1, max(0, int(kt / step_s)))
            kill_bins[idx] += 1.0
        if kills:
            last_kill_t = max(kills)

    if tracks_path and tracks_path.exists():
        td = json.loads(tracks_path.read_text(encoding="utf-8"))
        deaths = [float(dc["firstSeen"]) for dc in td.get("deathClusters", []) if dc.get("count", 1) >= 2]
        if not round_path:
            for dt in deaths:
                idx = min(n_bins - 1, max(0, int(dt / step_s)))
                kill_bins[idx] += 0.7
            if deaths:
                last_kill_t = max(deaths)

        # Compute attacker-defender proximity in same frame (trigger-discipline / close duel tension)
        atk_wp: dict[float, list[tuple[float, float]]] = {}
        def_wp: dict[float, list[tuple[float, float]]] = {}
        for tr in td.get("assignedTracks", {}).values():
            target = atk_wp if tr.get("team") == "attacker" else def_wp
            for w in tr.get("waypoints", []):
                bt = round(float(w["t"]) * 2.0) / 2.0
                target.setdefault(bt, []).append((float(w["x"]), float(w["y"])))
        for bt, aps in atk_wp.items():
            dps = def_wp.get(bt, [])
            if not aps or not dps:
                continue
            min_d = min(math.hypot(ax - dx, ay - dy) for ax, ay in aps for dx, dy in dps)
            if min_d < 0.14:
                idx = min(n_bins - 1, max(0, int(bt / step_s)))
                prox_bins[idx] = max(prox_bins[idx], (0.14 - min_d) / 0.14)

    return kill_bins, prox_bins, last_kill_t


def save_candidates_strip(video_path: Path, candidates: list[dict], out_path: Path) -> None:
    if not candidates:
        return
    tile_w, tile_h = 320, 180
    sample_fracs = [0.1, 0.5, 0.9]
    cols = len(sample_fracs)
    rows = len(candidates)
    canvas = np.zeros((rows * tile_h, cols * tile_w, 3), dtype=np.uint8)

    reqs: list[tuple[float, int, int]] = []
    for r_i, cand in enumerate(candidates):
        span = cand["endS"] - cand["startS"]
        for c_i, fr in enumerate(sample_fracs):
            reqs.append((cand["startS"] + span * fr, r_i, c_i))
    reqs.sort(key=lambda x: x[0])

    next_i = 0
    with av.open(str(video_path)) as c:
        vs = c.streams.video[0]
        for fr in c.decode(vs):
            t = float(fr.pts * fr.time_base) if fr.pts is not None else 0.0
            while next_i < len(reqs) and t >= reqs[next_i][0]:
                _, r_i, c_i = reqs[next_i]
                rgb = fr.reformat(width=tile_w, height=tile_h, format="rgb24").to_ndarray(format="rgb24")
                canvas[r_i * tile_h : (r_i + 1) * tile_h, c_i * tile_w : (c_i + 1) * tile_w] = rgb
                next_i += 1
            if next_i >= len(reqs):
                break

    vf = av.VideoFrame.from_ndarray(canvas, format="rgb24")
    with av.open(str(out_path), mode="w") as out:
        st = out.add_stream("mjpeg")
        st.width, st.height = canvas.shape[1], canvas.shape[0]
        st.pix_fmt = "yuvj420p"
        for pkt in st.encode(vf):
            out.mux(pkt)
        for pkt in st.encode():
            out.mux(pkt)


def main() -> None:
    ap = argparse.ArgumentParser(description="Score and surface top Part-1 viral gameplay hook windows")
    ap.add_argument("--video", required=True, help="Full-round gameplay clip (.mp4/.mkv)")
    ap.add_argument("--tracks", default="", help="Optional CV tracks_detected.json path")
    ap.add_argument("--round", default="", help="Optional round.json path")
    ap.add_argument("--hook-dur", type=float, default=4.2, help="Target hook window length in seconds (default 4.2)")
    ap.add_argument("--top-k", type=int, default=3, help="Number of non-overlapping hook candidates to output")
    ap.add_argument("--out", default="scratch/hooks", help="Output directory")
    args = ap.parse_args()

    vid_path = Path(args.video)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    step_s = 0.5

    audio, total_dur = _decode_mono_audio(vid_path)
    rms_norm, hf_norm = compute_audio_timeline(audio, total_dur, step_s)
    n_bins = len(rms_norm)
    motion_norm, kf_norm, _ = sample_visual_signals(vid_path, n_bins, step_s)
    kill_bins, prox_bins, last_kill_t = load_tactical_signals(
        n_bins,
        step_s,
        Path(args.tracks) if args.tracks else None,
        Path(args.round) if args.round else None,
    )

    win_bins = max(3, int(round(args.hook_dur / step_s)))
    # Skip opening 3s (likely buy barrier) unless total clip < 18s
    min_start_bin = int(3.0 / step_s) if total_dur > 18.0 else 0
    max_end_cutoff = (last_kill_t - 0.5) if (last_kill_t and last_kill_t > 12.0) else (total_dur - 3.0)

    scored: list[dict] = []
    for i in range(min_start_bin, max(min_start_bin + 1, n_bins - win_bins)):
        s_t = round(i * step_s, 2)
        e_t = round(s_t + args.hook_dur, 2)
        if e_t > total_dur - 0.4:
            continue

        sl = slice(i, i + win_bins)
        kill_score = float(np.sum(kill_bins[sl])) * 1.45 + float(np.max(kf_norm[sl])) * 0.85
        audio_score = float(np.mean(rms_norm[sl])) * 0.70 + float(np.max(hf_norm[sl])) * 1.15
        visual_score = float(np.mean(motion_norm[sl])) * 0.90 + float(np.max(motion_norm[sl])) * 0.55
        prox_score = float(np.mean(prox_bins[sl])) * 1.25

        # Anti-spoiler penalty: discourage picking final round-winning shot / end banner in Part 1
        spoiler_pen = 0.0
        if total_dur > 18.0 and e_t > max_end_cutoff:
            spoiler_pen = 2.4 * min(1.5, (e_t - max_end_cutoff) / 2.0 + 0.5)

        total_score = round(kill_score + audio_score + visual_score + prox_score - spoiler_pen, 3)

        reasons = []
        if np.sum(kill_bins[sl]) >= 1.5 or np.max(kf_norm[sl]) >= 0.85:
            reasons.append("multi-kill/killfeed burst")
        if np.max(hf_norm[sl]) >= 0.75:
            reasons.append("high audio/gunfire transient")
        if np.mean(motion_norm[sl]) >= 0.65:
            reasons.append("3D action/VFX spike")
        if np.mean(prox_bins[sl]) >= 0.35:
            reasons.append("close-proximity clutch tension")
        if spoiler_pen > 0:
            reasons.append("spoiler-penalized near round end")

        scored.append({
            "startS": s_t,
            "endS": e_t,
            "score": total_score,
            "breakdown": {
                "killBurst": round(kill_score, 3),
                "audioImpact": round(audio_score, 3),
                "visualMotion": round(visual_score, 3),
                "triggerProximity": round(prox_score, 3),
                "antiSpoilerPenalty": round(spoiler_pen, 3),
            },
            "reason": ", ".join(reasons) or "balanced action peak",
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    picks: list[dict] = []
    for cand in scored:
        if any(abs(cand["startS"] - p["startS"]) < max(3.5, args.hook_dur * 0.85) for p in picks):
            continue
        cand["rank"] = len(picks) + 1
        picks.append(cand)
        if len(picks) >= args.top_k:
            break

    save_candidates_strip(vid_path, picks, out_dir / "hook_candidates.jpg")
    report = {
        "video": str(vid_path),
        "durationS": round(total_dur, 2),
        "hookDurS": args.hook_dur,
        "candidates": picks,
    }
    (out_dir / "hook_candidates.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Analyzed {total_dur:.1f}s -> Top {len(picks)} viral hook candidates saved to {out_dir}:")
    for p in picks:
        print(f"  #{p['rank']}: [{p['startS']:.1f}s - {p['endS']:.1f}s] score={p['score']:.2f} ({p['reason']})")


if __name__ == "__main__":
    main()
