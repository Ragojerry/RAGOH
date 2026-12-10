/**
 * Assignments: give visit points to collectors and set each collector's work area.
 * Points: click them or draw a lasso, choose a collector, Assign. Work areas: draw a
 * polygon or upload a zipped shapefile / GeoJSON / KML. Phones alert collectors when they
 * enter or leave their area; supervisors are told when a collector stays outside.
 */
import type { Map as MlMap, MapMouseEvent } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState } from "react";
import { MapView, fitTo, labelFont, setData } from "../components/MapView";
import { currentUser, del, download, errorMessage, get, patch, post, upload } from "../lib/api";
import { useData } from "../lib/hooks";

interface Point { id: string; external_id: string; name: string; type: string; lat: number; lon: number; admin_area_id: string | null }
interface ImportReport { created: number; updated: number; assignments_created: number; errors: { row?: number; error?: string; [k: string]: unknown }[] }
const TYPES = ["household", "settlement", "facility", "school", "other"];
interface Holder { visit_point_id: string; collector_id: string; status: string; planned_date: string | null }
interface Collector { id: string; username: string; full_name: string; role: string; status: string; team_ids: string[] }
interface Team { id: string; name: string; campaign_id: string }
interface Campaign { id: string; name: string }
interface Area {
  id: string; collector_id: string; collector_name: string; name: string; geometry: GeoJSON.Polygon | GeoJSON.MultiPolygon;
  valid_from: string | null; valid_to: string | null; source: string; points_inside: number;
}
interface AssignResult { created: number; moved: number; already: number; skipped: { point: string; reason: string }[] }
interface ImportRow { row: number; name: string; collector: string | null; collector_id: string | null; points_inside: number; error: string | null; geometry: GeoJSON.MultiPolygon | null }
interface ImportOut { dry_run: boolean; fields: string[]; collector_field: string | null; rows: ImportRow[]; created: number; assigned: AssignResult | null }

// Categorical colours for collectors (fixed order, assigned by sorted name — never by rank).
const PALETTE = ["#2E6FD8", "#D9480F", "#2B8A3E", "#9C36B5", "#C2255C", "#0B7285", "#E67700", "#5C940D", "#364FC7", "#A61E4D"];
const OPEN = ["pending", "en_route", "arrived", "in_progress"];

/** Ray-casting point-in-polygon for a ring of [lon, lat]. */
export function inRing(lon: number, lat: number, ring: number[][]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i] as [number, number];
    const [xj, yj] = ring[j] as [number, number];
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function inGeometry(lon: number, lat: number, g: GeoJSON.Polygon | GeoJSON.MultiPolygon): boolean {
  const polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
  return polys.some(([outer, ...holes]) => !!outer && inRing(lon, lat, outer) && !holes.some((h) => inRing(lon, lat, h)));
}

type Tool = "select" | "lasso" | "draw" | "add" | "move";

/** The visit point nearest to a screen position, within `tol` pixels. */
function nearestPoint(m: MlMap, x: number, y: number, tol = 10): string | undefined {
  const hits = m.queryRenderedFeatures([[x - tol, y - tol], [x + tol, y + tol]], { layers: ["pts"] });
  let best: string | undefined;
  let bestD = Infinity;
  for (const f of hits) {
    if (f.geometry.type !== "Point") continue;
    const p = m.project(f.geometry.coordinates as [number, number]);
    const d = (p.x - x) ** 2 + (p.y - y) ** 2;
    if (d < bestD) { bestD = d; best = f.properties?.id as string | undefined; }
  }
  return best;
}

export function AssignPage() {
  const me = currentUser()!;
  const campaigns = useData(() => get<Campaign[]>("/campaigns"), []);
  const [campaignId, setCampaignId] = useState("");
  useEffect(() => {
    if (!campaignId && campaigns.data?.[0]) setCampaignId(campaigns.data[0].id);
  }, [campaigns.data, campaignId]);
  const points = useData(() => (campaignId ? get<{ items: Point[] }>("/visit-points", { campaign_id: campaignId, limit: 5000 }) : Promise.resolve({ items: [] })), [campaignId]);
  const holders = useData(() => (campaignId ? get<Holder[]>("/assignments/overview", { campaign_id: campaignId }) : Promise.resolve([])), [campaignId]);
  const areas = useData(() => (campaignId ? get<Area[]>("/work-areas", { campaign_id: campaignId }) : Promise.resolve([])), [campaignId]);
  const users = useData(() => get<Collector[]>("/users", { role: "collector" }), []);
  const teams = useData(() => get<Team[]>("/teams"), []);

  const [collectorId, setCollectorId] = useState("");
  const [tab, setTab] = useState<"points" | "areas">("points");
  const [tool, setTool] = useState<Tool>("select");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [draft, setDraft] = useState<[number, number][]>([]);
  const [msg, setMsg] = useState<{ ok?: string; err?: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [plannedDate, setPlannedDate] = useState("");
  const [takeFromOthers, setTakeFromOthers] = useState(false);
  const [areaName, setAreaName] = useState("");
  const [areaFrom, setAreaFrom] = useState("");
  const [areaTo, setAreaTo] = useState("");
  const [replaceArea, setReplaceArea] = useState(true);
  const [assignInside, setAssignInside] = useState(true);
  const [preview, setPreview] = useState<ImportRow[] | null>(null);

  const collectors = useMemo(
    () => (users.data ?? []).filter((u) => u.status === "active").sort((a, b) => a.full_name.localeCompare(b.full_name)),
    [users.data],
  );
  const color = useMemo(() => new Map(collectors.map((c, i) => [c.id, PALETTE[i % PALETTE.length]!])), [collectors]);
  const nameOf = useMemo(() => new Map(collectors.map((c) => [c.id, c.full_name])), [collectors]);
  const teamName = useMemo(() => new Map((teams.data ?? []).map((t) => [t.id, t.name])), [teams.data]);
  const holderOf = useMemo(() => new Map((holders.data ?? []).map((h) => [h.visit_point_id, h])), [holders.data]);
  const counts = useMemo(() => {
    const m = new Map<string, number>();
    for (const h of holders.data ?? []) if (OPEN.includes(h.status)) m.set(h.collector_id, (m.get(h.collector_id) ?? 0) + 1);
    return m;
  }, [holders.data]);
  const pts = points.data?.items ?? [];
  const free = pts.filter((p) => !holderOf.get(p.id)).length;

  // ---- map ---------------------------------------------------------------------------
  const map = useRef<MlMap | null>(null);
  const toolRef = useRef(tool);
  toolRef.current = tool;
  const fitted = useRef(false);

  const pointsFc = useMemo<GeoJSON.FeatureCollection>(() => ({
    type: "FeatureCollection",
    features: pts.map((p) => {
      const h = holderOf.get(p.id);
      const done = h && !OPEN.includes(h.status);
      return {
        type: "Feature", id: p.id,
        geometry: { type: "Point", coordinates: [p.lon, p.lat] },
        properties: { id: p.id, color: h ? (done ? "#475467" : color.get(h.collector_id) ?? "#98A2B3") : "#FFFFFF", sel: selected.has(p.id) ? 1 : 0, mine: collectorId && h?.collector_id === collectorId ? 1 : 0 },
      };
    }),
  }), [pts, holderOf, color, selected, collectorId]);

  const areasFc = useMemo<GeoJSON.FeatureCollection>(() => ({
    type: "FeatureCollection",
    features: [
      ...(areas.data ?? []).map((a) => ({
        type: "Feature" as const, geometry: a.geometry,
        properties: { color: color.get(a.collector_id) ?? "#6941C6", label: `${a.name} · ${a.collector_name}`, focus: !collectorId || a.collector_id === collectorId ? 1 : 0 },
      })),
      ...(preview ?? []).filter((r) => r.geometry && !r.error).map((r) => ({
        type: "Feature" as const, geometry: r.geometry!, properties: { color: "#101828", label: `${r.name} (new) · ${r.collector ?? ""}`, focus: 1 },
      })),
    ],
  }), [areas.data, color, collectorId, preview]);

  const draftFc = useMemo<GeoJSON.FeatureCollection>(() => ({
    type: "FeatureCollection",
    features: [
      ...(draft.length >= 2 ? [{ type: "Feature" as const, properties: {}, geometry: draft.length >= 3
        ? { type: "Polygon" as const, coordinates: [[...draft, draft[0]!]] } : { type: "LineString" as const, coordinates: draft } }] : []),
      ...draft.map((c) => ({ type: "Feature" as const, properties: {}, geometry: { type: "Point" as const, coordinates: c } })),
    ],
  }), [draft]);

  useEffect(() => { if (map.current) setData(map.current, "pts", pointsFc); }, [pointsFc]);
  useEffect(() => { if (map.current) setData(map.current, "areas", areasFc); }, [areasFc]);
  useEffect(() => { if (map.current) setData(map.current, "draft", draftFc); }, [draftFc]);
  useEffect(() => {
    if (map.current && pts.length && !fitted.current) {
      fitTo(map.current, pts.map((p) => [p.lon, p.lat]));
      fitted.current = true;
    }
  }, [pts]);
  useEffect(() => {
    if (map.current) map.current.getCanvas().style.cursor = tool === "select" ? "" : "crosshair";
    setDraft([]);
    if (map.current) {
      if (tool === "select") map.current.doubleClickZoom.enable();
      else map.current.doubleClickZoom.disable();
    }
  }, [tool]);

  const onReady = (m: MlMap) => {
    map.current = m;
    setData(m, "areas", areasFc);
    setData(m, "pts", pointsFc);
    setData(m, "draft", draftFc);
    m.addLayer({ id: "areas-fill", type: "fill", source: "areas", paint: { "fill-color": ["get", "color"], "fill-opacity": ["case", ["==", ["get", "focus"], 1], 0.12, 0.04] } });
    m.addLayer({ id: "areas-line", type: "line", source: "areas", paint: { "line-color": ["get", "color"], "line-width": ["case", ["==", ["get", "focus"], 1], 2.5, 1], "line-dasharray": [2, 1] } });
    labelFont().then((font) => {
      if (!m.getLayer("areas-label")) m.addLayer({ id: "areas-label", type: "symbol", source: "areas", layout: { "text-field": ["get", "label"], "text-font": font, "text-size": 12 }, paint: { "text-color": "#101828", "text-halo-color": "#fff", "text-halo-width": 1.5 } });
    });
    m.addLayer({ id: "pts-sel", type: "circle", source: "pts", filter: ["==", ["get", "sel"], 1], paint: { "circle-radius": 11, "circle-color": "#FFD43B", "circle-opacity": 0.85 } });
    m.addLayer({ id: "pts", type: "circle", source: "pts", paint: { "circle-radius": ["case", ["==", ["get", "mine"], 1], 7, 5.5], "circle-color": ["get", "color"], "circle-stroke-color": ["case", ["==", ["get", "sel"], 1], "#101828", "#344054"], "circle-stroke-width": ["case", ["==", ["get", "sel"], 1], 2.5, 1] } });
    m.addLayer({ id: "draft-fill", type: "fill", source: "draft", filter: ["==", ["geometry-type"], "Polygon"], paint: { "fill-color": "#FFD43B", "fill-opacity": 0.25 } });
    m.addLayer({ id: "draft-line", type: "line", source: "draft", filter: ["!=", ["geometry-type"], "Point"], paint: { "line-color": "#101828", "line-width": 2, "line-dasharray": [3, 2] } });
    m.addLayer({ id: "draft-pts", type: "circle", source: "draft", filter: ["==", ["geometry-type"], "Point"], paint: { "circle-radius": 5, "circle-color": "#101828", "circle-stroke-color": "#FFD43B", "circle-stroke-width": 2 } });
    m.on("click", (e: MapMouseEvent) => {
      if (toolRef.current === "add" || toolRef.current === "move") {
        setDraft([[e.lngLat.lng, e.lngLat.lat]]);
        return;
      }
      if (toolRef.current !== "select") {
        setDraft((d) => [...d, [e.lngLat.lng, e.lngLat.lat]]);
        return;
      }
      const id = nearestPoint(m, e.point.x, e.point.y);
      if (id) setSelected((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });
    });
    // Dots are small: accept clicks within 10 px and show a hand cursor near one.
    m.on("mousemove", (e: MapMouseEvent) => {
      if (toolRef.current === "select") m.getCanvas().style.cursor = nearestPoint(m, e.point.x, e.point.y) ? "pointer" : "";
    });
    if (import.meta.env.DEV) (window as unknown as { __assignMap?: MlMap }).__assignMap = m;
    if (pts.length && !fitted.current) { fitTo(m, pts.map((p) => [p.lon, p.lat])); fitted.current = true; }
    return () => { map.current = null; };
  };

  // ---- actions -------------------------------------------------------------------------
  const reload = () => { holders.reload(); areas.reload(); };
  const reloadAll = () => { points.reload(); holders.reload(); areas.reload(); };
  const removePicked = () => {
    if (!window.confirm(`Remove ${selected.size} point(s)? Collectors stop seeing them at their next sync. Visits already made stay in the records.`)) return;
    run(async () => {
      const r = await post<{ removed: number; skipped: { point: string; reason: string }[] }>("/visit-points/delete", { visit_point_ids: [...selected] });
      setSelected(new Set());
      reloadAll();
      return `${r.removed} point(s) removed.${r.skipped.length ? ` ${r.skipped.length} kept: ${r.skipped.slice(0, 4).map((x) => `${x.point} (${x.reason})`).join(", ")}.` : ""}`;
    });
  };
  const run = async (fn: () => Promise<string>) => {
    setBusy(true);
    setMsg(null);
    try {
      setMsg({ ok: await fn() });
    } catch (e) {
      setMsg({ err: errorMessage(e) });
    } finally {
      setBusy(false);
    }
  };
  const summary = (r: AssignResult, who: string) =>
    `${r.created + r.moved ? `${r.created + r.moved} point(s) now with ${who}` : `No new points for ${who}`}${r.moved ? ` (${r.moved} moved from others)` : ""}` +
    `${r.already ? `, ${r.already} already theirs` : ""}${r.skipped.length ? `. ${r.skipped.length} left: ${r.skipped.slice(0, 4).map((s) => `${s.point} (${s.reason})`).join(", ")}${r.skipped.length > 4 ? "…" : ""}` : ""}.`;

  const finishLasso = () => {
    if (draft.length < 3) return;
    const inside = pts.filter((p) => inRing(p.lon, p.lat, [...draft, draft[0]!])).map((p) => p.id);
    setSelected((s) => new Set([...s, ...inside]));
    setDraft([]);
    setTool("select");
  };
  const selectArea = (a: Area) => {
    setSelected(new Set(pts.filter((p) => inGeometry(p.lon, p.lat, a.geometry)).map((p) => p.id)));
    setTab("points");
  };
  const assign = () => run(async () => {
    const r = await post<AssignResult>("/assignments/bulk", { collector_id: collectorId, visit_point_ids: [...selected], planned_date: plannedDate || null, move_from_others: takeFromOthers });
    reload();
    setSelected(new Set());
    return summary(r, nameOf.get(collectorId) ?? "the collector");
  });
  const unassign = () => run(async () => {
    const r = await post<{ removed: number; skipped: { point: string; reason: string }[] }>("/assignments/unassign", { visit_point_ids: [...selected] });
    reload();
    setSelected(new Set());
    return `${r.removed} point(s) taken back.${r.skipped.length ? ` ${r.skipped.length} kept (already started or done).` : ""}`;
  });
  const saveArea = () => run(async () => {
    const r = await post<{ area: Area; assigned: AssignResult | null }>("/work-areas", {
      collector_id: collectorId, campaign_id: campaignId, name: areaName.trim() || `${nameOf.get(collectorId)?.split(" ")[0] ?? "Work"} area`,
      geometry: { type: "Polygon", coordinates: [[...draft, draft[0]!]] }, valid_from: areaFrom || null, valid_to: areaTo || null,
      replace_existing: replaceArea, assign_points: assignInside,
    });
    setDraft([]);
    setTool("select");
    setAreaName("");
    reload();
    return `Saved “${r.area.name}” — ${r.area.points_inside} point(s) inside.${r.assigned ? " " + summary(r.assigned, r.area.collector_name) : ""}`;
  });
  const removeArea = (a: Area) => run(async () => {
    await del(`/work-areas/${a.id}`);
    reload();
    return `Removed “${a.name}”. ${a.collector_name}'s phone stops using it at the next sync; their points stay assigned.`;
  });
  const renameArea = (a: Area) => {
    const name = window.prompt("New name for this work area", a.name);
    if (name && name.trim() && name !== a.name) run(async () => { await patch(`/work-areas/${a.id}`, { name: name.trim() }); reload(); return "Renamed."; });
  };
  const assignArea = (a: Area) => run(async () => {
    const r = await post<AssignResult>(`/work-areas/${a.id}/assign-points`, { move_from_others: takeFromOthers, planned_date: plannedDate || null });
    reload();
    return summary(r, a.collector_name);
  });
  const zoomTo = (g: GeoJSON.Polygon | GeoJSON.MultiPolygon) => {
    const polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    if (map.current) fitTo(map.current, polys.flatMap((p) => (p[0] ?? []) as [number, number][]));
  };

  const isPlanner = me.role !== "collector";
  const canEdit = me.role === "admin" || me.role === "manager";
  if (!isPlanner) return <div className="page">Not available.</div>;
  const who = nameOf.get(collectorId);
  const myAreas = (areas.data ?? []).filter((a) => !collectorId || a.collector_id === collectorId);

  return (
    <div className="page full">
      <aside className="side" style={{ width: 400 }}>
        <div className="form body">
          <h1 style={{ margin: 0 }}>Assignments</h1>
          {(campaigns.data?.length ?? 0) > 1 && (
            <label>Project<select value={campaignId} onChange={(e) => { setCampaignId(e.target.value); fitted.current = false; setSelected(new Set()); }}>
              {(campaigns.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select></label>
          )}
          <label>
            Collector
            <select value={collectorId} onChange={(e) => setCollectorId(e.target.value)}>
              <option value="">Choose a collector…</option>
              {collectors.map((c) => (
                <option key={c.id} value={c.id}>{c.full_name} — {c.team_ids.map((t) => teamName.get(t)).filter(Boolean).join(", ") || "no team"} · {counts.get(c.id) ?? 0} open</option>
              ))}
            </select>
          </label>
          <div className="tabs">
            <a href="#" className={tab === "points" ? "active" : ""} onClick={(e) => { e.preventDefault(); setTab("points"); setTool("select"); }}>Points</a>
            <a href="#" className={tab === "areas" ? "active" : ""} onClick={(e) => { e.preventDefault(); setTab("areas"); setTool("select"); }}>Work areas</a>
          </div>

          {tab === "points" ? (
            <>
              <div className="small muted">{pts.length} points · {free} not assigned. Click points on the map to pick them, or draw a lasso around several.</div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <button className={tool === "select" ? "" : "secondary"} onClick={() => setTool("select")}>Click to pick</button>
                <button className={tool === "lasso" ? "" : "secondary"} onClick={() => setTool("lasso")}>Lasso</button>
                <button className="secondary" onClick={() => setSelected(new Set(pts.filter((p) => !holderOf.get(p.id)).map((p) => p.id)))}>All free</button>
                <button className="secondary" disabled={!selected.size} onClick={() => setSelected(new Set())}>Clear</button>
                {canEdit && <button className={tool === "add" ? "" : "secondary"} onClick={() => setTool(tool === "add" ? "select" : "add")}>+ New point</button>}
              </div>
              {tool === "add" && (
                <NewPoint
                  campaignId={campaignId} pin={draft[0]} collectorId={collectorId} who={who} plannedDate={plannedDate}
                  onCancel={() => setTool("select")}
                  onSaved={(text) => { setTool("select"); reloadAll(); setMsg({ ok: text }); }}
                />
              )}
              {tool === "lasso" && (
                <div className="card notice small">
                  Click around the points to draw a lasso ({draft.length} corners).{" "}
                  <button disabled={draft.length < 3} onClick={finishLasso}>Pick points inside</button>{" "}
                  <button className="secondary" onClick={() => setTool("select")}>Cancel</button>
                </div>
              )}
              <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <b>{selected.size} point(s) picked</b>
                <label>Planned date (optional)<input type="date" value={plannedDate} onChange={(e) => setPlannedDate(e.target.value)} /></label>
                <label className="inline"><input type="checkbox" checked={takeFromOthers} onChange={(e) => setTakeFromOthers(e.target.checked)} /> Take points from other collectors (only ones not started)</label>
                <button disabled={!collectorId || !selected.size || busy} onClick={assign}>{who ? `Assign to ${who}` : "Choose a collector to assign"}</button>
                <button className="secondary" disabled={!selected.size || busy} onClick={unassign}>Take back (unassign)</button>
                {canEdit && <button className="danger" disabled={!selected.size || busy} onClick={removePicked}>Remove picked point(s)</button>}
              </div>
              {canEdit && selected.size === 1 && (() => {
                const one = pts.find((p) => selected.has(p.id));
                return one ? (
                  <EditPoint
                    key={one.id} point={one} pin={tool === "move" ? draft[0] : undefined} moving={tool === "move"}
                    onMove={() => setTool(tool === "move" ? "select" : "move")}
                    onSaved={(text) => { setTool("select"); reloadAll(); setMsg({ ok: text }); }}
                  />
                ) : null;
              })()}
              <PointTable
                points={pts} selected={selected} setSelected={setSelected} holderOf={holderOf} nameOf={nameOf} color={color}
                collectorId={collectorId} onZoom={(p) => map.current?.easeTo({ center: [p.lon, p.lat], zoom: Math.max(map.current.getZoom(), 15) })}
              />
              {canEdit ? (
                <PointUpload campaignId={campaignId} onDone={(text) => { reloadAll(); fitted.current = false; setMsg({ ok: text }); }} />
              ) : (
                <div className="small muted">Adding, removing or uploading points is done by a manager or admin.</div>
              )}
            </>
          ) : (
            <>
              <div className="small muted">A work area is where a collector should work. Their phone alerts them when they enter or leave it, and supervisors are told if they stay outside.</div>
              {tool !== "draw" ? (
                <button disabled={!collectorId} onClick={() => setTool("draw")}>{who ? `Draw an area for ${who}` : "Choose a collector to draw an area"}</button>
              ) : (
                <div className="card form">
                  <b>Drawing for {who}</b>
                  <div className="small muted">Click the map at each corner ({draft.length} so far, at least 3).</div>
                  <div style={{ display: "flex", gap: 6 }}>
                    <button className="secondary" disabled={!draft.length} onClick={() => setDraft((d) => d.slice(0, -1))}>Undo</button>
                    <button className="secondary" onClick={() => { setDraft([]); setTool("select"); }}>Cancel</button>
                  </div>
                  <label>Name<input value={areaName} onChange={(e) => setAreaName(e.target.value)} placeholder="e.g. Ward 3 north" /></label>
                  <div style={{ display: "flex", gap: 8 }}>
                    <label style={{ flex: 1 }}>From (optional)<input type="date" value={areaFrom} onChange={(e) => setAreaFrom(e.target.value)} /></label>
                    <label style={{ flex: 1 }}>To (optional)<input type="date" value={areaTo} onChange={(e) => setAreaTo(e.target.value)} /></label>
                  </div>
                  <label className="inline"><input type="checkbox" checked={replaceArea} onChange={(e) => setReplaceArea(e.target.checked)} /> Replace their current area</label>
                  <label className="inline"><input type="checkbox" checked={assignInside} onChange={(e) => setAssignInside(e.target.checked)} /> Give them all free points inside</label>
                  <button disabled={draft.length < 3 || busy} onClick={saveArea}>Save work area</button>
                </div>
              )}
              <AreaUpload
                campaignId={campaignId} collectorId={collectorId} who={who}
                onPreview={(rows) => { setPreview(rows); const g = rows.find((r) => r.geometry)?.geometry; if (g) zoomTo(g); }}
                onDone={(text) => { setPreview(null); reload(); setMsg({ ok: text }); }}
              />
              <div className="card" style={{ padding: 0 }}>
                <table className="data">
                  <thead><tr><th>Area</th><th>Collector</th><th className="right">Points</th></tr></thead>
                  <tbody>
                    {myAreas.map((a) => (
                      <tr key={a.id}>
                        <td>
                          <a href="#" onClick={(e) => { e.preventDefault(); zoomTo(a.geometry); }}>{a.name}</a>
                          {(a.valid_from || a.valid_to) && <div className="small muted">{a.valid_from ?? "…"} → {a.valid_to ?? "…"}</div>}
                          <div style={{ display: "flex", gap: 4, flexWrap: "wrap", marginTop: 4 }}>
                            <button className="secondary small" title="Pick the points inside" onClick={() => selectArea(a)}>Pick</button>
                            <button className="secondary small" title="Give the collector every free point inside" onClick={() => assignArea(a)}>Assign</button>
                            <button className="secondary small" onClick={() => renameArea(a)}>Rename</button>
                            <button className="danger small" onClick={() => removeArea(a)}>Remove</button>
                          </div>
                        </td>
                        <td><span className="dot" style={{ background: color.get(a.collector_id) }} /> {a.collector_name}</td>
                        <td className="right">{a.points_inside}</td>
                      </tr>
                    ))}
                    {!myAreas.length && <tr><td colSpan={3} className="muted">No work areas{who ? ` for ${who}` : ""} yet.</td></tr>}
                  </tbody>
                </table>
              </div>
            </>
          )}
          {msg?.ok && <div className="card notice small">{msg.ok}</div>}
          {msg?.err && <div className="error">{msg.err}</div>}
          {(points.error || holders.error || areas.error) && <div className="error">{points.error ?? holders.error ?? areas.error}</div>}
        </div>
      </aside>
      <div className="mapwrap">
        <MapView onReady={onReady} />
        <div className="legend">
          <div className="row"><span className="dot" style={{ background: "#fff", border: "1px solid #344054" }} /> Not assigned</div>
          <div className="row"><span className="dot" style={{ background: "#475467" }} /> Visited / closed</div>
          {collectors.filter((c) => counts.get(c.id)).slice(0, 10).map((c) => (
            <div key={c.id} className="row"><span className="dot" style={{ background: color.get(c.id) }} /> {c.full_name}</div>
          ))}
          <div className="row"><span className="dot" style={{ background: "#FFD43B", border: "2px solid #101828" }} /> Picked / drawing</div>
        </div>
      </div>
    </div>
  );
}

function AreaUpload({ campaignId, collectorId, who, onPreview, onDone }: {
  campaignId: string; collectorId: string; who: string | undefined;
  onPreview: (rows: ImportRow[]) => void; onDone: (text: string) => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [allToOne, setAllToOne] = useState(false);
  const [assign, setAssign] = useState(true);
  const [replace, setReplace] = useState(false);
  const [check, setCheck] = useState<ImportOut | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fields = (dry: boolean): Record<string, string> => ({
    campaign_id: campaignId, dry_run: String(dry), assign_points: String(assign), replace_existing: String(replace),
    ...(allToOne && collectorId ? { collector_id: collectorId } : {}),
  });
  const run = async (dry: boolean) => {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const r = await upload<ImportOut>("/work-areas/import", file, fields(dry));
      if (dry) { setCheck(r); onPreview(r.rows); }
      else {
        setCheck(null);
        onDone(`Imported ${r.created} work area(s).${r.assigned ? ` ${r.assigned.created + r.assigned.moved} point(s) assigned.` : ""}`);
      }
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const good = check?.rows.filter((r) => !r.error).length ?? 0;
  return (
    <div className="section-box">
      <b>Upload work areas</b>
      <div className="small muted">A zipped shapefile (.zip with .shp, .shx, .dbf, .prj — any projection), GeoJSON or KML/KMZ. One area per polygon. A <code>collector</code> (username) column says whose area it is — or give them all to one collector.</div>
      <input type="file" accept=".zip,.geojson,.json,.kml,.kmz" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setCheck(null); }} />
      <label className="inline"><input type="checkbox" checked={allToOne} disabled={!collectorId} onChange={(e) => setAllToOne(e.target.checked)} /> Give every area to {who ?? "the chosen collector"}</label>
      <label className="inline"><input type="checkbox" checked={assign} onChange={(e) => setAssign(e.target.checked)} /> Give each collector the free points inside their area</label>
      <label className="inline"><input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} /> Replace these collectors' current areas</label>
      <div style={{ display: "flex", gap: 6 }}>
        <button className="secondary" disabled={!file || busy} onClick={() => run(true)}>Check file</button>
        <button disabled={!check || !good || busy} onClick={() => run(false)}>Import {good || ""}</button>
      </div>
      {error && <div className="error">{error}</div>}
      {check && (
        <div style={{ maxHeight: 220, overflow: "auto" }}>
          <div className="small">Collector column: <b>{check.collector_field ?? "none found"}</b> · columns: {check.fields.join(", ") || "—"}</div>
          <table className="data">
            <thead><tr><th>#</th><th>Area</th><th>Collector</th><th className="right">Points</th></tr></thead>
            <tbody>
              {check.rows.map((r) => (
                <tr key={r.row}>
                  <td className="small">{r.row}</td>
                  <td>{r.name}{r.error && <div className="small error">{r.error}</div>}</td>
                  <td className="small">{r.collector ?? "—"}</td>
                  <td className="right">{r.error ? "" : r.points_inside}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function PointTable({ points, selected, setSelected, holderOf, nameOf, color, collectorId, onZoom }: {
  points: Point[]; selected: Set<string>; setSelected: (f: (s: Set<string>) => Set<string>) => void;
  holderOf: Map<string, Holder>; nameOf: Map<string, string>; color: Map<string, string>; collectorId: string;
  onZoom: (p: Point) => void;
}) {
  const [q, setQ] = useState("");
  const [show, setShow] = useState<"all" | "free" | "theirs" | "picked">("all");
  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return points.filter((p) => {
      const h = holderOf.get(p.id);
      if (show === "free" && h) return false;
      if (show === "theirs" && (!collectorId || h?.collector_id !== collectorId)) return false;
      if (show === "picked" && !selected.has(p.id)) return false;
      return !needle || p.name.toLowerCase().includes(needle) || p.external_id.toLowerCase().includes(needle);
    });
  }, [points, holderOf, show, collectorId, selected, q]);
  const shown = rows.slice(0, 300);
  const allOn = shown.length > 0 && shown.every((p) => selected.has(p.id));
  const toggle = (id: string) => setSelected((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  return (
    <div className="section-box">
      <b>Points list</b>
      <div style={{ display: "flex", gap: 6 }}>
        <input placeholder="Search name or ID" value={q} onChange={(e) => setQ(e.target.value)} style={{ flex: 1, minWidth: 0 }} />
        <select value={show} onChange={(e) => setShow(e.target.value as typeof show)} style={{ width: 130, flex: "none" }}>
          <option value="all">All</option>
          <option value="free">Not assigned</option>
          <option value="theirs" disabled={!collectorId}>This collector's</option>
          <option value="picked">Picked</option>
        </select>
      </div>
      <div style={{ maxHeight: 320, overflow: "auto" }}>
        <table className="data">
          <thead>
            <tr>
              <th><input type="checkbox" aria-label="Pick all shown" checked={allOn} onChange={() => setSelected((s) => { const n = new Set(s); for (const p of shown) { if (allOn) n.delete(p.id); else n.add(p.id); } return n; })} /></th>
              <th>Point</th><th>With</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((p) => {
              const h = holderOf.get(p.id);
              return (
                <tr key={p.id} className={selected.has(p.id) ? "selected" : ""}>
                  <td><input type="checkbox" aria-label={`Pick ${p.name}`} checked={selected.has(p.id)} onChange={() => toggle(p.id)} /></td>
                  <td><a href="#" onClick={(e) => { e.preventDefault(); onZoom(p); }}>{p.name}</a><div className="small muted">{p.external_id}</div></td>
                  <td className="small">
                    {h ? <><span className="dot" style={{ background: OPEN.includes(h.status) ? color.get(h.collector_id) : "#475467" }} /> {nameOf.get(h.collector_id) ?? "another collector"}{OPEN.includes(h.status) ? "" : ` (${h.status})`}</> : <span className="muted">—</span>}
                  </td>
                </tr>
              );
            })}
            {!rows.length && <tr><td colSpan={3} className="muted">No points match.</td></tr>}
          </tbody>
        </table>
      </div>
      {rows.length > shown.length && <div className="small muted">Showing 300 of {rows.length} — search or filter to narrow.</div>}
    </div>
  );
}

function NewPoint({ campaignId, pin, collectorId, who, plannedDate, onCancel, onSaved }: {
  campaignId: string; pin: [number, number] | undefined; collectorId: string; who: string | undefined; plannedDate: string;
  onCancel: () => void; onSaved: (text: string) => void;
}) {
  const [name, setName] = useState("");
  const [ext, setExt] = useState("");
  const [type, setType] = useState("household");
  const [give, setGive] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const save = async () => {
    if (!pin) return;
    setBusy(true);
    setError(null);
    try {
      const p = await post<Point>("/visit-points", {
        campaign_id: campaignId, name: name.trim(), external_id: ext.trim() || null, type, lon: pin[0], lat: pin[1],
        collector_id: give && collectorId ? collectorId : null, planned_date: plannedDate || null,
      });
      onSaved(`Added ${p.name} (${p.external_id})${give && who ? ` and gave it to ${who}` : ""}.`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="card form">
      <b>New point</b>
      <div className="small muted">{pin ? `Placed at ${pin[1].toFixed(5)}, ${pin[0].toFixed(5)} — click the map again to move it.` : "Click the map where the point is."}</div>
      <label>Name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Household of Musa Ali" /></label>
      <div style={{ display: "flex", gap: 8 }}>
        <label style={{ flex: 1 }}>ID (optional)<input value={ext} onChange={(e) => setExt(e.target.value)} placeholder="auto: PT-00001" /></label>
        <label style={{ flex: 1 }}>Type<select value={type} onChange={(e) => setType(e.target.value)}>{TYPES.map((t) => <option key={t}>{t}</option>)}</select></label>
      </div>
      <label className="inline"><input type="checkbox" checked={give} disabled={!collectorId} onChange={(e) => setGive(e.target.checked)} /> Give it to {who ?? "the chosen collector"}</label>
      {error && <div className="error">{error}</div>}
      <div style={{ display: "flex", gap: 6 }}>
        <button disabled={!pin || !name.trim() || busy} onClick={save}>Save point</button>
        <button className="secondary" onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}

function EditPoint({ point, pin, moving, onMove, onSaved }: {
  point: Point; pin: [number, number] | undefined; moving: boolean; onMove: () => void; onSaved: (text: string) => void;
}) {
  const [name, setName] = useState(point.name);
  const [type, setType] = useState(point.type);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const changed = name.trim() !== point.name || type !== point.type || !!pin;
  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await patch(`/visit-points/${point.id}`, {
        ...(name.trim() !== point.name ? { name: name.trim() } : {}),
        ...(type !== point.type ? { type } : {}),
        ...(pin ? { lon: pin[0], lat: pin[1] } : {}),
      });
      onSaved(`Saved ${name.trim()} (${point.external_id}).`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="section-box">
      <b>Edit {point.external_id}</b>
      <label>Name<input value={name} onChange={(e) => setName(e.target.value)} /></label>
      <label>Type<select value={type} onChange={(e) => setType(e.target.value)}>{TYPES.map((t) => <option key={t}>{t}</option>)}</select></label>
      <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
        <button className={moving ? "" : "secondary"} onClick={onMove}>{moving ? "Cancel move" : "Move on map"}</button>
        {moving && <span className="small muted">{pin ? "New place set — Save to keep it." : "Click the new place on the map."}</span>}
      </div>
      {error && <div className="error">{error}</div>}
      <button disabled={!changed || !name.trim() || busy} onClick={save}>Save changes</button>
    </div>
  );
}

function PointUpload({ campaignId, onDone }: { campaignId: string; onDone: (text: string) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [check, setCheck] = useState<ImportReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async (dry: boolean) => {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const r = await upload<ImportReport>("/visit-points/import", file, { campaign_id: campaignId, dry_run: String(dry) });
      if (dry) setCheck(r);
      else {
        setCheck(null);
        setFile(null);
        onDone(`Uploaded: ${r.created} new point(s), ${r.updated} updated${r.assignments_created ? `, ${r.assignments_created} assigned` : ""}${r.errors.length ? `; ${r.errors.length} row(s) skipped` : ""}.`);
      }
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const template = () => download("/visit-points/template.xlsx", {}).catch((e) => setError(errorMessage(e)));
  const ok = check ? check.created + check.updated : 0;
  return (
    <div className="section-box">
      <b>Upload points (Excel, CSV or GeoJSON)</b>
      <div className="small muted">
        One row per point with columns <code>external_id</code>, <code>name</code>, <code>lat</code>, <code>lon</code>; optional <code>type</code>, <code>collector</code> (username, to assign it), <code>planned_date</code>, <code>priority</code>, <code>geofence_m</code>. The first sheet is read. Rows with an ID that already exists update that point.{" "}
        <a href="#" onClick={(e) => { e.preventDefault(); template(); }}>Download a template</a> (Excel).
      </div>
      <input type="file" accept=".xlsx,.csv,.geojson,.json" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setCheck(null); }} />
      <div style={{ display: "flex", gap: 6 }}>
        <button className="secondary" disabled={!file || busy} onClick={() => run(true)}>Check file</button>
        <button disabled={!check || !ok || busy} onClick={() => run(false)}>Upload {ok || ""}</button>
      </div>
      {error && <div className="error">{error}</div>}
      {check && (
        <div className="small">
          <div><b>{check.created}</b> new · <b>{check.updated}</b> updated · <b>{check.assignments_created}</b> to assign · <b>{check.errors.length}</b> with problems</div>
          {check.errors.length > 0 && (
            <ul style={{ maxHeight: 140, overflow: "auto", margin: "4px 0", paddingLeft: 18 }}>
              {check.errors.slice(0, 50).map((er, i) => <li key={i} className="error">Row {String(er.row ?? "?")}: {String(er.error ?? er.message ?? JSON.stringify(er))}</li>)}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
