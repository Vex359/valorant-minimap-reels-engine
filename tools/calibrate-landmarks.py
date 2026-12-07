"""
Map Registration & Landmark Verification CLI:
Solves the 2x3 affine matrix from 3 non-collinear landmarks in manifest.json
and checks residual error on the verification landmarks.
With no arguments, verifies ALL maps listed in public/assets/maps/registry.json.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAPS_DIR = ROOT / "public" / "assets" / "maps"
REGISTRY_PATH = MAPS_DIR / "registry.json"


def solve_affine(p1, p2, p3):
    u1, v1 = p1["observerPixel"]
    u2, v2 = p2["observerPixel"]
    u3, v3 = p3["observerPixel"]
    det = u1 * (v2 - v3) - v1 * (u2 - u3) + (u2 * v3 - u3 * v2)
    if abs(det) < 1e-9:
        raise ValueError("Collinear landmarks")

    inv = [
        [(v2 - v3) / det, (v3 - v1) / det, (v1 - v2) / det],
        [(u3 - u2) / det, (u1 - u3) / det, (u2 - u1) / det],
        [(u2 * v3 - u3 * v2) / det, (u3 * v1 - u1 * v3) / det, (u1 * v2 - u2 * v1) / det],
    ]
    xs = [p1["baseNormalized"][0], p2["baseNormalized"][0], p3["baseNormalized"][0]]
    ys = [p1["baseNormalized"][1], p2["baseNormalized"][1], p3["baseNormalized"][1]]

    a, b, c = [sum(inv[r][k] * xs[k] for k in range(3)) for r in range(3)]
    d, e, f = [sum(inv[r][k] * ys[k] for k in range(3)) for r in range(3)]
    return (a, b, c, d, e, f)


def apply_affine(m, u, v):
    a, b, c, d, e, f = m
    return (a * u + b * v + c, d * u + e * v + f)


def verify_manifest(manifest_path: Path) -> bool:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cal = [lm for lm in manifest["landmarks"] if lm["role"] == "calibration"]
    ver = [lm for lm in manifest["landmarks"] if lm["role"] == "verification"]

    m = solve_affine(cal[0], cal[1], cal[2])
    max_err = 0.0
    for lm in ver:
        px, py = apply_affine(m, *lm["observerPixel"])
        tx, ty = lm["baseNormalized"]
        err = math.hypot(px - tx, py - ty)
        max_err = max(max_err, err)

    ok = max_err < 0.003
    rot = manifest.get("rotCcwDeg", 0)
    print(f"  {manifest['displayName']:10s} (rot {rot:3d}° CCW) | max residual = {max_err:.5f} ({max_err*1080:.2f}px @ 1080w) -> {'PASS' if ok else 'FAIL'}")
    return ok


def main():
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        p = Path(arg) if Path(arg).is_file() else (MAPS_DIR / arg.lower() / "manifest.json")
        if not verify_manifest(p):
            sys.exit(1)
        return

    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    print(f"=== Verifying All {len(registry['maps'])} Valorant Maps ===")
    all_ok = True
    for mid in sorted(registry["maps"].keys()):
        all_ok &= verify_manifest(MAPS_DIR / mid / "manifest.json")
    if not all_ok:
        sys.exit(1)
    print("All maps registered and verified: PASS")


if __name__ == "__main__":
    main()
