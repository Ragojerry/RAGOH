/** Teams: create, rename, set area, and choose the supervisor(s) and collectors. */
import { useEffect, useMemo, useState } from "react";
import { del, errorMessage, get, patch, post } from "../../lib/api";
import { useData } from "../../lib/hooks";
import {
  AreaSelect, Panel, areaLabel, useAreas, useCampaigns,
  type AdminTeam, type AdminUser, type Area,
} from "./common";

export function TeamsTab() {
  const campaigns = useCampaigns();
  const [campaignId, setCampaignId] = useState("");
  useEffect(() => {
    if (!campaignId && campaigns.data?.[0]) setCampaignId(campaigns.data[0].id);
  }, [campaigns.data, campaignId]);
  const teams = useData(() => get<AdminTeam[]>("/teams", { campaign_id: campaignId || null }), [campaignId]);
  const users = useData(() => get<AdminUser[]>("/users"), []);
  const areas = useAreas();
  const [editing, setEditing] = useState<AdminTeam | "new" | null>(null);

  const userById = useMemo(() => new Map((users.data ?? []).map((u) => [u.id, u])), [users.data]);
  const areaById = useMemo(() => new Map((areas.data ?? []).map((a) => [a.id, a])), [areas.data]);
  const reload = () => { teams.reload(); users.reload(); };
  const current = editing && editing !== "new" ? (teams.data ?? []).find((t) => t.id === editing.id) ?? editing : editing;

  return (
    <>
      <div className="filters">
        {(campaigns.data?.length ?? 0) > 1 && (
          <label>
            Project
            <select value={campaignId} onChange={(e) => setCampaignId(e.target.value)}>
              {(campaigns.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
        )}
        <span style={{ flex: 1 }} />
        <button disabled={!campaignId} onClick={() => setEditing("new")}>+ New team</button>
      </div>
      {teams.error && <div className="error">{teams.error}</div>}
      <div className="grid two">
        {(teams.data ?? []).map((t) => {
          const sups = t.members.filter((m) => m.role_in_team === "supervisor");
          const cols = t.members.filter((m) => m.role_in_team === "collector");
          return (
            <div key={t.id} className="card clickable-card" onClick={() => setEditing(t)} role="button" tabIndex={0}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                <h2 style={{ margin: 0 }}>{t.name}</h2>
                <span className="small muted">{areaLabel(areaById.get(t.admin_area_id))}</span>
              </div>
              <div className="small" style={{ marginTop: 6 }}>
                Supervisor: {sups.length ? sups.map((m) => userById.get(m.user_id)?.full_name ?? "…").join(", ") : <span className="error">none</span>}
              </div>
              <div className="small muted">{cols.length} collector{cols.length === 1 ? "" : "s"}{cols.length ? `: ${cols.map((m) => userById.get(m.user_id)?.full_name ?? "…").join(", ")}` : ""}</div>
            </div>
          );
        })}
      </div>
      {teams.data && !teams.data.length && <div className="muted">No teams in this project yet.</div>}
      {current && (
        <TeamPanel
          key={current === "new" ? "new" : current.id}
          team={current === "new" ? null : current}
          campaignId={campaignId}
          users={users.data ?? []}
          areas={areas.data ?? []}
          onClose={() => setEditing(null)}
          onSaved={(t) => { reload(); if (t) setEditing(t); }}
        />
      )}
    </>
  );
}

function TeamPanel({ team, campaignId, users, areas, onClose, onSaved }: {
  team: AdminTeam | null;
  campaignId: string;
  users: AdminUser[];
  areas: Area[];
  onClose: () => void;
  onSaved: (t?: AdminTeam) => void;
}) {
  const [name, setName] = useState(team?.name ?? "");
  const [areaId, setAreaId] = useState(team?.admin_area_id ?? "");
  const [addId, setAddId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const userById = new Map(users.map((u) => [u.id, u]));
  const memberIds = new Set(team?.members.map((m) => m.user_id) ?? []);
  const candidates = users.filter(
    (u) => u.status === "active" && (u.role === "collector" || u.role === "supervisor") && !memberIds.has(u.id),
  );

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const save = (e: React.FormEvent) => {
    e.preventDefault();
    run(async () => {
      const t = team
        ? await patch<AdminTeam>(`/teams/${team.id}`, { name: name.trim(), admin_area_id: areaId })
        : await post<AdminTeam>("/teams", { campaign_id: campaignId, name: name.trim(), admin_area_id: areaId });
      onSaved(t);
    });
  };

  const add = () => run(async () => {
    const u = userById.get(addId);
    if (!team || !u) return;
    await post(`/teams/${team.id}/members`, { user_id: u.id, role_in_team: u.role });
    setAddId("");
    onSaved();
  });

  const remove = (userId: string) => run(async () => {
    if (!team) return;
    await del(`/teams/${team.id}/members/${userId}`);
    onSaved();
  });

  const otherTeams = (u: AdminUser) => u.team_ids.filter((t) => t !== team?.id).length;
  return (
    <Panel title={team ? team.name : "New team"} onClose={onClose}>
      <form className="form" onSubmit={save}>
        <label>Team name<input required value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Team AMAC 1" /></label>
        <label>
          Area the team works in
          <AreaSelect areas={areas} value={areaId} onChange={setAreaId} required />
          <span className="small muted">Usually an LGA or ward. The team's supervisor and managers of this area see the team.</span>
        </label>
        {error && <div className="error">{error}</div>}
        <div><button type="submit" disabled={busy}>{team ? "Save" : "Create team"}</button></div>
      </form>
      {team && (
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <b>Members</b>
          <table className="data">
            <tbody>
              {[...team.members]
                .sort((a, b) => (a.role_in_team === b.role_in_team ? 0 : a.role_in_team === "supervisor" ? -1 : 1))
                .map((m) => (
                  <tr key={m.id}>
                    <td>{userById.get(m.user_id)?.full_name ?? "Unknown"} <span className="small muted">{userById.get(m.user_id)?.username}</span></td>
                    <td className="small">{m.role_in_team === "supervisor" ? "Supervisor" : "Collector"}</td>
                    <td className="right"><button type="button" className="secondary" disabled={busy} onClick={() => remove(m.user_id)}>Remove</button></td>
                  </tr>
                ))}
              {!team.members.length && <tr><td className="muted">No members yet.</td></tr>}
            </tbody>
          </table>
          <div style={{ display: "flex", gap: 6 }}>
            <select value={addId} onChange={(e) => setAddId(e.target.value)} style={{ flex: 1, minWidth: 0 }}>
              <option value="">Add a person…</option>
              {candidates.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.full_name} · {u.role === "supervisor" ? "Supervisor" : "Collector"}{otherTeams(u) ? " (already in another team)" : ""}
                </option>
              ))}
            </select>
            <button type="button" disabled={!addId || busy} onClick={add}>Add</button>
          </div>
          <div className="small muted">Removing someone keeps their history; they stop seeing this team's work from today. People not listed? Create them under Users first.</div>
        </div>
      )}
    </Panel>
  );
}
