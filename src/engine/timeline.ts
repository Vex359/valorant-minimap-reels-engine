import {
  ActorTrack,
  BlueprintOverlay,
  CameraKeyframe,
  CaptionSegment,
  CountBadgeGroup,
  ElevationLevel,
  ReelEditData,
  RoundEvent,
  ShakeCue,
  SpotlightCue,
  SubjectCallout,
  TimeRemapKeyframe,
  VisualModeSegment,
} from '../types/schema';

export function clamp(val: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, val));
}

export function easeInOutCubic(t: number): number {
  const c = clamp(t, 0, 1);
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}

export function easeOutCubic(t: number): number {
  const c = clamp(t, 0, 1);
  return 1 - Math.pow(1 - c, 3);
}

/** Ultra-fast exponential snap for combat cuts & overlays */
export function easeOutExpo(t: number): number {
  const c = clamp(t, 0, 1);
  return c >= 1 ? 1 : 1 - Math.pow(2, -12 * c);
}

/** Aggressive whip-pan / whip-zoom with slight kinetic overshoot snap */
export function easeOutBackSnap(t: number): number {
  const c = clamp(t, 0, 1);
  const s = 1.15;
  const p = c - 1;
  return 1 + (s + 1) * p * p * p + s * p * p;
}

export function resolveRoundTime(
  editT: number,
  remap: TimeRemapKeyframe[]
): number {
  if (remap.length === 0) return editT;
  if (editT <= remap[0].editT) return remap[0].roundT;
  for (let i = 0; i < remap.length - 1; i++) {
    const a = remap[i];
    const b = remap[i + 1];
    if (editT >= a.editT && editT <= b.editT) {
      const span = b.editT - a.editT;
      if (span <= 1e-6) return b.roundT;
      const alpha = (editT - a.editT) / span;
      return a.roundT + alpha * (b.roundT - a.roundT);
    }
  }
  return remap[remap.length - 1].roundT;
}

/** Inverse lookup: finds the approximate editT where a roundT event lands */
export function roundTimeToEditTime(
  targetRoundT: number,
  remap: TimeRemapKeyframe[]
): number | null {
  for (let i = 0; i < remap.length - 1; i++) {
    const a = remap[i];
    const b = remap[i + 1];
    const minR = Math.min(a.roundT, b.roundT);
    const maxR = Math.max(a.roundT, b.roundT);
    if (targetRoundT >= minR && targetRoundT <= maxR) {
      const rSpan = b.roundT - a.roundT;
      if (Math.abs(rSpan) < 1e-6) return a.editT;
      const alpha = (targetRoundT - a.roundT) / rSpan;
      return a.editT + alpha * (b.editT - a.editT);
    }
  }
  return null;
}

export interface InterpolatedActorState {
  actor: string;
  player: string;
  agent: string;
  team: 'attacker' | 'defender';
  featured: boolean;
  x: number;
  y: number;
  heading: number;
  level: ElevationLevel;
  alive: boolean;
  eliminatedAt?: number;
  /** Active recoil kick [0..1] when currently firing a weapon */
  firingKick: number;
}

function lerpAngleDeg(a: number, b: number, t: number): number {
  const diff = ((((b - a) % 360) + 540) % 360) - 180;
  return a + diff * t;
}

export function resolveActorState(
  track: ActorTrack,
  roundT: number,
  eliminatedAt?: number,
  firingKick = 0
): InterpolatedActorState {
  const keys = track.keys;
  const effectiveT =
    eliminatedAt !== undefined ? Math.min(roundT, eliminatedAt) : roundT;

  if (keys.length === 0) {
    return {
      actor: track.actor,
      player: track.player,
      agent: track.agent,
      team: track.team,
      featured: Boolean(track.featured),
      x: 0.5,
      y: 0.5,
      heading: 0,
      level: 'ground',
      alive: eliminatedAt === undefined || roundT < eliminatedAt,
      eliminatedAt,
      firingKick,
    };
  }

  if (effectiveT <= keys[0].t) {
    const k = keys[0];
    return {
      actor: track.actor,
      player: track.player,
      agent: track.agent,
      team: track.team,
      featured: Boolean(track.featured),
      x: k.x,
      y: k.y,
      heading: k.heading ?? 0,
      level: k.level ?? 'ground',
      alive: eliminatedAt === undefined || roundT < eliminatedAt,
      eliminatedAt,
      firingKick,
    };
  }

  for (let i = 0; i < keys.length - 1; i++) {
    const a = keys[i];
    const b = keys[i + 1];
    if (effectiveT >= a.t && effectiveT <= b.t) {
      const span = b.t - a.t;
      const rawAlpha = span <= 1e-6 ? 1 : clamp((effectiveT - a.t) / span, 0, 1);
      // Snappier tactical dash curve on short dashes (< 4s round time), linear on long rotations
      const alpha = span < 3.5 ? easeOutCubic(rawAlpha) : rawAlpha;
      const x = a.x + alpha * (b.x - a.x);
      const y = a.y + alpha * (b.y - a.y);

      const moveDist = Math.hypot(b.x - a.x, b.y - a.y);
      const inferredHeading =
        moveDist > 0.004
          ? (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI
          : undefined;
      const startH = a.heading ?? inferredHeading ?? 0;
      const endH = b.heading ?? inferredHeading ?? startH;

      return {
        actor: track.actor,
        player: track.player,
        agent: track.agent,
        team: track.team,
        featured: Boolean(track.featured),
        x,
        y,
        heading: lerpAngleDeg(startH, endH, easeOutExpo(rawAlpha)),
        level: rawAlpha < 0.5 ? a.level ?? 'ground' : b.level ?? a.level ?? 'ground',
        alive: eliminatedAt === undefined || roundT < eliminatedAt,
        eliminatedAt,
        firingKick,
      };
    }
  }

  const last = keys[keys.length - 1];
  return {
    actor: track.actor,
    player: track.player,
    agent: track.agent,
    team: track.team,
    featured: Boolean(track.featured),
    x: last.x,
    y: last.y,
    heading: last.heading ?? 0,
    level: last.level ?? 'ground',
    alive: eliminatedAt === undefined || roundT < eliminatedAt,
    eliminatedAt,
    firingKick,
  };
}

export interface CameraState {
  x: number;
  y: number;
  zoom: number;
}

/**
 * Whip-fast camera reframing & punch-zooms (default 0.13s whip-snap!).
 */
export function resolveCameraState(
  editT: number,
  cameraKeys: CameraKeyframe[]
): CameraState {
  if (cameraKeys.length === 0) return {x: 0.5, y: 0.5, zoom: 1.0};
  let current: CameraState = {
    x: cameraKeys[0].x,
    y: cameraKeys[0].y,
    zoom: cameraKeys[0].zoom,
  };

  for (let i = 1; i < cameraKeys.length; i++) {
    const target = cameraKeys[i];
    const dur = target.transitionDuration ?? 0.13;
    const easingMode = target.easing ?? 'whip';
    const startTransition = target.editT - dur;
    if (editT >= target.editT || dur <= 0.001 || easingMode === 'cut') {
      if (editT >= target.editT) {
        current = {x: target.x, y: target.y, zoom: target.zoom};
      }
    } else if (editT > startTransition) {
      const raw = (editT - startTransition) / dur;
      const p =
        easingMode === 'expo' ? easeOutExpo(raw) : easeOutBackSnap(raw);
      current = {
        x: current.x + p * (target.x - current.x),
        y: current.y + p * (target.y - current.y),
        zoom: Math.max(0.8, current.zoom + p * (target.zoom - current.zoom)),
      };
    }
  }
  return current;
}

export interface ShakeOffset {
  dx: number;
  dy: number;
  rotDeg: number;
  zoomPunch: number;
  flashColor: string | null;
  flashAlpha: number;
}

/**
 * Resolves high-impact combat screen shake + subtle live handheld tension drift
 * + edge impact flash on kills, wall slams, and spike plants.
 */
export function resolveCameraShake(
  editT: number,
  explicitShakes: ShakeCue[] | undefined,
  events: RoundEvent[],
  remap: TimeRemapKeyframe[]
): ShakeOffset {
  // Subtle handheld combat tension drift so frame never feels dead
  let dx = Math.sin(editT * 3.7) * 2.4 + Math.cos(editT * 7.1) * 1.1;
  let dy = Math.cos(editT * 4.3) * 2.4 + Math.sin(editT * 6.3) * 1.1;
  let rotDeg = Math.sin(editT * 2.9) * 0.12;
  let zoomPunch = 0;
  let flashColor: string | null = null;
  let flashAlpha = 0;

  const allShakes: ShakeCue[] = [...(explicitShakes ?? [])];

  // Auto-inject hard shakes for kills & spike plants mapped into editT
  for (const ev of events) {
    if (ev.kind === 'kill' || ev.kind === 'spikePlant') {
      const mappedEditT = roundTimeToEditTime(ev.t, remap);
      if (mappedEditT !== null) {
        const isKill = ev.kind === 'kill';
        allShakes.push({
          id: `auto-${ev.id}`,
          editT: mappedEditT,
          duration: isKill ? 0.26 : 0.34,
          intensityPx: isKill ? (ev.headshot !== false ? 28 : 20) : 26,
          rotationDeg: isKill ? 1.25 : 0.9,
          flashColor: isKill ? '#ef4444' : '#f59e0b',
        });
      }
    }
  }

  for (let idx = 0; idx < allShakes.length; idx++) {
    const sh = allShakes[idx];
    const dur = sh.duration ?? 0.26;
    const dt = editT - sh.editT;
    if (dt < 0 || dt > dur) continue;

    const progress = dt / dur;
    const decay = Math.pow(1 - progress, 2.2);
    const phase = idx * 2.39996;
    // High-frequency violent gun-impact oscillation (34 Hz)
    const oscX = Math.sin(dt * 215 + phase) * 0.72 + Math.cos(dt * 145) * 0.28;
    const oscY = Math.cos(dt * 195 + phase * 1.7) * 0.72 + Math.sin(dt * 165) * 0.28;
    const oscR = Math.sin(dt * 180 + phase * 0.5);

    dx += oscX * sh.intensityPx * decay;
    dy += oscY * sh.intensityPx * decay;
    rotDeg += oscR * (sh.rotationDeg ?? 1.0) * decay;
    zoomPunch = Math.max(zoomPunch, 0.045 * decay * (sh.intensityPx / 26));

    if (sh.flashColor) {
      const fAlpha = Math.pow(Math.max(0, 1 - dt / 0.16), 1.8) * 0.52;
      if (fAlpha > flashAlpha) {
        flashAlpha = fAlpha;
        flashColor = sh.flashColor;
      }
    }
  }

  return {dx, dy, rotDeg, zoomPunch, flashColor, flashAlpha};
}

export function resolveBlueprintBlend(
  editT: number,
  segments: VisualModeSegment[]
): number {
  let maxBlend = 0;
  for (const seg of segments) {
    if (seg.mode !== 'blueprint') continue;
    const fadeIn = seg.dissolveIn ?? 0.18;
    const fadeOut = seg.dissolveOut ?? 0.0;
    if (editT < seg.startT || editT > seg.endT + fadeOut) continue;

    let b = 1;
    if (fadeIn > 0 && editT < seg.startT + fadeIn) {
      b = easeOutExpo((editT - seg.startT) / fadeIn);
    } else if (editT > seg.endT) {
      b = fadeOut > 0 ? 1 - easeOutExpo((editT - seg.endT) / fadeOut) : 0;
    }
    maxBlend = Math.max(maxBlend, b);
  }
  return clamp(maxBlend, 0, 1);
}

export interface ActiveSpotlight {
  x: number;
  y: number;
  radius: number;
  dimLuma: number;
  strength: number;
}

export function resolveSpotlight(
  editT: number,
  cues: SpotlightCue[],
  actorMap: Record<string, InterpolatedActorState>
): ActiveSpotlight | null {
  const active: {cue: SpotlightCue; strength: number; x: number; y: number}[] = [];

  for (const cue of cues) {
    const fadeIn = cue.fadeIn ?? 0.12;
    const fadeOut = cue.fadeOut ?? 0.12;
    if (editT < cue.startT || editT > cue.endT) continue;

    let strength = 1;
    if (fadeIn > 0 && editT < cue.startT + fadeIn) {
      strength = easeOutExpo((editT - cue.startT) / fadeIn);
    }
    if (fadeOut > 0 && editT > cue.endT - fadeOut) {
      strength = Math.min(strength, easeOutExpo((cue.endT - editT) / fadeOut));
    }

    const actor = cue.targetActor ? actorMap[cue.targetActor] : undefined;
    const x = actor ? actor.x : cue.x ?? 0.5;
    const y = actor ? actor.y : cue.y ?? 0.5;
    active.push({cue, strength, x, y});
  }

  if (active.length === 0) return null;
  if (active.length === 1) {
    const a = active[0];
    return {
      x: a.x,
      y: a.y,
      radius: a.cue.radius ?? 0.085,
      dimLuma: a.cue.dimLuma ?? 0.18,
      strength: a.strength,
    };
  }

  const totalW = active.reduce((acc, item) => acc + item.strength, 0) || 1;
  const bx = active.reduce((acc, item) => acc + item.x * item.strength, 0) / totalW;
  const by = active.reduce((acc, item) => acc + item.y * item.strength, 0) / totalW;
  const br =
    active.reduce(
      (acc, item) => acc + (item.cue.radius ?? 0.085) * item.strength,
      0
    ) / totalW;
  const maxS = Math.max(...active.map((i) => i.strength));
  return {
    x: bx,
    y: by,
    radius: br,
    dimLuma: active[active.length - 1].cue.dimLuma ?? 0.18,
    strength: maxS,
  };
}

export function resolveActiveCaption(
  editT: number,
  captions: CaptionSegment[]
): (CaptionSegment & {popScale: number}) | null {
  for (const cap of captions) {
    if (editT >= cap.startT && editT <= cap.endT) {
      const dt = editT - cap.startT;
      const popScale = dt < 0.11 ? 0.92 + 0.08 * easeOutBackSnap(dt / 0.11) : 1.0;
      return {...cap, popScale};
    }
  }
  return null;
}

export function resolveSubjectCallouts(
  editT: number,
  callouts: SubjectCallout[]
): Record<string, string | true> {
  const map: Record<string, string | true> = {};
  for (const c of callouts) {
    if (editT >= c.startT && editT <= c.endT) {
      map[c.actor] = c.label || true;
    }
  }
  return map;
}

export function resolveCountBadges(
  editT: number,
  groups: CountBadgeGroup[]
): {x: number; y: number; text: string; opacity: number; scale: number}[] {
  const result: {x: number; y: number; text: string; opacity: number; scale: number}[] = [];
  for (const g of groups) {
    if (editT < g.startT || editT > g.endT) continue;
    const dt = editT - g.startT;
    const scale = dt < 0.14 ? 1.45 - 0.45 * easeOutExpo(dt / 0.14) : 1.0;
    const fadeOut = 0.12;
    let opacity = dt < 0.06 ? dt / 0.06 : 1;
    if (editT > g.endT - fadeOut) opacity = Math.min(opacity, (g.endT - editT) / fadeOut);
    for (const b of g.badges) {
      result.push({...b, opacity: clamp(opacity, 0, 1), scale});
    }
  }
  return result;
}

export function resolveBlueprintOverlays(
  editT: number,
  overlays: BlueprintOverlay[]
): (BlueprintOverlay & {progress: number; opacity: number})[] {
  const out: (BlueprintOverlay & {progress: number; opacity: number})[] = [];
  for (const ov of overlays) {
    if (editT < ov.startT || editT > ov.endT) continue;
    const drawDur = ov.drawDuration ?? 0.18;
    const progress =
      drawDur <= 0.001 ? 1 : easeOutExpo((editT - ov.startT) / drawDur);
    const fadeOut = 0.10;
    const opacity =
      editT > ov.endT - fadeOut ? clamp((ov.endT - editT) / fadeOut, 0, 1) : 1;
    out.push({...ov, progress, opacity});
  }
  return out;
}

export function validateReelTiming(reel: ReelEditData): void {
  if (reel.width !== 1080 || reel.height !== 1920) {
    console.warn(`Expected 1080x1920 vertical canvas, got ${reel.width}x${reel.height}`);
  }
}
