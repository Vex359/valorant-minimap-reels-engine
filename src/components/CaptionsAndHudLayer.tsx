import React from 'react';
import {staticFile} from 'remotion';
import {
  ActorTrack,
  CaptionSegment,
  RoundData,
  RoundEvent,
  TimeRemapKeyframe,
  WordTiming,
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
  wordCaptions?: WordTiming[];
  shake: ShakeOffset;
  editT: number;
  durationSeconds: number;
  blueprintBlend: number;
  aliveAttackers: number;
  aliveDefenders: number;
}

/**
 * Exact PeakCut "Hype" subtitle grouping (_groups with per = 2):
 * - Max 2 words per phrase (or 1 if combined chars > 16, gap > 0.45s, or sentence-ending punctuation)
 * - ALL CAPS, strips trailing commas/periods/semicolons
 */
interface HypeGroup {
  words: (WordTiming & {display: string})[];
  gStart: number;
  gEnd: number;
}

function buildHypeGroups(rawWords: WordTiming[]): HypeGroup[] {
  const cleaned = rawWords
    .map((w) => ({
      ...w,
      display: w.w.replace(/[.,;:]+$/g, '').toUpperCase(),
    }))
    .filter((w) => w.display.length > 0);

  const groups: WordTiming[][] = [];
  let cur: (WordTiming & {display: string})[] = [];

  for (const w of cleaned) {
    if (cur.length > 0) {
      const prev = cur[cur.length - 1];
      const charSum = cur.reduce((acc, x) => acc + x.w.length, 0) + w.w.length;
      const pauseGap = w.s - prev.e > 0.45;
      const sentenceEnd = /[.?!]$/.test(prev.w);
      if (cur.length >= 2 || charSum > 16 || pauseGap || sentenceEnd) {
        groups.push(cur);
        cur = [];
      }
    }
    cur.push(w);
  }
  if (cur.length > 0) groups.push(cur);

  return groups.map((g, gi) => {
    const gStart = Math.max(0, g[0].s);
    const nextStart =
      gi + 1 < groups.length ? groups[gi + 1][0].s : g[g.length - 1].e + 0.35;
    const gEnd = Math.min(g[g.length - 1].e + 0.25, nextStart);
    return {
      words: g as (WordTiming & {display: string})[],
      gStart,
      gEnd,
    };
  });
}

/**
 * Exact PeakCut "Hype" pop curve (pop: 114):
 * - Waiting (t < a): scale 1.0, base color (#FFFFFF or #FFD700 if key)
 * - Spoken (a <= t < b): active #FF3C3C, 0->90ms ramps 0.94 -> p, 90->200ms settles p -> (p - 0.05)
 * - After (t >= b): base color, 0->90ms eases (p - 0.05) -> 1.00
 */
function resolveHypeWordState(
  editT: number,
  a: number,
  b: number,
  wordLen: number,
  isKey?: boolean
): {color: string; scale: number; zIndex: number} {
  const baseColor = isKey ? '#FFD700' : '#FFFFFF';
  // Long words grow slightly less so neighbors never collide
  const estWidthPx = Math.max(80, wordLen * 62);
  const p = Math.max(1.04, Math.min(1.14, 1.0 + 2200 / (estWidthPx * 100)));
  const settle = p - 0.05;

  if (editT < a) {
    return {color: baseColor, scale: 1.0, zIndex: 1};
  }
  if (editT < b) {
    const ms = (editT - a) * 1000;
    let scale = settle;
    if (ms < 90) {
      scale = 0.94 + (p - 0.94) * (ms / 90);
    } else if (ms < 200) {
      scale = p - (p - settle) * ((ms - 90) / 110);
    }
    return {color: '#FF3C3C', scale, zIndex: 2};
  }

  const afterMs = (editT - b) * 1000;
  const scale =
    afterMs < 90 ? settle - (settle - 1.0) * (afterMs / 90) : 1.0;
  return {color: baseColor, scale, zIndex: 1};
}

export const CaptionsAndHudLayer: React.FC<Props> = ({
  roundMeta,
  teams,
  tracks,
  events,
  timeRemap,
  caption,
  wordCaptions,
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

  const hypeGroups = React.useMemo(
    () => (wordCaptions && wordCaptions.length > 0 ? buildHypeGroups(wordCaptions) : []),
    [wordCaptions]
  );

  const activeGroup = hypeGroups.find(
    (g) => editT >= g.gStart && editT <= g.gEnd
  );

  // Shrink font only if a 2-word phrase would exceed CAP_MAX_W (960px)
  const totalChars = activeGroup
    ? activeGroup.words.reduce((acc, w) => acc + w.display.length, 0) +
      (activeGroup.words.length - 1)
    : 0;
  const hypeFontSize =
    totalChars > 13 ? Math.max(82, Math.round(122 * (13 / totalChars))) : 122;

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        pointerEvents: 'none',
        fontFamily: 'Inter, "Segoe UI", Roboto, system-ui, sans-serif',
      }}
    >
      {/* Embed PeakCut's Anton font cleanly */}
      <style>{`
        @font-face {
          font-family: 'PeakCutAnton';
          src: url('${staticFile('fonts/Anton-Regular.ttf')}') format('truetype');
          font-weight: 400;
          font-style: normal;
        }
      `}</style>

      {/* Screen-space Violent Combat Edge Impact Vignette */}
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

      {/* Bottom vignette (keeps floating Anton letters crisp over dark background) */}
      <div
        style={{
          position: 'absolute',
          bottom: 0,
          left: 0,
          right: 0,
          height: 460,
          background:
            'linear-gradient(0deg, rgba(4,8,13,0.92) 0%, rgba(4,8,13,0.58) 55%, rgba(4,8,13,0) 100%)',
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

      {/* Live Combat Killfeed Stack */}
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

      {/* PeakCut "Hype" Subtitles: 1-2 words at a time, Anton font, ZERO box, active #FF3C3C pop + #FFD700 keywords */}
      {activeGroup ? (
        <div
          style={{
            position: 'absolute',
            left: 60,
            right: 60,
            top: 1460,
            height: 180,
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            gap: Math.round(hypeFontSize * 0.34),
          }}
        >
          {activeGroup.words.map((w, idx) => {
            const a = Math.max(activeGroup.gStart, w.s);
            const b =
              idx + 1 < activeGroup.words.length
                ? activeGroup.words[idx + 1].s
                : activeGroup.gEnd;
            const state = resolveHypeWordState(
              editT,
              a,
              b,
              w.display.length,
              w.key
            );
            return (
              <span
                key={`${w.s}-${idx}`}
                style={{
                  position: 'relative',
                  display: 'inline-block',
                  zIndex: state.zIndex,
                  fontFamily: "'PeakCutAnton', Impact, sans-serif",
                  fontSize: hypeFontSize,
                  lineHeight: 1.0,
                  letterSpacing: 1.5,
                  color: state.color,
                  WebkitTextStroke: '14px #000000',
                  paintOrder: 'stroke fill',
                  textShadow: '0 6px 14px rgba(0, 0, 0, 0.85)',
                  transform: `scale(${state.scale.toFixed(3)})`,
                  transformOrigin: 'center center',
                  whiteSpace: 'nowrap',
                }}
              >
                {w.display}
              </span>
            );
          })}
        </div>
      ) : (
        caption &&
        wordCaptions === undefined && (
          <div
            style={{
              position: 'absolute',
              left: 60,
              right: 60,
              top: 1460,
              textAlign: 'center',
              fontFamily: "'PeakCutAnton', Impact, sans-serif",
              fontSize: 96,
              color: '#FFFFFF',
              WebkitTextStroke: '12px #000000',
              paintOrder: 'stroke fill',
            }}
          >
            {caption.text.replace(/\*/g, '').toUpperCase()}
          </div>
        )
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
