import {LandmarkCalibration} from '../types/schema';

export interface AffineMatrix2D {
  /** x_norm = a * u + b * v + c */
  a: number;
  b: number;
  c: number;
  /** y_norm = d * u + e * v + f */
  d: number;
  e: number;
  f: number;
}

/**
 * Solves the exact 2x3 affine transformation mapping observer pixel coordinates [u, v]
 * to normalized base-map coordinates [x, y] from three non-collinear landmarks,
 * and computes residual error on verification landmarks (PDF Page 6 Step 1).
 */
export function solveThreePointAffine(
  p1: LandmarkCalibration,
  p2: LandmarkCalibration,
  p3: LandmarkCalibration
): AffineMatrix2D {
  const [u1, v1] = p1.observerPixel;
  const [u2, v2] = p2.observerPixel;
  const [u3, v3] = p3.observerPixel;

  const det = u1 * (v2 - v3) - v1 * (u2 - u3) + (u2 * v3 - u3 * v2);
  if (Math.abs(det) < 1e-9) {
    throw new Error('Calibration landmarks are collinear; choose 3 non-collinear map corners.');
  }

  const inv00 = (v2 - v3) / det;
  const inv01 = (v3 - v1) / det;
  const inv02 = (v1 - v2) / det;
  const inv10 = (u3 - u2) / det;
  const inv11 = (u1 - u3) / det;
  const inv12 = (u2 - u1) / det;
  const inv20 = (u2 * v3 - u3 * v2) / det;
  const inv21 = (u3 * v1 - u1 * v3) / det;
  const inv22 = (u1 * v2 - u2 * v1) / det;

  const [x1, y1] = p1.baseNormalized;
  const [x2, y2] = p2.baseNormalized;
  const [x3, y3] = p3.baseNormalized;

  return {
    a: inv00 * x1 + inv01 * x2 + inv02 * x3,
    b: inv10 * x1 + inv11 * x2 + inv12 * x3,
    c: inv20 * x1 + inv21 * x2 + inv22 * x3,
    d: inv00 * y1 + inv01 * y2 + inv02 * y3,
    e: inv10 * y1 + inv11 * y2 + inv12 * y3,
    f: inv20 * y1 + inv21 * y2 + inv22 * y3,
  };
}

export function applyAffine(
  matrix: AffineMatrix2D,
  u: number,
  v: number
): [number, number] {
  return [
    matrix.a * u + matrix.b * v + matrix.c,
    matrix.d * u + matrix.e * v + matrix.f,
  ];
}

export function computeLandmarkResidual(
  matrix: AffineMatrix2D,
  landmark: LandmarkCalibration
): number {
  const [predX, predY] = applyAffine(
    matrix,
    landmark.observerPixel[0],
    landmark.observerPixel[1]
  );
  const dx = predX - landmark.baseNormalized[0];
  const dy = predY - landmark.baseNormalized[1];
  return Math.hypot(dx, dy);
}
