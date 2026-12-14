import React from 'react';
import {
  AbsoluteFill,
  Audio,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {ReelEditData, RoundData} from '../types/schema';
import {
  clamp,
  InterpolatedActorState,
  resolveActiveCaption,
  resolveActorState,
  resolveBlueprintBlend,
  resolveBlueprintOverlays,
  resolveCameraShake,
  resolveCameraState,
  resolveCountBadges,
  resolveRoundTime,
  resolveSpotlight,
  resolveSubjectCallouts,
} from '../engine/timeline';
import {
  CANVAS_HEIGHT,
  CANVAS_WIDTH,
  getCameraTransformCss,
  WORLD_HEIGHT,
  WORLD_WIDTH,
} from '../engine/coordinates';
import {BaseMapLayer} from './BaseMapLayer';
import {BlueprintLayer} from './BlueprintLayer';
import {UtilityLayer} from './UtilityLayer';
import {SpikeAndEventsLayer} from './SpikeAndEventsLayer';
import {AgentMarkersLayer} from './AgentMarkersLayer';
import {
  GunfireAndCombatLayer,
  resolveActorCombatKick,
  resolveCombatShots,
} from './GunfireAndCombatLayer';
import {SpotlightLayer} from './SpotlightLayer';
import {CaptionsAndHudLayer} from './CaptionsAndHudLayer';
import {HookClipLayer} from './HookClipLayer';

export interface MinimapReelProps {
  round: RoundData;
  reel: ReelEditData;
}

export const MinimapReel: React.FC<MinimapReelProps> = ({round, reel}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const editT = frame / fps;

  // 1. Separate edit time from factual round time
  const roundT = resolveRoundTime(editT, reel.timeRemap);

  // 2. Determine elimination timestamps from round kill events
  const eliminationTimeByActor: Record<string, number> = {};
  for (const ev of round.events) {
    if (ev.kind === 'kill' && ev.victim) {
      const prev = eliminationTimeByActor[ev.victim];
      if (prev === undefined || ev.t < prev) {
        eliminationTimeByActor[ev.victim] = ev.t;
      }
    }
  }

  // 3. Interpolate all 10 actors in normalized [0..1] map coordinates
  const actorList: InterpolatedActorState[] = round.tracks.map((tr) =>
    resolveActorState(tr, roundT, eliminationTimeByActor[tr.actor])
  );
  const actorMap: Record<string, InterpolatedActorState> = {};
  for (const a of actorList) {
    actorMap[a.actor] = a;
  }

  // 4. Resolve combat gunfire shots & shooter recoil kicks in edit time
  const combatShots = resolveCombatShots(
    round.events,
    actorMap,
    reel.timeRemap,
    round.teams.attacker.color,
    round.teams.defender.color
  );
  const combatKicks = resolveActorCombatKick(combatShots, editT);

  // 5. Resolve snappy whip-camera, screen-shake trauma, blueprint, spotlight, and overlays
  const camera = resolveCameraState(editT, reel.camera);
  const shake = resolveCameraShake(
    editT,
    reel.shakes,
    round.events,
    reel.timeRemap
  );
  const blueprintBlend = resolveBlueprintBlend(editT, reel.visualModes);
  const spotlight = resolveSpotlight(editT, reel.spotlights, actorMap);
  const subjectCallouts = resolveSubjectCallouts(editT, reel.subjectCallouts);
  const countBadges = resolveCountBadges(editT, reel.countBadges);
  const blueprintOverlays = resolveBlueprintOverlays(
    editT,
    reel.blueprintOverlays
  );
  const activeCaption = resolveActiveCaption(editT, reel.captions);

  const markerOpacity = reel.hidePortraitsInBlueprint
    ? Math.max(0, 1 - blueprintBlend * 1.15)
    : 1;

  const hookClip = reel.hookClip;
  const inHook = Boolean(hookClip && editT >= hookClip.startT && editT < hookClip.endT);
  const postHookFlash =
    hookClip && editT >= hookClip.endT
      ? clamp(1 - (editT - hookClip.endT) / 0.16, 0, 1)
      : 0;

  const cutaway = reel.clipCutaway;
  const inCutaway = Boolean(cutaway && editT >= cutaway.startT);
  const dropFrame = cutaway ? Math.round(cutaway.startT * fps) : 0;
  const beatPeriod = 60 / (cutaway?.bpm ?? 136);
  const beatPhase = cutaway
    ? ((Math.max(0, editT - cutaway.startT) % beatPeriod) / beatPeriod)
    : 1;
  const beatPulse = cutaway && inCutaway ? Math.pow(1 - beatPhase, 3.2) : 0;
  const cutawayFlash =
    cutaway && inCutaway
      ? clamp(1 - (editT - cutaway.startT) / 0.24, 0, 1)
      : 0;

  let activeKillTag = cutaway?.killTags?.[0];
  if (cutaway?.killTags && inCutaway) {
    for (const tag of cutaway.killTags) {
      if (editT >= tag.t) activeKillTag = tag;
    }
  }

  const inlineClips = reel.inlineClips ?? [];
  const activeInline =
    !inHook && !inCutaway
      ? inlineClips.find((ic) => editT >= ic.startT && editT < ic.endT)
      : undefined;

  const aliveAttackers = actorList.filter(
    (a) => a.team === 'attacker' && a.alive
  ).length;
  const aliveDefenders = actorList.filter(
    (a) => a.team === 'defender' && a.alive
  ).length;

  return (
    <AbsoluteFill
      style={{
        width: CANVAS_WIDTH,
        height: CANVAS_HEIGHT,
        backgroundColor: '#060c13',
        overflow: 'hidden',
      }}
    >
      {reel.audioSrc && <Audio src={staticFile(reel.audioSrc)} />}

      {/* Part 1: Viral Gameplay Hook (centered blurred backdrop + top hook + bottom teaser) */}
      {hookClip && <HookClipLayer hook={hookClip} />}

      {/* Part 2: Animated Minimap + Mid-Animation 3D Inline Clip Inserts */}
      {!inHook && !inCutaway && (
        <>
          {!activeInline && (
            <div
              style={{
                position: 'absolute',
                left: 0,
                top: 0,
                width: WORLD_WIDTH,
                height: WORLD_HEIGHT,
                transformOrigin: '0 0',
                transform: getCameraTransformCss(camera, shake),
                willChange: 'transform',
              }}
            >
              <svg
                viewBox={`0 0 ${WORLD_WIDTH} ${WORLD_HEIGHT}`}
                width={WORLD_WIDTH}
                height={WORLD_HEIGHT}
                style={{overflow: 'visible', display: 'block'}}
              >
                <BaseMapLayer mapId={round.meta.mapId} />

                <UtilityLayer
                  events={round.events}
                  roundT={roundT}
                  attackerColor={round.teams.attacker.color}
                  defenderColor={round.teams.defender.color}
                  opacity={markerOpacity}
                />

                <BlueprintLayer
                  mapId={round.meta.mapId}
                  blend={blueprintBlend}
                  overlays={blueprintOverlays}
                />

                <SpikeAndEventsLayer
                  events={round.events}
                  actors={actorMap}
                  roundT={roundT}
                  opacity={markerOpacity}
                />

                <AgentMarkersLayer
                  actors={actorList}
                  roundT={roundT}
                  attackerColor={round.teams.attacker.color}
                  defenderColor={round.teams.defender.color}
                  subjectCallouts={subjectCallouts}
                  combatKicks={combatKicks}
                  opacity={markerOpacity}
                />

                <GunfireAndCombatLayer
                  events={round.events}
                  actors={actorMap}
                  editT={editT}
                  timeRemap={reel.timeRemap}
                  attackerColor={round.teams.attacker.color}
                  defenderColor={round.teams.defender.color}
                  opacity={markerOpacity}
                />

                <SpotlightLayer spotlight={spotlight} countBadges={countBadges} />
              </svg>
            </div>
          )}

          {/* Inline 3D / Vertical Scene Cutaways synced to narration */}
          {inlineClips.map((ic) => {
            const fromF = Math.round(ic.startT * fps);
            const durF = Math.max(1, Math.round((ic.endT - ic.startT) * fps));
            const clipFromF = Math.max(0, Math.round(ic.clipOffsetS * fps));
            return (
              <Sequence key={ic.id} from={fromF} durationInFrames={durF}>
                <AbsoluteFill
                  style={{
                    backgroundColor: '#05080f',
                    transform: `translate(${shake.dx.toFixed(1)}px, ${shake.dy.toFixed(1)}px)`,
                  }}
                >
                  <OffthreadVideo
                    src={staticFile(ic.src)}
                    startFrom={clipFromF}
                    muted
                    style={{
                      position: 'absolute',
                      left: '50%',
                      top: '50%',
                      height: '100%',
                      width: 'auto',
                      minWidth: '100%',
                      transform: 'translate(-50%, -50%) scale(1.15)',
                      filter: 'blur(26px) brightness(0.28) saturate(1.15)',
                      objectFit: 'cover',
                    }}
                  />
                  <div
                    style={{
                      position: 'absolute',
                      left: 0,
                      top: 520,
                      width: CANVAS_WIDTH,
                      height: 608,
                      overflow: 'hidden',
                      boxShadow: '0 0 36px rgba(0,0,0,0.85)',
                    }}
                  >
                    <OffthreadVideo
                      src={staticFile(ic.src)}
                      startFrom={clipFromF}
                      muted
                      style={{
                        width: '100%',
                        height: '100%',
                        objectFit: 'cover',
                        filter: 'brightness(0.82) contrast(1.16) saturate(1.12)',
                      }}
                    />
                  </div>
                </AbsoluteFill>
              </Sequence>
            );
          })}

          {/* Screen-space HUD, Live Killfeed, Impact Edge Flash, and Hype Subtitles */}
          <CaptionsAndHudLayer
            roundMeta={round.meta}
            teams={round.teams}
            tracks={round.tracks}
            events={round.events}
            timeRemap={reel.timeRemap}
            caption={activeCaption}
            wordCaptions={reel.wordCaptions}
            shake={shake}
            editT={editT}
            durationSeconds={reel.durationSeconds}
            blueprintBlend={blueprintBlend}
            aliveAttackers={aliveAttackers}
            aliveDefenders={aliveDefenders}
          />
          {postHookFlash > 0 && (
            <div
              style={{
                position: 'absolute',
                inset: 0,
                backgroundColor: '#e0f2fe',
                opacity: postHookFlash * 0.5,
                pointerEvents: 'none',
              }}
            />
          )}
        </>
      )}

      {/* Beat-Drop Live Ace Clip Showcase */}
      {cutaway && (
        <Sequence from={dropFrame}>
          <AbsoluteFill
            style={{
              backgroundColor: '#05070c',
              transform: `translate(${shake.dx.toFixed(1)}px, ${shake.dy.toFixed(1)}px) scale(${(1 + beatPulse * 0.016).toFixed(4)})`,
            }}
          >
            {/* Blurred dark ambient full-height backdrop */}
            <OffthreadVideo
              src={staticFile(cutaway.src)}
              startFrom={Math.max(0, Math.round((cutaway.clipOffsetS ?? 0) * fps))}
              muted
              style={{
                position: 'absolute',
                left: '50%',
                top: '50%',
                height: '100%',
                width: 'auto',
                minWidth: '100%',
                transform: 'translate(-50%, -50%) scale(1.15)',
                filter: 'blur(30px) brightness(0.28) contrast(1.18) saturate(1.15)',
                objectFit: 'cover',
              }}
            />

            {/* Gameplay only (no text above/below) with moody darkish Phonk filter */}
            <div
              style={{
                position: 'absolute',
                left: 0,
                top: 640,
                width: CANVAS_WIDTH,
                height: 608,
                overflow: 'hidden',
                boxShadow: `0 0 ${32 + beatPulse * 26}px rgba(0,0,0,0.85)`,
              }}
            >
              <OffthreadVideo
                src={staticFile(cutaway.src)}
                startFrom={Math.max(0, Math.round((cutaway.clipOffsetS ?? 0) * fps))}
                muted
                style={{
                  width: '100%',
                  height: '100%',
                  objectFit: 'cover',
                  filter: 'brightness(0.76) contrast(1.18) saturate(1.12)',
                }}
              />
              {/* Darkish moody vignette overlay */}
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  background:
                    'radial-gradient(circle at 50% 48%, rgba(0,0,0,0.06) 32%, rgba(0,0,0,0.48) 100%)',
                  pointerEvents: 'none',
                }}
              />
            </div>

            {/* White-Crimson Beat Drop Impact Flash */}
            {cutawayFlash > 0 && (
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  background: 'radial-gradient(circle, rgba(255,255,255,0.85) 0%, rgba(239,68,68,0.6) 100%)',
                  opacity: cutawayFlash * 0.75,
                  pointerEvents: 'none',
                }}
              />
            )}
          </AbsoluteFill>
        </Sequence>
      )}
    </AbsoluteFill>
  );
};
