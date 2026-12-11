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

      {/* Shared World Camera Group with Whip-Zoom & Impact Shake */}
      {!inCutaway && (
        <>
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
            {/* Blurred ambient full-height backdrop */}
            <OffthreadVideo
              src={staticFile(cutaway.src)}
              muted
              style={{
                position: 'absolute',
                left: '50%',
                top: '50%',
                height: '100%',
                width: 'auto',
                minWidth: '100%',
                transform: 'translate(-50%, -50%) scale(1.15)',
                filter: 'blur(26px) brightness(0.42) saturate(1.25)',
                objectFit: 'cover',
              }}
            />

            {/* Top Phonk Drop Header */}
            <div
              style={{
                position: 'absolute',
                top: 230,
                left: 0,
                right: 0,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: 10,
              }}
            >
              <div
                style={{
                  fontFamily: 'Anton, Impact, sans-serif',
                  fontSize: 64,
                  letterSpacing: 2,
                  color: '#ffffff',
                  textShadow:
                    '0 4px 0 #000, -3px -3px 0 #000, 3px -3px 0 #000, -3px 3px 0 #000, 3px 3px 0 #000, 0 0 24px rgba(255,60,60,0.65)',
                }}
              >
                {cutaway.topTag ?? 'WATCH THE ACE'}
              </div>
            </div>

            {/* Razor-sharp uncropped 16:9 gameplay hero */}
            <div
              style={{
                position: 'absolute',
                left: 0,
                top: 640,
                width: CANVAS_WIDTH,
                height: 608,
                overflow: 'hidden',
                borderTop: `4px solid rgba(255,60,60,${0.55 + beatPulse * 0.45})`,
                borderBottom: `4px solid rgba(61,217,182,${0.55 + beatPulse * 0.45})`,
                boxShadow: `0 0 ${28 + beatPulse * 28}px rgba(255,60,60,${0.32 + beatPulse * 0.35})`,
              }}
            >
              <OffthreadVideo
                src={staticFile(cutaway.src)}
                muted
                style={{
                  width: '100%',
                  height: '100%',
                  objectFit: 'cover',
                }}
              />
            </div>

            {/* Bottom Live Kill Counter Badge */}
            {activeKillTag && (
              <div
                style={{
                  position: 'absolute',
                  top: 1360,
                  left: 0,
                  right: 0,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  gap: 6,
                }}
              >
                <div
                  style={{
                    fontFamily: 'Anton, Impact, sans-serif',
                    fontSize: 82,
                    lineHeight: 1.0,
                    letterSpacing: 2,
                    color: activeKillTag.gold ? '#FFD700' : '#FF3C3C',
                    textShadow:
                      '0 5px 0 #000, -4px -4px 0 #000, 4px -4px 0 #000, -4px 4px 0 #000, 4px 4px 0 #000',
                    transform: `scale(${(1 + beatPulse * 0.05).toFixed(4)})`,
                  }}
                >
                  {activeKillTag.title}
                </div>
                {activeKillTag.subtitle && (
                  <div
                    style={{
                      fontFamily: 'Anton, Impact, sans-serif',
                      fontSize: 40,
                      letterSpacing: 1.5,
                      color: '#f8fafc',
                      textShadow: '0 3px 0 #000, -2px -2px 0 #000, 2px 2px 0 #000',
                    }}
                  >
                    {activeKillTag.subtitle}
                  </div>
                )}
              </div>
            )}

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
