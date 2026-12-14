import React from 'react';
import {
  AbsoluteFill,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {HookClipConfig} from '../types/schema';
import {CANVAS_WIDTH} from '../engine/coordinates';
import {clamp, easeOutBackSnap} from '../engine/timeline';

interface HookClipLayerProps {
  hook: HookClipConfig;
}

function renderStyledTokens(text: string, keyColor: string) {
  return text.split(/\s+/).filter(Boolean).map((tok, i) => {
    const isKey = tok.startsWith('*');
    const clean = tok.replace(/^\*/, '').toUpperCase();
    return (
      <span
        key={`${clean}-${i}`}
        style={{
          color: isKey ? keyColor : '#FFFFFF',
          marginRight: 18,
          display: 'inline-block',
        }}
      >
        {clean}
      </span>
    );
  });
}

export const HookClipLayer: React.FC<HookClipLayerProps> = ({hook}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const editT = frame / fps;
  const dur = Math.max(0.5, hook.endT - hook.startT);
  const progress = clamp((editT - hook.startT) / dur, 0, 1);

  const fromF = Math.round(hook.startT * fps);
  const durF = Math.max(1, Math.round(dur * fps));
  const clipFromF = Math.max(0, Math.round(hook.clipOffsetS * fps));
  const rate = hook.playbackRate ?? 1;

  // Dynamic entrance pop + slow zoom-in + crisp rewind flash at end
  const popScale = editT - hook.startT < 0.16 ? 0.9 + 0.1 * easeOutBackSnap((editT - hook.startT) / 0.16) : 1;
  const clipZoom = 1.0 + progress * 0.055;
  const bottomPulse = 1.0 + 0.03 * Math.sin(editT * 7.5);
  const endFlash = clamp((editT - (hook.endT - 0.14)) / 0.14, 0, 1);

  const topCleanLen = hook.topText.replace(/\*/g, '').length;
  const topFontSize = topCleanLen > 28 ? 74 : topCleanLen > 20 ? 84 : 94;
  const bottomText = hook.bottomText ?? 'EXPLANATION INCOMING...';

  return (
    <Sequence from={fromF} durationInFrames={durF}>
      <AbsoluteFill style={{backgroundColor: '#05080f', overflow: 'hidden'}}>
        <style>{`
          @font-face {
            font-family: 'HookAnton';
            src: url('${staticFile('fonts/Anton-Regular.ttf')}') format('truetype');
            font-weight: 400;
            font-style: normal;
          }
        `}</style>

        {/* Blurred full-bleed ambient clip background */}
        <OffthreadVideo
          src={staticFile(hook.src)}
          startFrom={clipFromF}
          playbackRate={rate}
          muted
          style={{
            position: 'absolute',
            left: '50%',
            top: '50%',
            height: '100%',
            width: 'auto',
            minWidth: '100%',
            transform: 'translate(-50%, -50%) scale(1.18)',
            filter: 'blur(30px) brightness(0.3) contrast(1.18) saturate(1.22)',
            objectFit: 'cover',
          }}
        />

        {/* Soft gradient vignette framing above/below hook typography */}
        <div
          style={{
            position: 'absolute',
            inset: 0,
            background:
              'linear-gradient(180deg, rgba(4,8,16,0.72) 0%, rgba(4,8,16,0.18) 32%, rgba(4,8,16,0.18) 68%, rgba(4,8,16,0.82) 100%)',
            pointerEvents: 'none',
          }}
        />

        {/* Above-clip bold viral hook text */}
        <div
          style={{
            position: 'absolute',
            left: 52,
            right: 52,
            top: 250,
            height: 350,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            textAlign: 'center',
            transform: `scale(${popScale.toFixed(3)})`,
          }}
        >
          <div
            style={{
              fontFamily: "'HookAnton', Impact, sans-serif",
              fontSize: topFontSize,
              lineHeight: 1.06,
              letterSpacing: 1.8,
              WebkitTextStroke: '14px #000000',
              paintOrder: 'stroke fill',
              textShadow: '0 10px 26px rgba(0, 0, 0, 0.92)',
            }}
          >
            {renderStyledTokens(hook.topText, '#FF3C3C')}
          </div>
        </div>

        {/* Centered crisp 16:9 viral gameplay clip window */}
        <div
          style={{
            position: 'absolute',
            left: 0,
            top: 636,
            width: CANVAS_WIDTH,
            height: 608,
            overflow: 'hidden',
            boxShadow: '0 0 48px rgba(0,0,0,0.92), 0 0 24px rgba(56,189,248,0.28)',
            borderTop: '3px solid rgba(255, 60, 60, 0.65)',
            borderBottom: '3px solid rgba(56, 189, 248, 0.65)',
          }}
        >
          <OffthreadVideo
            src={staticFile(hook.src)}
            startFrom={clipFromF}
            playbackRate={rate}
            muted
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
              transform: `scale(${clipZoom.toFixed(4)})`,
              filter: 'brightness(0.95) contrast(1.12) saturate(1.12)',
            }}
          />
        </div>

        {/* Below-clip curiosity kicker */}
        <div
          style={{
            position: 'absolute',
            left: 52,
            right: 52,
            top: 1300,
            height: 190,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            textAlign: 'center',
            transform: `scale(${bottomPulse.toFixed(3)})`,
          }}
        >
          <div
            style={{
              fontFamily: "'HookAnton', Impact, sans-serif",
              fontSize: 64,
              lineHeight: 1.08,
              letterSpacing: 2.2,
              WebkitTextStroke: '11px #000000',
              paintOrder: 'stroke fill',
              textShadow: '0 8px 22px rgba(0, 0, 0, 0.9)',
            }}
          >
            {renderStyledTokens(
              bottomText.includes('*') ? bottomText : `*${bottomText}`,
              '#FFD700'
            )}
          </div>
        </div>

        {/* Fast rewind flash into Part 2 animated explainer */}
        {endFlash > 0 && (
          <div
            style={{
              position: 'absolute',
              inset: 0,
              background:
                'radial-gradient(circle, rgba(255,255,255,0.9) 0%, rgba(56,189,248,0.65) 100%)',
              opacity: endFlash * 0.85,
              pointerEvents: 'none',
            }}
          />
        )}
      </AbsoluteFill>
    </Sequence>
  );
};
