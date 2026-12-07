import React from 'react';
import {Img, staticFile} from 'remotion';
import {InterpolatedActorState, clamp} from '../engine/timeline';
import {normToWorld} from '../engine/coordinates';

interface Props {
  actors: InterpolatedActorState[];
  roundT: number;
  attackerColor: string;
  defenderColor: string;
  subjectCallouts: Record<string, string | true>;
  combatKicks: Record<string, {kick: number; aimHeading?: number}>;
  opacity?: number;
}

const MARKER_DIAMETER = 58;
const RADIUS = MARKER_DIAMETER / 2;

export const AgentMarkersLayer: React.FC<Props> = ({
  actors,
  roundT,
  attackerColor,
  defenderColor,
  subjectCallouts,
  combatKicks,
  opacity = 1,
}) => {
  if (opacity <= 0.01) return null;

  const sorted = [...actors].sort((a, b) => Number(a.alive) - Number(b.alive));

  return (
    <g style={{opacity}}>
      {sorted.map((actor) => {
        const [baseWx, baseWy] = normToWorld(actor.x, actor.y);
        const teamColor =
          actor.team === 'attacker' ? attackerColor : defenderColor;

        if (!actor.alive) {
          const sinceDeath =
            actor.eliminatedAt !== undefined ? roundT - actor.eliminatedAt : 99;
          const burst = clamp(1 - sinceDeath / 0.9, 0, 1);
          const xSize = 14 + burst * 9;
          const deadAlpha = sinceDeath < 4.0 ? 0.94 : 0.55;
          return (
            <g
              key={actor.actor}
              transform={`translate(${baseWx}, ${baseWy})`}
              opacity={deadAlpha}
            >
              {burst > 0 && (
                <circle
                  r={20 + (1 - burst) * 28}
                  fill="#dc2626"
                  fillOpacity={0.25 * burst}
                  stroke="#ef4444"
                  strokeWidth={3.5 * burst}
                />
              )}
              <circle
                r={17}
                fill="#090d14"
                fillOpacity={0.9}
                stroke={teamColor}
                strokeWidth={1.8}
                strokeOpacity={0.55}
              />
              {/* Aggressive combat kill X slash */}
              <path
                d={`M ${-xSize} ${-xSize} L ${xSize} ${xSize} M ${xSize} ${-xSize} L ${-xSize} ${xSize}`}
                stroke="#ef4444"
                strokeWidth={5.2}
                strokeLinecap="round"
              />
              <path
                d={`M ${-xSize * 0.65} ${-xSize * 0.65} L ${xSize * 0.65} ${xSize * 0.65} M ${xSize * 0.65} ${-xSize * 0.65} L ${-xSize * 0.65} ${xSize * 0.65}`}
                stroke="#fef2f2"
                strokeWidth={2.0}
                strokeLinecap="round"
              />
            </g>
          );
        }

        const kickInfo = combatKicks[actor.actor];
        const kick = kickInfo?.kick ?? 0;
        const effectiveHeading =
          kick > 0.05 && kickInfo?.aimHeading !== undefined
            ? kickInfo.aimHeading
            : actor.heading;

        // Physical backward gun-recoil kick opposite firing vector!
        const rad = (effectiveHeading * Math.PI) / 180;
        const wx = baseWx - Math.cos(rad) * kick * 6.5;
        const wy = baseWy - Math.sin(rad) * kick * 6.5;

        const clipId = `agent-clip-${actor.actor}`;
        const callout = subjectCallouts[actor.actor];
        const calloutText =
          typeof callout === 'string' ? callout : actor.player;
        const isElevated = actor.level !== 'ground';

        return (
          <g key={actor.actor} transform={`translate(${wx}, ${wy})`}>
            <defs>
              <clipPath id={clipId}>
                <circle cx={0} cy={0} r={RADIUS - 3} />
              </clipPath>
            </defs>

            {/* Firing shock halo */}
            {kick > 0.08 && (
              <circle
                r={RADIUS + 5 + kick * 6}
                fill="none"
                stroke="#fb923c"
                strokeWidth={2.8 * kick}
                opacity={kick * 0.85}
              />
            )}

            {/* Directional heading wedge (flares fiery white-gold when firing) */}
            <g transform={`rotate(${effectiveHeading})`}>
              <path
                d={`M ${RADIUS - 6} -16 L ${RADIUS + 18 + kick * 6} 0 L ${RADIUS - 6} 16 Z`}
                fill={kick > 0.2 ? '#fde047' : teamColor}
                fillOpacity={0.95}
              />
            </g>

            {/* Drop shadow */}
            <circle cx={0} cy={2.5} r={RADIUS + 1.5} fill="rgba(0,0,0,0.75)" />

            {/* Dark portrait backdrop */}
            <circle cx={0} cy={0} r={RADIUS} fill="#0b151e" />

            {/* Cached Valorant-API agent head portrait */}
            <g clipPath={`url(#${clipId})`}>
              <foreignObject
                x={-RADIUS + 3}
                y={-RADIUS + 3}
                width={MARKER_DIAMETER - 6}
                height={MARKER_DIAMETER - 6}
              >
                <Img
                  src={staticFile(`assets/agents/${actor.agent}.png`)}
                  style={{
                    width: '100%',
                    height: '100%',
                    objectFit: 'cover',
                    display: 'block',
                  }}
                />
              </foreignObject>
            </g>

            {/* Team ring (flashes hot when firing) */}
            <circle
              cx={0}
              cy={0}
              r={RADIUS - 1.5}
              fill="none"
              stroke={kick > 0.35 ? '#fef08a' : teamColor}
              strokeWidth={kick > 0.35 ? 4.4 : 3.7}
            />

            {actor.featured && (
              <circle
                cx={0}
                cy={0}
                r={RADIUS - 4.2}
                fill="none"
                stroke="#fde047"
                strokeWidth={1.6}
                strokeOpacity={0.9}
              />
            )}

            {/* Elevation indicator */}
            {isElevated && (
              <g transform={`translate(${RADIUS - 6}, ${-RADIUS + 6})`}>
                <circle
                  r={8.5}
                  fill="#08121a"
                  stroke={teamColor}
                  strokeWidth={1.8}
                />
                <path
                  d="M -4 2.5 L 0 -3.5 L 4 2.5"
                  fill="none"
                  stroke="#f8fafc"
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </g>
            )}

            {/* Subject name label */}
            {callout && (
              <g transform={`translate(0, ${RADIUS + 17})`}>
                <rect
                  x={-Math.max(40, calloutText.length * 5.8 + 12)}
                  y={-12}
                  width={Math.max(80, calloutText.length * 11.6 + 24)}
                  height={23}
                  rx={5}
                  fill="#060d14"
                  fillOpacity={0.94}
                  stroke={teamColor}
                  strokeWidth={2}
                />
                <text
                  x={0}
                  y={4}
                  textAnchor="middle"
                  fill="#ffffff"
                  fontSize={13.5}
                  fontWeight={800}
                  fontFamily="Inter, Segoe UI, system-ui, sans-serif"
                  letterSpacing={0.4}
                >
                  {calloutText}
                </text>
              </g>
            )}
          </g>
        );
      })}
    </g>
  );
};
