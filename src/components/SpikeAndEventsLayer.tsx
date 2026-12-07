import React from 'react';
import {RoundEvent} from '../types/schema';
import {InterpolatedActorState, clamp} from '../engine/timeline';
import {normToWorld} from '../engine/coordinates';

interface Props {
  events: RoundEvent[];
  actors: Record<string, InterpolatedActorState>;
  roundT: number;
  opacity?: number;
}

type SpikeState =
  | {mode: 'carried'; actor: string}
  | {mode: 'dropped'; x: number; y: number}
  | {mode: 'planted'; x: number; y: number; plantedAt: number};

function resolveSpikeState(events: RoundEvent[], roundT: number): SpikeState | null {
  const spikeEvents = events
    .filter((e) =>
      ['spikeCarry', 'spikePickup', 'spikeDrop', 'spikePlant'].includes(e.kind)
    )
    .sort((a, b) => a.t - b.t);

  let state: SpikeState | null = null;
  for (const ev of spikeEvents) {
    if (ev.t > roundT) break;
    if (ev.kind === 'spikeCarry' || ev.kind === 'spikePickup') {
      state = {mode: 'carried', actor: ev.actor};
    } else if (ev.kind === 'spikeDrop') {
      state = {mode: 'dropped', x: ev.x, y: ev.y};
    } else if (ev.kind === 'spikePlant') {
      state = {mode: 'planted', x: ev.x, y: ev.y, plantedAt: ev.t};
    }
  }
  return state;
}

/**
 * Renders the distinct Spike marker (carried badge, dropped diamond, or pulsing planted state)
 * matching both the Valorant observer yellow triangle-reticle and the tactical gold spike cue.
 */
export const SpikeAndEventsLayer: React.FC<Props> = ({
  events,
  actors,
  roundT,
  opacity = 1,
}) => {
  if (opacity <= 0.01) return null;
  const spike = resolveSpikeState(events, roundT);
  if (!spike) return null;

  if (spike.mode === 'carried') {
    const carrier = actors[spike.actor];
    if (!carrier || !carrier.alive) return null;
    const [wx, wy] = normToWorld(carrier.x, carrier.y);
    // Offset slightly below-left of carrier portrait just like observer Clip A (Leo carrying Spike)
    return (
      <g transform={`translate(${wx - 16}, ${wy + 24})`} style={{opacity}}>
        <polygon
          points="-13,-9 13,-9 0,14"
          fill="#eab308"
          stroke="#111827"
          strokeWidth={2.2}
          strokeLinejoin="round"
        />
        <circle cx={0} cy={-1.5} r={4.5} fill="none" stroke="#111827" strokeWidth={1.8} />
        <circle cx={0} cy={-1.5} r={1.6} fill="#111827" />
      </g>
    );
  }

  if (spike.mode === 'dropped') {
    const [wx, wy] = normToWorld(spike.x, spike.y);
    return (
      <g transform={`translate(${wx}, ${wy})`} style={{opacity}}>
        <rect
          x={-11}
          y={-11}
          width={22}
          height={22}
          transform="rotate(45)"
          fill="#facc15"
          stroke="#0f172a"
          strokeWidth={2.4}
        />
        <circle r={3.5} fill="#0f172a" />
      </g>
    );
  }

  const [wx, wy] = normToWorld(spike.x, spike.y);
  const elapsed = Math.max(0, roundT - spike.plantedAt);
  const pulse = (elapsed * 1.6) % 1;
  const ringRadius = 18 + pulse * 36;
  const ringAlpha = clamp(1 - pulse, 0, 1) * 0.75;

  return (
    <g transform={`translate(${wx}, ${wy})`} style={{opacity}}>
      <circle
        r={ringRadius}
        fill="none"
        stroke="#f59e0b"
        strokeWidth={3}
        opacity={ringAlpha}
      />
      <circle r={20} fill="#ef4444" fillOpacity={0.25} />
      <polygon
        points="-16,-11 16,-11 0,17"
        fill="#facc15"
        stroke="#090d14"
        strokeWidth={2.6}
        strokeLinejoin="round"
      />
      <circle cx={0} cy={-2} r={5.5} fill="none" stroke="#090d14" strokeWidth={2} />
      <circle cx={0} cy={-2} r={2} fill="#dc2626" />
    </g>
  );
};
