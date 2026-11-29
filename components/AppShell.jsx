import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import Icon from "./Icon";
import { isDemoMode } from "../src/api/client";

const navigation = [
  { to: "/", label: "Dashboard", icon: "grid", end: true },
  { to: "/images", label: "Image generation", icon: "image" },
  { to: "/tasks", label: "Task generation", icon: "task" },
  { to: "/datasets", label: "Datasets", icon: "dataset" },
  { to: "/evaluations", label: "Model evaluation", icon: "sparkles" },
  { to: "/results", label: "Results & analytics", icon: "chart" },
];

const pageNames = {
  "/": "Dashboard",
  "/images": "Image generation",
  "/repositories": "Repositories",
  "/tasks": "Task generation",
  "/datasets": "Datasets",
  "/evaluations": "Model evaluation",
  "/results": "Results & analytics",
  "/reports": "Results & analytics",
  "/validation": "Validation",
};

export default function AppShell() {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  const isTaskDetail = location.pathname.startsWith("/tasks/");
  const pageName = isTaskDetail
    ? "Task details"
    : pageNames[location.pathname] || "Visual Task Factory";

  return (
    <div className="app-shell">
      {menuOpen && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <NavLink to="/" className="brand" onClick={() => setMenuOpen(false)}>
          <span className="brand-mark"><Icon name="bolt" size={20} /></span>
          <span>Visual Task<span className="brand-ai">Factory</span><small>AI BENCHMARK WORKSPACE</small></span>
        </NavLink>

        <div className="nav-caption">WORKSPACE</div>
        <nav className="main-nav" aria-label="Main navigation">
          {navigation.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMenuOpen(false)}
              className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
            >
              <Icon name={item.icon} size={18} />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card">
            <div className="help-badge"><Icon name="bolt" size={15} /></div>
            <strong>Make vision measurable</strong>
            <p>Build reproducible visual tasks and compare model performance.</p>
            <span>VISUAL TASK FACTORY <span>·</span> HACKATHON</span>
          </div>
          <div className="profile-row">
            <span className="avatar">RF</span>
            <span className="profile-copy"><strong>Project workspace</strong><small>Visual benchmark lab</small></span>
            <Icon name="settings" size={17} className="profile-settings" />
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="mobile-menu button-icon" onClick={() => setMenuOpen(true)} aria-label="Open navigation">
            <Icon name="menu" />
          </button>
          <div className="breadcrumbs"><span>Workspace</span><Icon name="chevron" size={14} /><strong>{pageName}</strong></div>
          <div className="topbar-right">
            <span className={`connection-indicator ${isDemoMode ? "connection-demo" : "connection-live"}`}><i /> {isDemoMode ? "Demo data" : "Backend connected"}</span>
            <span className="top-avatar">RF</span>
          </div>
        </header>
        <div className="content-area"><Outlet /></div>
        <footer className="app-footer"><span>Visual Task Factory</span><span>Verifiable visual benchmarks for AI models</span></footer>
      </main>
    </div>
  );
}
