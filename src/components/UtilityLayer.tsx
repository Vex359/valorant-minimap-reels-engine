import React from 'react';
import {Img, staticFile} from 'remotion';
import {RoundEvent} from '../types/schema';
import {clamp, easeOutCubic} from '../engine/timeline';
import {normToWorld, WORLD_WIDTH} from '../engine/coordinates';

interface Props {
  events: RoundEvent[];
  roundT: number;
  attackerColor: string;
  defenderColor: string;
  opacity?: number;
}

export const UtilityLayer: React.FC<Props> = ({
  events,
  roundT,
  attackerColor,
  defenderColor,
  opacity = 1,
}) => {
  if (opacity <= 0.01) return null;

  const active = events.filter((ev) => {
    if (
      ![
        'smokeOn',
        'wallOn',
        'mollyOn',
        'reconOn',
        'turretOn',
        'lockdownOn',
        'barrierOn',
        'flash',
      ].includes(ev.kind)
    ) {
      return false;
    }
    const endT = ev.endT ?? ev.t + (ev.kind === 'flash' ? 0.9 : 12);
    return roundT >= ev.t && roundT <= endT;
  });

  return (
    <g style={{opacity}}>
      {active.map((ev) => {
        const endT = ev.endT ?? ev.t + (ev.kind === 'flash' ? 0.9 : 12);
        const fadeIn = ev.kind === 'flash' ? 0.08 : 0.25;
        const fadeOut = ev.kind === 'flash' ? 0.45 : 0.35;
        let alpha = 1;
        if (roundT < ev.t + fadeIn) {
          alpha = easeOutCubic((roundT - ev.t) / fadeIn);
        }
        if (roundT > endT - fadeOut) {
          alpha = Math.min(alpha, clamp((endT - roundT) / fadeOut, 0, 1));
        }

        const [x1, y1] = normToWorld(ev.x, ev.y);
        const defaultColor =
          ev.color ??
          (ev.team === 'attacker'
            ? attackerColor
            : ev.team === 'defender'
            ? defenderColor
            : '#38bdf8');

        if (ev.kind === 'wallOn' && ev.x2 !== undefined && ev.y2 !== undefined) {
          const [x2, y2] = normToWorld(ev.x2, ev.y2);
          const deployP = easeOutCubic(clamp((roundT - ev.t) / 0.32, 0, 1));
          const cx2 = x1 + (x2 - x1) * deployP;
          const cy2 = y1 + (y2 - y1) * deployP;
          return (
            <g key={ev.id} opacity={alpha}>
              {/* Outer tactical glow */}
              <line
                x1={x1}
                y1={y1}
                x2={cx2}
                y2={cy2}
                stroke={defaultColor}
                strokeWidth={18}
                strokeOpacity={0.28}
                strokeLinecap="round"
              />
              {/* Core wall line (Viper Toxic Screen / Harbor High Tide) */}
              <line
                x1={x1}
                y1={y1}
                x2={cx2}
                y2={cy2}
                stroke={defaultColor}
                strokeWidth={8.5}
                strokeOpacity={0.92}
                strokeLinecap="round"
              />
              {/* Emitter origin dot */}
              <circle
                cx={x1}
                cy={y1}
                r={5.5}
                fill="#f8fafc"
                stroke={defaultColor}
                strokeWidth={2.5}
              />
            </g>
          );
        }

        if (ev.kind === 'barrierOn' && ev.x2 !== undefined && ev.y2 !== undefined) {
          const [x2, y2] = normToWorld(ev.x2, ev.y2);
          return (
            <g key={ev.id} opacity={alpha}>
              <line
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="#67e8f9"
                strokeWidth={11}
                strokeLinecap="square"
              />
              <line
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="#ecfeff"
                strokeWidth={3}
                strokeDasharray="8 5"
              />
            </g>
          );
        }

        if (ev.kind === 'smokeOn' || ev.kind === 'mollyOn') {
          const rPx = (ev.radius ?? 0.042) * WORLD_WIDTH;
          const pop = easeOutCubic(clamp((roundT - ev.t) / 0.22, 0, 1));
          const r = rPx * (0.65 + 0.35 * pop);
          const isSmoke = ev.kind === 'smokeOn';
          return (
            <g key={ev.id} transform={`translate(${x1}, ${y1})`} opacity={alpha}>
              <circle
                r={r}
                fill={defaultColor}
                fillOpacity={isSmoke ? 0.38 : 0.28}
                stroke={defaultColor}
                strokeWidth={isSmoke ? 3.2 : 2.5}
                strokeDasharray={isSmoke ? undefined : '6 4'}
              />
              {isSmoke && (
                <circle
                  r={r * 0.72}
                  fill={defaultColor}
                  fillOpacity={0.22}
                />
              )}
              {ev.abilityIcon && (
                <foreignObject x={-12} y={-12} width={24} height={24}>
                  <Img
                    src={staticFile(`assets/abilities/${ev.abilityIcon}.png`)}
                    style={{width: '100%', height: '100%', opacity: 0.9}}
                  />
                </foreignObject>
              )}
            </g>
          );
        }

        if (ev.kind === 'reconOn' || ev.kind === 'lockdownOn') {
          const rPx = (ev.radius ?? 0.09) * WORLD_WIDTH;
          const pulse = ((roundT - ev.t) * 1.8) % 1;
          return (
            <g key={ev.id} transform={`translate(${x1}, ${y1})`} opacity={alpha}>
              <circle
                r={rPx * pulse}
                fill="none"
                stroke={defaultColor}
                strokeWidth={3}
                opacity={1 - pulse}
              />
              <circle
                r={8}
                fill="#0b1520"
                stroke={defaultColor}
                strokeWidth={2.5}
              />
            </g>
          );
        }

        if (ev.kind === 'turretOn') {
          return (
            <g key={ev.id} transform={`translate(${x1}, ${y1})`} opacity={alpha}>
              <circle
                r={16}
                fill="#0b1520"
                fillOpacity={0.85}
                stroke={defaultColor}
                strokeWidth={2.2}
              />
              {ev.abilityIcon ? (
                <foreignObject x={-11} y={-11} width={22} height={22}>
                  <Img
                    src={staticFile(`assets/abilities/${ev.abilityIcon}.png`)}
                    style={{width: '100%', height: '100%'}}
                  />
                </foreignObject>
              ) : (
                <rect x={-5} y={-5} width={10} height={10} fill={defaultColor} />
              )}
            </g>
          );
        }

        // Flash pop (Skye Guiding Light, etc.)
        const flashPop = easeOutCubic(clamp((roundT - ev.t) / 0.2, 0, 1));
        return (
          <g key={ev.id} transform={`translate(${x1}, ${y1})`} opacity={alpha}>
            <circle
              r={14 + flashPop * 26}
              fill="#fef08a"
              fillOpacity={0.45 * (1 - flashPop * 0.5)}
              stroke="#fde047"
              strokeWidth={2.5}
            />
            <circle r={7} fill="#ffffff" />
          </g>
        );
      })}
    </g>
  );
};
