/** Projects (campaigns): create, edit details, and tune the settings the phones and
 * server use (geofences, tracking, stop detection, routing, flag rules, retention). */
import { useEffect, useState } from "react";
import { currentUser, errorMessage, get, patch, post, put } from "../../lib/api";
import { useData } from "../../lib/hooks";
import { useCampaigns, type Campaign } from "./common";

type Json = null | boolean | number | string | Json[] | { [k: string]: Json };
type Obj = { [k: string]: Json };

export const FLAG_TITLES: Record<string, string> = {
  R1: "Survey filled away from the visit point",
  R2: "Interview too short",
  R3: "Interview unusually long",
  R4: "Too many surveys in a short time",
  R5: "Very short stop at a completed point",
  R6: "Point marked done without a visit",
  R7: "Impossible movement (GPS jump)",
  R8: "Fake GPS (mock location) detected",
  R9: "Long idle time away from assigned points",
  R10: "Location tracking gap during shift",
  R11: "Working outside the assigned area",
  R12: "Activity outside working hours",
  R13: "Phone clock is wrong",
  R14: "Data-quality pattern",
  R15: "Low productivity compared with the team",
  S1: "Not visited by a supervisor recently",
  S2: "Serious flag left without follow-up",
};

const SECTION_TEXT: Record<string, [string, string] | undefined> = {
  geofence_m: ["Visit-point geofence (metres)", "How close a collector must be for a visit to count, by point type."],
  tracking: ["Phone location tracking", "How often phones record location. Shorter intervals use more battery."],
  stops: ["Stop detection", "When time spent in one place counts as a stop."],
  gps: ["GPS quality", "Which location points are trusted."],
  routing: ["Route suggestions", "How the day's suggested route is planned."],
  flags: ["Abnormal-behaviour flags", "Switch each check on or off and tune it."],
  risk: ["Risk score", "Points per open flag by severity, and the top of the scale."],
  retention: ["Data retention (days)", "How long detailed data is kept before it is summarised or deleted."],
  live: ["Live map", "When a collector shows as offline, idle or at a point."],
  alerts: ["Supervisor alerts", "Notifications sent to supervisors' phones."],
  privacy: ["Privacy notice", "Shown at first sign-in. Raise the notice version when the wording changes so everyone accepts it again."],
  general: ["General", ""],
};

/** "moving_interval_s" → "Moving interval (s)". */
export function humanize(key: string): string {
  const units: Record<string, string> = { s: "s", m: "m", min: "min", mps: "m/s", kmh: "km/h", pct: "%", days: "days", hours: "hours", share: "share 0–1" };
  const parts = key.split("_");
  const last = parts[parts.length - 1] ?? "";
  let unit = "";
  if (parts.length > 1 && units[last] && !["days", "hours", "share"].includes(last)) {
    unit = ` (${units[last]})`;
    parts.pop();
  }
  const text = parts.join(" ");
  return text.charAt(0).toUpperCase() + text.slice(1) + unit;
}

/** Leaves of `edited` that differ from `defaults`, as a nested object (what the campaign stores). */
export function diffConfig(edited: Json, defaults: Json): Json | undefined {
  if (edited && typeof edited === "object" && !Array.isArray(edited) && defaults && typeof defaults === "object" && !Array.isArray(defaults)) {
    const out: Obj = {};
    for (const [k, v] of Object.entries(edited)) {
      const d = diffConfig(v, (defaults as Obj)[k] ?? null);
      if (d !== undefined) out[k] = d;
    }
    return Object.keys(out).length ? out : undefined;
  }
  return JSON.stringify(edited) === JSON.stringify(defaults) ? undefined : edited;
}

export function ProjectsTab() {
  const me = currentUser()!;
  const campaigns = useCampaigns();
  const [selected, setSelected] = useState<string | "new" | null>(null);
  useEffect(() => {
    if (!selected && campaigns.data?.[0]) setSelected(campaigns.data[0].id);
  }, [campaigns.data, selected]);
  const campaign = campaigns.data?.find((c) => c.id === selected) ?? null;

  return (
    <div style={{ display: "flex", gap: 16, alignItems: "flex-start" }}>
      <div className="card" style={{ width: 260, flex: "none", padding: 8, display: "flex", flexDirection: "column", gap: 4 }}>
        {(campaigns.data ?? []).map((c) => (
          <button key={c.id} className={`listitem ${selected === c.id ? "active" : ""}`} onClick={() => setSelected(c.id)}>
            <b>{c.name}</b>
            <span className="small muted">{c.is_active ? "Active" : "Closed"}{c.start_date ? ` · ${c.start_date} → ${c.end_date ?? "…"}` : ""}</span>
          </button>
        ))}
        {me.role === "admin" && <button className="secondary" onClick={() => setSelected("new")}>+ New project</button>}
      </div>
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 14, minWidth: 0 }}>
        {campaigns.error && <div className="error">{campaigns.error}</div>}
        {selected === "new" && <Details key="new" campaign={null} onSaved={(c) => { campaigns.reload(); setSelected(c.id); }} />}
        {campaign && (
          <>
            <Details key={campaign.id} campaign={campaign} onSaved={() => campaigns.reload()} />
            <Settings key={`s-${campaign.id}`} campaignId={campaign.id} />
          </>
        )}
      </div>
    </div>
  );
}

function Details({ campaign, onSaved }: { campaign: Campaign | null; onSaved: (c: Campaign) => void }) {
  const me = currentUser()!;
  const readOnly = me.role !== "admin";
  const [f, setF] = useState({
    name: campaign?.name ?? "",
    type: campaign?.type ?? "survey",
    start_date: campaign?.start_date ?? "",
    end_date: campaign?.end_date ?? "",
    work_start_time: campaign?.work_start_time?.slice(0, 5) ?? "07:00",
    work_end_time: campaign?.work_end_time?.slice(0, 5) ?? "18:00",
    timezone: campaign?.timezone ?? "Africa/Lagos",
    is_active: campaign?.is_active ?? true,
  });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const set = <K extends keyof typeof f>(k: K, v: (typeof f)[K]) => setF((x) => ({ ...x, [k]: v }));

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setMsg(null);
    const body = {
      ...f,
      name: f.name.trim(),
      start_date: f.start_date || null,
      end_date: f.end_date || null,
      work_start_time: f.work_start_time || null,
      work_end_time: f.work_end_time || null,
    };
    try {
      const c = campaign
        ? await patch<Campaign>(`/campaigns/${campaign.id}`, body)
        : await post<Campaign>("/campaigns", { ...body, is_active: undefined });
      setMsg(campaign ? "Saved." : "Project created. Next: add teams, a form and visit points.");
      onSaved(c);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="card form" onSubmit={save}>
      <h2>{campaign ? "Project details" : "New project"}</h2>
      <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))" }}>
        <label style={{ gridColumn: "1 / -1" }}>Name<input required disabled={readOnly} value={f.name} onChange={(e) => set("name", e.target.value)} placeholder="e.g. FCT SMC Round 2" /></label>
        <label>
          Type
          <select disabled={readOnly} value={f.type} onChange={(e) => set("type", e.target.value)}>
            {["survey", "smc", "itn", "ri", "other"].map((t) => <option key={t} value={t}>{t === "smc" ? "SMC" : t === "itn" ? "ITN distribution" : t === "ri" ? "Routine immunisation" : t.charAt(0).toUpperCase() + t.slice(1)}</option>)}
          </select>
        </label>
        <label>Start date<input type="date" disabled={readOnly} value={f.start_date} onChange={(e) => set("start_date", e.target.value)} /></label>
        <label>End date<input type="date" disabled={readOnly} value={f.end_date} onChange={(e) => set("end_date", e.target.value)} /></label>
        <label>Work starts<input type="time" disabled={readOnly} value={f.work_start_time} onChange={(e) => set("work_start_time", e.target.value)} /></label>
        <label>Work ends<input type="time" disabled={readOnly} value={f.work_end_time} onChange={(e) => set("work_end_time", e.target.value)} /></label>
        <label>Time zone<input disabled={readOnly} value={f.timezone} onChange={(e) => set("timezone", e.target.value)} /></label>
        {campaign && (
          <label className="inline" style={{ alignSelf: "end" }}>
            <input type="checkbox" disabled={readOnly} checked={f.is_active} onChange={(e) => set("is_active", e.target.checked)} /> Project is active
          </label>
        )}
      </div>
      {error && <div className="error">{error}</div>}
      {msg && <div className="small">{msg}</div>}
      {readOnly ? <div className="small muted">Only administrators can change project details.</div> : <div><button disabled={busy}>{campaign ? "Save details" : "Create project"}</button></div>}
    </form>
  );
}

function Settings({ campaignId }: { campaignId: string }) {
  const defaults = useData(() => get<Obj>("/campaigns/config/defaults"), []);
  const cfg = useData(() => get<{ overrides: Obj; effective: Obj }>(`/campaigns/${campaignId}/config`), [campaignId]);
  const [edited, setEdited] = useState<Obj | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (cfg.data) {
      const { integrations: _drop, ...rest } = cfg.data.effective; // eslint-disable-line @typescript-eslint/no-unused-vars
      setEdited(structuredClone(rest));
    }
  }, [cfg.data]);
  if (!defaults.data || !edited) return <div className="card muted">{cfg.error ?? defaults.error ?? "Loading settings…"}</div>;
  const { integrations: _d, ...defs } = defaults.data; // eslint-disable-line @typescript-eslint/no-unused-vars

  const setAt = (path: string[], value: Json) => {
    setEdited((cur) => {
      const next = structuredClone(cur ?? {}) as Obj;
      let o: Obj = next;
      for (const k of path.slice(0, -1)) o = (o[k] ??= {}) as Obj;
      o[path[path.length - 1] ?? ""] = value;
      return next;
    });
    setMsg(null);
  };
  const changes = (diffConfig(edited, defs) ?? {}) as Obj;

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      const keep = cfg.data?.overrides.integrations;
      await put(`/campaigns/${campaignId}/config`, keep === undefined ? changes : { ...changes, integrations: keep });
      setMsg("Saved. Phones pick up the new settings at their next sync; flags use them from the next check.");
      cfg.reload();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const general = Object.entries(defs).filter(([, v]) => typeof v !== "object" || v === null);
  const sections = Object.entries(defs).filter(([k, v]) => typeof v === "object" && v !== null && k !== "flags");
  const nChanged = JSON.stringify(changes).match(/:/g)?.length ?? 0;

  return (
    <div className="card form">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <h2 style={{ margin: 0 }}>Settings</h2>
        <span className="small muted">{Object.keys(changes).length ? "Values changed from the defaults are highlighted." : "All settings are at their defaults."}</span>
      </div>
      {sections.map(([key, def]) => (
        <Section key={key} title={SECTION_TEXT[key]?.[0] ?? humanize(key)} hint={SECTION_TEXT[key]?.[1]}>
          <Fields path={[key]} value={edited[key]} def={def} onChange={setAt} />
        </Section>
      ))}
      {general.length > 0 && (
        <Section title="General" hint="">
          {general.map(([k, d]) => (
            <Leaf key={k} path={[k]} label={k === "offline_days" ? "Days a phone may work offline before it must sync" : humanize(k)} value={edited[k]} def={d} onChange={setAt} />
          ))}
        </Section>
      )}
      <Section title="Abnormal-behaviour flags" hint="Switch each check on or off and tune it.">
        <table className="data">
          <thead><tr><th>On</th><th>Check</th><th>Severity</th><th>Settings</th></tr></thead>
          <tbody>
            {Object.entries(defs.flags as Obj).map(([rule, d]) => {
              const v = ((edited.flags as Obj)?.[rule] ?? d) as Obj;
              const dd = d as Obj;
              return (
                <tr key={rule} className={v.enabled ? "" : "muted"}>
                  <td><input type="checkbox" aria-label={`${rule} on`} checked={Boolean(v.enabled)} onChange={(e) => setAt(["flags", rule, "enabled"], e.target.checked)} /></td>
                  <td><b>{rule}</b> {FLAG_TITLES[rule] ?? ""}</td>
                  <td>
                    <select value={String(v.severity)} onChange={(e) => setAt(["flags", rule, "severity"], e.target.value)} className={v.severity !== dd.severity ? "changed" : ""}>
                      {["low", "medium", "high"].map((s) => <option key={s} value={s}>{s}</option>)}
                    </select>
                  </td>
                  <td>
                    <div className="inline-fields">
                      {Object.entries(dd).filter(([k]) => k !== "enabled" && k !== "severity").map(([k, dv]) => (
                        <Leaf key={k} path={["flags", rule, k]} label={humanize(k)} value={v[k]} def={dv} onChange={setAt} compact />
                      ))}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </Section>
      {error && <div className="error">{error}</div>}
      {msg && <div className="small">{msg}</div>}
      <div style={{ display: "flex", gap: 8, alignItems: "center", position: "sticky", bottom: 0, background: "var(--surface)", padding: "8px 0" }}>
        <button onClick={save} disabled={busy}>Save settings</button>
        <button className="secondary" disabled={busy || !nChanged} onClick={() => setEdited(structuredClone(defs))}>Reset all to defaults</button>
        <span className="small muted">Saving is recorded in the audit log.</span>
      </div>
    </div>
  );
}

function Section({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  return (
    <details className="section" open={title.startsWith("Abnormal") || title.startsWith("Visit")}>
      <summary><b>{title}</b>{hint && <span className="small muted"> — {hint}</span>}</summary>
      <div style={{ paddingTop: 8 }}>{children}</div>
    </details>
  );
}

function Fields({ path, value, def, onChange }: { path: string[]; value: Json | undefined; def: Json | undefined; onChange: (p: string[], v: Json) => void }) {
  const v = (value ?? {}) as Obj;
  return (
    <div className="inline-fields">
      {Object.entries(def as Obj).map(([k, d]) =>
        d && typeof d === "object" && !Array.isArray(d)
          ? <div key={k} style={{ flexBasis: "100%" }}><div className="label">{humanize(k)}</div><Fields path={[...path, k]} value={v[k]} def={d} onChange={onChange} /></div>
          : <Leaf key={k} path={[...path, k]} label={humanize(k)} value={v[k]} def={d} onChange={onChange} />,
      )}
    </div>
  );
}

function Leaf({ path, label, value, def, onChange, compact }: {
  path: string[]; label: string; value: Json | undefined; def: Json | undefined; onChange: (p: string[], v: Json) => void; compact?: boolean;
}) {
  if (def === undefined) return null;
  const v = value === undefined ? def : value;
  const changed = JSON.stringify(v) !== JSON.stringify(def);
  const title = changed ? `Default: ${String(def)}` : undefined;
  let input;
  if (typeof def === "boolean") {
    input = <input type="checkbox" checked={Boolean(v)} onChange={(e) => onChange(path, e.target.checked)} />;
  } else if (typeof def === "number") {
    input = (
      <input
        type="number" step="any" value={v === null ? "" : String(v)} style={{ width: compact ? 90 : 110 }}
        className={changed ? "changed" : ""}
        onChange={(e) => onChange(path, e.target.value === "" ? def : Number(e.target.value))}
      />
    );
  } else if (path[path.length - 1] === "mode" && path[0] === "routing") {
    // The road network is built for walking only (Routing data workflow), so this is fixed.
    input = <input disabled value={v === "foot" ? "On foot" : String(v)} title="Routes are planned on the walking network" />;
  } else {
    const isTime = /^\d\d:\d\d$/.test(String(def));
    input = <input type={isTime ? "time" : "text"} value={v === null ? "" : String(v)} className={changed ? "changed" : ""} onChange={(e) => onChange(path, e.target.value)} />;
  }
  return (
    <label className={typeof def === "boolean" ? "inline" : ""} title={title}>
      {typeof def === "boolean" ? <>{input} {label}</> : <>{label}{input}</>}
      {changed && !compact && <span className="small muted">default {String(def)} · <a href="#" onClick={(e) => { e.preventDefault(); onChange(path, def); }}>reset</a></span>}
    </label>
  );
}
