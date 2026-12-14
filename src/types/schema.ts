export type TeamSide = 'attacker' | 'defender';

export type ElevationLevel =
  | 'ground'
  | 'rafters'
  | 'tube'
  | 'nest'
  | 'belt'
  | 'pipes'
  | 'yellow'
  | 'container';

export interface LandmarkCalibration {
  id: string;
  name: string;
  role: 'calibration' | 'verification';
  /** Normalized [0..1] coordinates on the base map PNG (origin top-left) */
  baseNormalized: [number, number];
  /** Pixel coordinates measured on the reference observer frame */
  observerPixel: [number, number];
}

export interface MapManifest {
  mapId: string;
  displayName: string;
  mapPatch: string;
  sourceUrl: string;
  vodVerificationUrl: string;
  retrievalDate: string;
  width: number;
  height: number;
  /** Crop bounds of playable map content inside base image [minX, minY, maxX, maxY] in [0..1] */
  activeBounds: [number, number, number, number];
  layoutVersion: string;
  patchNotes: string;
  landmarks: LandmarkCalibration[];
}

export interface TrackKeyframe {
  /** Seconds from round reference start */
  t: number;
  /** Normalized X [0..1], origin top-left */
  x: number;
  /** Normalized Y [0..1], origin top-left */
  y: number;
  /** Heading angle in degrees (0 = right/east, -90 = up/north, 90 = down/south, 180 = left/west) */
  heading?: number;
  /** Elevation callout level on Icebox */
  level?: ElevationLevel;
}

export interface ActorTrack {
  actor: string;
  player: string;
  agent: string;
  team: TeamSide;
  /** Highlight ring accent */
  featured?: boolean;
  keys: TrackKeyframe[];
}

export type RoundEventKind =
  | 'smokeOn'
  | 'wallOn'
  | 'mollyOn'
  | 'reconOn'
  | 'turretOn'
  | 'lockdownOn'
  | 'barrierOn'
  | 'flash'
  | 'gunfire'
  | 'kill'
  | 'spikeCarry'
  | 'spikeDrop'
  | 'spikePickup'
  | 'spikePlant';

export interface RoundEvent {
  id: string;
  /** Start time in round seconds */
  t: number;
  /** End time in round seconds (for persistent smokes, walls, gunfire bursts) */
  endT?: number;
  kind: RoundEventKind;
  actor: string;
  victim?: string;
  /** Optional target actor for dynamic gunfire tracking */
  targetActor?: string;
  weapon?: 'vandal' | 'phantom' | 'sheriff' | 'operator';
  shots?: number;
  headshot?: boolean;
  ability?: string;
  abilityIcon?: string;
  team?: TeamSide;
  x: number;
  y: number;
  /** End point for wall lines / gunfire targets */
  x2?: number;
  y2?: number;
  /** Normalized radius relative to map width */
  radius?: number;
  color?: string;
  label?: string;
}

export interface RoundData {
  meta: {
    roundId: string;
    match: string;
    event: string;
    mapId: string;
    mapPatch: string;
    roundNumber: number;
    scoreBefore: string;
    scoreAfter: string;
    vodUrl: string;
    vodTimecode: string;
    decisionSummary: string;
  };
  teams: {
    attacker: {
      name: string;
      code: string;
      color: string;
    };
    defender: {
      name: string;
      code: string;
      color: string;
    };
  };
  tracks: ActorTrack[];
  events: RoundEvent[];
}

export interface TimeRemapKeyframe {
  /** Seconds in the output vertical video (edit timeline) */
  editT: number;
  /** Seconds in the factual round timeline */
  roundT: number;
}

export interface CameraKeyframe {
  editT: number;
  /** Target center in normalized [0..1] map coordinates */
  x: number;
  y: number;
  /** 1.0 = full map width overview; ~1.85 = site punch-in */
  zoom: number;
  /** Fast whip transition duration in seconds (default 0.13s snappy whip) */
  transitionDuration?: number;
  /** Easing style: 'whip' (overshoot snap), 'expo' (hard snap), or 'cut' */
  easing?: 'whip' | 'expo' | 'cut';
}

export interface ShakeCue {
  id: string;
  editT: number;
  /** Shake duration in seconds (default 0.26s) */
  duration?: number;
  /** Peak pixel displacement on 1080x1920 canvas (e.g., 18 - 34) */
  intensityPx: number;
  /** Rotational jolt in degrees (default 1.1) */
  rotationDeg?: number;
  /** Optional edge impact flash color (e.g. '#ef4444' for kill, '#38bdf8' for wall slam) */
  flashColor?: string;
}

export interface VisualModeSegment {
  startT: number;
  endT: number;
  mode: 'minimap' | 'blueprint';
  /** Fast tactical dissolve in seconds */
  dissolveIn?: number;
  /** Dissolve out duration in seconds (0 = hard impact cut) */
  dissolveOut?: number;
}

export interface SpotlightCue {
  id: string;
  startT: number;
  endT: number;
  fadeIn?: number;
  fadeOut?: number;
  dimLuma?: number;
  targetActor?: string;
  x?: number;
  y?: number;
  radius?: number;
}

export interface SubjectCallout {
  startT: number;
  endT: number;
  actor: string;
  label?: string;
}

export interface CountBadgeGroup {
  startT: number;
  endT: number;
  badges: {
    x: number;
    y: number;
    text: string;
  }[];
}

export type BlueprintOverlayKind =
  | 'mintLine'
  | 'redArrow'
  | 'blueCurve'
  | 'zonePulse'
  | 'diamondMarker';

export interface BlueprintOverlay {
  id: string;
  kind: BlueprintOverlayKind;
  startT: number;
  endT: number;
  drawDuration?: number;
  points: [number, number][];
  color?: string;
  strokeWidthPx?: number;
  originDot?: boolean;
  endBadgeIcon?: string;
  label?: string;
}

export interface CaptionSegment {
  startT: number;
  endT: number;
  /** Sentence-case caption in 1-2 lines; words prefixed with * render in hot combat accent */
  text: string;
}

export interface WordTiming {
  w: string;
  s: number;
  e: number;
  /** Keyword highlight (gold #FFD700 in PeakCut Hype style) */
  key?: boolean;
}

export interface ClipCutawayTag {
  t: number;
  title: string;
  subtitle?: string;
  gold?: boolean;
}

export interface InlineClipInsert {
  id: string;
  /** Edit timeline start/end during the <=30s animated explainer */
  startT: number;
  endT: number;
  /** Clip file path under public/, e.g. video/fpx-drx-ascent-clip.mp4 */
  src: string;
  /** Seconds offset inside src clip where the crucial 3D/vertical/mechanical scene happens */
  clipOffsetS: number;
}

export interface HookClipConfig {
  /** Edit timeline start (seconds, typically 0.0) */
  startT: number;
  /** Edit timeline end (seconds, typically 3.5 - 5.0) where Part 1 cuts to Part 2 animation */
  endT: number;
  /** Video asset path under public/, e.g. video/t1-yfp-haven-clip.mp4 */
  src: string;
  /** Start offset inside source clip (seconds) for the viral moment */
  clipOffsetS: number;
  /** Bold hook text rendered ABOVE centered clip; wrap key words in * for highlight */
  topText: string;
  /** Teaser text rendered BELOW centered clip (defaults to "EXPLANATION INCOMING...") */
  bottomText?: string;
  /** Optional playback speed multiplier for Part 1 hook */
  playbackRate?: number;
}

export interface ClipCutaway {
  /** Edit timeline start where the <=30s animation hands off to the attached full round clip */
  startT: number;
  /** Video asset path inside public/, e.g. video/fpx-drx-ascent-clip.mp4 */
  src: string;
  /** Offset (seconds) inside src if trimming the attached ending clip */
  clipOffsetS?: number;
  topTag?: string;
  bpm?: number;
  killTags?: ClipCutawayTag[];
}

export interface ReelEditData {
  reelId: string;
  title: string;
  subtitle: string;
  fps: number;
  width: number;
  height: number;
  durationSeconds: number;
  audioSrc?: string;
  hidePortraitsInBlueprint?: boolean;
  /** Optional Part 1 viral gameplay hook before Part 2 minimap explanation */
  hookClip?: HookClipConfig;
  timeRemap: TimeRemapKeyframe[];
  camera: CameraKeyframe[];
  shakes?: ShakeCue[];
  visualModes: VisualModeSegment[];
  spotlights: SpotlightCue[];
  subjectCallouts: SubjectCallout[];
  countBadges: CountBadgeGroup[];
  blueprintOverlays: BlueprintOverlay[];
  captions: CaptionSegment[];
  wordCaptions?: WordTiming[];
  /** Short 1-3s mid-animation clip inserts for 3D/vertical scenes explained in VO */
  inlineClips?: InlineClipInsert[];
  /** Full clip attached after the <=30s animation completes */
  clipCutaway?: ClipCutaway;
}
