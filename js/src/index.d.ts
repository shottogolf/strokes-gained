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

export interface HoleShot {
  start: Position;
  end: Position | null;
  holed: boolean;
  penaltyStrokes: number;
  category: Category;
  strokesGained: number;
}

export interface Hole {
  par: number;
  strokes: number;
  shots: HoleShot[];
  byCategory: Record<Category, number>;
  total: number;
}

export interface Round {
  holes: number;
  strokes: number;
  byCategory: Record<Category, number>;
  total: number;
}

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
/** Strokes gained for every shot on a hole; the last position was holed. */
export declare function hole(positions: Position[], opts?: { par?: number }): Hole;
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
