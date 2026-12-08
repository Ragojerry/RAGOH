import { describe, expect, it } from "vitest";
import { areasFor, distanceToEdgeM, evaluate, insideArea } from "../src/lib/areaGeo";
import type { WorkArea } from "../src/lib/types";

const sq = (id: string, name: string, x0: number, y0: number, x1: number, y1: number, extra: Partial<WorkArea> = {}): WorkArea => ({
  id, collector_id: "c1", name, valid_from: null, valid_to: null,
  geometry: { type: "MultiPolygon", coordinates: [[[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]] },
  ...extra,
});

describe("work areas", () => {
  const ward = sq("a", "Ward 3", 7.0, 9.0, 7.01, 9.01); // ~1.1 km square
  it("knows inside from outside", () => {
    expect(insideArea(7.005, 9.005, ward)).toBe(true);
    expect(insideArea(7.02, 9.005, ward)).toBe(false);
  });
  it("respects holes", () => {
    const donut: WorkArea = { ...ward, geometry: { type: "Polygon", coordinates: [
      [[7.0, 9.0], [7.01, 9.0], [7.01, 9.01], [7.0, 9.01], [7.0, 9.0]],
      [[7.004, 9.004], [7.006, 9.004], [7.006, 9.006], [7.004, 9.006], [7.004, 9.004]],
    ] } };
    expect(insideArea(7.005, 9.005, donut)).toBe(false);
    expect(insideArea(7.002, 9.002, donut)).toBe(true);
  });
  it("measures distance to the edge in metres", () => {
    const d = distanceToEdgeM(7.0101, 9.005, ward); // ~11 m east of the east edge
    expect(d).toBeGreaterThan(8);
    expect(d).toBeLessThan(14);
  });
  it("does not flip to outside for small GPS wobble at the edge", () => {
    const justOut = { lon: 7.0101, lat: 9.005 }; // ~11 m outside
    expect(evaluate(justOut.lon, justOut.lat, [ward], true, 30).inside).toBe(true); // was inside → still inside
    expect(evaluate(justOut.lon, justOut.lat, [ward], false, 30).inside).toBe(false); // was outside → not yet in
    const farOut = evaluate(7.012, 9.005, [ward], true, 30);
    expect(farOut.inside).toBe(false);
    expect(farOut.area).toBe("Ward 3");
  });
  it("only uses areas valid today for this collector", () => {
    const past = sq("b", "Old", 7.0, 9.0, 7.01, 9.01, { valid_to: "2026-12-01" });
    const other = sq("c", "Theirs", 7.0, 9.0, 7.01, 9.01, { collector_id: "c2" });
    expect(areasFor([ward, past, other], "c1", "2026-12-08").map((a) => a.name)).toEqual(["Ward 3"]);
  });
});
