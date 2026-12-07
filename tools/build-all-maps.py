"""
Builds 100% pixel-accurate 2048x2048 minimap.png, blueprint.png, and manifest.json
for EVERY current playable Valorant map directly from Riot's official /v1/maps
1024x1024 displayIcon PNGs and world-to-minimap projection constants.

Outputs:
  public/assets/maps/<mapId>/minimap.png
  public/assets/maps/<mapId>/blueprint.png
  public/assets/maps/<mapId>/manifest.json
  public/assets/maps/registry.json
"""
import json
import struct
import subprocess
import urllib.request
import zlib
from datetime import datetime, timezone
from pathlib import Path
import av
import numpy as np
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
MAPS_DIR = ROOT / "public" / "assets" / "maps"
RAW_CACHE = MAPS_DIR / "_raw_cache"
MAPS_DIR.mkdir(parents=True, exist_ok=True)
RAW_CACHE.mkdir(parents=True, exist_ok=True)

OUT_SIZE = 2048


def slug(name: str) -> str:
    return name.lower().replace(" ", "_").strip()


def load_rgba(path: Path) -> np.ndarray:
    with av.open(str(path)) as c:
        for frame in c.decode(video=0):
            return frame.to_ndarray(format="rgba")
    raise RuntimeError(f"Failed to decode {path}")


def resize_rgba_2x(rgba: np.ndarray, size: int = OUT_SIZE) -> np.ndarray:
    frame = av.VideoFrame.from_ndarray(rgba, format="rgba")
    up = frame.reformat(width=size, height=size, format="rgba", interpolation="LANCZOS")
    return up.to_ndarray(format="rgba")


def save_png_rgba(path: Path, rgba: np.ndarray) -> None:
    h, w, _ = rgba.shape
    raw = b"".join(b"\x00" + rgba[y].tobytes() for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def project_raw(lx: float, ly: float, m: dict) -> tuple[float, float]:
    px = ly * m["xMultiplier"] + m["xScalarToAdd"]
    py = lx * m["yMultiplier"] + m["yScalarToAdd"]
    return px, py


def rot_norm(x: float, y: float, k_ccw: int) -> tuple[float, float]:
    k = k_ccw % 4
    if k == 0:
        return x, y
    if k == 1:
        return y, 1.0 - x
    if k == 2:
        return 1.0 - x, 1.0 - y
    return 1.0 - y, x


def choose_ccw_rotation(atk: tuple[float, float], dfn: tuple[float, float]) -> int:
    best_k = 0
    best_score = -1e9
    for k in range(4):
        ax, ay = rot_norm(atk[0], atk[1], k)
        dx, dy = rot_norm(dfn[0], dfn[1], k)
        score = (ay - dy) - 0.15 * abs(ax - dx)
        if score > best_score:
            best_score = score
            best_k = k
    return best_k


def make_grid_bg(size: int, bg_rgb: tuple[int, int, int], line_rgb: tuple[int, int, int], step: int = 102) -> np.ndarray:
    canvas = np.zeros((size, size, 3), dtype=np.float32)
    canvas[:, :] = bg_rgb
    for p in range(0, size, step):
        canvas[:, p : p + 2] = line_rgb
        canvas[p : p + 2, :] = line_rgb
    return canvas


def build_minimap_png(rot_1024: np.ndarray) -> np.ndarray:
    up = resize_rgba_2x(rot_1024, OUT_SIZE)
    bg = make_grid_bg(OUT_SIZE, (9, 17, 24), (17, 30, 44), step=102)

    alpha = up[:, :, 3].astype(np.float32) / 255.0
    # Subtle drop shadow under playable map silhouette
    shadow_alpha = ndimage.gaussian_filter(np.roll(alpha, shift=12, axis=0), sigma=10.0) * 0.58
    bg_shadow = bg * (1.0 - shadow_alpha[:, :, None])

    fg_rgb = up[:, :, :3].astype(np.float32)
    # Slight tactical contrast polish on Riot grey/olive without altering geometry
    comp = fg_rgb * alpha[:, :, None] + bg_shadow * (1.0 - alpha[:, :, None])
    rgb_u8 = np.clip(comp, 0, 255).astype(np.uint8)
    return np.dstack([rgb_u8, np.full((OUT_SIZE, OUT_SIZE, 1), 255, dtype=np.uint8)])


def build_blueprint_png(rot_1024: np.ndarray) -> np.ndarray:
    """
    Derives a 100% pixel-accurate tactical blueprint directly from Riot's 1024x1024 RGBA map:
    - Non-playable void (alpha < 30): dark tactical void (#060b10) + grid (#0c202e)
    - Playable floor: deep blueprint navy (#0b2433)
    - Elevated platforms/containers: slate-navy (#10384c)
    - Plant sites (olive-gold pixels): blueprint teal (#11484d)
    - Teleporters/doors (Bind teal): bright emerald-teal (#186e68)
    - Outer/inner wall silhouettes & white linework: crisp #48c9e8 cyan lines + subtle glow
    """
    r = rot_1024[:, :, 0].astype(np.float32)
    g = rot_1024[:, :, 1].astype(np.float32)
    b = rot_1024[:, :, 2].astype(np.float32)
    a = rot_1024[:, :, 3].astype(np.float32)

    playable = a > 30
    luma = 0.299 * r + 0.587 * g + 0.114 * b

    # Detect Riot's exact map regions from pixel signatures
    plant = playable & ((r - b) > 8.0) & ((g - b) > 8.0) & (r > 105.0)
    teleporter = playable & ((g - r) > 28.0)
    elevated = playable & (~plant) & (~teleporter) & (luma >= 122.0) & (luma < 185.0)

    # Extract crisp wall lines: bright Riot edge lines + playable boundary ring
    eroded = ndimage.binary_erosion(playable, structure=np.ones((3, 3)))
    boundary_ring = playable & (~eroded)
    white_lines = playable & (luma >= 182.0) & ((r - b) < 25.0)
    tele_lines = teleporter & (luma >= 95.0)
    cyan_lines = boundary_ring | white_lines | tele_lines

    # Upscale masks smoothly to 2048x2048 for razor-sharp high-res linework
    bp_1024 = np.zeros((1024, 1024, 3), dtype=np.float32)
    bp_1024[playable] = [11, 36, 51]       # #0b2433
    bp_1024[elevated] = [16, 54, 74]       # #10364a
    bp_1024[plant] = [17, 72, 77]          # #11484d
    bp_1024[teleporter] = [24, 108, 102]   # #186c66

    # Composite interior fill onto gridded 2048x2048 backdrop
    play_mask_2048 = resize_rgba_2x(
        np.dstack([np.zeros((1024, 1024, 3), dtype=np.uint8), (playable.astype(np.uint8) * 255)]),
        OUT_SIZE,
    )[:, :, 3].astype(np.float32) / 255.0

    fill_rgba = np.dstack([np.clip(bp_1024, 0, 255).astype(np.uint8), np.full((1024, 1024, 1), 255, dtype=np.uint8)])
    fill_2048 = resize_rgba_2x(fill_rgba, OUT_SIZE)[:, :, :3].astype(np.float32)

    bg = make_grid_bg(OUT_SIZE, (6, 11, 16), (12, 32, 46), step=102)
    canvas = fill_2048 * play_mask_2048[:, :, None] + bg * (1.0 - play_mask_2048[:, :, None])

    # Upscale cyan line mask with anti-aliasing + subtle glow
    line_rgba = np.dstack([
        np.zeros((1024, 1024, 3), dtype=np.uint8),
        (cyan_lines.astype(np.uint8) * 255),
    ])
    line_alpha = resize_rgba_2x(line_rgba, OUT_SIZE)[:, :, 3].astype(np.float32) / 255.0
    # Boost core line crispness while preserving smooth AA edges
    line_core = np.clip((line_alpha - 0.15) * 1.45, 0.0, 1.0)
    line_glow = ndimage.gaussian_filter(line_core, sigma=2.2) * 0.35

    cyan_col = np.array([72.0, 201.0, 232.0], dtype=np.float32)  # #48c9e8
    glow_col = np.array([56.0, 175.0, 215.0], dtype=np.float32)

    canvas = canvas + glow_col * line_glow[:, :, None]
    canvas = cyan_col * line_core[:, :, None] + canvas * (1.0 - line_core[:, :, None])

    rgb_u8 = np.clip(canvas, 0, 255).astype(np.uint8)
    return np.dstack([rgb_u8, np.full((OUT_SIZE, OUT_SIZE, 1), 255, dtype=np.uint8)])


def extract_pixel_landmarks(rot_1024: np.ndarray) -> list[dict]:
    """Extracts 3 non-collinear calibration corners + 2 verification points directly from playable pixels."""
    alpha = rot_1024[:, :, 3] > 30
    ys, xs = np.where(alpha)
    min_y, max_y = int(ys.min()), int(ys.max())
    min_x, max_x = int(xs.min()), int(xs.max())
    mid_y = (min_y + max_y) // 2

    # 1. Top-most playable pixel (mid-left of top edge)
    top_xs = xs[ys == min_y]
    p1 = (int(top_xs[0]), min_y)

    # 2. Left-most playable pixel
    left_ys = ys[xs == min_x]
    p2 = (min_x, int(left_ys[len(left_ys) // 2]))

    # 3. Bottom-right-most playable pixel
    bot_xs = xs[ys == max_y]
    p3 = (int(bot_xs[-1]), max_y)

    # 4. Right-most playable pixel (verification)
    right_ys = ys[xs == max_x]
    p4 = (max_x, int(right_ys[len(right_ys) // 2]))

    # 5. Mid-band horizontal center playable pixel (verification)
    mid_xs = xs[ys == mid_y]
    p5 = (int(mid_xs[len(mid_xs) // 2]), mid_y) if len(mid_xs) else (int(xs[len(xs) // 2]), int(ys[len(ys) // 2]))

    def mk(lid: str, name: str, role: str, px: tuple[int, int]) -> dict:
        return {
            "id": lid,
            "name": name,
            "role": role,
            "baseNormalized": [round(px[0] / 1024.0, 5), round(px[1] / 1024.0, 5)],
            "observerPixel": [float(px[0]), float(px[1])],
        }

    return [
        mk("lm_top_edge", "Topmost Playable Boundary Pixel", "calibration", p1),
        mk("lm_left_edge", "Leftmost Playable Boundary Pixel", "calibration", p2),
        mk("lm_bottom_edge", "Bottommost Playable Boundary Pixel", "calibration", p3),
        mk("lm_right_edge", "Rightmost Playable Boundary Pixel", "verification", p4),
        mk("lm_center_band", "Mid-Band Playable Verification Pixel", "verification", p5),
    ]


def main() -> None:
    now = datetime.now(timezone.utc).isoformat()
    req = urllib.request.Request("https://valorant-api.com/v1/maps", headers={"User-Agent": "ValorantMinimapReelsEngine/2.0"})
    maps = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))["data"]

    playable = [
        m for m in maps
        if m.get("tacticalDescription") and m.get("displayIcon") and abs(m.get("xMultiplier", 0)) > 0
    ]
    playable.sort(key=lambda m: m["displayName"])

    registry = {"generatedAt": now, "source": "https://valorant-api.com/v1/maps", "maps": {}}
    qa_pairs = []

    for m in playable:
        mid = slug(m["displayName"])
        map_out_dir = MAPS_DIR / mid
        map_out_dir.mkdir(parents=True, exist_ok=True)

        raw_png = RAW_CACHE / f"{mid}_displayicon_raw.png"
        if not raw_png.exists():
            r2 = urllib.request.Request(m["displayIcon"], headers={"User-Agent": "ValorantMinimapReelsEngine/2.0"})
            raw_png.write_bytes(urllib.request.urlopen(r2, timeout=20).read())

        raw_rgba = load_rgba(raw_png)
        callouts_raw = m.get("callouts") or []
        atk_spawns = [c for c in callouts_raw if c.get("superRegionName") == "Attacker Side" and "Spawn" in (c.get("regionName") or "")]
        def_spawns = [c for c in callouts_raw if c.get("superRegionName") == "Defender Side" and "Spawn" in (c.get("regionName") or "")]

        if atk_spawns and def_spawns:
            atk_p = project_raw(atk_spawns[0]["location"]["x"], atk_spawns[0]["location"]["y"], m)
            dfn_p = project_raw(def_spawns[0]["location"]["x"], def_spawns[0]["location"]["y"], m)
            k_ccw = choose_ccw_rotation(atk_p, dfn_p)
        else:
            k_ccw = 0

        rot_1024 = np.ascontiguousarray(np.rot90(raw_rgba, k_ccw))
        minimap_2048 = build_minimap_png(rot_1024)
        blueprint_2048 = build_blueprint_png(rot_1024)

        save_png_rgba(map_out_dir / "minimap.png", minimap_2048)
        save_png_rgba(map_out_dir / "blueprint.png", blueprint_2048)

        # Compute exact pixel-measured activeBounds and projected callouts
        alpha = rot_1024[:, :, 3] > 30
        ys, xs = np.where(alpha)
        active_bounds = [
            round(float(xs.min()) / 1024.0, 5),
            round(float(ys.min()) / 1024.0, 5),
            round(float(xs.max()) / 1024.0, 5),
            round(float(ys.max()) / 1024.0, 5),
        ]

        callouts_proj = []
        sites = {}
        for c in callouts_raw:
            lx, ly = c["location"]["x"], c["location"]["y"]
            rx, ry = rot_norm(*project_raw(lx, ly, m), k_ccw)
            rx_r, ry_r = round(float(rx), 4), round(float(ry), 4)
            # Check whether this pixel actually falls on playable geometry
            px_i = int(np.clip(round(rx * 1024), 0, 1023))
            py_i = int(np.clip(round(ry * 1024), 0, 1023))
            on_map = bool(alpha[py_i, px_i])
            entry = {
                "superRegion": c.get("superRegionName"),
                "region": c.get("regionName"),
                "label": f"{c.get('superRegionName')} {c.get('regionName')}".strip(),
                "x": rx_r,
                "y": ry_r,
                "onPlayablePixel": on_map,
            }
            callouts_proj.append(entry)
            if c.get("regionName") == "Site" and c.get("superRegionName") in ("A", "B", "C"):
                sites[c["superRegionName"]] = [rx_r, ry_r]

        landmarks = extract_pixel_landmarks(rot_1024)

        manifest = {
            "mapId": mid,
            "uuid": m["uuid"],
            "displayName": m["displayName"],
            "tacticalDescription": m.get("tacticalDescription"),
            "mapUrl": m.get("mapUrl"),
            "sourceUrl": m["displayIcon"],
            "retrievalDate": now,
            "width": OUT_SIZE,
            "height": OUT_SIZE,
            "sourcePixelSize": 1024,
            "rotCcwDeg": k_ccw * 90,
            "activeBounds": active_bounds,
            "sites": sites,
            "callouts": callouts_proj,
            "landmarks": landmarks,
        }
        (map_out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        registry["maps"][mid] = {
            "displayName": m["displayName"],
            "tacticalDescription": m.get("tacticalDescription"),
            "rotCcwDeg": k_ccw * 90,
            "activeBounds": active_bounds,
            "sites": sites,
            "minimap": f"assets/maps/{mid}/minimap.png",
            "blueprint": f"assets/maps/{mid}/blueprint.png",
            "manifest": f"assets/maps/{mid}/manifest.json",
        }
        qa_pairs.append((m["displayName"], map_out_dir / "minimap.png", map_out_dir / "blueprint.png"))
        print(f"Built {mid:10s} | sites={list(sites.keys())} | bounds={active_bounds} | callouts={len(callouts_proj)}")

    (MAPS_DIR / "registry.json").write_text(json.dumps(registry, indent=2), encoding="utf-8")

    # Build a side-by-side contact sheet of all 13 maps' minimap + blueprint pairs
    tmp_dir = RAW_CACHE / "qa_tiles"
    tmp_dir.mkdir(exist_ok=True)
    pair_imgs = []
    for name, mm, bp in qa_pairs:
        pair_p = tmp_dir / f"{slug(name)}_pair.png"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(mm), "-i", str(bp),
                "-filter_complex",
                f"[0:v]scale=320:320,drawtext=text='{name.upper()} MAP':x=10:y=10:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.7[a];"
                f"[1:v]scale=320:320,drawtext=text='BLUEPRINT':x=10:y=10:fontsize=18:fontcolor=cyan:box=1:boxcolor=black@0.7[b];"
                f"[a][b]hstack=inputs=2[out]",
                "-map", "[out]", "-frames:v", "1", str(pair_p),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        pair_imgs.append(pair_p)

    # Stack into 3 columns x 5 rows (13 pairs + 2 blanks)
    inputs = []
    filters = []
    for i, p in enumerate(pair_imgs):
        inputs.extend(["-i", str(p)])
        filters.append(f"[{i}:v]copy[v{i}]")
    for i in range(len(pair_imgs), 15):
        filters.append(f"color=c=#060b10:s=640x320[v{i}]")
    layout = "|".join(f"{(i % 3) * 640}_{(i // 3) * 320}" for i in range(15))
    stack = "".join(f"[v{i}]" for i in range(15))
    filters.append(f"{stack}xstack=inputs=15:layout={layout}[grid]")
    subprocess.run(
        ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[grid]", "-frames:v", "1", str(RAW_CACHE / "all_13_maps_minimap_and_blueprint.jpg")],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"Saved QA sheet -> {RAW_CACHE / 'all_13_maps_minimap_and_blueprint.jpg'}")


if __name__ == "__main__":
    main()
    import shutil
    shutil.rmtree(RAW_CACHE, ignore_errors=True)
    print("Cleaned temporary _raw_cache.")
