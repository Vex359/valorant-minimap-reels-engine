import React from 'react';
import {RoundEvent, TimeRemapKeyframe} from '../types/schema';
import {
  clamp,
  InterpolatedActorState,
  roundTimeToEditTime,
} from '../engine/timeline';
import {normToWorld} from '../engine/coordinates';

interface Props {
  events: RoundEvent[];
  actors: Record<string, InterpolatedActorState>;
  editT: number;
  timeRemap: TimeRemapKeyframe[];
  attackerColor: string;
  defenderColor: string;
  opacity?: number;
}

export interface ResolvedShotVisual {
  id: string;
  shooterId: string;
  sx: number;
  sy: number;
  tx: number;
  ty: number;
  shotEditT: number;
  teamColor: string;
  lethal: boolean;
}

/**
 * Computes frame-accurate edit-time gunshot instances from both explicit `gunfire` events
 * and automatic lethal bursts leading into every `kill` event.
 */
export function resolveCombatShots(
  events: RoundEvent[],
  actors: Record<string, InterpolatedActorState>,
  timeRemap: TimeRemapKeyframe[],
  attackerColor: string,
  defenderColor: string
): ResolvedShotVisual[] {
  const shots: ResolvedShotVisual[] = [];

  for (const ev of events) {
    if (ev.kind !== 'gunfire' && ev.kind !== 'kill') continue;
    const baseEditT = roundTimeToEditTime(ev.t, timeRemap);
    if (baseEditT === null) continue;

    const shooter = actors[ev.actor];
    const targetActor =
      ev.kind === 'kill'
        ? ev.victim
          ? actors[ev.victim]
          : undefined
        : ev.targetActor
        ? actors[ev.targetActor]
        : undefined;

    const sxNorm = shooter ? shooter.x : ev.x;
    const syNorm = shooter ? shooter.y : ev.y;
    const txNorm = targetActor
      ? targetActor.x
      : ev.kind === 'kill'
      ? ev.x
      : ev.x2 ?? ev.x;
    const tyNorm = targetActor
      ? targetActor.y
      : ev.kind === 'kill'
      ? ev.y
      : ev.y2 ?? ev.y;

    const team =
      shooter?.team ?? ev.team ?? 'attacker';
    const teamColor = team === 'attacker' ? attackerColor : defenderColor;

    if (ev.kind === 'kill') {
      // If headshot one-tap (shots === 1), single lethal crack; otherwise rapid lethal burst ending on kill
      const count = ev.shots ?? (ev.headshot ? 1 : 3);
      const spacing = ev.weapon === 'phantom' ? 0.078 : 0.092;
      for (let i = 0; i < count; i++) {
        const offset = (i - (count - 1)) * spacing;
        // Deterministic micro-spread on non-final rounds
        const spread = i === count - 1 ? 0 : ((i % 2 === 0 ? 1 : -1) * 0.012);
        shots.push({
          id: `${ev.id}-s${i}`,
          shooterId: ev.actor,
          sx: sxNorm,
          sy: syNorm,
          tx: txNorm + spread,
          ty: tyNorm - spread * 0.7,
          shotEditT: baseEditT + offset,
          teamColor,
          lethal: i === count - 1,
        });
      }
    } else {
      const count = ev.shots ?? 4;
      const spacing = ev.weapon === 'vandal' ? 0.095 : 0.082;
      for (let i = 0; i < count; i++) {
        const spread = ((i % 3) - 1) * 0.014;
        shots.push({
          id: `${ev.id}-g${i}`,
          shooterId: ev.actor,
          sx: sxNorm,
          sy: syNorm,
          tx: txNorm + spread,
          ty: tyNorm - spread * 0.6,
          shotEditT: baseEditT + i * spacing,
          teamColor,
          lethal: false,
        });
      }
    }
  }

  return shots;
}

/**
 * Computes active recoil kick [0..1] and firing heading override per actor at `editT`.
 */
export function resolveActorCombatKick(
  shots: ResolvedShotVisual[],
  editT: number
): Record<string, {kick: number; aimHeading?: number}> {
  const out: Record<string, {kick: number; aimHeading?: number}> = {};
  for (const s of shots) {
    const dt = editT - s.shotEditT;
    if (dt >= -0.02 && dt <= 0.14) {
      const k = dt < 0 ? 0.3 : Math.pow(1 - dt / 0.14, 1.8);
      const heading = (Math.atan2(s.ty - s.sy, s.tx - s.sx) * 180) / Math.PI;
      const prev = out[s.shooterId];
      if (!prev || k > prev.kick) {
        out[s.shooterId] = {kick: k, aimHeading: heading};
      }
    }
  }
  return out;
}

export const GunfireAndCombatLayer: React.FC<Props> = ({
  events,
  actors,
  editT,
  timeRemap,
  attackerColor,
  defenderColor,
  opacity = 1,
}) => {
  if (opacity <= 0.01) return null;

  const shots = resolveCombatShots(
    events,
    actors,
    timeRemap,
    attackerColor,
    defenderColor
  );

  return (
    <g style={{opacity}}>
      {shots.map((s, idx) => {
        const dt = editT - s.shotEditT;
        const flightDur = 0.13;
        const impactDur = s.lethal ? 0.36 : 0.18;
        if (dt < 0 || dt > Math.max(flightDur, impactDur)) return null;

        const [sx, sy] = normToWorld(s.sx, s.sy);
        const [tx, ty] = normToWorld(s.tx, s.ty);
        const dx = tx - sx;
        const dy = ty - sy;
        const dist = Math.hypot(dx, dy) || 1;
        const ux = dx / dist;
        const uy = dy / dist;
        const angleDeg = (Math.atan2(dy, dx) * 180) / Math.PI;

        // Start muzzle flash at outer rim of 58px agent portrait (radius 32px)
        const mx = sx + ux * 34;
        const my = sy + uy * 34;

        // Bullet tracer head & tail advancing at ultra-high velocity
        const tFlight = clamp(dt / 0.085, 0, 1);
        const tailFlight = clamp((dt - 0.032) / 0.085, 0, 1);
        const hx = mx + (tx - mx) * tFlight;
        const hy = my + (ty - my) * tFlight;
        const lx = mx + (tx - mx) * tailFlight;
        const ly = my + (ty - my) * tailFlight;

        const muzzleAlpha = clamp(1 - dt / 0.075, 0, 1);
        const tracerAlpha = clamp(1 - (dt - 0.03) / 0.10, 0, 1);
        const impactDt = dt - 0.045;
        const impactAlpha =
          impactDt >= 0 ? clamp(1 - impactDt / impactDur, 0, 1) : 0;

        return (
          <g key={`${s.id}-${idx}`}>
            {/* Fiery Star Muzzle Flash at shooter barrel */}
            {muzzleAlpha > 0.01 && (
              <g
                transform={`translate(${mx.toFixed(1)}, ${my.toFixed(1)}) rotate(${angleDeg.toFixed(1)}) scale(${(
                  0.85 +
                  0.55 * muzzleAlpha
                ).toFixed(2)})`}
                opacity={muzzleAlpha}
              >
                <circle r={16} fill="#f97316" fillOpacity={0.42} />
                {/* Side muzzle blast fins */}
                <polygon
                  points="0,0 26,-4 12,0 26,4"
                  fill="#fb923c"
                />
                <polygon
                  points="-2,0 10,-14 6,-2 28,0 6,2 10,14"
                  fill="#fde047"
                />
                <circle cx={4} cy={0} r={5.5} fill="#ffffff" />
              </g>
            )}

            {/* High-Velocity Glowing Bullet Tracer Streak */}
            {tracerAlpha > 0.01 && (
              <g opacity={tracerAlpha}>
                {/* Team-colored plasma wake */}
                <line
                  x1={lx}
                  y1={ly}
                  x2={hx}
                  y2={hy}
                  stroke={s.lethal ? '#ef4444' : s.teamColor}
                  strokeWidth={s.lethal ? 9.5 : 7}
                  strokeOpacity={0.48}
                  strokeLinecap="round"
                />
                {/* Hot gold jacket */}
                <line
                  x1={lx}
                  y1={ly}
                  x2={hx}
                  y2={hy}
                  stroke="#fde047"
                  strokeWidth={s.lethal ? 4.8 : 3.4}
                  strokeLinecap="round"
                />
                {/* White-hot supersonic core */}
                <line
                  x1={lx + (hx - lx) * 0.35}
                  y1={ly + (hy - ly) * 0.35}
                  x2={hx}
                  y2={hy}
                  stroke="#ffffff"
                  strokeWidth={2.2}
                  strokeLinecap="round"
                />
              </g>
            )}

            {/* Target Hit Sparks & Lethal Headshot Shatter Burst */}
            {impactAlpha > 0.01 && (
              <g
                transform={`translate(${tx.toFixed(1)}, ${ty.toFixed(1)})`}
                opacity={impactAlpha}
              >
                {s.lethal ? (
                  <>
                    {/* Explosive crimson shockwave */}
                    <circle
                      r={14 + (1 - impactAlpha) * 54}
                      fill="none"
                      stroke="#ef4444"
                      strokeWidth={5 * impactAlpha}
                    />
                    <circle
                      r={10 + (1 - impactAlpha) * 32}
                      fill="#dc2626"
                      fillOpacity={0.35 * impactAlpha}
                    />
                    {/* 8 violent radial shrapnel spark slashes */}
                    {[0, 45, 90, 135, 180, 225, 270, 315].map((ang) => {
                      const r1 = 8 + (1 - impactAlpha) * 18;
                      const r2 = 22 + (1 - impactAlpha) * 38;
                      const rad = (ang * Math.PI) / 180;
                      return (
                        <line
                          key={ang}
                          x1={Math.cos(rad) * r1}
                          y1={Math.sin(rad) * r1}
                          x2={Math.cos(rad) * r2}
                          y2={Math.sin(rad) * r2}
                          stroke={ang % 90 === 0 ? '#fef08a' : '#ef4444'}
                          strokeWidth={3.2}
                          strokeLinecap="round"
                        />
                      );
                    })}
                  </>
                ) : (
                  <>
                    {/* Non-lethal ricochet / armor hit sparks */}
                    {[-35, 0, 35, 145, -145].map((off) => {
                      const rad = ((angleDeg + 180 + off) * Math.PI) / 180;
                      const r1 = 4 + (1 - impactAlpha) * 8;
                      const r2 = 14 + (1 - impactAlpha) * 18;
                      return (
                        <line
                          key={off}
                          x1={Math.cos(rad) * r1}
                          y1={Math.sin(rad) * r1}
                          x2={Math.cos(rad) * r2}
                          y2={Math.sin(rad) * r2}
                          stroke="#fde047"
                          strokeWidth={2.4}
                          strokeLinecap="round"
                        />
                      );
                    })}
                  </>
                )}
              </g>
            )}
          </g>
        );
      })}
    </g>
  );
};
