import React from 'react';
import {Img, staticFile} from 'remotion';
import registryJson from '../../public/assets/maps/registry.json';
import {BlueprintOverlay} from '../types/schema';
import {normToWorld, WORLD_HEIGHT, WORLD_WIDTH} from '../engine/coordinates';

interface Props {
  mapId: string;
  blend: number;
  overlays: (BlueprintOverlay & {progress: number; opacity: number})[];
}

type RegistryMapEntry = {
  sites?: Record<string, [number, number]>;
};

const REGISTRY = registryJson as unknown as {
  maps: Record<string, RegistryMapEntry>;
};

function interpolatePolyline(
  pts: [number, number][],
  progress: number
): [number, number][] {
  if (pts.length < 2) return pts;
  if (progress >= 0.999) return pts;

  const segLengths: number[] = [];
  let total = 0;
  for (let i = 0; i < pts.length - 1; i++) {
    const d = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
    segLengths.push(d);
    total += d;
  }
  const targetLen = total * Math.max(0.001, progress);
  const out: [number, number][] = [pts[0]];
  let accum = 0;
  for (let i = 0; i < segLengths.length; i++) {
    const seg = segLengths[i];
    if (accum + seg >= targetLen) {
      const rem = seg > 1e-6 ? (targetLen - accum) / seg : 1;
      out.push([
        pts[i][0] + (pts[i + 1][0] - pts[i][0]) * rem,
        pts[i][1] + (pts[i + 1][1] - pts[i][1]) * rem,
      ]);
      break;
    }
    out.push(pts[i + 1]);
    accum += seg;
  }
  return out;
}

function buildSmoothSvgPath(pts: [number, number][]): string {
  if (pts.length === 0) return '';
  if (pts.length === 1) return `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
  if (pts.length === 2) {
    return `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)} L ${pts[1][0].toFixed(1)} ${pts[1][1].toFixed(1)}`;
  }
  let d = `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[Math.max(0, i - 1)];
    const p1 = pts[i];
    const p2 = pts[i + 1];
    const p3 = pts[Math.min(pts.length - 1, i + 2)];
    const cp1x = p1[0] + (p2[0] - p0[0]) / 6;
    const cp1y = p1[1] + (p2[1] - p0[1]) / 6;
    const cp2x = p2[0] - (p3[0] - p1[0]) / 6;
    const cp2y = p2[1] - (p3[1] - p1[1]) / 6;
    d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2[0].toFixed(1)} ${p2[1].toFixed(1)}`;
  }
  return d;
}

/**
 * Dissolves into the multi-layer SVG tactical blueprint (0.35-0.45s) and draws
 * mint lines (with white origin dot), red route arrows, and blue counter-arcs
 * one event at a time (matching Clip B 00:18.4 - 00:24.3 and PDF Page 2/4/6).
 */
export const BlueprintLayer: React.FC<Props> = ({
  mapId,
  blend,
  overlays,
}) => {
  if (blend <= 0.005 && overlays.length === 0) return null;
  const sites = REGISTRY.maps[mapId]?.sites ?? {};

  return (
    <g>
      {blend > 0.005 && (
        <g opacity={blend}>
          {/* Oversized dark blueprint void so zoomed edges stay seamless */}
          <rect
            x={-WORLD_WIDTH}
            y={-WORLD_HEIGHT}
            width={WORLD_WIDTH * 3}
            height={WORLD_HEIGHT * 3}
            fill="#060b10"
          />
          <foreignObject x={0} y={0} width={WORLD_WIDTH} height={WORLD_HEIGHT}>
            <Img
              src={staticFile(`assets/maps/${mapId}/blueprint.png`)}
              style={{
                width: '100%',
                height: '100%',
                display: 'block',
              }}
            />
          </foreignObject>
          {Object.entries(sites).map(([siteName, [nx, ny]]) => {
            const [wx, wy] = normToWorld(nx, ny);
            return (
              <text
                key={siteName}
                x={wx}
                y={wy + 13}
                textAnchor="middle"
                fill="#f8fafc"
                stroke="#060b10"
                strokeWidth={4}
                paintOrder="stroke"
                fontFamily="Inter, Segoe UI, Arial, sans-serif"
                fontWeight={800}
                fontSize={38}
                opacity={0.48}
              >
                {siteName}
              </text>
            );
          })}
        </g>
      )}

      {overlays.map((ov) => {
        const worldPts = ov.points.map(([nx, ny]) => normToWorld(nx, ny));
        const partial = interpolatePolyline(worldPts, ov.progress);
        const pathD =
          ov.kind === 'blueCurve' || ov.kind === 'redArrow'
            ? buildSmoothSvgPath(partial)
            : partial
                .map(
                  ([x, y], idx) =>
                    `${idx === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`
                )
                .join(' ');

        if (ov.kind === 'diamondMarker') {
          const [cx, cy] = worldPts[0];
          const color = ov.color ?? '#ef4444';
          return (
            <g
              key={ov.id}
              transform={`translate(${cx}, ${cy}) scale(${0.5 + 0.5 * ov.progress})`}
              opacity={ov.opacity * 0.72}
            >
              <rect
                x={-11}
                y={-11}
                width={22}
                height={22}
                transform="rotate(45)"
                fill={color}
              />
            </g>
          );
        }

        if (ov.kind === 'zonePulse') {
          const [cx, cy] = worldPts[0];
          const color = ov.color ?? '#38bdf8';
          return (
            <g key={ov.id} transform={`translate(${cx}, ${cy})`} opacity={ov.opacity}>
              <circle
                r={36 * ov.progress}
                fill={color}
                fillOpacity={0.18}
                stroke={color}
                strokeWidth={2.5}
              />
            </g>
          );
        }

        if (ov.kind === 'mintLine') {
          const [ox, oy] = worldPts[0];
          const strokeW = ov.strokeWidthPx ?? 14; // ~25-28px after 1.8x punch-in (Clip B spec: 25-31px)
          const color = ov.color ?? '#47f2a7';
          return (
            <g key={ov.id} opacity={ov.opacity}>
              <path
                d={pathD}
                fill="none"
                stroke={color}
                strokeWidth={strokeW + 8}
                strokeOpacity={0.22}
                strokeLinecap="butt"
              />
              <path
                d={pathD}
                fill="none"
                stroke={color}
                strokeWidth={strokeW}
                strokeLinecap="butt"
              />
              {ov.originDot !== false && (
                <circle cx={ox} cy={oy} r={strokeW * 0.72} fill="#ffffff" />
              )}
            </g>
          );
        }

        if (ov.kind === 'redArrow' || ov.kind === 'blueCurve') {
          const isBlue = ov.kind === 'blueCurve';
          const color = ov.color ?? (isBlue ? '#3b82f6' : '#e03131');
          const strokeW = ov.strokeWidthPx ?? (isBlue ? 4.8 : 4.4);
          const tip = partial[partial.length - 1];
          const prev = partial[Math.max(0, partial.length - 2)];
          const angleDeg =
            (Math.atan2(tip[1] - prev[1], tip[0] - prev[0]) * 180) / Math.PI;

          return (
            <g key={ov.id} opacity={ov.opacity}>
              <path
                d={pathD}
                fill="none"
                stroke={color}
                strokeWidth={strokeW}
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              {ov.progress > 0.08 && (
                <g transform={`translate(${tip[0]}, ${tip[1]}) rotate(${angleDeg})`}>
                  <path
                    d="M -11 -7.5 L 2 0 L -11 7.5"
                    fill="none"
                    stroke={color}
                    strokeWidth={strokeW}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </g>
              )}
              {ov.endBadgeIcon && ov.progress > 0.88 && (
                <g transform={`translate(${tip[0] + 18}, ${tip[1]})`}>
                  <rect
                    x={-14}
                    y={-14}
                    width={28}
                    height={28}
                    rx={5}
                    fill="#1e293b"
                    stroke="#64748b"
                    strokeWidth={1.5}
                  />
                  <foreignObject x={-11} y={-11} width={22} height={22}>
                    <Img
                      src={staticFile(`assets/abilities/${ov.endBadgeIcon}.png`)}
                      style={{width: '100%', height: '100%'}}
                    />
                  </foreignObject>
                </g>
              )}
            </g>
          );
        }

        return null;
      })}
    </g>
  );
};
