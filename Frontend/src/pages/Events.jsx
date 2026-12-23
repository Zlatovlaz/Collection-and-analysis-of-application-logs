import { useEffect, useMemo, useState } from 'react';
import { Search, SlidersHorizontal, X } from 'lucide-react';
import { getEvents } from '../services/api';
import EventsTable from '../components/EventsTable';

export default function Events({ onSelectEvent, onDemoChange }) {
  const [events, setEvents] = useState([]);
  const [search, setSearch] = useState('');
  const [level, setLevel] = useState('ALL');
  const [app, setApp] = useState('ALL');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getEvents({ limit: 200, offset: 0 }).then(result => {
      setEvents(result.items);
      onDemoChange(result.demo);
      setLoading(false);
    });
  }, []);

  const apps = useMemo(() => [...new Set(events.map(e => e.app).filter(Boolean))].sort(), [events]);
  const filtered = events.filter(event => {
    const text = `${event.message} ${event.code} ${event.app} ${event.id}`.toLowerCase();
    return text.includes(search.toLowerCase()) &&
      (level === 'ALL' || String(event.level).toUpperCase() === level) &&
      (app === 'ALL' || event.app === app);
  });

  const clear = () => { setSearch(''); setLevel('ALL'); setApp('ALL'); };
  return (
    <>
      <div className="page-heading"><div><div className="eyebrow">LOG STREAM</div><h1>События</h1><p>Просматривайте и фильтруйте входящие события от агентов.</p></div><div className="heading-count"><b>{filtered.length}</b><span>записей</span></div></div>
      <section className="panel events-panel">
        <div className="filters">
          <div className="search-box"><Search size={17}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Поиск по сообщению, коду или приложению..."/></div>
          <div className="filter-control"><SlidersHorizontal size={15}/><select value={level} onChange={e => setLevel(e.target.value)}><option value="ALL">Все уровни</option><option value="ERROR">ERROR</option><option value="WARN">WARN</option><option value="INFO">INFO</option><option value="DEBUG">DEBUG</option></select></div>
          <div className="filter-control"><select value={app} onChange={e => setApp(e.target.value)}><option value="ALL">Все приложения</option>{apps.map(name => <option key={name}>{name}</option>)}</select></div>
          {(search || level !== 'ALL' || app !== 'ALL') && <button className="clear-button" onClick={clear}><X size={14}/> Сбросить</button>}
        </div>
        {loading ? <div className="loading-state">Загружаем события…</div> : <EventsTable events={filtered} onSelect={onSelectEvent}/>}
        <div className="panel-foot"><span><span className="green-dot"/> {filtered.length} событий отображается</span><span>Фильтрация на стороне интерфейса</span></div>
      </section>
    </>
  );
}
