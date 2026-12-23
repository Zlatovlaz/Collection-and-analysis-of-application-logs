import { useEffect, useMemo, useState } from 'react';
import { Activity, AlertTriangle, Layers3, Server, ArrowUpRight, Clock3, RefreshCw } from 'lucide-react';
import { getEvents, getErrorSummary, getHealth } from '../services/api';
import StatCard from '../components/StatCard';
import EventsTable from '../components/EventsTable';

const fmt = (date) => date ? new Date(date).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }) : '—';

export default function Dashboard({ onSelectEvent, onDemoChange, onOnlineChange }) {
  const [events, setEvents] = useState([]);
  const [errors, setErrors] = useState([]);
  const [online, setOnline] = useState(false);
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    const [eventResult, errorResult, health] = await Promise.all([getEvents({ limit: 100, offset: 0 }), getErrorSummary(), getHealth()]);
    setEvents(eventResult.items);
    setErrors(errorResult.items);
    setOnline(health.online);
    onDemoChange(eventResult.demo || errorResult.demo);
    onOnlineChange(health.online);
    setLoading(false);
  }
  useEffect(() => { load(); }, []);

  const counts = useMemo(() => ({
    total: events.length,
    errors: events.filter(e => String(e.level).toUpperCase() === 'ERROR').length,
    warnings: events.filter(e => String(e.level).toUpperCase() === 'WARN' || String(e.level).toUpperCase() === 'WARNING').length,
    apps: new Set(events.map(e => e.app).filter(Boolean)).size
  }), [events]);

  const bars = useMemo(() => {
  const times = events.map(e => Date.parse(e.event_ts)).filter(Number.isFinite);
  const result = Array(24).fill(0);
  if (!times.length) return result;
  const min = Math.min(...times);
  const span = Math.max(...times) - min || 1;
  times.forEach(t => result[Math.min(23, Math.floor((t - min) / span * 24))]++);
  const top = Math.max(...result);
  return result.map(n => n / top * 100);
}, [events]);
  const servers = Object.values(events.reduce((acc, e) => {
    const s = acc[e.source_id] ??= { id: e.source_id, errors: 0, last: e.event_ts };
    if (e.level === 'ERROR') s.errors++;
    if (e.event_ts > s.last) s.last = e.event_ts;
    return acc;
  }, {}));
  
  return (
    <>
      <div className="page-heading">
        <div><div className="eyebrow">OVERVIEW</div><h1>Обзор системы</h1><p>Состояние приложений и последние события в одном месте.</p></div>
        <button className="button button-secondary" onClick={load} disabled={loading}><RefreshCw size={15} className={loading ? 'spin' : ''}/> Обновить</button>
      </div>

      <div className="stats-grid">
        <StatCard label="Всего событий" value={counts.total.toLocaleString('ru-RU')} note="Загружено событий" icon={Activity} tone="blue"/>
        <StatCard label="Ошибки" value={counts.errors} note="С уровнем ERROR" icon={AlertTriangle} tone="red"/>
        <StatCard label="Предупреждения" value={counts.warnings} note="С уровнем WARN" icon={Layers3} tone="orange"/>
        <StatCard label="Приложения" value={counts.apps} note="Уникальных источников" icon={Server} tone="green"/>
      </div>

      <div className="stats-grid">
        {servers.map(s => (
          <div className="stat-card" key={s.id}>
            <div className="stat-top"><span>{s.id}</span><Server size={18}/></div>
            <div className="stat-value">{s.errors}</div>
            <div className="stat-note">ошибок · последнее событие в {fmt(s.last)}</div>
          </div>
        ))}
      </div>
      
      <div className="dashboard-grid">
        <section className="panel activity-panel">
          <div className="panel-heading"><div><h2>Активность событий</h2><p>Распределение за последнее время</p></div><span className="live-label"><i/> LIVE VIEW</span></div>
          <div className="chart-summary"><strong>{counts.total}</strong><span>событий в выборке</span><span className="chart-period"><Clock3 size={13}/> Последние события</span></div>
          <div className="bar-chart" aria-label="Демонстрационный график активности">
            {bars.map((height, i) => <div key={i} className="bar-column"><span style={{ height: `${height}%` }} /></div>)}
          </div>
          <div className="chart-axis"><span>Ранее</span><span>Сейчас</span></div>
        </section>

        <section className="panel health-panel">
          <div className="panel-heading"><div><h2>Состояние сервера</h2><p>Проверка доступности API</p></div><Server size={18} className="muted-icon"/></div>
          <div className="health-status"><div className={`health-orb ${online ? 'ok' : 'bad'}`}><Server size={22}/></div><div><b>{online ? 'Сервер отвечает' : 'Нет ответа от API'}</b><span>{online ? 'GET /health успешно выполнен' : 'Проверьте запуск FastAPI'}</span></div></div>
          <div className="health-detail"><span>Endpoint</span><code>GET /health</code></div>
          <div className="health-detail"><span>Статус</span><b className={online ? 'text-green' : 'text-red'}>{online ? 'Online' : 'Offline'}</b></div>
          <div className="health-detail"><span>Групп ошибок</span><b>{errors.length}</b></div>
        </section>
      </div>

      <section className="panel recent-panel">
        <div className="panel-heading"><div><h2>Последние события</h2><p>Недавно полученные записи</p></div><a className="text-link" href="/events">Все события <ArrowUpRight size={15}/></a></div>
        <EventsTable events={events} onSelect={onSelectEvent} compact/>
        <div className="panel-foot"><span>Показано {Math.min(events.length, 6)} из {events.length}</span><span>Обновлено: {fmt(new Date())}</span></div>
      </section>
    </>
  );
}
