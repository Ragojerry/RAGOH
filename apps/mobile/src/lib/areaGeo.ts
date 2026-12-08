/** Pure geometry for work areas (no device APIs, so it is unit-tested). */
import type { WorkArea } from "./types";

type Ring = number[][]; // [lon, lat][]

export function polygonsOf(a: WorkArea): Ring[][] {
  return a.geometry.type === "Polygon" ? [a.geometry.coordinates] : a.geometry.coordinates;
}

function inRing(lon: number, lat: number, ring: Ring): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i] as [number, number];
    const [xj, yj] = ring[j] as [number, number];
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** Inside the outer ring and not in a hole, for any polygon of the area. */
export function insideArea(lon: number, lat: number, a: WorkArea): boolean {
  return polygonsOf(a).some(([outer, ...holes]) => !!outer && inRing(lon, lat, outer) && !holes.some((h) => inRing(lon, lat, h)));
}

/** Metres from the point to the nearest edge of the area (flat-earth approximation, fine at city scale). */
export function distanceToEdgeM(lon: number, lat: number, a: WorkArea): number {
  const kx = 111_320 * Math.cos((lat * Math.PI) / 180);
  const ky = 110_540;
  let best = Infinity;
  for (const poly of polygonsOf(a)) {
    for (const ring of poly) {
      for (let i = 1; i < ring.length; i++) {
        const [x1, y1] = ring[i - 1] as [number, number];
        const [x2, y2] = ring[i] as [number, number];
        const ax = (x1 - lon) * kx, ay = (y1 - lat) * ky;
        const bx = (x2 - lon) * kx, by = (y2 - lat) * ky;
        const dx = bx - ax, dy = by - ay;
        const len2 = dx * dx + dy * dy;
        const tt = len2 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / len2)) : 0;
        best = Math.min(best, Math.hypot(ax + tt * dx, ay + tt * dy));
      }
    }
  }
  return best;
}

/** Areas that apply on `day` (YYYY-MM-DD) for this collector. */
export function areasFor(all: WorkArea[], collectorId: string, day: string): WorkArea[] {
  return all.filter(
    (a) => a.collector_id === collectorId && (!a.valid_from || a.valid_from <= day) && (!a.valid_to || a.valid_to >= day),
  );
}

export type AreaState = { inside: boolean; area: string | null; edgeM: number };

/**
 * Inside/outside with a tolerance band at the edge so GPS wobble doesn't flip the state:
 * you only count as having left once you are `toleranceM` beyond the boundary, and only
 * as having arrived once you are inside it.
 */
export function evaluate(lon: number, lat: number, areas: WorkArea[], wasInside: boolean | null, toleranceM: number): AreaState {
  let nearest: { name: string; d: number } | null = null;
  for (const a of areas) {
    if (insideArea(lon, lat, a)) return { inside: true, area: a.name, edgeM: 0 };
    const d = distanceToEdgeM(lon, lat, a);
    if (!nearest || d < nearest.d) nearest = { name: a.name, d };
  }
  const edgeM = nearest?.d ?? Infinity;
  if (wasInside && edgeM <= toleranceM) return { inside: true, area: nearest?.name ?? null, edgeM };
  return { inside: false, area: nearest?.name ?? null, edgeM };
}

/** Centre of the first polygon's outer ring (for zooming a map to it). */
export function areaCenter(a: WorkArea): [number, number] | null {
  const ring = polygonsOf(a)[0]?.[0];
  if (!ring?.length) return null;
  const xs = ring.map((p) => p[0] as number), ys = ring.map((p) => p[1] as number);
  return [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2];
}
