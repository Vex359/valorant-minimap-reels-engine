"""
Hybrid Computer-Vision Minimap Tracker (`tools/track-from-minimap.py`):
Supports BOTH broadcast minimap modes seamlessly inside the same clip:
  1. Fixed Observer HUD (`observer`): Multi-scale 0/180 deg FFT edge calibration, tracks all
     10 living agents + all Attacker Red X / Defender Blue X death markers.
  2. Rotating 1P Player Radar (`1p_radar`): Auto-detects the static POV triangle anchor & zoom
     scale, solves continuous 360-deg camera rotation per frame via chroma-filtered clipped-aperture
     cosine FFT correlation, extracts exact POV player (x, y, headingDeg) + visible teammates,
     spotted enemies, and Death X markers.

Outputs:
  1. <out_dir>/tracks_detected.json   (observer + 1p_radar frame logs, povTrack, deathClusters, assignedTracks)
  2. <out_dir>/verify_align.png       (observer median overlay, if observer frames exist)
  3. <out_dir>/verify_1p_align.png    (up to 4 sample 1P radar rotation lock overlays, if 1P frames exist)
  4. <out_dir>/verify_detections.png  (canonical map showing tracked paths, 1P POV trail, and Death X markers)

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


def warp_1p_to_canon(
    frame_rgb: np.ndarray, sz: int, ang: int, mcx: float, mcy: float,
    hud_cx: float | None = None, hud_cy: float | None = None, hud_r: float | None = None
) -> tuple[np.ndarray, np.ndarray]:
    """Inverse-warps a 1P rotating HUD frame to canonical 512x512; valid mask restricts strictly inside HUD radar circle."""
    a_rad = math.radians(ang)
    yy, xx = np.mgrid[0:CANON, 0:CANON]
    dxc = (xx - (CANON - 1) / 2.0) * (sz / float(CANON))
    dyc = (yy - (CANON - 1) / 2.0) * (sz / float(CANON))
    hx = np.round(mcx + dxc * math.cos(a_rad) + dyc * math.sin(a_rad)).astype(np.int32)
    hy = np.round(mcy - dxc * math.sin(a_rad) + dyc * math.cos(a_rad)).astype(np.int32)
    h, w, _ = frame_rgb.shape
    valid = (hx >= 0) & (hx < w) & (hy >= 0) & (hy < h)
    if hud_cx is not None and hud_cy is not None and hud_r is not None:
        in_ap = ((hx - hud_cx) ** 2 + (hy - hud_cy) ** 2 <= (hud_r - 22.0) ** 2) & (hy >= int(0.05 * h))
        valid &= in_ap
    warped = np.zeros((CANON, CANON, 3), dtype=np.uint8)
    warped[valid] = frame_rgb[hy[valid], hx[valid]]
    return warped, valid


def _detect_1p_pov_anchor(non_obs_frames: list[tuple[float, np.ndarray]]) -> tuple[float, float, float]:
    """Finds static white/yellow POV player reticle center (cx, cy) & aperture radius across 1P frames."""
    h, w, _ = non_obs_frames[0][1].shape
    rw, rh = min(w, int(0.265 * w)), min(h, int(0.43 * h))  # e.g. 508x464 @ 1080p
    step = max(1, len(non_obs_frames) // 12)
    med = np.median(np.stack([non_obs_frames[i][1][:rh, :rw] for i in range(0, len(non_obs_frames), step)], axis=0), axis=0)
    r, g, b = med[..., 0].astype(np.float32), med[..., 1].astype(np.float32), med[..., 2].astype(np.float32)
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    chroma = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    pov_pix = (((luma > 165.0) & (chroma > 25.0)) | (luma > 215.0)).astype(np.float32)
    pov_pix[: int(0.16 * rh), :] = 0.0
    pov_pix[int(0.80 * rh) :, :] = 0.0
    pov_pix[:, : int(0.16 * rw)] = 0.0
    pov_pix[:, int(0.82 * rw) :] = 0.0
    blob = ndimage.gaussian_filter(pov_pix, sigma=4.0)
    iy, ix = np.unravel_index(np.argmax(blob), blob.shape)
    if float(blob[iy, ix]) < 0.08:
        return (rw * 0.48, rh * 0.44, min(rw, rh) * 0.45)
    return (float(ix), float(iy), min(rw, rh) * 0.465)


def _build_1p_rot_bank(ref_rgb: np.ndarray, sz: int, angles: list[int], sig: float, half_res: bool) -> list[tuple]:
    work_sz = sz // 2 if half_res else sz
    m_rgb = resize_rgb(ref_rgb, work_sz, work_sz)
    m_e = neutral_map_edges(m_rgb, sig=sig)
    m_mask = ndimage.binary_dilation((m_rgb.mean(axis=2) > 45.0), iterations=2).astype(np.float32)
    bank = []
    for ang in angles:
        rot_e = ndimage.rotate(m_e, ang, reshape=True, order=1, mode="constant", cval=0.0)
        rot_m = ndimage.rotate(m_mask, ang, reshape=True, order=0, mode="constant", cval=0.0)
        ys, xs = np.where(rot_m > 0.5)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        re_p = rot_e[y0:y1, x0:x1]
        rm_p = rot_m[y0:y1, x0:x1]
        re2_p = re_p * re_p
        tot_tpl = float(np.sum(re2_p)) + 1e-6
        rcy, rcx = rot_e.shape[0] / 2.0, rot_e.shape[1] / 2.0
        bcy, bcx = (y0 + y1) / 2.0, (x0 + x1) / 2.0
        bank.append((ang, re_p[::-1, ::-1], rm_p[::-1, ::-1], re2_p[::-1, ::-1], tot_tpl, rcx - bcx, rcy - bcy))
    return bank


def _match_1p_bank(
    re_vis: np.ndarray, re2_vis: np.ndarray, hud_mask: np.ndarray, bank: list[tuple],
    sz_full: int, hud_cx: float, hud_cy: float, walk_512: np.ndarray, mult: float,
    anchor_xy: tuple[float, float] | None = None, max_jump: float = 0.28
) -> tuple[float, int, float, float, float, float]:
    best = (-1.0, 0, 0.0, 0.0, 0.0, 0.0)
    for ang, re_rev, rm_rev, re2_rev, tot_tpl, offx, offy in bank:
        num = signal.fftconvolve(re_vis, re_rev, mode="same")
        den_roi = np.maximum(1e-5, signal.fftconvolve(re2_vis, rm_rev, mode="same"))
        den_tpl = np.maximum(1e-5, signal.fftconvolve(hud_mask, re2_rev, mode="same"))
        ncc = np.where(den_tpl >= 0.45 * tot_tpl, num / np.sqrt(den_roi * den_tpl), -1.0)
        a_rad = math.radians(ang)
        for _ in range(4):
            iy, ix = np.unravel_index(np.argmax(ncc), ncc.shape)
            sc = float(ncc[iy, ix])
            if sc <= best[0]:
                break
            mcx = (ix + offx) * mult
            mcy = (iy + offy) * mult
            dxh, dyh = hud_cx - mcx, hud_cy - mcy
            px = 0.5 + (dxh * math.cos(a_rad) - dyh * math.sin(a_rad)) / sz_full
            py = 0.5 + (dxh * math.sin(a_rad) + dyh * math.cos(a_rad)) / sz_full
            ipx, ipy = int(px * CANON), int(py * CANON)
            in_walk = 0 <= ipx < CANON and 0 <= ipy < CANON and walk_512[ipy, ipx]
            in_jump = (anchor_xy is None) or (math.hypot(px - anchor_xy[0], py - anchor_xy[1]) <= max_jump)
            if in_walk and in_jump:
                best = (sc, ang, mcx, mcy, px, py)
                break
            ncc[max(0, iy - 5) : iy + 6, max(0, ix - 5) : ix + 6] = -1.0
    return best


def calibrate_and_align_1p_frames(
    non_obs_frames: list[tuple[float, np.ndarray]], cal_obs: dict
) -> tuple[dict, dict[float, dict]]:
    """Auto-calibrates clip's 1P POV anchor & zoom scale, then tracks 360 deg camera rotation continuously."""
    if len(non_obs_frames) < 2:
        return {}, {}

    ref_rgb = cal_obs["refRgb"]
    walk_512 = ndimage.binary_dilation(cal_obs["walkMask"], iterations=3)
    h, w, _ = non_obs_frames[0][1].shape
    rw, rh = min(w, int(0.265 * w)), min(h, int(0.43 * h))

    hud_cx, hud_cy, hud_r = _detect_1p_pov_anchor(non_obs_frames)

    yyh, xxh = np.ogrid[: rh // 2, : rw // 2]
    hud_h = (((xxh - hud_cx / 2.0) ** 2 + (yyh - hud_cy / 2.0) ** 2 <= (hud_r / 2.0) ** 2) & (yyh >= int(0.03 * rh / 2))).astype(np.float32)
    yy1, xx1 = np.ogrid[:rh, :rw]
    hud_1 = (((xx1 - hud_cx) ** 2 + (yy1 - hud_cy) ** 2 <= hud_r ** 2) & (yy1 >= int(0.03 * rh))).astype(np.float32)

    # Probe up to 5 evenly spaced 1P frames to lock consensus clip zoom scale `sz_1p`
    probe_idxs = sorted(set(int(round(k * (len(non_obs_frames) - 1) / min(4, len(non_obs_frames) - 1))) for k in range(min(5, len(non_obs_frames)))))
    sz_candidates = list(range(int(0.145 * w), min(int(0.22 * w), min(rw, rh) - 8), 14))
    coarse_angles = list(range(0, 360, 5))

    scale_votes: list[tuple[float, int, float, float]] = []
    for pidx in probe_idxs:
        _, fr = non_obs_frames[pidx]
        roi_h = fr[:rh:2, :rw:2]
        re_h = neutral_map_edges(roi_h, sig=0.9) * hud_h
        re2_h = re_h * re_h
        b_probe = (-1.0, sz_candidates[len(sz_candidates) // 2], 0.5, 0.5)
        for sz in sz_candidates:
            bank_s = _build_1p_rot_bank(ref_rgb, sz, coarse_angles, sig=0.9, half_res=True)
            res = _match_1p_bank(re_h, re2_h, hud_h, bank_s, sz, hud_cx, hud_cy, walk_512, 2.0)
            if res[0] > b_probe[0]:
                b_probe = (res[0], sz, res[4], res[5])
        if b_probe[0] >= 0.28:
            scale_votes.append(b_probe)

    if not scale_votes:
        return {}, {}

    scale_votes.sort(key=lambda x: x[1])
    sz_1p = int(np.median([sv[1] for sv in scale_votes]))
    # Refine +-12px using best scoring probe frame
    best_pidx = probe_idxs[0]
    best_psc = -1.0
    for pidx in probe_idxs:
        fr_p = non_obs_frames[pidx][1]
        re_h = neutral_map_edges(fr_p[:rh:2, :rw:2], sig=0.9) * hud_h
        rc = _match_1p_bank(re_h, re_h * re_h, hud_h, _build_1p_rot_bank(ref_rgb, sz_1p, coarse_angles, 0.9, True), sz_1p, hud_cx, hud_cy, walk_512, 2.0)
        if rc[0] > best_psc:
            best_psc = rc[0]
            best_pidx = pidx
    fr_top = non_obs_frames[best_pidx][1]
    re_h_top = neutral_map_edges(fr_top[:rh:2, :rw:2], sig=0.9) * hud_h
    rc_top = _match_1p_bank(re_h_top, re_h_top * re_h_top, hud_h, _build_1p_rot_bank(ref_rgb, sz_1p, coarse_angles, 0.9, True), sz_1p, hud_cx, hud_cy, walk_512, 2.0)
    best_fine_sz = (-1.0, sz_1p)
    re_p1 = neutral_map_edges(fr_top[:rh, :rw], sig=0.6) * hud_1
    re2_p1 = re_p1 * re_p1
    for sz_t in range(max(180, sz_1p - 12), sz_1p + 13, 4):
        ang_win = [((rc_top[1] + d) % 360) for d in range(-4, 5)]
        res_f = _match_1p_bank(re_p1, re2_p1, hud_1, _build_1p_rot_bank(ref_rgb, sz_t, ang_win, 0.6, False), sz_t, hud_cx, hud_cy, walk_512, 1.0)
        if res_f[0] > best_fine_sz[0]:
            best_fine_sz = (res_f[0], sz_t)
    sz_1p = best_fine_sz[1]

    coarse_bank = _build_1p_rot_bank(ref_rgb, sz_1p, coarse_angles, sig=0.9, half_res=True)
    fine_cache: dict[int, tuple] = {}

    def get_fine_bank(ang_list: list[int]) -> list[tuple]:
        missing = [a for a in ang_list if a not in fine_cache]
        if missing:
            for item in _build_1p_rot_bank(ref_rgb, sz_1p, missing, sig=0.6, half_res=False):
                fine_cache[item[0]] = item
        return [fine_cache[a] for a in ang_list]

    cal1p = {"sz1p": int(sz_1p), "hudCx": round(hud_cx, 1), "hudCy": round(hud_cy, 1), "hudR": round(hud_r, 1)}

    # Unconstrained coarse pass to find strongest spatial seed cluster (top frames >= 0.43 agree on round site)
    raw_cands: list[tuple[int, float, np.ndarray, tuple]] = []
    for idx, (t, fr) in enumerate(non_obs_frames):
        roi_h = fr[:rh:2, :rw:2]
        re_h = neutral_map_edges(roi_h, sig=0.9) * hud_h
        rc = _match_1p_bank(re_h, re_h * re_h, hud_h, coarse_bank, sz_1p, hud_cx, hud_cy, walk_512, 2.0)
        raw_cands.append((idx, t, fr, rc))

    good_seeds = [c for c in raw_cands if c[3][0] >= 0.44] or sorted(raw_cands, key=lambda c: c[3][0], reverse=True)[:3]
    # Pick medoid seed (frame whose POV matches largest cluster within 0.25 norm)
    best_seed = max(
        good_seeds,
        key=lambda c: sum(1 for o in good_seeds if math.hypot(o[3][4] - c[3][4], o[3][5] - c[3][5]) < 0.25) + c[3][0],
    )
    seed_idx = best_seed[0]
    aligned_by_t: dict[float, dict] = {}

    def align_index(idx: int, prev_xy: tuple[float, float, float] | None, prev_ang: int | None) -> tuple[tuple[float, float, float] | None, int | None]:
        t, fr = non_obs_frames[idx]
        max_j = min(0.28, 0.22 * abs(t - prev_xy[0]) + 0.09) if prev_xy is not None else 0.40
        anc = (prev_xy[1], prev_xy[2]) if prev_xy is not None else None

        re_h = neutral_map_edges(fr[:rh:2, :rw:2], sig=0.9) * hud_h
        re2_h = re_h * re_h
        res_c = (-1.0, 0, 0.0, 0.0, 0.0, 0.0)
        if prev_ang is not None:
            near_bank = [b for b in coarse_bank if min(abs(b[0] - prev_ang), 360 - abs(b[0] - prev_ang)) <= 50]
            res_c = _match_1p_bank(re_h, re2_h, hud_h, near_bank, sz_1p, hud_cx, hud_cy, walk_512, 2.0, anc, max_j)
        if res_c[0] < 0.36:
            res_c = _match_1p_bank(re_h, re2_h, hud_h, coarse_bank, sz_1p, hud_cx, hud_cy, walk_512, 2.0, anc, max_j)
        if res_c[0] < 0.33:
            return prev_xy, None

        re_1 = neutral_map_edges(fr[:rh, :rw], sig=0.6) * hud_1
        re2_1 = re_1 * re_1
        ang_win = [((res_c[1] + da) % 360) for da in range(-4, 5)]
        res_f = _match_1p_bank(re_1, re2_1, hud_1, get_fine_bank(ang_win), sz_1p, hud_cx, hud_cy, walk_512, 1.0, anc, max_j)
        sc, ang, mcx, mcy, px, py = res_f if res_f[0] >= 0.20 else res_c
        aligned_by_t[t] = {
            "score": round(res_c[0], 4),
            "ang": int(ang),
            "mcx": round(mcx, 2),
            "mcy": round(mcy, 2),
            "povX": round(px, 4),
            "povY": round(py, 4),
            "headingDeg": round((-90.0 + ang) % 360.0, 1),
        }
        return (t, px, py), ang

    # Bidirectional continuous propagation from verified spatial medoid `seed_idx`!
    seed_xy, seed_ang = align_index(seed_idx, (best_seed[1], best_seed[3][4], best_seed[3][5]), best_seed[3][1])
    px_f, pa_f = seed_xy, seed_ang
    for idx in range(seed_idx + 1, len(non_obs_frames)):
        px_f, pa_f = align_index(idx, px_f, pa_f)
    px_b, pa_b = seed_xy, seed_ang
    for idx in range(seed_idx - 1, -1, -1):
        px_b, pa_b = align_index(idx, px_b, pa_b)

    return cal1p, aligned_by_t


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
    round_path: Path, assigned_tracks: dict[str, dict], deaths: list[dict], pov_track: list[dict],
    clip_offset: float, pov_actor: str = ""
) -> dict:
    """Pins CV-verified Death X coordinates onto kill events and victim keys (and optional 1P POV waypoints)."""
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

    pov_pinned = 0
    if pov_actor and pov_track:
        for tr in rd["tracks"]:
            if tr["actor"] == pov_actor and "keys" in tr:
                for p in pov_track:
                    rt = round(float(p["t"]) - clip_offset, 2)
                    if rt < 0.0:
                        continue
                    tr["keys"] = [kp for kp in tr["keys"] if abs(float(kp["t"]) - rt) > 0.35]
                    tr["keys"].append({"t": rt, "x": p["x"], "y": p["y"], "heading": p["headingDeg"], "level": "ground"})
                    pov_pinned += 1
                tr["keys"].sort(key=lambda kp: float(kp["t"]))
                break

    round_path.write_text(json.dumps(rd, indent=2) + "\n", encoding="utf-8")
    return {"roundPath": str(round_path), "pinnedKills": pinned_count, "pinnedPovKeys": pov_pinned}


def main() -> None:
    ap = argparse.ArgumentParser(description="Hybrid Observer + 360-deg 1P Rotating Minimap Tracker")
    ap.add_argument("--video", required=True, help="Round video clip (.mp4/.mkv)")
    ap.add_argument("--map", required=True, help="Map ID (e.g. ascent, breeze, split)")
    ap.add_argument("--attackers", default="", help="Comma-separated attacker agent keys")
    ap.add_argument("--defenders", default="", help="Comma-separated defender agent keys")
    ap.add_argument("--round", default="", help="Optional existing round.json to load roster from")
    ap.add_argument("--fps", type=float, default=1.0, help="Frame sampling rate (default 1.0 fps)")
    ap.add_argument("--start", type=float, default=0.0, help="Start timestamp inside clip (s)")
    ap.add_argument("--end", type=float, default=None, help="End timestamp inside clip (s)")
    ap.add_argument("--no-1p", action="store_true", help="Disable 360-deg 1P rotating radar fallback")
    ap.add_argument("--write-round", action="store_true", help="Pin detected Death X (and --pov-actor if set) into --round JSON")
    ap.add_argument("--pov-actor", default="", help="Optional featured actor id (e.g. a1) to also pin 1P POV trajectory when --write-round")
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

    # Pass 1: Fixed Observer HUD check
    cal_obs = calibrate_observer_roi(frames, args.map)
    print(f"Observer calibration: top_left=({cal_obs['u0']}, {cal_obs['v0']}) size={cal_obs['sizePx']}px flip={cal_obs['flipDeg']}deg score={cal_obs['score']:.4f}")
    obs_active = cal_obs["score"] >= 0.24
    obs_thr = max(0.24, cal_obs["score"] * 0.44)

    ref_edges = cal_obs["refEdgesCanon"]
    obs_frames_map: dict[float, tuple[np.ndarray, float]] = {}
    non_obs_frames: list[tuple[float, np.ndarray]] = []
    for t, rgb in frames:
        if obs_active:
            warped = warp_frame_to_canon(rgb, cal_obs)
            e_sc = float(np.sum(edge_map(warped.mean(axis=2)) * ref_edges))
            if e_sc >= obs_thr:
                obs_frames_map[t] = (warped, e_sc)
                continue
        non_obs_frames.append((t, rgb))

    if obs_frames_map:
        align_vis = (cal_obs["medCanon"].astype(np.float32) * 0.65 + cal_obs["refCanon"].astype(np.float32) * 0.35).astype(np.uint8)
        save_png_rgb(out_dir / "verify_align.png", align_vis)

    # Pass 2: 360-deg Rotating 1P Radar calibration on remaining frames
    cal1p: dict = {}
    aligned_1p: dict[float, dict] = {}
    if not args.no_1p and len(non_obs_frames) >= 2:
        cal1p, aligned_1p = calibrate_and_align_1p_frames(non_obs_frames, cal_obs)
        if aligned_1p:
            print(f"1P Rotating Radar calibration: sz={cal1p['sz1p']}px anchor=({cal1p['hudCx']}, {cal1p['hudCy']}) matched {len(aligned_1p)}/{len(non_obs_frames)} non-observer frames")
            # Save verify_1p_align.png collage (up to 4 sample frames)
            sample_1p_items = sorted(aligned_1p.items())
            pick_idxs = sorted(set(int(round(i * (len(sample_1p_items) - 1) / min(3, len(sample_1p_items) - 1))) for i in range(min(4, len(sample_1p_items)))))
            strip = np.zeros((CANON, CANON * len(pick_idxs), 3), dtype=np.uint8)
            fr_by_t = {ft: fr for ft, fr in non_obs_frames}
            for col_i, s_idx in enumerate(pick_idxs):
                t_1p, meta_1p = sample_1p_items[s_idx]
                w_1p, _ = warp_1p_to_canon(fr_by_t[t_1p], cal1p["sz1p"], meta_1p["ang"], meta_1p["mcx"], meta_1p["mcy"], cal1p["hudCx"], cal1p["hudCy"], cal1p["hudR"])
                blend = (w_1p.astype(np.float32) * 0.65 + cal_obs["refCanon"].astype(np.float32) * 0.35).astype(np.uint8)
                draw_cross(blend, meta_1p["povX"], meta_1p["povY"], (255, 220, 40), r=10)
                strip[:, col_i * CANON : (col_i + 1) * CANON] = blend
            save_png_rgb(out_dir / "verify_1p_align.png", strip)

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
    pov_track: list[dict] = []

    for t, rgb in frames:
        if t in obs_frames_map:
            warped, e_sc = obs_frames_map[t]
            mode = "observer"
            valid_mask = walk_valid
            pov_info = None
        elif t in aligned_1p:
            meta = aligned_1p[t]
            warped, valid_1p = warp_1p_to_canon(rgb, cal1p["sz1p"], meta["ang"], meta["mcx"], meta["mcy"], cal1p["hudCx"], cal1p["hudCy"], cal1p["hudR"])
            e_sc = meta["score"]
            mode = "1p_radar"
            valid_mask = walk_valid & valid_1p
            # Exclude POV yellow arrow/cone center so it isn't misclassified as another actor
            px_pov, py_pov = int(meta["povX"] * CANON), int(meta["povY"] * CANON)
            valid_mask[max(0, py_pov - 11) : min(CANON, py_pov + 12), max(0, px_pov - 11) : min(CANON, px_pov + 12)] = False
            pov_info = {"x": meta["povX"], "y": meta["povY"], "headingDeg": meta["headingDeg"], "score": e_sc}
            pov_track.append({"t": t, **pov_info})
        else:
            frame_logs.append({"t": t, "mode": "none", "validMinimap": False, "edgeScore": 0.0, "blobs": [], "deathX": []})
            continue

        blobs = detect_living_blobs(warped, cal_obs["refCanon"], valid_mask)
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
        deaths = detect_death_x_markers(warped, cal_obs["refCanon"], valid_mask, kept_blobs)
        entry = {
            "t": t,
            "mode": mode,
            "validMinimap": True,
            "edgeScore": round(e_sc, 4),
            "blobs": kept_blobs,
            "deathX": deaths,
        }
        if pov_info is not None:
            entry["pov"] = pov_info
        frame_logs.append(entry)

    death_clusters = cluster_death_markers(frame_logs)
    _, assigned_tracks = link_blobs_to_tracklets(frame_logs, actors_meta)

    # Composite visual verification map (Observer/1P living icons + Death X + Gold 1P POV trail)
    vis = cal_obs["refCanon"].copy()
    for tr in assigned_tracks.values():
        col = (239, 83, 80) if tr["team"] == "attacker" else (61, 217, 182)
        for wp in tr["waypoints"]:
            draw_dot(vis, wp["x"], wp["y"], col, r=4)
    for pv in pov_track:
        draw_dot(vis, pv["x"], pv["y"], (250, 204, 21), r=5)
    for dx in death_clusters:
        x_col = (255, 220, 40) if dx["team"] == "attacker" else (110, 215, 255)
        draw_cross(vis, dx["x"], dx["y"], x_col, r=7)
    save_png_rgb(out_dir / "verify_detections.png", vis)

    pin_res = None
    if args.write_round and args.round:
        pin_res = pin_deaths_to_round(Path(args.round), assigned_tracks, death_clusters, pov_track, args.clip_offset, args.pov_actor)

    n_obs = sum(1 for f in frame_logs if f["mode"] == "observer")
    n_1p = sum(1 for f in frame_logs if f["mode"] == "1p_radar")
    n_skip = len(frame_logs) - n_obs - n_1p
    report = {
        "video": str(args.video),
        "mapId": args.map,
        "modeCounts": {"observer": n_obs, "1p_radar": n_1p, "skipped": n_skip},
        "observerCalibration": {k: cal_obs[k] for k in ("score", "u0", "v0", "sizePx", "flipDeg", "frameW", "frameH")},
        "calibration1p": cal1p,
        "actors": actors_meta,
        "povTrack": pov_track,
        "deathClusters": death_clusters,
        "assignedTracks": assigned_tracks,
        "roundPin": pin_res,
        "frames": frame_logs,
    }
    out_json = out_dir / "tracks_detected.json"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Processed {len(frame_logs)} frames ({n_obs} observer + {n_1p} 1P rotating radar, {n_skip} non-minimap) -> {out_json}")
    print(f"Detected {len(pov_track)} 1P POV waypoints, {len(death_clusters)} Death X clusters, {len(assigned_tracks)} agent tracklets")
    if pin_res:
        print(f"Pinned {pin_res['pinnedKills']} kill coordinates (+{pin_res['pinnedPovKeys']} POV keys) into {pin_res['roundPath']}")
    print(f"Visual checks saved in {out_dir}")


if __name__ == "__main__":
    main()
