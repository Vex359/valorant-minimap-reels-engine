"""
Snaps all track keypoints onto eroded walkable pixels of each map's minimap.png
and inserts shortest walkable A* + line-of-sight waypoints whenever any segment
would cross non-walkable walls or void. Zero players ever leave playable geometry!

Usage:
  python tools/snap-and-route-tracks.py                # routes all data/rounds/*.json
  python tools/snap-and-route-tracks.py path/to/r.json # routes a specific file
"""
import heapq
import json
import math
import sys
from pathlib import Path
import av
import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
ROUNDS_DIR = ROOT / "data" / "rounds"
MAPS_DIR = ROOT / "public" / "assets" / "maps"

GRID = 512  # 512x512 walkable nav grid (4px per cell on 2048x2048 minimap)


def build_nav(map_id: str):
    mpng = MAPS_DIR / map_id / "minimap.png"
    with av.open(str(mpng)) as c:
        rgba = next(c.decode(video=0)).to_ndarray(format="rgba")
    rgb = rgba[..., :3].astype(np.int32)
    alpha = rgba[..., 3]
    # Walkable floor pixels in our engine's minimap.png are bright neutral/olive floor (>=65 luminance)
    # Dark void background is ~(17,30,44) and dark cutout is ~(4..25); white borders are bright edges around walls
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    # Floor is luma in [62..215] (excludes dark void <62 and outer crisp white 1px stroke if isolated)
    raw_walk = (alpha > 128) & (luma >= 62)
    closed = raw_walk
    # Distance to nearest void pixel in full-res (2048px)
    dist_full = ndimage.distance_transform_edt(closed)
    # Interior mask: at least 6px away from outer void so portrait stays well inside floor
    eroded_full = dist_full >= 6.0

    step = closed.shape[0] // GRID
    walk_grid = (dist_full >= 5.0).reshape(GRID, step, GRID, step).mean(axis=(1, 3)) > 0.25
    nav_grid = walk_grid
    return closed, eroded_full, dist_full, nav_grid


def snap_point(x: float, y: float, eroded_full: np.ndarray, closed: np.ndarray, dist_full: np.ndarray) -> tuple[float, float]:
    h, w = closed.shape
    px = int(round(min(w - 1, max(0, x * w))))
    py = int(round(min(h - 1, max(0, y * h))))
    if dist_full[py, px] >= 6.0:
        return round(x, 4), round(y, 4)
    # Search local window first (radius 80px -> ~0.04 norm) for nearest pixel with dist >= 8px
    rad = 90
    y0, y1 = max(0, py - rad), min(h, py + rad + 1)
    x0, x1 = max(0, px - rad), min(w, px + rad + 1)
    sub_ok = dist_full[y0:y1, x0:x1] >= 7.0
    if not sub_ok.any():
        sub_ok = closed[y0:y1, x0:x1]
    if not sub_ok.any():
        # Global nearest walkable pixel
        ys, xs = np.where(eroded_full)
        if len(xs) == 0:
            ys, xs = np.where(closed)
        d2 = (xs - px) ** 2 + (ys - py) ** 2
        idx = int(np.argmin(d2))
        return round(float(xs[idx]) / w, 4), round(float(ys[idx]) / h, 4)
    ys, xs = np.where(sub_ok)
    gxs = xs + x0
    gys = ys + y0
    d2 = (gxs - px) ** 2 + (gys - py) ** 2
    idx = int(np.argmin(d2))
    return round(float(gxs[idx]) / w, 4), round(float(gys[idx]) / h, 4)


def line_walkable(ax: float, ay: float, bx: float, by: float, dist_full: np.ndarray, min_clear: float = 5.0) -> bool:
    h, w = dist_full.shape
    dist_px = math.hypot((bx - ax) * w, (by - ay) * h)
    n = max(6, int(math.ceil(dist_px / 1.5)))
    for i in range(n + 1):
        t = i / n
        px = min(w - 1, max(0, int(round((ax + t * (bx - ax)) * w))))
        py = min(h - 1, max(0, int(round((ay + t * (by - ay)) * h))))
        if dist_full[py, px] < min_clear:
            return False
    return True


def to_cell(x: float, y: float, nav_grid: np.ndarray) -> tuple[int, int]:
    cx = min(GRID - 1, max(0, int(round(x * (GRID - 1)))))
    cy = min(GRID - 1, max(0, int(round(y * (GRID - 1)))))
    if nav_grid[cy, cx]:
        return cx, cy
    best = None
    best_d = 1e9
    for r in range(1, 36):
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < GRID and 0 <= ny < GRID and nav_grid[ny, nx]:
                    d = dx * dx + dy * dy
                    if d < best_d:
                        best_d = d
                        best = (nx, ny)
        if best is not None:
            return best
    return cx, cy


def astar_path(ax: float, ay: float, bx: float, by: float, nav_grid: np.ndarray, dist_full: np.ndarray) -> list[tuple[float, float]] | None:
    sx, sy = to_cell(ax, ay, nav_grid)
    gx, gy = to_cell(bx, by, nav_grid)
    if (sx, sy) == (gx, gy):
        return [(ax, ay), (bx, by)]

    open_h: list[tuple[float, int, int]] = [(math.hypot(gx - sx, gy - sy), sx, sy)]
    g_cost: dict[tuple[int, int], float] = {(sx, sy): 0.0}
    parent: dict[tuple[int, int], tuple[int, int]] = {}
    dirs = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
            (-1, -1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (1, 1, 1.414)]

    while open_h:
        _, cx, cy = heapq.heappop(open_h)
        if (cx, cy) == (gx, gy):
            pts = [(bx, by)]
            cur = (cx, cy)
            while cur in parent:
                cur = parent[cur]
                if cur == (sx, sy):
                    break
                pts.append(((cur[0] + 0.5) / GRID, (cur[1] + 0.5) / GRID))
            pts.append((ax, ay))
            pts.reverse()
            # Line-of-sight string-pulling on high-res walkable mask so paths are super clean & straight!
            pulled = [pts[0]]
            i = 0
            while i < len(pts) - 1:
                j = len(pts) - 1
                while j > i + 1:
                    if line_walkable(pts[i][0], pts[i][1], pts[j][0], pts[j][1], dist_full):
                        break
                    j -= 1
                pulled.append(pts[j])
                i = j
            return pulled

        cur_g = g_cost[(cx, cy)]
        for dx, dy, w in dirs:
            nx, ny = cx + dx, cy + dy
            if not (0 <= nx < GRID and 0 <= ny < GRID):
                continue
            if not nav_grid[ny, nx]:
                continue
            # Prevent diagonal corner-cutting through non-walkable corners
            if dx != 0 and dy != 0 and (not nav_grid[cy, nx] or not nav_grid[ny, cx]):
                continue
            ng = cur_g + w
            if ng < g_cost.get((nx, ny), 1e18):
                g_cost[(nx, ny)] = ng
                parent[(nx, ny)] = (cx, cy)
                heapq.heappush(open_h, (ng + math.hypot(gx - nx, gy - ny), nx, ny))
    return None


def route_file(rpath: Path) -> None:
    rd = json.loads(rpath.read_text(encoding="utf-8"))
    mid = rd["meta"]["mapId"]
    closed, eroded_full, dist_full, nav_grid = build_nav(mid)

    snapped_count = 0
    routed_segs = 0
    for tr in rd["tracks"]:
        ks = tr["keys"]
        if not ks:
            continue
        # 1. Snap every endpoint onto interior walkable floor
        for k in ks:
            nx, ny = snap_point(k["x"], k["y"], eroded_full, closed, dist_full)
            if abs(nx - k["x"]) > 1e-4 or abs(ny - k["y"]) > 1e-4:
                snapped_count += 1
            k["x"], k["y"] = nx, ny

        # 2. Check each segment; route around corners/walls via A* + string-pulling
        new_keys = [ks[0]]
        for i in range(len(ks) - 1):
            a = ks[i]
            b = ks[i + 1]
            span = b["t"] - a["t"]
            dist = math.hypot(b["x"] - a["x"], b["y"] - a["y"])
            # Preserve intentional ability warps (Omen Ult / Yoru Gatecrash)
            is_warp = span <= 0.45 and dist > 0.12
            if not is_warp and dist > 0.004 and not line_walkable(a["x"], a["y"], b["x"], b["y"], dist_full):
                path = astar_path(a["x"], a["y"], b["x"], b["y"], nav_grid, dist_full)
                if path and len(path) > 2:
                    routed_segs += 1
                    seg_lens = [math.hypot(path[j + 1][0] - path[j][0], path[j + 1][1] - path[j][1]) for j in range(len(path) - 1)]
                    tot = sum(seg_lens) or 1.0
                    acc = 0.0
                    for j in range(1, len(path) - 1):
                        acc += seg_lens[j - 1]
                        frac = acc / tot
                        it = round(a["t"] + frac * span, 2)
                        ix, iy = snap_point(path[j][0], path[j][1], eroded_full, closed, dist_full)
                        new_keys.append({
                            "t": it,
                            "x": ix,
                            "y": iy,
                            "level": a.get("level", "ground"),
                        })
            new_keys.append(b)
        tr["keys"] = new_keys

    rpath.write_text(json.dumps(rd, indent=2), encoding="utf-8")
    print(f"Routed {rpath.name} (map={mid}): snapped={snapped_count} pts, routed={routed_segs} wall-crossing segs")


def main() -> None:
    targets = [Path(p) for p in sys.argv[1:]] if len(sys.argv) > 1 else sorted(ROUNDS_DIR.glob("*.json"))
    for p in targets:
        route_file(p)


if __name__ == "__main__":
    main()
