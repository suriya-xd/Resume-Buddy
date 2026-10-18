import { NavLink } from 'react-router-dom';
import {
  History, Settings, Plus, FileText
} from 'lucide-react';

export function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="sidebar-logo">
        <div className="sidebar-logo-icon">⚡</div>
        <span className="sidebar-logo-text">ResumeAI</span>
      </div>

      <NavLink
        to="/new"
        id="nav-new-session"
        className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
      >
        <Plus size={16} />
        New Session
      </NavLink>

      <div className="sidebar-section-label">Workspace</div>

      <NavLink
        to="/history"
        id="nav-history"
        className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
      >
        <History size={16} />
        Session History
      </NavLink>

      <NavLink
        to="/source"
        id="nav-source"
        className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
      >
        <FileText size={16} />
        Source Resume
      </NavLink>

      <div className="sidebar-section-label" style={{ marginTop: 'auto' }}>Config</div>

      <NavLink
        to="/settings"
        id="nav-settings"
        className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
      >
        <Settings size={16} />
        Settings
      </NavLink>
    </aside>
  );
}
