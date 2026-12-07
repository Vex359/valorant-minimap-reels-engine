import React from 'react';
import {
  ActorTrack,
  CaptionSegment,
  RoundData,
  RoundEvent,
  TimeRemapKeyframe,
} from '../types/schema';
import {
  clamp,
  easeOutBackSnap,
  roundTimeToEditTime,
  ShakeOffset,
} from '../engine/timeline';

interface Props {
  roundMeta: RoundData['meta'];
  teams: RoundData['teams'];
  tracks: ActorTrack[];
  events: RoundEvent[];
  timeRemap: TimeRemapKeyframe[];
  caption: (CaptionSegment & {popScale?: number}) | null;
  shake: ShakeOffset;
  editT: number;
  durationSeconds: number;
  blueprintBlend: number;
  aliveAttackers: number;
  aliveDefenders: number;
}

function renderRichCaptionText(text: string): React.ReactNode {
  // Words prefixed with * render in hot tactical red/amber emphasis
  const tokens = text.split(/(\s+)/);
  return tokens.map((tok, i) => {
    if (tok.startsWith('*') && tok.length > 1) {
      return (
        <span
          key={i}
          style={{
            color: '#f87171',
            textShadow: '0 0 18px rgba(239, 68, 68, 0.55)',
            fontWeight: 900,
          }}
        >
          {tok.slice(1)}
        </span>
      );
    }
    return <React.Fragment key={i}>{tok}</React.Fragment>;
  });
}

export const CaptionsAndHudLayer: React.FC<Props> = ({
  roundMeta,
  teams,
  tracks,
  events,
  timeRemap,
  caption,
  shake,
  editT,
  durationSeconds,
  blueprintBlend,
  aliveAttackers,
  aliveDefenders,
}) => {
  const showFanNotice = editT >= durationSeconds - 2.6;
  const noticeAlpha = showFanNotice
    ? clamp((editT - (durationSeconds - 2.6)) / 0.3, 0, 1)
    : 0;

  const trackById: Record<string, ActorTrack> = {};
  for (const t of tracks) trackById[t.actor] = t;

  // Resolve live tactical killfeed items visible around editT
  const activeKills = events
    .filter((e) => e.kind === 'kill' && e.victim)
    .map((e) => ({
      event: e,
      killEditT: roundTimeToEditTime(e.t, timeRemap),
    }))
    .filter(
      (item): item is {event: RoundEvent; killEditT: number} =>
        item.killEditT !== null &&
        editT >= item.killEditT &&
        editT <= item.killEditT + 1.85
    )
    .slice(-3);

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        pointerEvents: 'none',
        fontFamily: 'Inter, "Segoe UI", Roboto, system-ui, sans-serif',
      }}
    >
      {/* Screen-space Violent Combat Edge Impact Vignette on kills / wall slams */}
      {shake.flashColor && shake.flashAlpha > 0.01 && (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            boxShadow: `inset 0 0 155px 38px ${shake.flashColor}`,
            opacity: shake.flashAlpha,
          }}
        />
      )}

      {/* Top vignette */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          height: 235,
          background:
            'linear-gradient(180deg, rgba(4,8,13,0.94) 0%, rgba(4,8,13,0.58) 64%, rgba(4,8,13,0) 100%)',
        }}
      />

      {/* Bottom vignette */}
      <div
        style={{
          position: 'absolute',
          bottom: 0,
          left: 0,
          right: 0,
          height: 520,
          background:
            'linear-gradient(0deg, rgba(4,8,13,0.96) 0%, rgba(4,8,13,0.74) 58%, rgba(4,8,13,0) 100%)',
        }}
      />

      {/* Top Match Context Bar */}
      <div
        style={{
          position: 'absolute',
          top: 64,
          left: 44,
          right: 44,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 10,
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 18,
            padding: '12px 26px',
            borderRadius: 12,
            backgroundColor: 'rgba(8, 15, 23, 0.92)',
            border: '1.5px solid rgba(239, 68, 68, 0.35)',
            boxShadow: '0 12px 32px rgba(0,0,0,0.6)',
          }}
        >
          <div style={{display: 'flex', alignItems: 'center', gap: 10}}>
            <span
              style={{
                width: 13,
                height: 13,
                borderRadius: '50%',
                backgroundColor: teams.attacker.color,
                boxShadow: `0 0 12px ${teams.attacker.color}`,
              }}
            />
            <span
              style={{
                color: '#f8fafc',
                fontWeight: 900,
                fontSize: 24,
                letterSpacing: 0.9,
              }}
            >
              {teams.attacker.code}
            </span>
            <span
              style={{
                color: '#fca5a5',
                fontWeight: 800,
                fontSize: 19,
              }}
            >
              {aliveAttackers}v{aliveDefenders}
            </span>
          </div>

          <div
            style={{
              width: 1,
              height: 22,
              backgroundColor: 'rgba(148, 163, 184, 0.3)',
            }}
          />

          <div
            style={{
              color: '#e2e8f0',
              fontSize: 19,
              fontWeight: 700,
              letterSpacing: 0.8,
              textTransform: 'uppercase',
            }}
          >
            {roundMeta.mapId} · R{roundMeta.roundNumber} ({roundMeta.scoreBefore})
          </div>

          <div
            style={{
              width: 1,
              height: 22,
              backgroundColor: 'rgba(148, 163, 184, 0.3)',
            }}
          />

          <div style={{display: 'flex', alignItems: 'center', gap: 10}}>
            <span
              style={{
                color: '#f8fafc',
                fontWeight: 900,
                fontSize: 24,
                letterSpacing: 0.9,
              }}
            >
              {teams.defender.code}
            </span>
            <span
              style={{
                width: 13,
                height: 13,
                borderRadius: '50%',
                backgroundColor: teams.defender.color,
                boxShadow: `0 0 12px ${teams.defender.color}`,
              }}
            />
          </div>
        </div>

        {blueprintBlend > 0.35 && (
          <div
            style={{
              opacity: blueprintBlend,
              padding: '5px 16px',
              borderRadius: 999,
              backgroundColor: 'rgba(17, 72, 77, 0.9)',
              border: '1.5px solid #48c9e8',
              color: '#e0f2fe',
              fontSize: 15,
              fontWeight: 800,
              letterSpacing: 1.8,
              textTransform: 'uppercase',
            }}
          >
            Tactical Breakdown · Patch {roundMeta.mapPatch}
          </div>
        )}
      </div>

      {/* Valorant-Style Live Combat Killfeed Stack (Upper-Right under header) */}
      {activeKills.length > 0 && (
        <div
          style={{
            position: 'absolute',
            top: 158,
            right: 42,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'flex-end',
            gap: 8,
          }}
        >
          {activeKills.map(({event, killEditT}) => {
            const killer = trackById[event.actor];
            const victim = event.victim ? trackById[event.victim] : undefined;
            if (!killer || !victim) return null;
            const dt = editT - killEditT;
            const slide = dt < 0.12 ? easeOutBackSnap(dt / 0.12) : 1;
            const fadeOut =
              dt > 1.55 ? clamp((1.85 - dt) / 0.3, 0, 1) : 1;
            const killerColor =
              killer.team === 'attacker'
                ? teams.attacker.color
                : teams.defender.color;
            const victimColor =
              victim.team === 'attacker'
                ? teams.attacker.color
                : teams.defender.color;

            return (
              <div
                key={event.id}
                style={{
                  transform: `translateX(${(1 - slide) * 90}px)`,
                  opacity: fadeOut,
                  display: 'flex',
                  alignItems: 'center',
                  gap: 10,
                  padding: '7px 15px',
                  borderRadius: 8,
                  backgroundColor: 'rgba(9, 14, 22, 0.92)',
                  borderLeft: `4px solid ${killerColor}`,
                  borderRight: `2px solid ${victimColor}`,
                  boxShadow: '0 8px 22px rgba(0,0,0,0.65)',
                }}
              >
                <span
                  style={{
                    color: killerColor,
                    fontWeight: 800,
                    fontSize: 18,
                  }}
                >
                  {killer.player}
                </span>
                <span
                  style={{
                    color: '#fde047',
                    fontWeight: 900,
                    fontSize: 16,
                    letterSpacing: 0.5,
                  }}
                >
                  {event.headshot !== false ? '⌖ HS' : '︻デ═一'}
                </span>
                <span
                  style={{
                    color: victimColor,
                    fontWeight: 800,
                    fontSize: 18,
                    textDecoration: 'line-through',
                  }}
                >
                  {victim.player}
                </span>
              </div>
            );
          })}
        </div>
      )}

      {/* Snappy Combat Captions in safe phone zone (y = 1440..1590) */}
      {caption && (
        <div
          style={{
            position: 'absolute',
            left: 52,
            right: 52,
            top: 1440,
            display: 'flex',
            justifyContent: 'center',
          }}
        >
          <div
            style={{
              maxWidth: 950,
              transform: `scale(${(caption.popScale ?? 1).toFixed(3)})`,
              padding: '18px 30px',
              borderRadius: 16,
              backgroundColor: 'rgba(7, 12, 19, 0.92)',
              border: '1.5px solid rgba(239, 68, 68, 0.32)',
              boxShadow: '0 16px 40px rgba(0, 0, 0, 0.72)',
              color: '#f8fafc',
              fontSize: 38,
              lineHeight: 1.3,
              fontWeight: 800,
              textAlign: 'center',
              letterSpacing: -0.2,
            }}
          >
            {renderRichCaptionText(caption.text)}
          </div>
        </div>
      )}

      {/* Riot Games Legal Jibber Jabber fan-content notice on closing hold */}
      {noticeAlpha > 0.01 && (
        <div
          style={{
            position: 'absolute',
            left: 72,
            right: 72,
            bottom: 64,
            opacity: noticeAlpha * 0.72,
            color: '#94a3b8',
            fontSize: 15,
            lineHeight: 1.35,
            textAlign: 'center',
          }}
        >
          {roundMeta.event} · Created under Riot Games&apos; &ldquo;Legal Jibber Jabber&rdquo;
          policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.
        </div>
      )}
    </div>
  );
};
