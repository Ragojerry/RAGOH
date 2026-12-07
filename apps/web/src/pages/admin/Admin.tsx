/** Admin section (admins and managers): set up projects, people, teams, forms and places. */
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { currentUser } from "../../lib/api";
import { FormsTab } from "./Forms";
import { PlacesTab } from "./Places";
import { ProjectsTab } from "./Projects";
import { TeamsTab } from "./Teams";
import { UsersTab } from "./Users";

const TABS = [
  ["projects", "Projects", "Create a project and tune its settings."],
  ["users", "Users", "Accounts for collectors, supervisors, managers and admins."],
  ["teams", "Teams", "Group collectors under a supervisor in an area."],
  ["forms", "Forms", "Upload XLSForms and see what the phones get."],
  ["places", "Areas & points", "Boundaries and the visit points collectors go to."],
] as const;

export function AdminPage() {
  const me = currentUser();
  if (!me || (me.role !== "admin" && me.role !== "manager")) return <Navigate to="/live" replace />;
  return (
    <div className="page">
      <div style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
        <h1>Admin</h1>
        <nav className="tabs">
          {TABS.map(([to, label, hint]) => (
            <NavLink key={to} to={`/admin/${to}`} title={hint} className={({ isActive }) => (isActive ? "active" : "")}>{label}</NavLink>
          ))}
        </nav>
      </div>
      <Routes>
        <Route path="projects" element={<ProjectsTab />} />
        <Route path="users" element={<UsersTab />} />
        <Route path="teams" element={<TeamsTab />} />
        <Route path="forms" element={<FormsTab />} />
        <Route path="places" element={<PlacesTab />} />
        <Route path="*" element={<Navigate to="projects" replace />} />
      </Routes>
      <div className="small muted">Setting up a new project: 1) Projects → create it · 2) Areas &amp; points → boundaries · 3) Users → staff · 4) Teams → group them · 5) Forms → upload the survey · 6) Areas &amp; points → upload visit points. Every change is recorded in the audit log.</div>
    </div>
  );
}
