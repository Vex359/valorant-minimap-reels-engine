import React from 'react';
import {Composition, Still} from 'remotion';
import {MinimapReel} from './components/MinimapReel';
import {ReelThumbnail} from './components/ReelThumbnail';
import {ReelEditData, RoundData} from './types/schema';

import pilotRoundJson from '../data/rounds/fnatic-vs-loud-lockin-r15.json';
import pilotReelJson from '../data/reels/fnatic-vs-loud-lockin-pilot.json';

import teachingRoundJson from '../data/rounds/teaching-a-fake-into-b.json';
import teachingReelJson from '../data/reels/teaching-a-fake-into-b-reel.json';

import havenRoundJson from '../data/rounds/prx-haven-omen-ace.json';
import havenReelJson from '../data/reels/prx-haven-omen-ace-reel.json';

import splitRoundJson from '../data/rounds/prx-split-yoru-ace.json';
import splitReelJson from '../data/reels/prx-split-yoru-ace-reel.json';

import ascentRoundJson from '../data/rounds/fpx-drx-ascent-r25.json';
import ascentReelJson from '../data/reels/fpx-drx-ascent-r25-reel.json';

import breezeRoundJson from '../data/rounds/edg-prx-breeze-r6.json';
import breezeReelJson from '../data/reels/edg-prx-breeze-r6-reel.json';

import t1HavenRoundJson from '../data/rounds/t1-yfp-haven-r8.json';
import t1HavenReelJson from '../data/reels/t1-yfp-haven-r8-reel.json';

import fncLoudRoundJson from '../data/rounds/fnc-loud-abyss-r25.json';
import fncLoudReelJson from '../data/reels/fnc-loud-abyss-r25-reel.json';

import loudNrgRoundJson from '../data/rounds/loud-nrg-summit-r12.json';
import loudNrgReelJson from '../data/reels/loud-nrg-summit-r12-reel.json';

import vitGeRoundJson from '../data/rounds/vit-ge-abyss-r5.json';
import vitGeReelJson from '../data/reels/vit-ge-abyss-r5-reel.json';

const pilotRound = pilotRoundJson as unknown as RoundData;
const pilotReel = pilotReelJson as unknown as ReelEditData;

const teachingRound = teachingRoundJson as unknown as RoundData;
const teachingReel = teachingReelJson as unknown as ReelEditData;

const havenRound = havenRoundJson as unknown as RoundData;
const havenReel = havenReelJson as unknown as ReelEditData;

const splitRound = splitRoundJson as unknown as RoundData;
const splitReel = splitReelJson as unknown as ReelEditData;

const ascentRound = ascentRoundJson as unknown as RoundData;
const ascentReel = ascentReelJson as unknown as ReelEditData;

const breezeRound = breezeRoundJson as unknown as RoundData;
const breezeReel = breezeReelJson as unknown as ReelEditData;

const t1HavenRound = t1HavenRoundJson as unknown as RoundData;
const t1HavenReel = t1HavenReelJson as unknown as ReelEditData;

const fncLoudRound = fncLoudRoundJson as unknown as RoundData;
const fncLoudReel = fncLoudReelJson as unknown as ReelEditData;

const loudNrgRound = loudNrgRoundJson as unknown as RoundData;
const loudNrgReel = loudNrgReelJson as unknown as ReelEditData;

const vitGeRound = vitGeRoundJson as unknown as RoundData;
const vitGeReel = vitGeReelJson as unknown as ReelEditData;

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="FnaticLoudPilot"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(pilotReel.durationSeconds * pilotReel.fps)}
        fps={pilotReel.fps}
        width={pilotReel.width}
        height={pilotReel.height}
        defaultProps={{
          round: pilotRound,
          reel: pilotReel,
        }}
      />
      <Composition
        id="TeachingAFakeIntoB"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(
          teachingReel.durationSeconds * teachingReel.fps
        )}
        fps={teachingReel.fps}
        width={teachingReel.width}
        height={teachingReel.height}
        defaultProps={{
          round: teachingRound,
          reel: teachingReel,
        }}
      />
      <Composition
        id="PrxHavenOmenAce"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(
          havenReel.durationSeconds * havenReel.fps
        )}
        fps={havenReel.fps}
        width={havenReel.width}
        height={havenReel.height}
        defaultProps={{
          round: havenRound,
          reel: havenReel,
        }}
      />
      <Composition
        id="PrxSplitYoruAce"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(
          splitReel.durationSeconds * splitReel.fps
        )}
        fps={splitReel.fps}
        width={splitReel.width}
        height={splitReel.height}
        defaultProps={{
          round: splitRound,
          reel: splitReel,
        }}
      />
      <Composition
        id="FpxDrxAscentClutch"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(
          ascentReel.durationSeconds * ascentReel.fps
        )}
        fps={ascentReel.fps}
        width={ascentReel.width}
        height={ascentReel.height}
        defaultProps={{
          round: ascentRound,
          reel: ascentReel,
        }}
      />
      <Composition
        id="EdgPrxBreezeAce"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(
          breezeReel.durationSeconds * breezeReel.fps
        )}
        fps={breezeReel.fps}
        width={breezeReel.width}
        height={breezeReel.height}
        defaultProps={{
          round: breezeRound,
          reel: breezeReel,
        }}
      />
      <Composition
        id="T1YfpHaven4k"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(
          t1HavenReel.durationSeconds * t1HavenReel.fps
        )}
        fps={t1HavenReel.fps}
        width={t1HavenReel.width}
        height={t1HavenReel.height}
        defaultProps={{
          round: t1HavenRound,
          reel: t1HavenReel,
        }}
      />
      <Still
        id="T1YfpHavenThumb"
        component={ReelThumbnail as unknown as React.FC<Record<string, unknown>>}
        width={1080}
        height={1920}
        defaultProps={{
          mapId: 'haven',
          heroSrc: 'video/t1-yfp-haven-hero.jpg',
          agent: 'neon',
          player: 'BUZZ',
          teamTag: 'T1',
          scoreBadge: 'T1 vs YFP · HAVEN · DOWN 1–6',
          topLine: 'DOWN 1–6...',
          highlightLine: 'INSANE 4K!',
          victims: ['fade', 'neon', 'omen', 'viper'],
          tagLine: 'OP + SHORTY + OVERDRIVE CLUTCH',
        }}
      />
      <Still
        id="T1G2AbyssThumb"
        component={ReelThumbnail as unknown as React.FC<Record<string, unknown>>}
        width={1080}
        height={1920}
        defaultProps={{
          mapId: 'abyss',
          heroSrc: 'video/t1-g2-abyss-hero.jpg',
          agent: 'omen',
          player: 'IZU',
          teamTag: 'T1',
          badgeSuffix: '1v3',
          highlightFontSize: 106,
          scoreBadge: 'G2 vs T1 · ABYSS · DOWN 1–4',
          topLine: '0 SHOTS FIRED...',
          highlightLine: 'TRIGGER DISCIPLINE!',
          victims: ['harbor', 'hush'],
          tagLine: 'SMOKE NINJA + FULL DEFUSE CLUTCH',
          accentColor: '#a855f7',
          mapFocusOrigin: [29, 43],
          mapVectorLine: [29, 43, 33, 37],
          mapKillMarkers: [
            [33, 44],
            [29, 36],
          ],
        }}
      />
      <Composition
        id="FncLoudAbyssAce"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(
          fncLoudReel.durationSeconds * fncLoudReel.fps
        )}
        fps={fncLoudReel.fps}
        width={fncLoudReel.width}
        height={fncLoudReel.height}
        defaultProps={{
          round: fncLoudRound,
          reel: fncLoudReel,
        }}
      />
      <Composition
        id="LoudNrgSummitClutch"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(
          loudNrgReel.durationSeconds * loudNrgReel.fps
        )}
        fps={loudNrgReel.fps}
        width={loudNrgReel.width}
        height={loudNrgReel.height}
        defaultProps={{
          round: loudNrgRound,
          reel: loudNrgReel,
        }}
      />
      <Composition
        id="VitGeAbyssClutch"
        component={MinimapReel as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={Math.round(
          vitGeReel.durationSeconds * vitGeReel.fps
        )}
        fps={vitGeReel.fps}
        width={vitGeReel.width}
        height={vitGeReel.height}
        defaultProps={{
          round: vitGeRound,
          reel: vitGeReel,
        }}
      />
    </>
  );
};
