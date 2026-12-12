"""
Static Computer-Vision Minimap Tracker (`tools/track-from-minimap.py`):
Tracks player positions and death markers strictly from STATIC / FIXED-ORIENTATION
top-left minimaps (`observer` 0 deg or 180 deg flip). Rotating 1P player minimaps
are explicitly NOT supported and are rejected.

Outputs:
  1. <out_dir>/tracks_detected.json   (observer frame logs, deathClusters, assignedTracks)
  2. <out_dir>/verify_align.png       (observer median overlay onto canonical map)
  3. <out_dir>/verify_detections.png  (canonical map showing tracked paths and Death X markers)

Usage:
  python tools/track-from-minimap.py ^
    --video path/to/clip.mp4 ^
    --map breeze ^
    --round data/rounds/my-round.json ^
    --fps 1 ^
    --out scratch/cv_track
"""
import argparse
import json
import math
import sys
from pathlib import Path
import av
import numpy as np
from scipy import ndimage, optimize, signal

ROOT = Path(__file__).resolve().parent.parent
MAPS_DIR = ROOT / "public" / "assets" / "maps"
AGENTS_DIR = ROOT / "public" / "assets" / "agents"
CANON = 512  # Canonical warped map working resolution


def save_png_rgb(path: Path, rgb: np.ndarray) -> None:
    h, w, _ = rgb.shape
    rgba = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), np.full((h, w), 255, dtype=np.uint8)])
    vf = av.VideoFrame.from_ndarray(rgba, format="rgba")
    with av.open(str(path), mode="w") as out:
        st = out.add_stream("png")
        st.width, st.height = w, h
        st.pix_fmt = "rgba"
        for pkt in st.encode(vf):
            out.mux(pkt)
        for pkt in st.encode():
            out.mux(pkt)


def resize_rgb(arr: np.ndarray, w: int, h: int) -> np.ndarray:
    vf = av.VideoFrame.from_ndarray(arr.astype(np.uint8), format="rgb24")
    return vf.reformat(width=w, height=h, format="rgb24", interpolation="BICUBIC").to_ndarray(format="rgb24")


def resize_rgba(arr: np.ndarray, w: int, h: int) -> np.ndarray:
    vf = av.VideoFrame.from_ndarray(arr.astype(np.uint8), format="rgba")
    return vf.reformat(width=w, height=h, format="rgba", interpolation="LANCZOS").to_ndarray(format="rgba")


def edge_map(gray: np.ndarray) -> np.ndarray:
    gx = ndimage.sobel(gray.astype(np.float32), axis=1)
    gy = ndimage.sobel(gray.astype(np.float32), axis=0)
    e = np.hypot(gx, gy)
    e = np.maximum(0.0, e - float(np.mean(e)) - 0.5 * float(np.std(e)))
    return e / (float(np.linalg.norm(e)) + 1e-6)


def neutral_map_edges(rgb: np.ndarray, sig: float = 0.0) -> np.ndarray:
    """Sobel edges weighted toward neutral gray/white map pixels, suppressing colorful sky/trees/HUD bars."""
    f = rgb.astype(np.float32)
    gray = 0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2]
    chroma = np.max(f, axis=2) - np.min(f, axis=2)
    w = np.exp(-np.maximum(0.0, chroma - 14.0) / 16.0)
    gx = ndimage.sobel(gray, axis=1) * w
    gy = ndimage.sobel(gray, axis=0) * w
    e = np.hypot(gx, gy)
    e = np.maximum(0.0, e - float(np.mean(e)) - 0.5 * float(np.std(e)))
    if sig > 0:
        e = ndimage.gaussian_filter(e, sigma=sig)
    return e / (float(np.linalg.norm(e)) + 1e-6)


def sample_video_frames(
    video_path: Path, sample_fps: float, start_s: float = 0.0, end_s: float | None = None
) -> list[tuple[float, np.ndarray]]:
    frames: list[tuple[float, np.ndarray]] = []
    step = 1.0 / max(0.25, sample_fps)
    next_t = start_s
    with av.open(str(video_path)) as c:
        vs = c.streams.video[0]
        for frame in c.decode(vs):
            t = float(frame.pts * frame.time_base) if frame.pts is not None else 0.0
            if end_s is not None and t > end_s:
                break
            if t + 1e-4 >= next_t:
                frames.append((round(t, 3), frame.to_ndarray(format="rgb24")))
                next_t += step
    return frames


def _fit_observer_on_median(med_roi: np.ndarray, ref_rgb: np.ndarray, w: int, h: int, rw: int, rh: int) -> tuple[float, int, int, int, int]:
    roi_e = edge_map(med_roi.mean(axis=2))
    best = (-1.0, 0, 0, 0, 0)
    for flip in (0, 180):
        ref_rot = ref_rgb if flip == 0 else ref_rgb[::-1, ::-1]
        for sz in range(int(0.14 * w), min(rh - 4, rw - 4, int(0.25 * w)), 8):
            re = edge_map(resize_rgb(ref_rot, sz, sz).mean(axis=2))
            corr = signal.fftconvolve(roi_e, re[::-1, ::-1], mode="valid")
            iy, ix = np.unravel_index(np.argmax(corr), corr.shape)
            sc = float(corr[iy, ix])
            if sc > best[0]:
                best = (sc, int(ix), int(iy), sz, flip)

    _, _, _, bsz, bflip = best
    ref_rot = ref_rgb if bflip == 0 else ref_rgb[::-1, ::-1]
    for sz in range(max(48, bsz - 8), min(rh - 4, rw - 4, bsz + 9), 2):
        re = edge_map(resize_rgb(ref_rot, sz, sz).mean(axis=2))
        corr = signal.fftconvolve(roi_e, re[::-1, ::-1], mode="valid")
        iy, ix = np.unravel_index(np.argmax(corr), corr.shape)
        sc2 = float(corr[iy, ix])
        if sc2 > best[0]:
            best = (sc2, int(ix), int(iy), sz, bflip)
    return best


def calibrate_observer_roi(frames: list[tuple[float, np.ndarray]], map_id: str) -> dict:
    """Calibrates fixed 0/180 deg top-left Observer HUD minimap across full clip & quarters (handles mixed 1P+Obs clips)."""
    with av.open(str(MAPS_DIR / map_id / "minimap.png")) as c:
        ref_rgba = next(c.decode(video=0)).to_ndarray(format="rgba")
    ref_rgb = ref_rgba[..., :3]

    h, w, _ = frames[0][1].shape
    rw, rh = int(0.32 * w), int(0.48 * h)

    # Probe full median + 4 temporal quarters so even a brief 3-4s Observer window inside a 1P clip is found cleanly!
    windows: list[list[tuple[float, np.ndarray]]] = [frames]
    if len(frames) >= 8:
        for q in range(4):
            s = (q * len(frames)) // 4
            e = ((q + 1) * len(frames)) // 4
            if e - s >= 2:
                windows.append(frames[s:e])

    best_overall = (-1.0, 0, 0, 0, 0)
    best_med_roi = None
    for win in windows:
        step_idx = max(1, len(win) // 16)
        med_roi = np.median(
            np.stack([win[i][1][:rh, :rw] for i in range(0, len(win), step_idx)], axis=0), axis=0
        ).astype(np.uint8)
        cand = _fit_observer_on_median(med_roi, ref_rgb, w, h, rw, rh)
        if cand[0] > best_overall[0]:
            best_overall = cand
            best_med_roi = med_roi

    score, u0, v0, size_px, flip = best_overall
    ref_canon = resize_rgb(ref_rgb, CANON, CANON)
    ref_luma = 0.299 * ref_canon[..., 0] + 0.587 * ref_canon[..., 1] + 0.114 * ref_canon[..., 2]
    walk_mask = ref_luma >= 60.0
    med_crop = best_med_roi[v0 : v0 + size_px, u0 : u0 + size_px]
    if flip == 180:
        med_crop = med_crop[::-1, ::-1]
    med_canon = resize_rgb(med_crop, CANON, CANON)
    return {
        "score": round(score, 4),
        "u0": int(u0),
        "v0": int(v0),
        "sizePx": int(size_px),
        "flipDeg": int(flip),
        "frameW": w,
        "frameH": h,
        "refRgb": ref_rgb,
        "refCanon": ref_canon,
        "refEdgesCanon": edge_map(ref_canon.mean(axis=2)),
        "medCanon": med_canon,
        "walkMask": walk_mask,
    }


def warp_frame_to_canon(frame_rgb: np.ndarray, cal: dict) -> np.ndarray:
    u0, v0, sz, flip = cal["u0"], cal["v0"], cal["sizePx"], cal["flipDeg"]
    crop = frame_rgb[v0 : v0 + sz, u0 : u0 + sz]
    if flip == 180:
        crop = crop[::-1, ::-1]
    return resize_rgb(crop, CANON, CANON)


def _make_octant_kernels(r_in: float = 6.5, r_out: float = 10.8, size: int = 23):
    yy, xx = np.ogrid[:size, :size]
    c = (size - 1) / 2.0
    dx, dy = xx - c, yy - c
    rad = np.hypot(dx, dy)
    ang = (np.arctan2(dy, dx) + math.pi) * (4.0 / math.pi)
    octs = []
    for k in range(8):
        m = ((rad >= r_in) & (rad <= r_out) & (np.floor(ang) % 8 == k)).astype(np.float32)
        m /= max(1.0, float(np.sum(m)))
        octs.append(m)
    inner = (rad <= 5.5).astype(np.float32)
    inner /= max(1.0, float(np.sum(inner)))
    return octs, inner


_OCTS, _INNER_K = _make_octant_kernels()


def _closed_ring_score(ring_pix: np.ndarray) -> np.ndarray:
    resps = np.stack([signal.fftconvolve(ring_pix, k[::-1, ::-1], mode="same") for k in _OCTS], axis=0)
    sorted_oct = np.sort(resps, axis=0)
    pair_ok = (
        (np.maximum(resps[0], resps[4]) > 0.10)
        & (np.maximum(resps[1], resps[5]) > 0.10)
        & (np.maximum(resps[2], resps[6]) > 0.10)
        & (np.maximum(resps[3], resps[7]) > 0.10)
    )
    score = 0.65 * sorted_oct[1] + 0.35 * sorted_oct[2]
    return np.where(pair_ok, score, 0.0)


def _make_x_kernels(size: int = 11):
    yy, xx = np.ogrid[:size, :size]
    c = (size - 1) / 2.0
    dx, dy = xx - c, yy - c
    rad = np.hypot(dx, dy)
    in_b = rad <= c * 0.95
    d1 = ((np.abs(dx - dy) <= 1.2) & in_b).astype(np.float32)
    d2 = ((np.abs(dx + dy) <= 1.2) & in_b).astype(np.float32)
    center = (rad <= 1.4).astype(np.float32)
    pockets = ((rad >= 2.0) & (rad <= c * 0.90) & ((np.abs(dx) <= 1.2) | (np.abs(dy) <= 1.2))).astype(np.float32)
    for k in (d1, d2, center, pockets):
        k /= max(1.0, float(np.sum(k)))
    return d1, d2, center, pockets


_XD1, _XD2, _XC, _XP = _make_x_kernels(11)


def detect_death_x_markers(warped: np.ndarray, ref_canon: np.ndarray, walk_valid: np.ndarray, live_blobs: list[dict]) -> list[dict]:
    """Detects compact 11x11 Attacker Red X and Defender Blue X markers inside dynamic map area."""
    r = warped[..., 0].astype(np.float32)
    g = warped[..., 1].astype(np.float32)
    b = warped[..., 2].astype(np.float32)
    diff_ref = np.linalg.norm(warped.astype(np.float32) - ref_canon.astype(np.float32), axis=2)
    dyn = diff_ref > 22.0

    red_mask = (dyn & (r > 135.0) & (r - b > 36.0) & (r - g > 30.0)).astype(np.float32)
    blue_mask = (dyn & (b > 115.0) & (b - r > 35.0) & (g - r > 15.0)).astype(np.float32)

    valid_x = walk_valid.copy()
    for lb in live_blobs:
        ix, iy = lb["px"], lb["py"]
        valid_x[max(0, iy - 9) : min(CANON, iy + 10), max(0, ix - 9) : min(CANON, ix + 10)] = False

    markers: list[dict] = []
    for mask, team in ((red_mask, "attacker"), (blue_mask, "defender")):
        c1 = signal.fftconvolve(mask, _XD1[::-1, ::-1], mode="same")
        c2 = signal.fftconvolve(mask, _XD2[::-1, ::-1], mode="same")
        cc = signal.fftconvolve(mask, _XC[::-1, ::-1], mode="same")
        cp = signal.fftconvolve(mask, _XP[::-1, ::-1], mode="same")
        score = np.minimum(np.minimum(c1, c2), cc) - 0.85 * cp
        score = np.where(valid_x, score, 0.0)
        work = score.copy()
        for _ in range(8):
            iy, ix = np.unravel_index(np.argmax(work), work.shape)
            val = float(work[iy, ix])
            if val < 0.22:
                break
            markers.append({
                "x": round(float(ix) / CANON, 4),
                "y": round(float(iy) / CANON, 4),
                "team": team,
                "score": round(val, 3),
            })
            work[max(0, iy - 8) : min(CANON, iy + 9), max(0, ix - 8) : min(CANON, ix + 9)] = 0.0
    return markers


def detect_living_blobs(warped: np.ndarray, ref_canon: np.ndarray, walk_valid: np.ndarray) -> list[dict]:
    """Detects circular living agent portrait blobs inside walk_valid via 8-octant closed rings."""
    r = warped[..., 0].astype(np.float32)
    g = warped[..., 1].astype(np.float32)
    b = warped[..., 2].astype(np.float32)
    diff_ref = np.linalg.norm(warped.astype(np.float32) - ref_canon.astype(np.float32), axis=2)
    dyn = diff_ref > 24.0

    red_p = (dyn & (r > 130.0) & (r - g > 38.0) & (r - b > 38.0)).astype(np.float32)
    teal_p = (dyn & (g > 125.0) & (b > 115.0) & (g - r > 25.0)).astype(np.float32)
    obs_p = (dyn & (r > 195.0) & (g > 185.0) & (b > 90.0)).astype(np.float32)

    s_red = _closed_ring_score(np.maximum(red_p, 0.78 * obs_p))
    s_teal = _closed_ring_score(np.maximum(teal_p, 0.78 * obs_p))
    raw_red = _closed_ring_score(red_p)
    raw_teal = _closed_ring_score(teal_p)

    luma = 0.299 * r + 0.587 * g + 0.114 * b
    m1 = signal.fftconvolve(luma, _INNER_K[::-1, ::-1], mode="same")
    m2 = signal.fftconvolve(luma * luma, _INNER_K[::-1, ::-1], mode="same")
    istd = np.sqrt(np.maximum(0.0, m2 - m1 * m1))

    ring_any = np.maximum(s_red, s_teal)
    blob_score = ring_any * np.clip((istd - 8.0) / 22.0, 0.0, 1.3)
    blob_score = np.where(walk_valid, blob_score, 0.0)

    blobs: list[dict] = []
    work = blob_score.copy()
    for _ in range(12):
        iy, ix = np.unravel_index(np.argmax(work), work.shape)
        val = float(work[iy, ix])
        if val < 0.12:
            break
        team = "attacker" if raw_red[iy, ix] >= raw_teal[iy, ix] else "defender"
        blobs.append({
            "x": round(float(ix) / CANON, 4),
            "y": round(float(iy) / CANON, 4),
            "px": int(ix),
            "py": int(iy),
            "team": team,
            "ringScore": round(val, 3),
        })
        work[max(0, iy - 10) : min(CANON, iy + 11), max(0, ix - 10) : min(CANON, ix + 11)] = 0.0
    return blobs


def load_agent_templates(agent_keys: list[str], diams: tuple[int, ...] = (16, 18, 20, 22)) -> dict[str, list[tuple[np.ndarray, np.ndarray]]]:
    """Loads agent icons composited over dark minimap slate background (normal + mirror)."""
    templates: dict[str, list[tuple[np.ndarray, np.ndarray]]] = {}
    slate = np.array([30.0, 36.0, 43.0], dtype=np.float32)
    for ag in set(agent_keys):
        p = AGENTS_DIR / f"{ag}.png"
        if not p.exists():
            raise FileNotFoundError(f"Missing cached agent portrait: {p}")
        with av.open(str(p)) as c:
            rgba = next(c.decode(video=0)).to_ndarray(format="rgba")
        scaled: list[tuple[np.ndarray, np.ndarray]] = []
        for d in diams:
            rs = resize_rgba(rgba, d, d)
            yy, xx = np.ogrid[:d, :d]
            rad = (d - 1) / 2.0
            cmask = ((xx - rad) ** 2 + (yy - rad) ** 2) <= (rad * 0.85) ** 2
            alpha = rs[..., 3:4].astype(np.float32) / 255.0
            comp = rs[..., :3].astype(np.float32) * alpha + slate * (1.0 - alpha)
            for variant in (comp, comp[:, ::-1]):
                tpl = np.zeros((d, d, 3), dtype=np.float32)
                for ch in range(3):
                    vals = variant[..., ch][cmask]
                    m = float(np.mean(vals))
                    s = float(np.std(vals)) + 1e-6
                    tpl[..., ch] = np.where(cmask, (variant[..., ch] - m) / s, 0.0)
                scaled.append((tpl, cmask))
        templates[ag] = scaled
    return templates


def zncc_patch_score(warped_shifted: np.ndarray, px: int, py: int, tpl_list: list[tuple[np.ndarray, np.ndarray]]) -> float:
    best = -1.0
    for tpl, cmask in tpl_list:
        d = tpl.shape[0]
        r0 = d // 2
        m = cmask.astype(np.float32)
        n_pix = float(np.sum(m))
        for dy in (-2, 0, 2):
            for dx in (-2, 0, 2):
                cx, cy = px + dx, py + dy
                y0, y1 = cy - r0, cy - r0 + d
                x0, x1 = cx - r0, cx - r0 + d
                if y0 < 0 or x0 < 0 or y1 > CANON or x1 > CANON:
                    continue
                patch = warped_shifted[y0:y1, x0:x1]
                corr_sum = 0.0
                ok = True
                for ch in range(3):
                    c = patch[..., ch][cmask]
                    t = tpl[..., ch][cmask]
                    mu = float(np.mean(c))
                    var = float(np.sum((c - mu) ** 2))
                    if var < 100.0 * n_pix:
                        ok = False
                        break
                    corr_sum += float(np.sum((c - mu) * t)) / (math.sqrt(var * n_pix) + 1e-6)
                if ok:
                    sc = corr_sum / 3.0
                    if sc > best:
                        best = sc
    return best


def cluster_death_markers(frame_logs: list[dict]) -> list[dict]:
    clusters: list[dict] = []
    for fl in frame_logs:
        if not fl["validMinimap"]:
            continue
        t = fl["t"]
        for dx in fl["deathX"]:
            matched = None
            best_d = 0.028
            for cl in clusters:
                if cl["team"] != dx["team"]:
                    continue
                dist = math.hypot(cl["x"] - dx["x"], cl["y"] - dx["y"])
                if dist < best_d:
                    best_d = dist
                    matched = cl
            if matched is None:
                clusters.append({
                    "team": dx["team"],
                    "xs": [dx["x"]],
                    "ys": [dx["y"]],
                    "x": dx["x"],
                    "y": dx["y"],
                    "firstSeen": t,
                    "lastSeen": t,
                    "count": 1,
                })
            else:
                matched["xs"].append(dx["x"])
                matched["ys"].append(dx["y"])
                matched["x"] = round(float(np.median(matched["xs"])), 4)
                matched["y"] = round(float(np.median(matched["ys"])), 4)
                matched["lastSeen"] = t
                matched["count"] += 1
    last_valid_t = max((f["t"] for f in frame_logs if f["validMinimap"]), default=0.0)
    out = [
        {k: cl[k] for k in ("team", "x", "y", "firstSeen", "lastSeen", "count")}
        for cl in clusters
        if cl["count"] >= 2 or cl["lastSeen"] >= last_valid_t - 0.5
    ]
    out.sort(key=lambda item: item["firstSeen"])
    return out


def link_blobs_to_tracklets(frame_logs: list[dict], actors_meta: list[dict]) -> tuple[list[dict], dict[str, dict]]:
    valid_frames = [f for f in frame_logs if f["validMinimap"]]
    tracklets: list[dict] = []
    active_ids: list[int] = []

    for f in valid_frames:
        t = f["t"]
        blobs = f["blobs"]
        unmatched_blobs = list(range(len(blobs)))
        new_active: list[int] = []

        for tid in list(active_ids):
            tr = tracklets[tid]
            dt = max(0.25, t - tr["lastT"])
            max_d = min(0.18, 0.11 * dt + 0.03)
            lx, ly = tr["pts"][-1]["x"], tr["pts"][-1]["y"]
            best_bi, best_dist = None, max_d
            for bi in unmatched_blobs:
                b = blobs[bi]
                if b["team"] != tr["team"]:
                    continue
                d = math.hypot(b["x"] - lx, b["y"] - ly)
                if d < best_dist:
                    best_dist = d
                    best_bi = bi
            if best_bi is not None:
                b = blobs[best_bi]
                unmatched_blobs.remove(best_bi)
                tr["pts"].append({"t": t, "x": b["x"], "y": b["y"], "scores": b["agentScores"]})
                tr["lastT"] = t
                new_active.append(tid)
            elif t - tr["lastT"] <= 2.2:
                new_active.append(tid)

        for bi in unmatched_blobs:
            b = blobs[bi]
            tid = len(tracklets)
            tracklets.append({
                "id": tid,
                "team": b["team"],
                "lastT": t,
                "pts": [{"t": t, "x": b["x"], "y": b["y"], "scores": b["agentScores"]}],
            })
            new_active.append(tid)
        active_ids = new_active

    assigned_tracklets: dict[str, dict] = {}
    for team in ("attacker", "defender"):
        team_actors = [a for a in actors_meta if a["team"] == team]
        team_trs = sorted(
            [tr for tr in tracklets if tr["team"] == team and len(tr["pts"]) >= 2],
            key=lambda item: len(item["pts"]),
            reverse=True,
        )[:8]
        if not team_actors or not team_trs:
            continue
        cost = np.full((len(team_trs), len(team_actors)), 0.0, dtype=np.float32)
        for ri, tr in enumerate(team_trs):
            for ci, act in enumerate(team_actors):
                mean_sc = float(np.mean([p["scores"].get(act["agent"], 0.0) for p in tr["pts"]]))
                cost[ri, ci] = -mean_sc
        row_ind, col_ind = optimize.linear_sum_assignment(cost)
        for ri, ci in zip(row_ind, col_ind):
            tr = team_trs[ri]
            act = team_actors[ci]
            mean_sc = round(float(-cost[ri, ci]), 3)
            if mean_sc >= 0.18:
                tr["assignedActor"] = act["actor"]
                assigned_tracklets[act["actor"]] = {
                    "actor": act["actor"],
                    "player": act["player"],
                    "agent": act["agent"],
                    "team": team,
                    "meanZncc": mean_sc,
                    "waypoints": [{"t": p["t"], "x": p["x"], "y": p["y"]} for p in tr["pts"]],
                }
    return tracklets, assigned_tracklets


def draw_dot(img: np.ndarray, x_norm: float, y_norm: float, color: tuple[int, int, int], r: int = 4) -> None:
    h, w, _ = img.shape
    cx, cy = int(round(x_norm * w)), int(round(y_norm * h))
    y0, y1 = max(0, cy - r), min(h, cy + r + 1)
    x0, x1 = max(0, cx - r), min(w, cx + r + 1)
    for yy in range(y0, y1):
        for xx in range(x0, x1):
            if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                img[yy, xx] = color


def draw_cross(img: np.ndarray, x_norm: float, y_norm: float, color: tuple[int, int, int], r: int = 7) -> None:
    h, w, _ = img.shape
    cx, cy = int(round(x_norm * w)), int(round(y_norm * h))
    for d in range(-r, r + 1):
        for dx, dy in [(d, d), (d, -d)]:
            for ox, oy in [(0, 0), (1, 0), (0, 1)]:
                px, py = cx + dx + ox, cy + dy + oy
                if 0 <= px < w and 0 <= py < h:
                    img[py, px] = color


def pin_deaths_to_round(
    round_path: Path, assigned_tracks: dict[str, dict], deaths: list[dict], clip_offset: float
) -> dict:
    """Pins CV-verified Death X coordinates onto kill events and victim keys."""
    rd = json.loads(round_path.read_text(encoding="utf-8"))
    team_by_actor = {tr["actor"]: tr["team"] for tr in rd["tracks"]}
    pinned_count = 0
    used_indices: set[int] = set()

    for ev in rd.get("events", []):
        if ev.get("kind") != "kill" or not ev.get("victim"):
            continue
        victim = ev["victim"]
        v_team = team_by_actor.get(victim)
        if not v_team:
            continue
        ev_clip_t = float(ev["t"]) + clip_offset
        best_idx, best_cost = None, 1e9
        for idx, dx in enumerate(deaths):
            if dx["team"] != v_team:
                continue
            sp_dist = math.hypot(dx["x"] - float(ev["x"]), dx["y"] - float(ev["y"]))
            dt = abs(dx["firstSeen"] - ev_clip_t)
            reuse_pen = 0.08 if idx in used_indices else 0.0
            if sp_dist < 0.14 or (dt < 3.0 and sp_dist < 0.28):
                cost = sp_dist + 0.015 * dt + reuse_pen
                if cost < best_cost:
                    best_cost = cost
                    best_idx = idx
        if best_idx is not None:
            used_indices.add(best_idx)
            best_dx = deaths[best_idx]
            ev["x"] = best_dx["x"]
            ev["y"] = best_dx["y"]
            for tr in rd["tracks"]:
                if tr["actor"] == victim and "keys" in tr:
                    tr["keys"] = [kp for kp in tr["keys"] if abs(float(kp["t"]) - float(ev["t"])) > 0.05]
                    tr["keys"].append({"t": float(ev["t"]), "x": best_dx["x"], "y": best_dx["y"], "level": "ground"})
                    tr["keys"].sort(key=lambda kp: float(kp["t"]))
                    break
            pinned_count += 1

    round_path.write_text(json.dumps(rd, indent=2) + "\n", encoding="utf-8")
    return {"roundPath": str(round_path), "pinnedKills": pinned_count}


def main() -> None:
    ap = argparse.ArgumentParser(description="Static Fixed-Minimap CV Tracker (no rotating minimaps)")
    ap.add_argument("--video", required=True, help="Round video clip (.mp4/.mkv)")
    ap.add_argument("--map", required=True, help="Map ID (e.g. ascent, breeze, split)")
    ap.add_argument("--attackers", default="", help="Comma-separated attacker agent keys")
    ap.add_argument("--defenders", default="", help="Comma-separated defender agent keys")
    ap.add_argument("--round", default="", help="Optional existing round.json to load roster from")
    ap.add_argument("--fps", type=float, default=1.0, help="Frame sampling rate (default 1.0 fps)")
    ap.add_argument("--start", type=float, default=0.0, help="Start timestamp inside clip (s)")
    ap.add_argument("--end", type=float, default=None, help="End timestamp inside clip (s)")
    ap.add_argument("--write-round", action="store_true", help="Pin detected Death X into --round JSON")
    ap.add_argument("--clip-offset", type=float, default=0.0, help="clip_t = round_t + clip_offset when pinning to --round")
    ap.add_argument("--out", default="scratch/cv_track", help="Output directory for JSON & visual verification PNGs")
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    atk_agents = [x.strip() for x in args.attackers.split(",") if x.strip()]
    def_agents = [x.strip() for x in args.defenders.split(",") if x.strip()]
    roster_tracks: list[dict] = []
    if args.round:
        rd = json.loads(Path(args.round).read_text(encoding="utf-8"))
        for tr in rd["tracks"]:
            roster_tracks.append(tr)
            if tr["team"] == "attacker" and not args.attackers:
                atk_agents.append(tr["agent"])
            elif tr["team"] == "defender" and not args.defenders:
                def_agents.append(tr["agent"])

    if not atk_agents and not def_agents:
        raise ValueError("Provide --attackers/--defenders or --round JSON.")

    frames = sample_video_frames(Path(args.video), args.fps, args.start, args.end)
    if len(frames) < 2:
        raise RuntimeError("Fewer than 2 frames sampled from video.")

    cal_obs = calibrate_observer_roi(frames, args.map)
    print(f"Static minimap calibration: top_left=({cal_obs['u0']}, {cal_obs['v0']}) size={cal_obs['sizePx']}px flip={cal_obs['flipDeg']}deg score={cal_obs['score']:.4f}")
    obs_active = cal_obs["score"] >= 0.24
    obs_thr = max(0.24, cal_obs["score"] * 0.44)

    ref_edges = cal_obs["refEdgesCanon"]
    obs_frames_map: dict[float, tuple[np.ndarray, float]] = {}
    skipped_count = 0
    for t, rgb in frames:
        if obs_active:
            warped = warp_frame_to_canon(rgb, cal_obs)
            e_sc = float(np.sum(edge_map(warped.mean(axis=2)) * ref_edges))
            if e_sc >= obs_thr:
                obs_frames_map[t] = (warped, e_sc)
                continue
        skipped_count += 1

    if not obs_active or len(obs_frames_map) < 2:
        print(
            f"ERROR: Static/fixed minimap required (observer score={cal_obs['score']:.4f}, "
            f"matched={len(obs_frames_map)}/{len(frames)} frames). Rotating minimaps are NOT supported. "
            "Please provide a clip with a static/fixed-orientation minimap.",
            file=sys.stderr,
        )
        sys.exit(2)

    align_vis = (cal_obs["medCanon"].astype(np.float32) * 0.65 + cal_obs["refCanon"].astype(np.float32) * 0.35).astype(np.uint8)
    save_png_rgb(out_dir / "verify_align.png", align_vis)
    if skipped_count > 0:
        print(f"Note: Skipped {skipped_count}/{len(frames)} frames without a static minimap (rotating minimaps are ignored).")

    all_agents = sorted(set(atk_agents + def_agents))
    templates = load_agent_templates(all_agents, diams=(16, 18, 20, 22))
    actors_meta = (
        [{"actor": tr["actor"], "player": tr["player"], "agent": tr["agent"], "team": tr["team"]} for tr in roster_tracks]
        if roster_tracks
        else [{"actor": f"a{i+1}", "player": ag, "agent": ag, "team": "attacker"} for i, ag in enumerate(atk_agents)]
        + [{"actor": f"d{i+1}", "player": ag, "agent": ag, "team": "defender"} for i, ag in enumerate(def_agents)]
    )

    walk_valid = cal_obs["walkMask"]
    frame_logs: list[dict] = []

    for t, _ in frames:
        if t not in obs_frames_map:
            frame_logs.append({"t": t, "mode": "none", "validMinimap": False, "edgeScore": 0.0, "blobs": [], "deathX": []})
            continue
        warped, e_sc = obs_frames_map[t]
        blobs = detect_living_blobs(warped, cal_obs["refCanon"], walk_valid)
        warped_shifted = warped.astype(np.float32) - 128.0
        kept_blobs: list[dict] = []
        for b in blobs:
            team_agents = atk_agents if b["team"] == "attacker" else def_agents
            b["agentScores"] = {
                ag: round(zncc_patch_score(warped_shifted, b["px"], b["py"], templates[ag]), 3)
                for ag in set(team_agents)
            }
            best_ag = max(b["agentScores"], key=lambda k: b["agentScores"][k]) if b["agentScores"] else ""
            b["topAgent"] = best_ag
            b["topConf"] = b["agentScores"].get(best_ag, 0.0)
            if b["topConf"] >= 0.22:
                kept_blobs.append(b)
        deaths = detect_death_x_markers(warped, cal_obs["refCanon"], walk_valid, kept_blobs)
        frame_logs.append(
            {
                "t": t,
                "mode": "observer",
                "validMinimap": True,
                "edgeScore": round(e_sc, 4),
                "blobs": kept_blobs,
                "deathX": deaths,
            }
        )

    death_clusters = cluster_death_markers(frame_logs)
    _, assigned_tracks = link_blobs_to_tracklets(frame_logs, actors_meta)

    vis = cal_obs["refCanon"].copy()
    for tr in assigned_tracks.values():
        col = (239, 83, 80) if tr["team"] == "attacker" else (61, 217, 182)
        for wp in tr["waypoints"]:
            draw_dot(vis, wp["x"], wp["y"], col, r=4)
    for dx in death_clusters:
        x_col = (255, 220, 40) if dx["team"] == "attacker" else (110, 215, 255)
        draw_cross(vis, dx["x"], dx["y"], x_col, r=7)
    save_png_rgb(out_dir / "verify_detections.png", vis)

    pin_res = None
    if args.write_round and args.round:
        pin_res = pin_deaths_to_round(Path(args.round), assigned_tracks, death_clusters, args.clip_offset)

    n_obs = sum(1 for f in frame_logs if f["mode"] == "observer")
    n_skip = len(frame_logs) - n_obs
    report = {
        "video": str(args.video),
        "mapId": args.map,
        "modeCounts": {"observer": n_obs, "skipped": n_skip},
        "observerCalibration": {k: cal_obs[k] for k in ("score", "u0", "v0", "sizePx", "flipDeg", "frameW", "frameH")},
        "actors": actors_meta,
        "deathClusters": death_clusters,
        "assignedTracks": assigned_tracks,
        "roundPin": pin_res,
        "frames": frame_logs,
    }
    out_json = out_dir / "tracks_detected.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Processed {len(frame_logs)} frames ({n_obs} static minimap, {n_skip} non-static skipped) -> {out_json}")
    print(f"Detected {len(death_clusters)} Death X clusters, {len(assigned_tracks)} agent tracklets")
    if pin_res:
        print(f"Pinned {pin_res['pinnedKills']} kill coordinates into {pin_res['roundPath']}")
    print(f"Visual checks saved in {out_dir}")


if __name__ == "__main__":
    main()
