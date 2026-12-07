import React from 'react';
import {AbsoluteFill, Audio, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {ReelEditData, RoundData} from '../types/schema';
import {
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
          <BaseMapLayer
            mapId={round.meta.mapId}
            mapPatch={round.meta.mapPatch}
          />

          <UtilityLayer
            events={round.events}
            roundT={roundT}
            attackerColor={round.teams.attacker.color}
            defenderColor={round.teams.defender.color}
            opacity={markerOpacity}
          />

          <BlueprintLayer
            mapId={round.meta.mapId}
            mapPatch={round.meta.mapPatch}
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
    </AbsoluteFill>
  );
};
