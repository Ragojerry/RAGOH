/** Areas & visit points: the geography (state → LGA → ward → settlement) and the points
 * collectors visit. Uploads are checked first (nothing saved), then imported. */
import type { Map as MlMap } from "maplibre-gl";
import { useEffect, useMemo, useRef, useState } from "react";
import { EMPTY, MapView, fitTo, setData } from "../../components/MapView";
import { currentUser, errorMessage, get, post, upload } from "../../lib/api";
import { useData } from "../../lib/hooks";
import {
  AreaSelect, LEVEL_TEXT, ReportView, areaTree, useAreas, useCampaigns,
  type Area, type ImportReport,
} from "./common";

interface Point {
  id: string;
  external_id: string;
  name: string;
  type: string;
  admin_area_id: string | null;
  lat: number;
  lon: number;
  priority: number;
}

export function PlacesTab() {
  const isAdmin = currentUser()!.role === "admin";
  const areas = useAreas();
  return (
    <div className="grid two" style={{ alignItems: "start" }}>
      <AreasCard areas={areas.data ?? []} error={areas.error} isAdmin={isAdmin} onChanged={areas.reload} />
      <PointsCard areas={areas.data ?? []} />
    </div>
  );
}

function AreasCard({ areas, error, isAdmin, onChanged }: { areas: Area[]; error: string | null; isAdmin: boolean; onChanged: () => void }) {
  const [adding, setAdding] = useState(false);
  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const a of areas) c[a.level] = (c[a.level] ?? 0) + 1;
    return c;
  }, [areas]);
  return (
    <div className="card form">
      <h2>Areas</h2>
      <div className="small muted">
        {Object.entries(LEVEL_TEXT).filter(([k]) => counts[k]).map(([k, t]) => `${counts[k]} ${t}${counts[k] === 1 ? "" : "s"}`).join(" · ") || "No areas yet."}
      </div>
      <div className="tree">
        {areaTree(areas).map(({ area, depth }) => (
          <div key={area.id} style={{ paddingLeft: depth * 16 }}>
            {area.name} <span className="small muted">{LEVEL_TEXT[area.level]} · {area.code}</span>
          </div>
        ))}
      </div>
      {error && <div className="error">{error}</div>}
      {isAdmin ? (
        <>
          <FileImport
            title="Import boundaries (GeoJSON)"
            hint={<>A GeoJSON FeatureCollection. Each feature needs <code>code</code>, <code>name</code>, <code>level</code> (state, lga, ward or settlement) and, below the top, <code>parent_code</code>. Re-importing the same codes updates them, so official boundaries can replace the demo rectangles.</>}
            accept=".geojson,.json"
            path="/admin-areas/import"
            fields={{}}
            onImported={onChanged}
          />
          {adding ? <AddArea areas={areas} onDone={() => { setAdding(false); onChanged(); }} /> : <div><button className="secondary" onClick={() => setAdding(true)}>+ Add one area by hand</button></div>}
        </>
      ) : (
        <div className="small muted">Only administrators can change areas.</div>
      )}
    </div>
  );
}

function AddArea({ areas, onDone }: { areas: Area[]; onDone: () => void }) {
  const [f, setF] = useState({ name: "", code: "", level: "ward" as Area["level"], parent_id: "" });
  const [error, setError] = useState<string | null>(null);
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await post("/admin-areas", { name: f.name.trim(), code: f.code.trim(), level: f.level, parent_id: f.parent_id || null });
      onDone();
    } catch (err) {
      setError(errorMessage(err));
    }
  };
  return (
    <form className="card form" onSubmit={save}>
      <div className="grid" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <label>Name<input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
        <label>Code<input required value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} placeholder="e.g. FCT-AMAC-W01" /></label>
        <label>
          Level
          <select value={f.level} onChange={(e) => setF({ ...f, level: e.target.value as Area["level"] })}>
            {(Object.keys(LEVEL_TEXT) as Area["level"][]).map((l) => <option key={l} value={l}>{LEVEL_TEXT[l]}</option>)}
          </select>
        </label>
        <label>Inside<AreaSelect areas={areas} value={f.parent_id} onChange={(id) => setF({ ...f, parent_id: id })} placeholder="(top level)" /></label>
      </div>
      <div className="small muted">Without a boundary, points are matched to this area only by the area code in the visit-point file.</div>
      {error && <div className="error">{error}</div>}
      <div><button>Add area</button></div>
    </form>
  );
}

function PointsCard({ areas }: { areas: Area[] }) {
  const campaigns = useCampaigns();
  const [campaignId, setCampaignId] = useState("");
  const [areaId, setAreaId] = useState("");
  useEffect(() => {
    if (!campaignId && campaigns.data?.[0]) setCampaignId(campaigns.data[0].id);
  }, [campaigns.data, campaignId]);
  const points = useData(
    () => (campaignId ? get<{ total: number; items: Point[] }>("/visit-points", { campaign_id: campaignId, admin_area_id: areaId || null, limit: 2000 }) : Promise.resolve({ total: 0, items: [] })),
    [campaignId, areaId],
  );
  const map = useRef<MlMap | null>(null);
  const draw = (m: MlMap, items: Point[]) => {
    setData(m, "pts", {
      type: "FeatureCollection",
      features: items.map((p) => ({ type: "Feature", geometry: { type: "Point", coordinates: [p.lon, p.lat] }, properties: { name: p.name } })),
    });
    fitTo(m, items.map((p) => [p.lon, p.lat]));
  };
  useEffect(() => {
    if (map.current && points.data) draw(map.current, points.data.items);
  }, [points.data]);
  const areaName = new Map(areas.map((a) => [a.id, a.name]));

  return (
    <div className="card form">
      <h2>Visit points</h2>
      <div className="filters">
        {(campaigns.data?.length ?? 0) > 1 && (
          <label>
            Project
            <select value={campaignId} onChange={(e) => setCampaignId(e.target.value)}>
              {(campaigns.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
        )}
        <label>Area<AreaSelect areas={areas} value={areaId} onChange={setAreaId} placeholder="All areas" /></label>
        <span className="small muted" style={{ alignSelf: "center" }}>{points.data ? `${points.data.total} points` : ""}{points.data && points.data.total > points.data.items.length ? ` (showing ${points.data.items.length})` : ""}</span>
      </div>
      <div style={{ position: "relative", height: 300, borderRadius: 8, overflow: "hidden", border: "1px solid var(--border)" }}>
        <MapView
          onReady={(m) => {
            map.current = m;
            setData(m, "pts", EMPTY);
            m.addLayer({ id: "pts", type: "circle", source: "pts", paint: { "circle-radius": 4, "circle-color": "#257de0", "circle-stroke-color": "#fff", "circle-stroke-width": 1 } });
            if (points.data) draw(m, points.data.items);
            return () => { map.current = null; };
          }}
        />
      </div>
      {points.error && <div className="error">{points.error}</div>}
      <div style={{ maxHeight: 220, overflow: "auto" }}>
        <table className="data">
          <thead><tr><th>ID</th><th>Name</th><th>Type</th><th>Area</th></tr></thead>
          <tbody>
            {(points.data?.items ?? []).slice(0, 200).map((p) => (
              <tr key={p.id}><td className="small">{p.external_id}</td><td>{p.name}</td><td className="small">{p.type}</td><td className="small">{p.admin_area_id ? areaName.get(p.admin_area_id) ?? "" : "—"}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      {campaignId && (
        <FileImport
          title="Upload visit points (CSV, Excel or GeoJSON)"
          hint={<>Columns: <code>external_id</code>, <code>name</code>, <code>lat</code>, <code>lon</code> (required), and optionally <code>type</code> (household, settlement, facility, school, other), <code>admin_area_code</code>, <code>priority</code>, <code>geofence_m</code>, <code>window_start</code>/<code>window_end</code> (HH:MM), <code>planned_date</code> (YYYY-MM-DD) and <code>collector</code> (username, to assign it). Other columns are kept as extra details. Re-uploading the same IDs updates them.</>}
          accept=".csv,.xlsx,.geojson,.json"
          path="/visit-points/import"
          fields={{ campaign_id: campaignId }}
          onImported={points.reload}
        />
      )}
    </div>
  );
}

/** Choose a file → Check (dry run, nothing saved) → Import. */
function FileImport({ title, hint, accept, path, fields, onImported }: {
  title: string;
  hint: React.ReactNode;
  accept: string;
  path: string;
  fields: Record<string, string>;
  onImported: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [report, setReport] = useState<{ r: ImportReport; dry: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async (dry: boolean) => {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const r = await upload<ImportReport>(path, file, { ...fields, dry_run: String(dry) });
      setReport({ r, dry });
      if (!dry) onImported();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="section-box">
      <b>{title}</b>
      <div className="small muted">{hint}</div>
      <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
        <input type="file" accept={accept} onChange={(e) => { setFile(e.target.files?.[0] ?? null); setReport(null); }} />
        <button className="secondary" disabled={!file || busy} onClick={() => run(true)}>Check file</button>
        <button disabled={!file || busy || !report?.dry} onClick={() => run(false)} title={report?.dry ? "" : "Check the file first"}>Import</button>
      </div>
      {error && <div className="error">{error}</div>}
      {report && <ReportView report={report.r} dryRun={report.dry} />}
    </div>
  );
}
