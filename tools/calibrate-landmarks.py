"""
Map Registration & Landmark Verification CLI (PDF Page 6 Step 1):
Solves the 2x3 affine matrix from 3 non-collinear landmarks in manifest.json
and checks residual error on the 4th+ verification landmarks.
"""
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MANIFEST = os.path.join(ROOT, "public", "assets", "maps", "icebox", "6.02", "manifest.json")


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


def main():
    manifest_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MANIFEST
    with open(manifest_path, "r", encoding="utf-8") as fp:
        manifest = json.load(fp)

    cal = [lm for lm in manifest["landmarks"] if lm["role"] == "calibration"]
    ver = [lm for lm in manifest["landmarks"] if lm["role"] == "verification"]

    m = solve_affine(cal[0], cal[1], cal[2])
    print(f"=== Map Registration Check: {manifest['displayName']} (Patch {manifest['mapPatch']}) ===")
    print(f"Affine [u,v -> x,y]: x = {m[0]:.6f}*u + {m[1]:.6f}*v + {m[2]:.6f}")
    print(f"                     y = {m[3]:.6f}*u + {m[4]:.6f}*v + {m[5]:.6f}")

    max_err = 0.0
    for lm in ver:
        px, py = apply_affine(m, *lm["observerPixel"])
        tx, ty = lm["baseNormalized"]
        err = math.hypot(px - tx, py - ty)
        max_err = max(max_err, err)
        print(f"  [VERIFY] {lm['name']}: predicted=({px:.4f}, {py:.4f}) actual=({tx:.4f}, {ty:.4f}) err={err:.5f} ({err*1080:.2f}px @ 1080w)")

    status = "PASS" if max_err < 0.003 else "RECALIBRATE"
    print(f"Registration Status: {status} (max residual = {max_err:.5f})")
    if status != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
