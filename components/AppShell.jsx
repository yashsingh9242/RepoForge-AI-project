import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import Icon from "./Icon";
import { api, isDemoMode } from "../src/api/client";

const primaryNav = [
  { to: "/", label: "Overview", icon: "grid", end: true },
  { to: "/images", label: "Image Studio", icon: "image" },
  { to: "/tasks", label: "Task Builder", icon: "task" },
  { to: "/datasets", label: "Datasets", icon: "dataset" },
  { to: "/evaluations", label: "Evaluations", icon: "sparkles" },
  { to: "/results", label: "Results & Reports", icon: "chart" },
];

const secondaryNav = [
  { to: "/repositories", label: "Repositories", icon: "repo" },
  { to: "/validation", label: "Validation Feed", icon: "check" },
];

const pageNames = {
  "/": "Overview",
  "/images": "Image Studio",
  "/repositories": "Repositories",
  "/tasks": "Task Builder",
  "/datasets": "Datasets",
  "/evaluations": "Evaluations",
  "/results": "Results & Reports",
  "/reports": "Results & Reports",
  "/validation": "Validation Feed",
};

export default function AppShell() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const location = useLocation();
  const isTaskDetail = location.pathname.startsWith("/tasks/");
  const pageName = isTaskDetail
    ? "Task Details"
    : pageNames[location.pathname] || "Visual Task Factory";

  useEffect(() => {
    let active = true;
    api.getHealth().then((data) => { if (active) setHealth(data); }).catch(() => {});
    return () => { active = false; };
  }, []);

  const configuredModels = health?.models ? Object.values(health.models).filter(Boolean).length : 0;

  return (
    <div className="app-shell">
      {menuOpen && (
        <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />
      )}
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <NavLink to="/" className="brand" onClick={() => setMenuOpen(false)}>
          <span className="brand-mark"><Icon name="bolt" size={17} /></span>
          <span className="brand-copy">
            <strong>RepoForge</strong>
            <small>Visual Task Factory</small>
          </span>
        </NavLink>

        <div className="nav-section">
          <div className="nav-caption">BENCHMARK</div>
          <nav className="main-nav" aria-label="Main navigation">
            {primaryNav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMenuOpen(false)}
                className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
              >
                <Icon name={item.icon} size={16} />
                <span>{item.label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="nav-section">
          <div className="nav-caption">HARBOR PIPELINE</div>
          <nav className="main-nav" aria-label="Pipeline navigation">
            {secondaryNav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMenuOpen(false)}
                className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
              >
                <Icon name={item.icon} size={16} />
                <span>{item.label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="sidebar-bottom">
          <div className="env-card">
            <div className="env-row">
              <span className={`env-dot ${isDemoMode ? "env-dot-demo" : "env-dot-live"}`} />
              <strong>{isDemoMode ? "Demo Sandbox" : "API Connected"}</strong>
            </div>
            <p>
              {isDemoMode
                ? "Using local sample fixtures. Set VITE_API_BASE_URL to connect FastAPI."
                : `Provider: ${health?.imageProvider || "procedural"} · ${configuredModels} live LLM${configuredModels === 1 ? "" : "s"}`}
            </p>
          </div>
          <div className="profile-row">
            <span className="avatar">RF</span>
            <span className="profile-copy">
              <strong>RepoForge Lab</strong>
              <small>v1.1 · Local workspace</small>
            </span>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="mobile-menu button-icon" onClick={() => setMenuOpen(true)} aria-label="Open navigation">
              <Icon name="menu" size={18} />
            </button>
            <div className="breadcrumbs">
              <span>Workspace</span>
              <Icon name="chevron" size={13} />
              <strong>{pageName}</strong>
            </div>
          </div>
          <div className="topbar-right">
            <span className={`connection-indicator ${isDemoMode ? "connection-demo" : "connection-live"}`}>
              <i />
              {isDemoMode ? "Demo data" : "Backend live"}
            </span>
          </div>
        </header>
        <div className="content-area"><Outlet /></div>
        <footer className="app-footer">
          <span>RepoForge · Visual Task Factory</span>
          <span>Deterministic ground-truth generation &amp; model evaluation</span>
        </footer>
      </main>
    </div>
  );
}
