import React from 'react';
import {Composition} from 'remotion';
import {MinimapReel} from './components/MinimapReel';
import {ReelEditData, RoundData} from './types/schema';

import pilotRoundJson from '../data/rounds/fnatic-vs-loud-lockin-r15.json';
import pilotReelJson from '../data/reels/fnatic-vs-loud-lockin-pilot.json';

import teachingRoundJson from '../data/rounds/teaching-a-fake-into-b.json';
import teachingReelJson from '../data/reels/teaching-a-fake-into-b-reel.json';

const pilotRound = pilotRoundJson as unknown as RoundData;
const pilotReel = pilotReelJson as unknown as ReelEditData;

const teachingRound = teachingRoundJson as unknown as RoundData;
const teachingReel = teachingReelJson as unknown as ReelEditData;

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
    </>
  );
};
