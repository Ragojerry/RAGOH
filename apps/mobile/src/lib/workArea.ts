/**
 * Work-area alerts on the collector's phone. Runs inside the background location task,
 * so it works offline: notifies on entering and on leaving the assigned area, and
 * repeats the "left" alert every few minutes while the collector stays outside.
 */
import { areasFor, evaluate, type AreaState } from "./areaGeo";
import { getDb, getMeta, setMeta } from "./db";
import { t } from "./i18n";
import type { WorkArea } from "./types";

const DEFAULTS = { alert_on_enter: true, alert_on_leave: true, leave_repeat_min: 10, edge_tolerance_m: 30 };

type Saved = { inside: boolean; area: string | null; since: number; lastLeaveAlert: number; day: string };

function today(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export async function allWorkAreas(): Promise<WorkArea[]> {
  return JSON.parse((await getMeta("work_areas")) ?? "[]") as WorkArea[];
}

/** This user's areas for today. */
export async function myWorkAreas(): Promise<WorkArea[]> {
  const me = await getMeta("user_id");
  if (!me) return [];
  return areasFor(await allWorkAreas(), me, today());
}

async function config(): Promise<typeof DEFAULTS> {
  const db = await getDb();
  const row = await db.getFirstAsync<{ json: string }>("SELECT json FROM campaigns LIMIT 1");
  const wa = row ? ((JSON.parse(row.json) as { config?: { work_area?: Partial<typeof DEFAULTS> } }).config?.work_area ?? {}) : {};
  return { ...DEFAULTS, ...wa };
}

/** Last known inside/outside state, for the Home screen. */
export async function workAreaStatus(): Promise<(Saved & { names: string[] }) | null> {
  const areas = await myWorkAreas();
  if (!areas.length) return null;
  const raw = await getMeta("work_area_state");
  const s = raw ? (JSON.parse(raw) as Saved) : null;
  const names = areas.map((a) => a.name);
  return s && s.day === today() ? { ...s, names } : { inside: false, area: null, since: 0, lastLeaveAlert: 0, day: today(), names };
}

/** Called with each new location fix during a shift. Returns the new state (or null if no area). */
export async function checkWorkArea(lat: number, lon: number, notify: (title: string, body: string) => Promise<void>): Promise<AreaState | null> {
  const areas = await myWorkAreas();
  if (!areas.length) return null;
  const cfg = await config();
  const raw = await getMeta("work_area_state");
  const prev: Saved | null = raw ? (JSON.parse(raw) as Saved) : null;
  const fresh = !prev || prev.day !== today();
  const now = Date.now();
  const st = evaluate(lon, lat, areas, fresh ? null : prev.inside, cfg.edge_tolerance_m);
  const next: Saved = fresh
    ? { inside: st.inside, area: st.area, since: now, lastLeaveAlert: 0, day: today() }
    : { ...prev, area: st.area ?? prev.area };

  if (!fresh && st.inside !== prev.inside) {
    next.inside = st.inside;
    next.since = now;
    if (st.inside && cfg.alert_on_enter) {
      await notify(t("You are in your work area"), t("{area} — your visits here count.", { area: st.area ?? "" }));
    }
    if (!st.inside && cfg.alert_on_leave) {
      await notify(t("You have left your work area"), t("You are {m} m outside {area}. Go back unless your supervisor asked you to.", {
        m: Math.round(st.edgeM), area: st.area ?? "",
      }));
      next.lastLeaveAlert = now;
    }
  } else if (fresh && st.inside && cfg.alert_on_enter) {
    await notify(t("You are in your work area"), t("{area} — your visits here count.", { area: st.area ?? "" }));
  } else if (!st.inside && cfg.alert_on_leave && cfg.leave_repeat_min > 0 && now - next.lastLeaveAlert >= cfg.leave_repeat_min * 60_000 && !fresh) {
    const mins = Math.round((now - next.since) / 60_000);
    await notify(t("Still outside your work area"), t("{min} min outside {area}. Your supervisor may be told.", { min: mins, area: st.area ?? "" }));
    next.lastLeaveAlert = now;
  }
  await setMeta("work_area_state", JSON.stringify(next));
  return st;
}
