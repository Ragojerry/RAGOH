/**
 * Form data: analyse a form's submissions, browse and download them, track custom KPIs,
 * and connect Power BI, Excel, Google Sheets, Kibana and other tools.
 */
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { BarCell } from "../components/Table";
import { ColumnChart, StatTile } from "../components/charts";
import { currentUser, del, download, errorMessage, get, post, put, withQuery } from "../lib/api";
import { useData } from "../lib/hooks";

interface Campaign { id: string; name: string }
interface FormItem { id: string; campaign_id: string; name: string; kind: string; is_active: boolean; submissions: number; last_submission: string | null }
interface Choice { name: string; label: string }
interface Question { name: string; label: string; type: string; group?: string; choices?: Choice[]; meta?: boolean }
interface Team { id: string; name: string; campaign_id: string }
interface Person { id: string; full_name: string; role: string }
export interface Cond { field: string; op: string; value?: unknown }
interface QSummary {
  name: string; label: string; type: string; answered: number; missing: number;
  counts?: { value: string; label: string; count: number }[];
  stats?: { min: number; max: number; mean: number; median: number; sum: number };
  histogram?: { from: number; to: number; count: number }[];
  top?: { value: string; count: number }[];
  range?: { first: string; last: string };
}
interface Summary {
  total: number; collectors: number; first: string | null; last: string | null; median_duration_min: number | null;
  with_location: number; by_day: { date: string; count: number }[]; by_collector: { name: string; count: number }[];
  by_team: { name: string; count: number }[]; questions: QSummary[]; truncated: boolean;
}
type Row = Record<string, unknown>;
interface Page { total: number; columns: string[]; items: Row[]; truncated: boolean }
interface Kpi {
  id?: string; form_id: string; name: string; description?: string | null; agg: string; field?: string | null;
  filters: Cond[]; numerator: Cond[]; target?: number | null; higher_is_better: boolean; unit?: string | null;
  breakdown: string; position?: number; form_name?: string;
}
interface KpiValue {
  id: string; name: string; form: string; value: number | null; target: number | null; unit: string | null;
  status: "on_track" | "close" | "off_track" | null; n: number; breakdown_by: string; description: string | null;
  breakdown?: { group: string; value: number | null; n: number }[];
}
interface Token { id: string; name: string; prefix: string; created_at: string; expires_at: string | null; last_used_at: string | null; token?: string }

const OPS: Record<string, [string, string][]> = {
  number: [["eq", "="], ["ne", "≠"], ["gt", ">"], ["gte", "≥"], ["lt", "<"], ["lte", "≤"], ["empty", "is empty"], ["not_empty", "is answered"]],
  choice: [["eq", "is"], ["ne", "is not"], ["in", "is any of"], ["empty", "is empty"], ["not_empty", "is answered"]],
  multi: [["contains", "includes"], ["in", "includes any of"], ["empty", "is empty"], ["not_empty", "is answered"]],
  text: [["eq", "is"], ["ne", "is not"], ["contains", "contains"], ["empty", "is empty"], ["not_empty", "is answered"]],
  date: [["eq", "on"], ["gte", "on or after"], ["lte", "on or before"], ["empty", "is empty"], ["not_empty", "is answered"]],
};
const kindOf = (q?: Question) =>
  !q ? "text" : ["integer", "decimal", "calculate", "repeat"].includes(q.type) ? "number" : q.type === "select_one" ? "choice"
    : q.type === "select_multiple" ? "multi" : ["date", "datetime"].includes(q.type) ? "date" : "text";
const AGGS: [string, string][] = [
  ["count", "Number of submissions"], ["percent", "Percentage of submissions where…"], ["sum", "Total of a number"],
  ["avg", "Average of a number"], ["median", "Median of a number"], ["min", "Smallest value"], ["max", "Largest value"],
  ["distinct", "Number of different answers"],
];
const STATUS: Record<string, [string, string, string]> = {
  on_track: ["✓", "On track", "var(--st-at-point)"], close: ["!", "Close to target", "var(--sev-medium)"], off_track: ["✕", "Off track", "var(--sev-high)"],
};
const BY: Record<string, string> = { team: "team", collector: "collector", area: "area", day: "day" };
const fmt = (v: unknown) => (typeof v === "number" ? v.toLocaleString(undefined, { maximumFractionDigits: 2 }) : v == null ? "" : Array.isArray(v) ? v.join(" ") : String(v));
const META_HEAD: [string, string][] = [["_ended_at", "Submitted"], ["_collector", "Collector"], ["_team", "Team"], ["_point_id", "Point"], ["_duration_min", "Minutes"]];

export function DataPage() {
  const me = currentUser()!;
  const canEdit = me.role === "admin" || me.role === "manager";
  const campaigns = useData(() => get<Campaign[]>("/campaigns"), []);
  const [campaignId, setCampaignId] = useState("");
  useEffect(() => { if (!campaignId && campaigns.data?.[0]) setCampaignId(campaigns.data[0].id); }, [campaigns.data, campaignId]);
  const forms = useData(() => (campaignId ? get<FormItem[]>("/form-data/forms", { campaign_id: campaignId }) : Promise.resolve([])), [campaignId]);
  const [formId, setFormId] = useState("");
  useEffect(() => {
    const list = forms.data ?? [];
    if (list.length && !list.some((f) => f.id === formId)) setFormId([...list].sort((a, b) => b.submissions - a.submissions)[0]!.id);
  }, [forms.data, formId]);
  const fields = useData(() => (formId ? get<{ questions: Question[]; meta: Question[] }>(`/form-data/${formId}/fields`) : Promise.resolve(null)), [formId]);
  const teams = useData(() => get<Team[]>("/teams"), []);
  const people = useData(() => get<Person[]>("/users", { role: "collector" }), []);

  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [teamId, setTeamId] = useState("");
  const [collectorId, setCollectorId] = useState("");
  const [conds, setConds] = useState<Cond[]>([]);
  const [tab, setTab] = useState<"summary" | "table" | "kpis" | "connect">("summary");
  const ready = conds.filter((c) => c.field && (["empty", "not_empty"].includes(c.op) || (c.value !== undefined && c.value !== "")));
  const params = useMemo(() => ({
    date_from: from || undefined, date_to: to || undefined, team_id: teamId || undefined, collector_id: collectorId || undefined,
    filters: ready.length ? JSON.stringify(ready) : undefined,
  }), [from, to, teamId, collectorId, ready]);
  const key = JSON.stringify(params);
  const allFields = useMemo(() => [...(fields.data?.questions ?? []), ...(fields.data?.meta ?? [])], [fields.data]);
  const form = forms.data?.find((f) => f.id === formId);
  const campaignTeams = (teams.data ?? []).filter((t) => !campaignId || t.campaign_id === campaignId);

  return (
    <div className="page">
      <div style={{ display: "flex", alignItems: "baseline", gap: 12, flexWrap: "wrap" }}>
        <h1 style={{ margin: 0 }}>Form data</h1>
        <span className="muted small">Analyse submissions, download them, track KPIs and connect your BI tools.</span>
      </div>
      <div className="card filters">
        {(campaigns.data?.length ?? 0) > 1 && (
          <label>Project<select value={campaignId} onChange={(e) => { setCampaignId(e.target.value); setFormId(""); setConds([]); }}>
            {(campaigns.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select></label>
        )}
        <label>Form<select value={formId} onChange={(e) => { setFormId(e.target.value); setConds([]); }}>
          {(forms.data ?? []).map((f) => <option key={f.id} value={f.id}>{f.name} ({f.submissions.toLocaleString()})</option>)}
        </select></label>
        <label>From<input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} /></label>
        <label>To<input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} /></label>
        <label>Team<select value={teamId} onChange={(e) => setTeamId(e.target.value)}>
          <option value="">All teams</option>
          {campaignTeams.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select></label>
        <label>Collector<select value={collectorId} onChange={(e) => setCollectorId(e.target.value)}>
          <option value="">Everyone</option>
          {(people.data ?? []).map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}
        </select></label>
        {(from || to || teamId || collectorId || conds.length > 0) && (
          <button className="secondary" onClick={() => { setFrom(""); setTo(""); setTeamId(""); setCollectorId(""); setConds([]); }}>Clear filters</button>
        )}
        <div style={{ flexBasis: "100%" }}>
          <Conditions fields={allFields} value={conds} onChange={setConds} addLabel="+ Filter by an answer" />
        </div>
      </div>
      <div className="tabs">
        {([["summary", "Summary"], ["table", "Submissions"], ["kpis", "KPIs"], ["connect", "Connect BI tools"]] as const).map(([k, l]) => (
          <a key={k} href="#" className={tab === k ? "active" : ""} onClick={(e) => { e.preventDefault(); setTab(k); }}>{l}</a>
        ))}
      </div>
      {!forms.data?.length && !forms.loading && <div className="card muted">This project has no forms yet. Upload one in Admin → Forms.</div>}
      {formId && tab === "summary" && <SummaryTab formId={formId} params={params} paramsKey={key} />}
      {formId && tab === "table" && <TableTab formId={formId} form={form} params={params} paramsKey={key} questions={fields.data?.questions ?? []} />}
      {tab === "kpis" && <KpisTab campaignId={campaignId} forms={forms.data ?? []} params={params} paramsKey={key} canEdit={canEdit} defaultFormId={formId} />}
      {tab === "connect" && <ConnectTab forms={forms.data ?? []} campaignId={campaignId} isAdmin={me.role === "admin"} />}
    </div>
  );
}

// ---- filters --------------------------------------------------------------------------------
export function Conditions({ fields, value, onChange, addLabel }: { fields: Question[]; value: Cond[]; onChange: (c: Cond[]) => void; addLabel: string }) {
  const set = (i: number, c: Partial<Cond>) => onChange(value.map((x, j) => (j === i ? { ...x, ...c } : x)));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      {value.map((c, i) => {
        const q = fields.find((f) => f.name === c.field);
        const kind = kindOf(q);
        const needsValue = !["empty", "not_empty"].includes(c.op);
        return (
          <div key={i} style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
            <select value={c.field} aria-label="Question" onChange={(e) => {
              const nq = fields.find((f) => f.name === e.target.value);
              set(i, { field: e.target.value, op: OPS[kindOf(nq)]![0]![0], value: "" });
            }} style={{ maxWidth: 320 }}>
              <option value="">Choose a question…</option>
              {fields.map((f) => <option key={f.name} value={f.name}>{f.meta ? `• ${f.label}` : f.label}</option>)}
            </select>
            <select value={c.op} aria-label="Condition" onChange={(e) => set(i, { op: e.target.value })}>
              {OPS[kind]!.map(([o, l]) => <option key={o} value={o}>{l}</option>)}
            </select>
            {needsValue && (q?.choices?.length ? (
              c.op === "in" ? (
                <select multiple value={Array.isArray(c.value) ? (c.value as string[]) : []} aria-label="Values" style={{ minHeight: 60 }}
                  onChange={(e) => set(i, { value: Array.from(e.target.selectedOptions).map((o) => o.value) })}>
                  {q.choices.map((ch) => <option key={ch.name} value={ch.name}>{ch.label}</option>)}
                </select>
              ) : (
                <select value={String(c.value ?? "")} aria-label="Value" onChange={(e) => set(i, { value: e.target.value })}>
                  <option value="">…</option>
                  {q.choices.map((ch) => <option key={ch.name} value={ch.name}>{ch.label}</option>)}
                </select>
              )
            ) : (
              <input aria-label="Value" type={kind === "number" ? "number" : kind === "date" ? "date" : "text"} value={String(c.value ?? "")}
                onChange={(e) => set(i, { value: kind === "number" && e.target.value !== "" ? Number(e.target.value) : e.target.value })} style={{ width: 160 }} />
            ))}
            <button className="secondary small" aria-label="Remove condition" onClick={() => onChange(value.filter((_, j) => j !== i))}>✕</button>
          </div>
        );
      })}
      <div><button className="secondary small" disabled={!fields.length} onClick={() => onChange([...value, { field: "", op: "eq", value: "" }])}>{addLabel}</button></div>
    </div>
  );
}

// ---- summary --------------------------------------------------------------------------------
function SummaryTab({ formId, params, paramsKey }: { formId: string; params: Record<string, string | undefined>; paramsKey: string }) {
  const s = useData(() => get<Summary>(`/form-data/${formId}/summary`, params), [formId, paramsKey]);
  if (s.error) return <div className="error">{s.error}</div>;
  if (!s.data) return <div className="muted">Loading…</div>;
  const d = s.data;
  if (!d.total) return <div className="card muted">No submissions match these filters yet.</div>;
  return (
    <>
      {d.truncated && <div className="card notice small">Showing the newest 200,000 submissions. Narrow the dates to see the rest.</div>}
      <div className="grid tiles">
        <StatTile label="Submissions" value={d.total.toLocaleString()} sub={d.first ? `${d.first} → ${d.last}` : undefined} />
        <StatTile label="Collectors" value={d.collectors} sub={`${(d.total / Math.max(1, d.collectors)).toFixed(1)} each on average`} />
        <StatTile label="Median time per form" value={d.median_duration_min != null ? `${d.median_duration_min} min` : "—"} />
        <StatTile label="With GPS location" value={`${Math.round((100 * d.with_location) / d.total)}%`} sub={`${d.with_location} of ${d.total}`} />
      </div>
      <div className="grid two">
        <ColumnChart title="Submissions per day" unit="submissions" data={d.by_day.map((x) => ({ key: x.date, label: x.date.slice(5), tip: x.date, value: x.count }))} />
        <RankCard title="By team" items={d.by_team} total={d.total} />
      </div>
      <RankCard title="By collector (top 30)" items={d.by_collector} total={d.total} />
      <h2 style={{ margin: "6px 0 0" }}>Answers</h2>
      <div className="grid two">
        {d.questions.map((q) => <QuestionCard key={q.name} q={q} />)}
      </div>
    </>
  );
}

function RankCard({ title, items, total }: { title: string; items: { name: string; count: number }[]; total: number }) {
  const max = Math.max(1, ...items.map((i) => i.count));
  return (
    <div className="card">
      <h2>{title}</h2>
      <table className="data">
        <tbody>
          {items.map((i) => (
            <tr key={i.name}>
              <td>{i.name}</td>
              <td style={{ width: "50%" }}><BarCell pct={(100 * i.count) / max} label={`${i.count.toLocaleString()} (${Math.round((100 * i.count) / total)}%)`} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function QuestionCard({ q }: { q: QSummary }) {
  const base = q.answered || 1;
  return (
    <div className="card">
      <div style={{ fontWeight: 700 }}>{q.label}</div>
      <div className="small muted" style={{ marginBottom: 6 }}>
        <code>{q.name}</code> · {q.type.replace("_", " ")} · {q.answered.toLocaleString()} answered{q.missing ? `, ${q.missing.toLocaleString()} blank or skipped` : ""}
      </div>
      {q.counts && (
        <table className="data"><tbody>
          {q.counts.map((c) => (
            <tr key={c.value}><td>{c.label}</td><td style={{ width: "55%" }}><BarCell pct={(100 * c.count) / base} label={`${c.count.toLocaleString()} (${Math.round((100 * c.count) / base)}%)`} /></td></tr>
          ))}
        </tbody></table>
      )}
      {q.counts && q.type === "select_multiple" && <div className="small muted">People can pick several answers, so percentages can add up to more than 100%.</div>}
      {q.stats && (
        <>
          <div style={{ display: "flex", gap: 16, flexWrap: "wrap", margin: "4px 0 8px" }} className="small">
            {(["mean", "median", "min", "max", "sum"] as const).map((k) => (
              <div key={k}><div className="muted">{k === "mean" ? "Average" : k[0]!.toUpperCase() + k.slice(1)}</div><b className="num">{fmt(q.stats![k])}</b></div>
            ))}
          </div>
          {q.histogram && q.histogram.length > 1 && (
            <table className="data"><tbody>
              {q.histogram.map((h) => {
                const max = Math.max(1, ...q.histogram!.map((x) => x.count));
                return <tr key={`${h.from}`}><td className="num" style={{ whiteSpace: "nowrap" }}>{h.from === h.to ? fmt(h.from) : `${fmt(h.from)}–${fmt(h.to)}`}</td><td style={{ width: "65%" }}><BarCell pct={(100 * h.count) / max} label={h.count.toLocaleString()} /></td></tr>;
              })}
            </tbody></table>
          )}
        </>
      )}
      {q.top && (
        <table className="data"><tbody>
          {q.top.map((t) => <tr key={t.value}><td>{t.value || <span className="muted">(blank)</span>}</td><td className="right num">{t.count}</td></tr>)}
        </tbody></table>
      )}
      {q.range && <div className="small">From <b>{q.range.first}</b> to <b>{q.range.last}</b></div>}
      {!q.counts && !q.stats && !q.top && !q.range && <div className="small muted">{q.answered ? "See the Submissions tab for these answers." : "No answers yet."}</div>}
    </div>
  );
}

// ---- table ----------------------------------------------------------------------------------
function TableTab({ formId, form, params, paramsKey, questions }: { formId: string; form?: FormItem; params: Record<string, string | undefined>; paramsKey: string; questions: Question[] }) {
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [labels, setLabels] = useState(true);
  const [open, setOpen] = useState<Row | null>(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => setOffset(0), [paramsKey, search, formId]);
  const page = useData(() => get<Page>(`/form-data/${formId}/submissions`, { ...params, q: search || undefined, offset, limit: 50 }), [formId, paramsKey, search, offset]);
  const qmap = useMemo(() => new Map(questions.map((x) => [x.name, x])), [questions]);
  const show = (col: string, v: unknown) => {
    const qq = qmap.get(col);
    if (!labels || !qq?.choices || v == null || v === "") return fmt(v);
    const lab = new Map(qq.choices.map((c) => [c.name, c.label]));
    const parts = Array.isArray(v) ? v.map(String) : qq.type === "select_multiple" ? String(v).split(" ") : [String(v)];
    return parts.map((p) => lab.get(p) ?? p).join(", ");
  };
  const dl = async (format: string) => {
    setBusy(format); setErr(null);
    try { await download(`/form-data/${formId}/export`, { ...params, format, labels: String(labels) }); } catch (e) { setErr(errorMessage(e)); } finally { setBusy(""); }
  };
  const cols = page.data?.columns ?? [];
  return (
    <>
      <div className="card" style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
        <form onSubmit={(e) => { e.preventDefault(); setSearch(q); }} style={{ display: "flex", gap: 6 }}>
          <input placeholder="Search any answer, collector or point" value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 280 }} />
          <button className="secondary">Search</button>
        </form>
        <label className="inline"><input type="checkbox" checked={labels} onChange={(e) => setLabels(e.target.checked)} /> Show answer labels (not codes)</label>
        <span style={{ flex: 1 }} />
        <b className="small">Download {page.data ? `${page.data.total.toLocaleString()} submission(s)` : ""}:</b>
        <button disabled={!!busy} onClick={() => dl("xlsx")}>{busy === "xlsx" ? "Preparing…" : "Excel"}</button>
        <button className="secondary" disabled={!!busy} onClick={() => dl("csv")}>{busy === "csv" ? "Preparing…" : "CSV"}</button>
        <button className="secondary" disabled={!!busy} onClick={() => dl("geojson")}>{busy === "geojson" ? "Preparing…" : "GeoJSON (map)"}</button>
      </div>
      {err && <div className="error">{err}</div>}
      <div className="small muted">Downloads use the filters above{search ? "" : ""}{form ? ` · ${form.name}` : ""}. Every download is recorded in the audit log.</div>
      {page.error && <div className="error">{page.error}</div>}
      <div className="card" style={{ padding: 0, overflow: "auto", maxHeight: "60vh" }}>
        <table className="data">
          <thead><tr>{META_HEAD.map(([, l]) => <th key={l}>{l}</th>)}{cols.map((c) => <th key={c} title={qmap.get(c)?.label}>{c}</th>)}</tr></thead>
          <tbody>
            {(page.data?.items ?? []).map((r) => (
              <tr key={String(r._id)} onClick={() => setOpen(r)} style={{ cursor: "pointer" }}>
                {META_HEAD.map(([k]) => <td key={k} className="small" style={{ whiteSpace: "nowrap" }}>{k === "_ended_at" ? String(r[k] ?? "").replace("T", " ").slice(0, 16) : fmt(r[k])}</td>)}
                {cols.map((c) => <td key={c} className="small">{show(c, r[c])}</td>)}
              </tr>
            ))}
            {page.data && !page.data.items.length && <tr><td colSpan={META_HEAD.length + cols.length} className="muted">No submissions match.</td></tr>}
          </tbody>
        </table>
      </div>
      {page.data && page.data.total > 50 && (
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <button className="secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))}>← Newer</button>
          <span className="small">{offset + 1}–{Math.min(offset + 50, page.data.total)} of {page.data.total.toLocaleString()}</span>
          <button className="secondary" disabled={offset + 50 >= page.data.total} onClick={() => setOffset(offset + 50)}>Older →</button>
        </div>
      )}
      {open && (
        <div className="drawer" role="dialog" aria-label="Submission">
          <div className="form">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ margin: 0 }}>Submission</h2>
              <button className="secondary" onClick={() => setOpen(null)}>Close</button>
            </div>
            <table className="data"><tbody>
              {([["_ended_at", "Submitted"], ["_collector", "Collector"], ["_team", "Team"], ["_area", "Area"], ["_point_id", "Visit point"], ["_duration_min", "Minutes"], ["_lat", "Latitude"], ["_lon", "Longitude"], ["_accuracy_m", "GPS accuracy (m)"], ["_form_version", "Form version"], ["_id", "Submission ID"]] as const).map(([k, l]) => (
                <tr key={k}><td className="muted">{l}</td><td>{fmt(open[k])}</td></tr>
              ))}
              {cols.map((c) => <tr key={c}><td className="muted">{qmap.get(c)?.label ?? c}</td><td>{show(c, open[c]) || <span className="muted">—</span>}</td></tr>)}
            </tbody></table>
          </div>
        </div>
      )}
    </>
  );
}

// ---- KPIs -----------------------------------------------------------------------------------
function KpisTab({ campaignId, forms, params, paramsKey, canEdit, defaultFormId }: {
  campaignId: string; forms: FormItem[]; params: Record<string, string | undefined>; paramsKey: string; canEdit: boolean; defaultFormId: string;
}) {
  const kpis = useData(() => (campaignId ? get<Kpi[]>("/kpis", { campaign_id: campaignId }) : Promise.resolve([])), [campaignId]);
  const values = useData(() => (campaignId ? get<KpiValue[]>("/kpis/values", { ...params, campaign_id: campaignId, filters: undefined }) : Promise.resolve([])), [campaignId, paramsKey]);
  const [editing, setEditing] = useState<Kpi | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const reload = () => { kpis.reload(); values.reload(); };
  const blank: Kpi = { form_id: defaultFormId, name: "", agg: "percent", filters: [], numerator: [], higher_is_better: true, breakdown: "team", target: null, unit: "%" };
  return (
    <>
      <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
        <span className="small muted" style={{ flex: 1 }}>KPIs follow the date, team and collector filters above (not the answer filters — each KPI has its own).</span>
        {canEdit && <button onClick={() => setEditing(blank)}>+ New KPI</button>}
      </div>
      {values.error && <div className="error">{values.error}</div>}
      {values.data && !values.data.length && (
        <div className="card muted">No KPIs yet.{canEdit ? " Make one with + New KPI — for example “% of households with a net”, “Average household size” or “Children under 5 reached”." : " A manager or admin can add them."}</div>
      )}
      <div className="grid tiles" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(240px, 1fr))" }}>
        {(values.data ?? []).map((v) => {
          const st = v.status ? STATUS[v.status] : null;
          return (
            <div key={v.id} className="card tile" style={{ borderTop: st ? `4px solid ${st[2]}` : undefined, cursor: "pointer" }} onClick={() => setOpen(open === v.id ? null : v.id)}>
              <div className="label">{v.name}</div>
              <div className="value num">{v.value == null ? "—" : `${fmt(v.value)}${v.unit === "%" ? "%" : v.unit ? ` ${v.unit}` : ""}`}</div>
              <div className="sub">
                {v.target != null && <>Target {fmt(v.target)}{v.unit === "%" ? "%" : ""} · </>}
                {st && <b style={{ color: st[2] }}>{st[0]} {st[1]}</b>}
                {!st && <>{v.n.toLocaleString()} submissions</>}
              </div>
              <div className="sub">{v.form}{v.description ? ` · ${v.description}` : ""}</div>
            </div>
          );
        })}
      </div>
      {open && (() => {
        const v = values.data?.find((x) => x.id === open);
        const k = kpis.data?.find((x) => x.id === open);
        if (!v) return null;
        const max = Math.max(1e-9, ...(v.breakdown ?? []).map((b) => b.value ?? 0));
        return (
          <div className="card">
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <h2 style={{ margin: 0, flex: 1 }}>{v.name} — by {BY[v.breakdown_by] ?? v.breakdown_by}</h2>
              {canEdit && k && <button className="secondary small" onClick={() => setEditing(k)}>Edit</button>}
              {canEdit && k && <button className="danger small" onClick={async () => { if (window.confirm(`Delete the KPI “${v.name}”?`)) { await del(`/kpis/${v.id}`); setOpen(null); reload(); } }}>Delete</button>}
            </div>
            <table className="data"><thead><tr><th>{(BY[v.breakdown_by] ?? v.breakdown_by).replace(/^./, (c) => c.toUpperCase())}</th><th>Value</th><th className="right">Submissions</th></tr></thead><tbody>
              {(v.breakdown ?? []).map((b) => (
                <tr key={b.group}><td>{b.group}</td><td style={{ width: "50%" }}><BarCell pct={b.value == null ? 0 : (100 * b.value) / max} label={b.value == null ? "—" : `${fmt(b.value)}${v.unit === "%" ? "%" : ""}`} /></td><td className="right num">{b.n}</td></tr>
              ))}
            </tbody></table>
          </div>
        );
      })()}
      {editing && <KpiEditor kpi={editing} forms={forms} params={params} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
    </>
  );
}

function KpiEditor({ kpi, forms, params, onClose, onSaved }: { kpi: Kpi; forms: FormItem[]; params: Record<string, string | undefined>; onClose: () => void; onSaved: () => void }) {
  const [k, setK] = useState<Kpi>(kpi);
  const [preview, setPreview] = useState<KpiValue | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const fields = useData(() => (k.form_id ? get<{ questions: Question[]; meta: Question[] }>(`/form-data/${k.form_id}/fields`) : Promise.resolve(null)), [k.form_id]);
  const all = [...(fields.data?.questions ?? []), ...(fields.data?.meta ?? [])];
  const numeric = all.filter((q) => kindOf(q) === "number");
  const fieldList = k.agg === "distinct" ? all : numeric;
  const set = (p: Partial<Kpi>) => setK((x) => ({ ...x, ...p }));
  const clean = (cs: Cond[]) => cs.filter((c) => c.field && (["empty", "not_empty"].includes(c.op) || (c.value !== undefined && c.value !== "")));
  const body = () => ({ ...k, filters: clean(k.filters), numerator: clean(k.numerator), field: ["count", "percent"].includes(k.agg) ? null : k.field, target: k.target === null || (k.target as unknown) === "" ? null : Number(k.target) });
  useEffect(() => {
    const t = setTimeout(async () => {
      if (!k.form_id || (!["count", "percent"].includes(k.agg) && !k.field) || (k.agg === "percent" && !clean(k.numerator).length)) { setPreview(null); return; }
      try {
        setPreview(await post<KpiValue>(withQuery("/kpis/preview", { ...params, filters: undefined }), { ...body(), name: k.name || "Preview" }));
      } catch { setPreview(null); }
    }, 400);
    return () => clearTimeout(t);
  }, [JSON.stringify(k)]);
  const save = async () => {
    setBusy(true); setError(null);
    try {
      if (k.id) await put(`/kpis/${k.id}`, body()); else await post("/kpis", body());
      onSaved();
    } catch (e) { setError(errorMessage(e)); } finally { setBusy(false); }
  };
  return (
    <div className="drawer" role="dialog" aria-label="KPI">
      <div className="form">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h2 style={{ margin: 0 }}>{k.id ? "Edit KPI" : "New KPI"}</h2>
          <button className="secondary" onClick={onClose}>Close</button>
        </div>
        <label>Name<input value={k.name} onChange={(e) => set({ name: e.target.value })} placeholder="e.g. Households with a mosquito net" /></label>
        <label>Form<select value={k.form_id} onChange={(e) => set({ form_id: e.target.value, field: null, filters: [], numerator: [] })}>
          {forms.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
        </select></label>
        <label>Calculation<select value={k.agg} onChange={(e) => set({ agg: e.target.value, unit: e.target.value === "percent" ? "%" : k.unit === "%" ? "" : k.unit })}>
          {AGGS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select></label>
        {!["count", "percent"].includes(k.agg) && (
          <label>Question<select value={k.field ?? ""} onChange={(e) => set({ field: e.target.value })}>
            <option value="">Choose…</option>
            {fieldList.map((q) => <option key={q.name} value={q.name}>{q.meta ? `• ${q.label}` : q.label}</option>)}
          </select></label>
        )}
        <div>
          <div className="small" style={{ fontWeight: 600, color: "var(--text-2)" }}>Only include submissions where (optional)</div>
          <Conditions fields={all} value={k.filters} onChange={(filters) => set({ filters })} addLabel="+ Add condition" />
        </div>
        {k.agg === "percent" && (
          <div>
            <div className="small" style={{ fontWeight: 600, color: "var(--text-2)" }}>Count towards the percentage when</div>
            <Conditions fields={all} value={k.numerator} onChange={(numerator) => set({ numerator })} addLabel="+ Add condition" />
          </div>
        )}
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <label style={{ flex: 1 }}>Target (optional)<input type="number" value={k.target ?? ""} onChange={(e) => set({ target: e.target.value === "" ? null : Number(e.target.value) })} /></label>
          <label style={{ flex: 1 }}>Good when<select value={k.higher_is_better ? "up" : "down"} onChange={(e) => set({ higher_is_better: e.target.value === "up" })}>
            <option value="up">at or above target</option><option value="down">at or below target</option>
          </select></label>
          <label style={{ width: 90 }}>Unit<input value={k.unit ?? ""} onChange={(e) => set({ unit: e.target.value })} placeholder="%" /></label>
        </div>
        <label>Break down by<select value={k.breakdown} onChange={(e) => set({ breakdown: e.target.value })}>
          <option value="team">Team</option><option value="collector">Collector</option><option value="area">Area</option><option value="day">Day</option>
        </select></label>
        <label>Description (optional)<input value={k.description ?? ""} onChange={(e) => set({ description: e.target.value })} placeholder="How it is defined, source, target year…" /></label>
        <div className="card" style={{ background: "var(--page)" }}>
          <div className="small muted">Preview with the current date/team filters</div>
          <div style={{ fontSize: 24, fontWeight: 700 }}>{preview?.value == null ? "—" : `${fmt(preview.value)}${k.unit === "%" ? "%" : k.unit ? ` ${k.unit}` : ""}`}</div>
          {preview && <div className="small muted">from {preview.n.toLocaleString()} submissions{preview.status ? ` · ${STATUS[preview.status]![1]}` : ""}</div>}
        </div>
        {error && <div className="error">{error}</div>}
        <button disabled={!k.name.trim() || busy} onClick={save}>Save KPI</button>
      </div>
    </div>
  );
}

// ---- connect --------------------------------------------------------------------------------
function ConnectTab({ forms, campaignId, isAdmin }: { forms: FormItem[]; campaignId: string; isAdmin: boolean }) {
  const tokens = useData(() => get<Token[]>("/api-tokens"), []);
  const [name, setName] = useState("Power BI");
  const [made, setMade] = useState<Token | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  const base = `${window.location.origin}/api/v1/feeds`;
  const copy = (text: string) => { void navigator.clipboard?.writeText(text); setCopied(text); setTimeout(() => setCopied(""), 1500); };
  const create = async () => {
    setError(null);
    try { setMade(await post<Token>("/api-tokens", { name: name.trim() || "BI tool", expires_days: 365 })); tokens.reload(); } catch (e) { setError(errorMessage(e)); }
  };
  const tok = made?.token ?? "YOUR_TOKEN";
  const Url = ({ u }: { u: string }) => (
    <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
      <code style={{ flex: 1, overflowX: "auto", whiteSpace: "nowrap", background: "var(--page)", padding: "4px 6px", borderRadius: 4 }}>{u}</code>
      <button className="secondary small" onClick={() => copy(u)}>{copied === u ? "Copied" : "Copy"}</button>
    </div>
  );
  return (
    <>
      <div className="card form">
        <h2 style={{ margin: 0 }}>1. Make a data token</h2>
        <div className="small muted">A token lets a BI tool read the same data you can see (read-only). Make one per tool so you can switch one off without breaking the others. It lasts a year.</div>
        <div style={{ display: "flex", gap: 6 }}>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="What it is for, e.g. Power BI – state office" style={{ flex: 1 }} />
          <button onClick={create}>Make token</button>
        </div>
        {made?.token && (
          <div className="card notice">
            <b>Copy this token now — it is shown only once.</b>
            <Url u={made.token} />
          </div>
        )}
        {error && <div className="error">{error}</div>}
        {(tokens.data?.length ?? 0) > 0 && (
          <table className="data">
            <thead><tr><th>Token</th><th>Starts with</th><th>Last used</th><th>Expires</th><th /></tr></thead>
            <tbody>{tokens.data!.map((t) => (
              <tr key={t.id}>
                <td>{t.name}</td><td><code>{t.prefix}…</code></td>
                <td className="small">{t.last_used_at ? new Date(t.last_used_at).toLocaleString() : "never"}</td>
                <td className="small">{t.expires_at ? t.expires_at.slice(0, 10) : "never"}</td>
                <td className="right"><button className="danger small" onClick={async () => { if (window.confirm(`Switch off the token “${t.name}”? Tools using it stop updating.`)) { await del(`/api-tokens/${t.id}`); tokens.reload(); } }}>Switch off</button></td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </div>

      <div className="card form">
        <h2 style={{ margin: 0 }}>2. Data links</h2>
        <div className="small muted">Each link always returns the latest data. Add <code>&amp;labels=true</code> for answer labels instead of codes, and <code>&amp;date_from=2026-12-01</code> / <code>&amp;date_to=…</code> to limit dates.</div>
        {forms.map((f) => (
          <div key={f.id}>
            <b>{f.name}</b> <span className="small muted">({f.submissions.toLocaleString()} submissions)</span>
            <Url u={`${base}/forms/${f.id}.csv?token=${tok}`} />
          </div>
        ))}
        <div><b>KPIs</b> <span className="small muted">(one row per KPI and per team/collector/day)</span><Url u={`${base}/kpis.csv?campaign_id=${campaignId}&token=${tok}`} /></div>
        <div className="small muted">JSON versions: replace <code>.csv</code> with <code>.json</code>. Without <code>?token=</code>, tools can send the token as a password (Basic) or as <code>Authorization: Bearer</code>.</div>
      </div>

      <div className="grid two">
        <Guide title="Power BI">
          <li>Home → <b>Get data</b> → <b>Web</b>.</li>
          <li>Paste a form's CSV link <b>without</b> the <code>?token=…</code> part, and press OK.</li>
          <li>When asked how to connect, choose <b>Basic</b>: user name <code>ragoh</code> (anything), password = your token. Choose the level <code>{window.location.origin}</code> so all links use it.</li>
          <li>Load the table. Use <b>Refresh</b> (or schedule refresh in Power BI Service with the same Basic sign-in).</li>
        </Guide>
        <Guide title="Excel">
          <li>Data → <b>From Web</b>.</li>
          <li>Paste the CSV link with <code>?token=…</code>, press OK, then <b>Load</b>.</li>
          <li>Data → <b>Refresh all</b> pulls the newest submissions.</li>
        </Guide>
        <Guide title="Google Sheets / Looker Studio">
          <li>In a cell: <code>=IMPORTDATA("CSV link with ?token=…")</code>. It refreshes about every hour.</li>
          <li>Looker Studio: connect to that sheet, or use a CSV/URL connector with the same link.</li>
          <li>Anyone who can see the sheet can see the data — share it only with people who should.</li>
        </Guide>
        <Guide title="Kibana (Elasticsearch)">
          <li>RAGOH can send submissions, stops, daily summaries and flags to your Elasticsearch, where Kibana builds dashboards and maps (answers are under <code>answers.*</code>).</li>
          <li>{isAdmin ? <>Set it up and check its status in <a href="/integrations">Integrations</a> → Elasticsearch.</> : "An admin sets this up under Integrations → Elasticsearch."}</li>
          <li>In Kibana, create a data view on <code>ragoh-submissions*</code> (the prefix may differ) with <code>ended_at</code> as the time field.</li>
        </Guide>
        <Guide title="Tableau, Metabase, R, Python and others">
          <li>Any tool that reads a CSV or JSON web link works: use the links above.</li>
          <li>R: <code>read.csv("CSV link with ?token=…")</code> · Python: <code>pandas.read_csv("…")</code>.</li>
          <li>Keep tokens out of shared code; switch a token off here if it leaks.</li>
        </Guide>
        <Guide title="DHIS2">
          <li>Daily totals can be pushed to DHIS2 as data values. {isAdmin ? <>See <a href="/integrations">Integrations</a> → DHIS2.</> : "An admin sets this up under Integrations."}</li>
        </Guide>
      </div>
    </>
  );
}

function Guide({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="card">
      <h2 style={{ marginTop: 0 }}>{title}</h2>
      <ol className="small" style={{ paddingLeft: 18, margin: 0, display: "flex", flexDirection: "column", gap: 4 }}>{children}</ol>
    </div>
  );
}
