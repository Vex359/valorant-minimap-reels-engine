import React from 'react';
import {AbsoluteFill, Img, staticFile} from 'remotion';

export interface ReelThumbnailProps {
  mapId: string;
  heroSrc: string;
  agent: string;
  player: string;
  teamTag: string;
  scoreBadge: string;
  topLine: string;
  highlightLine: string;
  victims: string[];
  tagLine: string;
  badgeSuffix?: string;
  highlightFontSize?: number;
  accentColor?: string;
  mapFocusOrigin?: [number, number];
  mapVectorLine?: [number, number, number, number];
  mapKillMarkers?: [number, number][];
}

export const ReelThumbnail: React.FC<ReelThumbnailProps> = ({
  mapId,
  heroSrc,
  agent,
  player,
  teamTag,
  scoreBadge,
  topLine,
  highlightLine,
  victims,
  tagLine,
  badgeSuffix = '4K',
  highlightFontSize = 142,
  accentColor = '#38bdf8',
  mapFocusOrigin = [36, 57],
  mapVectorLine = [36, 57, 49, 52],
  mapKillMarkers = [
    [43, 58],
    [38.5, 58],
    [41.5, 58],
    [49.5, 51.5],
  ],
}) => {
  return (
    <AbsoluteFill
      style={{
        backgroundColor: '#050b14',
        fontFamily: 'ThumbAnton, Anton, Impact, sans-serif',
        overflow: 'hidden',
      }}
    >
      <style>{`
        @font-face {
          font-family: 'ThumbAnton';
          src: url('${staticFile('fonts/Anton-Regular.ttf')}') format('truetype');
          font-weight: 400;
          font-style: normal;
        }
      `}</style>
      {/* Blurred electric Overdrive background texture */}
      <Img
        src={staticFile(heroSrc)}
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          filter: 'blur(26px) brightness(0.28) saturate(1.4)',
          transform: 'scale(1.12)',
        }}
      />

      {/* Deep tactical gradient & Haven Blueprint watermark */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          background:
            'radial-gradient(circle at 50% 44%, rgba(56,189,248,0.22) 0%, rgba(10,20,36,0.72) 48%, rgba(4,8,16,0.96) 100%)',
        }}
      />
      <Img
        src={staticFile(`assets/maps/${mapId}/blueprint.png`)}
        style={{
          position: 'absolute',
          left: '50%',
          top: '48%',
          width: 1240,
          height: 1240,
          opacity: 0.17,
          transform: 'translate(-50%, -50%) rotate(-9deg)',
          filter: 'brightness(1.3) drop-shadow(0 0 24px rgba(56,189,248,0.45))',
        }}
      />

      {/* Diagonal crimson-cyan esports aura streaks */}
      <div
        style={{
          position: 'absolute',
          left: -180,
          top: 320,
          width: 1440,
          height: 12,
          background:
            'linear-gradient(90deg, rgba(239,68,68,0), rgba(239,68,68,0.65), rgba(56,189,248,0.75), rgba(56,189,248,0))',
          transform: 'rotate(-7deg)',
          filter: 'blur(4px)',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: -180,
          bottom: 340,
          width: 1440,
          height: 12,
          background:
            'linear-gradient(90deg, rgba(56,189,248,0), rgba(56,189,248,0.75), rgba(255,215,0,0.65), rgba(239,68,68,0))',
          transform: 'rotate(-7deg)',
          filter: 'blur(4px)',
        }}
      />

      {/* SAFE CENTER STACK (fits 9:16 full AND 4:5 / 1:1 grid crop cleanly) */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          padding: '0 44px',
        }}
      >
        {/* Top Match & Deficit Pill */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            padding: '10px 28px',
            borderRadius: 999,
            background: 'rgba(6, 13, 24, 0.88)',
            border: '2px solid rgba(56, 189, 248, 0.72)',
            boxShadow: '0 10px 30px rgba(0,0,0,0.65), 0 0 24px rgba(56,189,248,0.35)',
            marginBottom: 24,
          }}
        >
          <span
            style={{
              width: 14,
              height: 14,
              borderRadius: '50%',
              backgroundColor: '#ef4444',
              boxShadow: '0 0 12px #ef4444',
            }}
          />
          <span
            style={{
              color: '#f8fafc',
              fontSize: 32,
              letterSpacing: 3,
              textTransform: 'uppercase',
            }}
          >
            {scoreBadge}
          </span>
          <span
            style={{
              width: 14,
              height: 14,
              borderRadius: '50%',
              backgroundColor: '#3dd9b6',
              boxShadow: '0 0 12px #3dd9b6',
            }}
          />
        </div>

        {/* Bold Two-Line Hype Headline */}
        <div
          style={{
            textAlign: 'center',
            lineHeight: 0.94,
            transform: 'rotate(-2deg)',
            marginBottom: 34,
          }}
        >
          <div
            style={{
              fontSize: 108,
              color: '#ffffff',
              letterSpacing: 3,
              WebkitTextStroke: '3px #050a12',
              textShadow: '0 10px 26px rgba(0,0,0,0.92), 0 0 36px rgba(255,255,255,0.2)',
            }}
          >
            {topLine}
          </div>
          <div
            style={{
              fontSize: highlightFontSize,
              color: '#ffd700',
              letterSpacing: 4,
              WebkitTextStroke: '4px #050a12',
              textShadow:
                '0 12px 30px rgba(0,0,0,0.95), 0 0 42px rgba(255,215,0,0.55), 0 0 80px rgba(56,189,248,0.45)',
            }}
          >
            {highlightLine}
          </div>
        </div>

        {/* Hero Frame Card + Floating Haven Blueprint Minimap & BuZz Portrait */}
        <div
          style={{
            position: 'relative',
            width: 970,
            height: 556,
            marginBottom: 46,
          }}
        >
          {/* Main Tilted Overdrive Action Window */}
          <div
            style={{
              position: 'relative',
              width: '100%',
              height: '100%',
              borderRadius: 28,
              overflow: 'hidden',
              border: '5px solid #38bdf8',
              boxShadow:
                '0 28px 65px rgba(0,0,0,0.92), 0 0 48px rgba(56,189,248,0.55)',
              transform: 'rotate(-1.2deg)',
            }}
          >
            <Img
              src={staticFile(heroSrc)}
              style={{
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                transform: 'scale(1.16)',
              }}
            />
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background:
                  'linear-gradient(180deg, rgba(0,0,0,0.12) 0%, rgba(0,0,0,0) 45%, rgba(4,10,20,0.72) 100%)',
              }}
            />
          </div>

          {/* Floating Tactical Haven Minimap Card (Top Right) */}
          <div
            style={{
              position: 'absolute',
              right: -18,
              top: -42,
              width: 248,
              height: 248,
              borderRadius: 24,
              backgroundColor: 'rgba(6, 15, 28, 0.94)',
              border: '3px solid #3dd9b6',
              boxShadow:
                '0 18px 40px rgba(0,0,0,0.9), 0 0 28px rgba(61,217,182,0.45)',
              transform: 'rotate(5deg)',
              overflow: 'hidden',
              padding: 8,
            }}
          >
            <Img
              src={staticFile(`assets/maps/${mapId}/minimap.png`)}
              style={{width: '100%', height: '100%', objectFit: 'contain'}}
            />
            {/* Glowing SVG Kill Vector & Red X Markers inside Mid Doors -> Courtyard */}
            <svg
              viewBox="0 0 100 100"
              style={{position: 'absolute', inset: 8, width: 'calc(100% - 16px)', height: 'calc(100% - 16px)'}}
            >
              <line
                x1={mapVectorLine[0]}
                y1={mapVectorLine[1]}
                x2={mapVectorLine[2]}
                y2={mapVectorLine[3]}
                stroke={accentColor}
                strokeWidth="2.8"
                strokeLinecap="round"
              />
              <circle
                cx={mapFocusOrigin[0]}
                cy={mapFocusOrigin[1]}
                r="4.5"
                fill="#3dd9b6"
                stroke="#ffffff"
                strokeWidth="1.5"
              />
              {mapKillMarkers.map(([cx, cy], idx) => (
                <g key={idx}>
                  <line x1={cx - 3} y1={cy - 3} x2={cx + 3} y2={cy + 3} stroke="#ef4444" strokeWidth="2.2" />
                  <line x1={cx + 3} y1={cy - 3} x2={cx - 3} y2={cy + 3} stroke="#ef4444" strokeWidth="2.2" />
                </g>
              ))}
            </svg>
          </div>

          {/* Floating Hero Agent Portrait + 4K Badge (Bottom Left) */}
          <div
            style={{
              position: 'absolute',
              left: -16,
              bottom: -44,
              display: 'flex',
              alignItems: 'flex-end',
              gap: 16,
            }}
          >
            <div
              style={{
                width: 220,
                height: 220,
                borderRadius: '50%',
                background: 'radial-gradient(circle, #1e3a5f 0%, #07111f 100%)',
                border: '6px solid #3dd9b6',
                boxShadow:
                  '0 18px 42px rgba(0,0,0,0.95), 0 0 36px rgba(56,189,248,0.65)',
                overflow: 'hidden',
              }}
            >
              <Img
                src={staticFile(`assets/agents/${agent}.png`)}
                style={{width: '100%', height: '100%', objectFit: 'cover'}}
              />
            </div>

            <div
              style={{
                background: 'linear-gradient(135deg, #ef4444 0%, #b91c1c 100%)',
                border: '3px solid #ffd700',
                borderRadius: 18,
                padding: '8px 24px',
                marginBottom: 14,
                boxShadow: '0 12px 32px rgba(0,0,0,0.85), 0 0 24px rgba(239,68,68,0.55)',
                transform: 'rotate(-2deg)',
              }}
            >
              <span
                style={{
                  color: '#ffffff',
                  fontSize: 54,
                  letterSpacing: 3,
                  WebkitTextStroke: '1.5px #050a12',
                }}
              >
                {teamTag} {player} · {badgeSuffix}
              </span>
            </div>
          </div>

          {/* 4 Victim Portraits with Red X Overlay (Bottom Right) */}
          <div
            style={{
              position: 'absolute',
              right: 12,
              bottom: -36,
              display: 'flex',
              gap: 10,
              padding: '10px 14px',
              borderRadius: 20,
              backgroundColor: 'rgba(6, 12, 22, 0.92)',
              border: '2px solid rgba(239,68,68,0.75)',
              boxShadow: '0 14px 32px rgba(0,0,0,0.9)',
            }}
          >
            {victims.map((v, i) => (
              <div
                key={`${v}-${i}`}
                style={{
                  position: 'relative',
                  width: 68,
                  height: 68,
                  borderRadius: '50%',
                  overflow: 'hidden',
                  border: '2.5px solid #ef4444',
                  backgroundColor: '#111827',
                }}
              >
                <Img
                  src={staticFile(`assets/agents/${v}.png`)}
                  style={{
                    width: '100%',
                    height: '100%',
                    objectFit: 'cover',
                    filter: 'grayscale(0.55) brightness(0.72)',
                  }}
                />
                <svg
                  viewBox="0 0 40 40"
                  style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}
                >
                  <line x1="8" y1="8" x2="32" y2="32" stroke="#ef4444" strokeWidth="4.5" strokeLinecap="round" />
                  <line x1="32" y1="8" x2="8" y2="32" stroke="#ef4444" strokeWidth="4.5" strokeLinecap="round" />
                </svg>
              </div>
            ))}
          </div>
        </div>

        {/* Bottom Punch Tagline */}
        <div
          style={{
            marginTop: 22,
            padding: '10px 32px',
            borderRadius: 14,
            background: 'rgba(6, 14, 26, 0.86)',
            border: '2px solid rgba(255, 215, 0, 0.72)',
            boxShadow: '0 10px 28px rgba(0,0,0,0.8)',
          }}
        >
          <span
            style={{
              color: '#f8fafc',
              fontSize: 40,
              letterSpacing: 3,
              textTransform: 'uppercase',
            }}
          >
            {tagLine}
          </span>
        </div>
      </div>
    </AbsoluteFill>
  );
};
