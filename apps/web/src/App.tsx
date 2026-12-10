import { useEffect, useState } from "react";
import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";
import { currentUser, logout, onAuthChange, type User } from "./lib/api";
import { AdminPage } from "./pages/admin/Admin";
import { AssignPage } from "./pages/Assign";
import { DataPage } from "./pages/Data";
import { AuditPage } from "./pages/Audit";
import { CoveragePage } from "./pages/Coverage";
import { DevicesPage } from "./pages/Devices";
import { ExportsPage } from "./pages/Exports";
import { FlagsPage } from "./pages/Flags";
import { IntegrationsPage } from "./pages/Integrations";
import { LivePage } from "./pages/Live";
import { LoginPage } from "./pages/Login";
import { PrivacyPage } from "./pages/Privacy";
import { ReplayPage } from "./pages/Replay";
import { TeamPage } from "./pages/Team";

const NAV = [
  ["/live", "Live map"],
  ["/replay", "Route replay"],
  ["/team", "Team overview"],
  ["/assign", "Assignments"],
  ["/data", "Form data"],
  ["/coverage", "Coverage"],
  ["/flags", "Flags"],
  ["/exports", "Exports"],
  ["/phones", "Phones"],
] as const;

export function App() {
  const [user, setUser] = useState<User | null>(currentUser());
  useEffect(() => onAuthChange(setUser), []);
  if (!user) return <LoginPage />;
  return (
    <BrowserRouter>
      <header className="topbar">
        <img className="logo" src="/logo-wordmark.png" alt="RAGOH" />
        <nav>
          {NAV.map(([to, label]) => (
            <NavLink key={to} to={to} className={({ isActive }) => (isActive ? "active" : "")}>{label}</NavLink>
          ))}
          {user.role !== "supervisor" && (
            <NavLink to="/audit" className={({ isActive }) => (isActive ? "active" : "")}>Audit log</NavLink>
          )}
          {(user.role === "admin" || user.role === "manager") && (
            <NavLink to="/admin" className={({ isActive }) => (isActive ? "active" : "")}>Admin</NavLink>
          )}
          {user.role === "admin" && (
            <NavLink to="/integrations" className={({ isActive }) => (isActive ? "active" : "")}>Integrations</NavLink>
          )}
        </nav>
        <NavLink to="/privacy" className="small" style={{ color: "#d8e8df" }}>Privacy</NavLink>
        <span className="small">{user.full_name} · {user.role}</span>
        <button onClick={() => logout()}>Sign out</button>
      </header>
      <Routes>
        <Route path="/live" element={<LivePage />} />
        <Route path="/replay" element={<ReplayPage />} />
        <Route path="/team" element={<TeamPage />} />
        <Route path="/assign" element={<AssignPage />} />
        <Route path="/data" element={<DataPage />} />
        <Route path="/coverage" element={<CoveragePage />} />
        <Route path="/flags" element={<FlagsPage />} />
        <Route path="/flags/:id" element={<FlagsPage />} />
        <Route path="/exports" element={<ExportsPage />} />
        <Route path="/phones" element={<DevicesPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/privacy" element={<PrivacyPage />} />
        <Route path="/integrations" element={<IntegrationsPage />} />
        <Route path="/admin/*" element={<AdminPage />} />
        <Route path="*" element={<Navigate to="/live" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
