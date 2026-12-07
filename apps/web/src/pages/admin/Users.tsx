/** Users: list, create (optionally straight into a team), edit, disable, reset password. */
import type { ColumnDef } from "@tanstack/react-table";
import { useMemo, useState } from "react";
import { currentUser, errorMessage, get, patch, post } from "../../lib/api";
import { ago } from "../../lib/format";
import { useData } from "../../lib/hooks";
import { DataTable } from "../../components/Table";
import {
  AreaChecklist, LANGUAGES, Panel, ROLE_TEXT, newPassword, useAreas,
  type AdminTeam, type AdminUser, type Area, type Role,
} from "./common";

export function UsersTab() {
  const me = currentUser()!;
  const users = useData(() => get<AdminUser[]>("/users"), []);
  const teams = useData(() => get<AdminTeam[]>("/teams"), []);
  const areas = useAreas();
  const [q, setQ] = useState("");
  const [role, setRole] = useState("");
  const [showDisabled, setShowDisabled] = useState(false);
  const [editing, setEditing] = useState<AdminUser | "new" | null>(null);

  const teamName = useMemo(() => new Map((teams.data ?? []).map((t) => [t.id, t.name])), [teams.data]);
  const rows = (users.data ?? []).filter(
    (u) =>
      (showDisabled || u.status === "active") &&
      (!role || u.role === role) &&
      (!q || `${u.full_name} ${u.username} ${u.phone ?? ""}`.toLowerCase().includes(q.toLowerCase())),
  );

  const columns: ColumnDef<AdminUser, unknown>[] = [
    { header: "Name", accessorKey: "full_name", cell: (c) => <><b>{c.row.original.full_name}</b><div className="small muted">{c.row.original.username}</div></> },
    { header: "Role", accessorKey: "role", cell: (c) => ROLE_TEXT[c.getValue() as Role] },
    { header: "Team", id: "team", accessorFn: (u) => u.team_ids.map((t) => teamName.get(t) ?? "").join(", "), cell: (c) => (c.getValue() as string) || <span className="muted">—</span> },
    { header: "Phone", accessorKey: "phone", cell: (c) => (c.getValue() as string | null) ?? <span className="muted">—</span> },
    { header: "Last login", accessorKey: "last_login_at", cell: (c) => ago(c.getValue() as string | null) },
    {
      header: "Status", accessorKey: "status",
      cell: (c) => <span className={`chip ${c.getValue() === "active" ? "" : "sev-low"}`}>{c.getValue() === "active" ? "Active" : "Disabled"}</span>,
    },
  ];

  return (
    <>
      <div className="filters">
        <label>Search<input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Name, username or phone" /></label>
        <label>
          Role
          <select value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="">All roles</option>
            {(Object.keys(ROLE_TEXT) as Role[]).map((r) => <option key={r} value={r}>{ROLE_TEXT[r]}</option>)}
          </select>
        </label>
        <label className="inline"><input type="checkbox" checked={showDisabled} onChange={(e) => setShowDisabled(e.target.checked)} /> Show disabled</label>
        <span style={{ flex: 1 }} />
        <button onClick={() => setEditing("new")}>+ New user</button>
      </div>
      {users.error && <div className="error">{users.error}</div>}
      <div className="card" style={{ padding: 0 }}>
        <DataTable data={rows} columns={columns} rowId={(u) => u.id} onRowClick={(u) => setEditing(u)} initialSort={[{ id: "full_name", desc: false }]} empty="No users match." />
      </div>
      <div className="small muted">{rows.length} of {users.data?.length ?? 0} users. {me.role === "manager" && "As a manager you can add and edit collectors and supervisors in your areas."}</div>
      {editing && (
        <UserPanel
          user={editing === "new" ? null : editing}
          teams={teams.data ?? []}
          areas={areas.data ?? []}
          onClose={() => setEditing(null)}
          onSaved={() => { users.reload(); teams.reload(); }}
        />
      )}
    </>
  );
}

function UserPanel({ user, teams, areas, onClose, onSaved }: {
  user: AdminUser | null;
  teams: AdminTeam[];
  areas: Area[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const me = currentUser()!;
  const isNew = user === null;
  const roles: Role[] = me.role === "admin" ? ["collector", "supervisor", "manager", "admin"] : ["collector", "supervisor"];
  const editable = isNew || me.role === "admin" || user.role === "collector" || user.role === "supervisor";
  const [form, setForm] = useState({
    username: user?.username ?? "",
    full_name: user?.full_name ?? "",
    phone: user?.phone ?? "",
    email: user?.email ?? "",
    role: (user?.role ?? "collector") as Role,
    language: user?.language ?? "en",
    area_ids: user?.area_ids ?? [],
    team_id: "",
    password: isNew ? newPassword() : "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const set = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) => setForm((f) => ({ ...f, [k]: v }));
  const fieldStaff = form.role === "collector" || form.role === "supervisor";
  const showAreas = form.role === "manager" || form.role === "supervisor";

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setDone(null);
    try {
      if (isNew) {
        if (me.role === "manager" && !form.team_id && !form.area_ids.length) {
          throw new Error("Choose a team (or an area), otherwise you will not be able to see this person afterwards.");
        }
        await post("/users", {
          username: form.username.trim(),
          full_name: form.full_name.trim(),
          phone: form.phone.trim() || null,
          email: form.email.trim() || null,
          role: form.role,
          language: form.language,
          password: form.password,
          area_ids: showAreas ? form.area_ids : [],
          team_id: fieldStaff && form.team_id ? form.team_id : null,
        });
        setDone(`Created. Give ${form.full_name.split(" ")[0] || "them"} the username “${form.username.trim()}” and password “${form.password}”. The password is not shown again.`);
      } else {
        await patch(`/users/${user.id}`, {
          full_name: form.full_name.trim(),
          phone: form.phone.trim() || null,
          email: form.email.trim() || null,
          language: form.language,
          ...(showAreas ? { area_ids: form.area_ids } : {}),
        });
        setDone("Saved.");
      }
      onSaved();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const setStatus = async (status: "active" | "disabled") => {
    if (!user) return;
    setBusy(true);
    setError(null);
    try {
      await patch(`/users/${user.id}`, { status });
      setDone(status === "disabled" ? "Disabled: they are signed out and cannot sign in." : "Enabled again.");
      onSaved();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const resetPassword = async () => {
    if (!user) return;
    const pw = newPassword();
    setBusy(true);
    setError(null);
    try {
      await post(`/users/${user.id}/reset-password`, { new_password: pw });
      setDone(`New password for ${user.username}: “${pw}”. They are signed out on all devices. The password is not shown again.`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Panel title={isNew ? "New user" : user.full_name} onClose={onClose}>
      <form className="form" onSubmit={save}>
        {isNew ? (
          <>
            <label>Username<input required minLength={3} pattern="[A-Za-z0-9_.\-]+" value={form.username} onChange={(e) => set("username", e.target.value)} placeholder="e.g. amina.b" autoComplete="off" /></label>
            <label>
              Role
              <select value={form.role} onChange={(e) => set("role", e.target.value as Role)}>
                {roles.map((r) => <option key={r} value={r}>{ROLE_TEXT[r]}</option>)}
              </select>
            </label>
          </>
        ) : (
          <div className="small muted">Username <b>{user.username}</b> · {ROLE_TEXT[user.role]} · {user.status === "active" ? "active" : "disabled"}</div>
        )}
        <label>Full name<input required value={form.full_name} disabled={!editable} onChange={(e) => set("full_name", e.target.value)} /></label>
        <label>Phone<input value={form.phone} disabled={!editable} onChange={(e) => set("phone", e.target.value)} placeholder="+234…" /></label>
        <label>Email (optional)<input type="email" value={form.email} disabled={!editable} onChange={(e) => set("email", e.target.value)} /></label>
        <label>
          App language
          <select value={form.language} disabled={!editable} onChange={(e) => set("language", e.target.value)}>
            {LANGUAGES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
          </select>
        </label>
        {isNew && fieldStaff && (
          <label>
            Team
            <select value={form.team_id} onChange={(e) => set("team_id", e.target.value)}>
              <option value="">{me.role === "manager" ? "Choose a team…" : "No team yet"}</option>
              {teams.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </label>
        )}
        {showAreas && (
          <div>
            <div className="label">{form.role === "manager" ? "Areas this manager looks after" : "Extra areas this supervisor may see (besides their team)"}</div>
            <AreaChecklist areas={areas} value={form.area_ids} onChange={(ids) => set("area_ids", ids)} />
          </div>
        )}
        {isNew && (
          <label>
            Password
            <div style={{ display: "flex", gap: 6 }}>
              <input required minLength={8} value={form.password} onChange={(e) => set("password", e.target.value)} style={{ flex: 1, fontFamily: "ui-monospace, monospace" }} />
              <button type="button" className="secondary" onClick={() => set("password", newPassword())}>New</button>
            </div>
            <span className="small muted">Write it down and give it to them; they cannot see it later.</span>
          </label>
        )}
        {error && <div className="error">{error}</div>}
        {done && <div className="card notice">{done}</div>}
        {editable && <div><button type="submit" disabled={busy}>{isNew ? "Create user" : "Save changes"}</button></div>}
      </form>
      {!isNew && editable && user.id !== me.id && (
        <div className="card" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <b>Account</b>
          <div className="small muted">Last login {ago(user.last_login_at)}.</div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button type="button" className="secondary" disabled={busy} onClick={resetPassword}>Reset password</button>
            {user.status === "active"
              ? <button type="button" className="danger" disabled={busy} onClick={() => setStatus("disabled")}>Disable account</button>
              : <button type="button" disabled={busy} onClick={() => setStatus("active")}>Enable account</button>}
          </div>
          <div className="small muted">Disabling signs them out everywhere and keeps their data. To block a lost phone instead, use Phones.</div>
        </div>
      )}
    </Panel>
  );
}
