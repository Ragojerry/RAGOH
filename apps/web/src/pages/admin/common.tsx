/** Shared pieces for the Admin screens: types, loaders, area picker, side panel. */
import type { ReactNode } from "react";
import { get } from "../../lib/api";
import { useData } from "../../lib/hooks";

export type Role = "collector" | "supervisor" | "manager" | "admin";

export interface AdminUser {
  id: string;
  username: string;
  full_name: string;
  phone: string | null;
  email: string | null;
  role: Role;
  status: "active" | "disabled";
  language: string;
  last_login_at: string | null;
  area_ids: string[];
  team_ids: string[];
}

export interface Area {
  id: string;
  parent_id: string | null;
  level: "country" | "state" | "lga" | "ward" | "settlement";
  name: string;
  code: string;
}

export interface TeamMember {
  id: string;
  user_id: string;
  role_in_team: "collector" | "supervisor";
  active_from: string;
}

export interface AdminTeam {
  id: string;
  campaign_id: string;
  name: string;
  admin_area_id: string;
  members: TeamMember[];
}

export interface Campaign {
  id: string;
  name: string;
  type: string;
  start_date: string | null;
  end_date: string | null;
  work_start_time: string | null;
  work_end_time: string | null;
  timezone: string;
  is_active: boolean;
}

export interface ImportReport {
  created: number;
  updated: number;
  assignments_created: number;
  errors: Record<string, unknown>[];
}

export const ROLE_TEXT: Record<Role, string> = {
  collector: "Data collector",
  supervisor: "Supervisor",
  manager: "Manager",
  admin: "Administrator",
};

export const LANGUAGES: [string, string][] = [
  ["en", "English"],
  ["ha", "Hausa"],
  ["yo", "Yoruba"],
  ["ig", "Igbo"],
  ["pcm", "Pidgin"],
];

export const LEVEL_TEXT: Record<Area["level"], string> = {
  country: "Country",
  state: "State",
  lga: "LGA",
  ward: "Ward",
  settlement: "Settlement",
};

export function useAreas() {
  return useData(() => get<Area[]>("/admin-areas"), []);
}

export function useCampaigns() {
  return useData(() => get<Campaign[]>("/campaigns"), []);
}

/** Areas in tree order (parent before children) with their depth, for indented pickers. */
export function areaTree(areas: Area[]): { area: Area; depth: number }[] {
  const byParent = new Map<string | null, Area[]>();
  const ids = new Set(areas.map((a) => a.id));
  for (const a of areas) {
    // A parent outside the user's scope: treat the area as a root.
    const key = a.parent_id && ids.has(a.parent_id) ? a.parent_id : null;
    byParent.set(key, [...(byParent.get(key) ?? []), a]);
  }
  const out: { area: Area; depth: number }[] = [];
  const walk = (parent: string | null, depth: number) => {
    for (const a of (byParent.get(parent) ?? []).sort((x, y) => x.name.localeCompare(y.name))) {
      out.push({ area: a, depth });
      walk(a.id, depth + 1);
    }
  };
  walk(null, 0);
  return out;
}

export function areaLabel(a: Area | undefined): string {
  return a ? `${a.name} (${LEVEL_TEXT[a.level]})` : "—";
}

export function AreaSelect({ areas, value, onChange, required, placeholder = "Choose an area…" }: {
  areas: Area[];
  value: string;
  onChange: (id: string) => void;
  required?: boolean;
  placeholder?: string;
}) {
  return (
    <select value={value} required={required} onChange={(e) => onChange(e.target.value)}>
      <option value="">{placeholder}</option>
      {areaTree(areas).map(({ area, depth }) => (
        <option key={area.id} value={area.id}>
          {"  ".repeat(depth)}{area.name} · {LEVEL_TEXT[area.level]}
        </option>
      ))}
    </select>
  );
}

/** Tick-box list of areas (for which areas a manager or supervisor may see). */
export function AreaChecklist({ areas, value, onChange }: { areas: Area[]; value: string[]; onChange: (ids: string[]) => void }) {
  const set = new Set(value);
  return (
    <div className="checklist">
      {areaTree(areas).map(({ area, depth }) => (
        <label key={area.id} style={{ paddingLeft: depth * 16 }}>
          <input
            type="checkbox"
            checked={set.has(area.id)}
            onChange={(e) => onChange(e.target.checked ? [...value, area.id] : value.filter((v) => v !== area.id))}
          />
          {area.name} <span className="muted small">{LEVEL_TEXT[area.level]}</span>
        </label>
      ))}
      {!areas.length && <span className="muted small">No areas yet — add them under Areas &amp; points.</span>}
    </div>
  );
}

/** Side panel used for create/edit forms. */
export function Panel({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="drawer" role="dialog" aria-label={title}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h2 style={{ margin: 0 }}>{title}</h2>
        <button className="secondary" onClick={onClose} aria-label="Close">Close</button>
      </div>
      {children}
    </div>
  );
}

/** A random password that is easy to read out over the phone (no 0/O, 1/l/I). */
export function newPassword(length = 12): string {
  const chars = "ABCDEFGHJKMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789";
  const bytes = new Uint32Array(length);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => chars[b % chars.length]).join("");
}

export function ReportView({ report, dryRun }: { report: ImportReport; dryRun: boolean }) {
  return (
    <div className="card" style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <b>{dryRun ? "Check result (nothing saved yet)" : "Imported"}</b>
      <div className="small">
        {dryRun ? "Would create" : "Created"} <b>{report.created}</b> · {dryRun ? "would update" : "updated"} <b>{report.updated}</b>
        {report.assignments_created > 0 && <> · assignments <b>{report.assignments_created}</b></>}
        {" · "}rows with problems <b className={report.errors.length ? "error" : ""}>{report.errors.length}</b>
      </div>
      {report.errors[0] && (
        <div style={{ maxHeight: 220, overflow: "auto" }}>
          <table className="data">
            <thead><tr>{Object.keys(report.errors[0]).map((k) => <th key={k}>{k.replace(/_/g, " ")}</th>)}</tr></thead>
            <tbody>
              {report.errors.slice(0, 200).map((e, i) => (
                <tr key={i}>{Object.keys(report.errors[0] ?? {}).map((k) => <td key={k} className="small">{String(e[k] ?? "")}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
