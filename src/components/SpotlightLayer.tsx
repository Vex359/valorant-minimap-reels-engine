import React from 'react';
import {ActiveSpotlight} from '../engine/timeline';
import {normToWorld, WORLD_HEIGHT, WORLD_WIDTH} from '../engine/coordinates';

interface Props {
  spotlight: ActiveSpotlight | null;
  countBadges: {
    x: number;
    y: number;
    text: string;
    opacity: number;
    scale?: number;
  }[];
}

export const SpotlightLayer: React.FC<Props> = ({spotlight, countBadges}) => {
  return (
    <g>
      {spotlight && spotlight.strength > 0.01 && (
        <g>
          <defs>
            <radialGradient
              id="tactical-spotlight-grad"
              cx={spotlight.x * WORLD_WIDTH}
              cy={spotlight.y * WORLD_HEIGHT}
              r={spotlight.radius * WORLD_WIDTH}
              gradientUnits="userSpaceOnUse"
            >
              <stop offset="0%" stopColor="#000000" stopOpacity={0} />
              <stop offset="48%" stopColor="#000000" stopOpacity={0.08} />
              <stop
                offset="100%"
                stopColor="#020509"
                stopOpacity={(1 - spotlight.dimLuma) * spotlight.strength}
              />
            </radialGradient>
          </defs>
          <rect
            x={-WORLD_WIDTH}
            y={-WORLD_HEIGHT}
            width={WORLD_WIDTH * 3}
            height={WORLD_HEIGHT * 3}
            fill="url(#tactical-spotlight-grad)"
          />
          <circle
            cx={spotlight.x * WORLD_WIDTH}
            cy={spotlight.y * WORLD_HEIGHT}
            r={spotlight.radius * WORLD_WIDTH * 0.64}
            fill="none"
            stroke="#ef4444"
            strokeWidth={2.4}
            strokeDasharray="10 6"
            strokeOpacity={0.55 * spotlight.strength}
          />
        </g>
      )}

      {countBadges.map((b, idx) => {
        const [wx, wy] = normToWorld(b.x, b.y);
        const sc = b.scale ?? 1;
        return (
          <g
            key={`${b.text}-${idx}`}
            transform={`translate(${wx}, ${wy}) scale(${sc.toFixed(3)})`}
            opacity={b.opacity}
          >
            <text
              x={0}
              y={18}
              textAnchor="middle"
              fill="#ffffff"
              stroke="#050b12"
              strokeWidth={8}
              paintOrder="stroke"
              fontSize={56}
              fontWeight={900}
              fontFamily="Inter, Segoe UI, system-ui, sans-serif"
            >
              {b.text}
            </text>
          </g>
        );
      })}
    </g>
  );
};
