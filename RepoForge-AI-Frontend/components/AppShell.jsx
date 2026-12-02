import { useCallback, useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import Icon from "./Icon";
import { API_BASE_URL, api, isDemoMode } from "../src/api/client";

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
  const [connectionState, setConnectionState] = useState(isDemoMode ? "demo" : "checking");
  const location = useLocation();
  const isTaskDetail = location.pathname.startsWith("/tasks/");
  const pageName = isTaskDetail
    ? "Task Details"
    : pageNames[location.pathname] || "Visual Task Factory";

  const checkHealth = useCallback(() => {
    if (isDemoMode) {
      setConnectionState("demo");
      return undefined;
    }
    let active = true;
    setConnectionState((prev) => (prev === "live" ? "live" : "checking"));
    api.getHealth()
      .then((data) => {
        if (!active) return;
        setHealth(data);
        setConnectionState("live");
      })
      .catch(() => {
        if (!active) return;
        setConnectionState("offline");
      });
    return () => { active = false; };
  }, []);

  useEffect(() => checkHealth(), [checkHealth]);

  const configuredModels = health?.models ? Object.values(health.models).filter(Boolean).length : 0;
  const backendDocsUrl = API_BASE_URL ? `${API_BASE_URL.replace(/\/api\/?$/, "")}/docs` : null;

  const indicatorLabel =
    connectionState === "demo"
      ? "Demo sandbox"
      : connectionState === "live"
        ? "Backend live"
        : connectionState === "offline"
          ? "Backend offline"
          : "Connecting…";

  return (
    <div className="app-shell">
      {menuOpen && (
        <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />
      )}
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <NavLink to="/" className="brand" onClick={() => setMenuOpen(false)}>
          <span className="brand-mark"><Icon name="bolt" size={17} /></span>
          <span className="brand-copy">
            <strong>RepoForge AI</strong>
            <small>Visual Task Factory</small>
          </span>
        </NavLink>

        <div className="nav-section">
          <div className="nav-caption">BENCHMARK STUDIO</div>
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
              <span className={`env-dot env-dot-${connectionState}`} />
              <strong>
                {connectionState === "demo"
                  ? "Demo Sandbox"
                  : connectionState === "live"
                    ? "FastAPI Connected"
                    : connectionState === "offline"
                      ? "Backend Unreachable"
                      : "Connecting…"}
              </strong>
            </div>
            <p>
              {connectionState === "demo"
                ? "Using local sample fixtures. Set VITE_API_BASE_URL to connect FastAPI."
                : connectionState === "offline"
                  ? "Start FastAPI on port 8000, then click retry to sync live data."
                  : `Provider: ${health?.imageProvider || "procedural"} · ${configuredModels} live LLM${configuredModels === 1 ? "" : "s"}`}
            </p>
            {connectionState === "offline" && (
              <button type="button" className="env-retry-btn" onClick={checkHealth}>
                Retry connection
              </button>
            )}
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
            {backendDocsUrl && (
              <a className="topbar-docs-link" href={backendDocsUrl} target="_blank" rel="noreferrer">
                API Docs <Icon name="external" size={13} />
              </a>
            )}
            <span className={`connection-indicator connection-${connectionState}`}>
              <i />
              {indicatorLabel}
            </span>
          </div>
        </header>
        <div className="content-area"><Outlet /></div>
        <footer className="app-footer">
          <span>RepoForge AI · Visual Task Factory</span>
          <span>Deterministic ground-truth generation &amp; multimodal evaluation</span>
        </footer>
      </main>
    </div>
  );
}
