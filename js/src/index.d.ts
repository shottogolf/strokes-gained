export type Lie = 'tee' | 'fairway' | 'rough' | 'sand' | 'recovery' | 'green';
export type Category = 'offTee' | 'approach' | 'aroundGreen' | 'putting';
export type Bucket = 'longGame' | 'shortGame' | 'sand' | 'putting';

/** Where a shot is played from. Give exactly one of yards, feet or meters. `bunker` is accepted as `sand`. */
export interface Position {
  lie: Lie | 'bunker';
  yards?: number;
  feet?: number;
  meters?: number;
  /** In `hole()`: penalty strokes on the shot that ended here. */
  penaltyStrokes?: number;
}

export interface Shot {
  start: Position;
  end?: Position | null;
  holed?: boolean;
  penaltyStrokes?: number;
}

/** Who strokes are measured against: the Tour, scratch, or a handicap index. */
export type Vs = 'tour' | 'scratch' | number | string;

export interface HoleShot {
  start: Position;
  end: Position | null;
  holed: boolean;
  penaltyStrokes: number;
  category: Category;
  /** Against the hole's `vs`. */
  strokesGained: number;
  /** Against the PGA Tour. */
  strokesGainedTour: number;
}

export interface Hole {
  par: number;
  vs: Vs;
  strokes: number;
  shots: HoleShot[];
  byCategory: Record<Category, number>;
  total: number;
  totalTour: number;
}

export interface Round {
  holes: number;
  vs: Vs;
  strokes: number;
  byCategory: Record<Category, number>;
  total: number;
  totalTour: number;
}

/** Shots per 18 holes by category (offTee, approach, aroundGreen, putting). */
export type RoundCounts = Record<Category, number>;

export declare const LIES: readonly Lie[];
export declare const CATEGORIES: readonly Category[];
export declare const BUCKETS: readonly Bucket[];
export declare const baseline: Readonly<{
  version: number;
  sources: Record<string, string>;
  tour: Record<string, readonly number[]>;
  levels: {
    handicaps: readonly number[];
    roundVsScratch: Record<Bucket, readonly number[]>;
    tourRoundVsScratch: Record<Bucket, number>;
    tourEffectiveIndex: number;
  };
}>;

/** A position's distance in yards. */
export declare function distanceYards(p: Pick<Position, 'yards' | 'feet' | 'meters'>): number;
/** PGA Tour expected strokes to hole out from a position. */
export declare function expectedStrokes(position: Position): number;
/** Strokes gained against the PGA Tour for one shot. */
export declare function strokesGained(shot: Shot): number;
/** The category a shot counts in. A par-3 tee shot is an approach; around the green is 30 yards and in. */
export declare function category(start: Position, opts?: { par?: number; aroundGreenMaxYards?: number }): Category;
/** Strokes gained for every shot on a hole; the last position was holed. `vs` defaults to 'tour'. */
export declare function hole(positions: Position[], opts?: { par?: number; vs?: Vs; counts?: RoundCounts }): Hole;
/** A typical round's shots per category, used to spread a level's per-round strokes over single shots. */
export declare const TYPICAL_ROUND: Readonly<RoundCounts>;
export declare function parseVs(vs?: Vs): { kind: 'tour' | 'scratch' } | { kind: 'handicap'; handicap: number };
/** "the PGA Tour", "a scratch golfer", "a typical 15 handicap". */
export declare function vsLabel(vs?: Vs): string;
/** What to add to a Tour number in `category` to read it against `vs` (per putted hole for putting). Mirrors Shotto's SGConversion.shift. */
export declare function sgShift(category: Category, vs: Vs, conversion: { scoredPer18: Partial<RoundCounts>; teeShare: number; longCoverage?: number }): number;
/** `sgShift` with a round's counts (the typical round by default). */
export declare function baselineShift(category: Category, vs?: Vs, opts?: { counts?: RoundCounts }): number;
/** Add up holes from `hole()`. */
export declare function round(holes: Hole[]): Round;
/** Strokes per round a golfer of this handicap gives away to scratch in one part of the game. */
export declare function levelVsScratch(bucket: Bucket, handicap: number): number;
/** Strokes per round the average Tour player gains on scratch in one part of the game. */
export declare function tourVsScratch(bucket: Bucket): number;
/** The handicap whose typical strokes against scratch match `sgVsScratch`. */
export declare function playsLikeHandicap(
  sgVsScratch: number,
  buckets: Array<{ bucket: Bucket; share?: number }>,
  opts?: { extendingToTour?: boolean },
): number;
/** Parse "150y fairway", "20ft green", "bunker 30 yards", "rough 95 +1". */
export declare function parsePosition(text: string): Position;
/** Parse "tee 410, fairway 150, green 20ft, green 3ft". */
export declare function parseHole(text: string): Position[];
