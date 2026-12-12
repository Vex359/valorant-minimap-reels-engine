import React from 'react';
import {Composition} from 'remotion';
import {MinimapReel} from './components/MinimapReel';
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
    </>
  );
};
