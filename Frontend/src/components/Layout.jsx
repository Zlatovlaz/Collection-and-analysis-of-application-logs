import { NavLink, Outlet } from 'react-router-dom';
import { Activity, LayoutDashboard, List, AlertTriangle, Radio, CircleHelp } from 'lucide-react';

const nav = [
  { to: '/', label: 'Обзор', icon: LayoutDashboard, end: true },
  { to: '/events', label: 'События', icon: List },
  { to: '/errors', label: 'Ошибки', icon: AlertTriangle }
];

export default function Layout({ online, demo }) {
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Activity size={21} /></div>
          <div><strong>log<span>monitor</span></strong><small>OBSERVABILITY PLATFORM</small></div>
        </div>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="navigation">
          {nav.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <Icon size={18} /><span>{label}</span>
              {label === 'Ошибки' && <span className="nav-dot" />}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="help-card"><CircleHelp size={18}/><div><b>Нужна помощь?</b><span>Документация проекта</span></div></div>
          <div className="user-row"><div className="avatar">LM</div><div><b>Log Monitor</b><span>Team workspace</span></div><span className="more">···</span></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><b>/</b><strong>Мониторинг</strong></div>
          <div className="topbar-right">
            <div className={`connection ${online ? 'connected' : 'disconnected'}`}><span />{online ? 'Сервер доступен' : 'Нет соединения'}</div>
            <div className="top-avatar">LM</div>
          </div>
        </header>
        {demo && <div className="demo-banner"><Radio size={15}/><span>Демонстрационные данные</span><small>Включён режим ?demo=1 или API недоступен: показаны встроенные демо-данные, а не события с сервера.</small></div>}
        <div className="page-content"><Outlet /></div>
        <footer className="footer"><span>LOG MONITOR <i>•</i> TEAM PROJECT</span><span>Monitoring made simple</span></footer>
      </main>
    </div>
  );
}
