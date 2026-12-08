import { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../auth';
import { Alert } from './ui';

const LINKS = [
  ['/dashboard', 'Dashboard', '▦'],
  ['/expenses', 'Expenses', '↓'],
  ['/income', 'Income', '↑'],
  ['/categories', 'Categories', '◫'],
  ['/budgets', 'Budgets', '◔'],
  ['/predictions', 'AI Prediction', '✦'],
  ['/suggestions', 'AI Suggestions', '✧'],
  ['/analytics', 'Analytics & Reports', '▤'],
  ['/profile', 'Profile & Settings', '●'],
];

export default function Layout() {
  const { user, logout, authNotice, clearAuthNotice } = useAuth();
  const [open, setOpen] = useState(false);

  return (
    <div className="app-shell">
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="brand">
          <span className="brand-mark">₹</span>
          <div>
            <div className="fw-bold lh-sm">Smart Expense</div>
            <small className="opacity-75">AI Predictor</small>
          </div>
        </div>
        <nav className="nav flex-column mt-3">
          {LINKS.map(([to, label, icon]) => (
            <NavLink key={to} to={to} className="nav-link" onClick={() => setOpen(false)}>
              <span className="nav-icon">{icon}</span>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="small opacity-75 text-truncate">{user.email}</div>
          <button className="btn btn-sm btn-outline-light w-100 mt-2" onClick={logout}>
            Log out
          </button>
        </div>
      </aside>
      {open && <div className="sidebar-scrim" onClick={() => setOpen(false)} />}

      <div className="main">
        <header className="topbar">
          <button className="btn btn-outline-secondary d-lg-none" aria-label="Open menu" onClick={() => setOpen(true)}>
            ☰
          </button>
          <div className="ms-auto text-muted">
            Hello, <strong>{user.name.split(' ')[0]}</strong>
          </div>
        </header>
        <main className="content">
          <Alert type="success" onClose={clearAuthNotice}>{authNotice}</Alert>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
