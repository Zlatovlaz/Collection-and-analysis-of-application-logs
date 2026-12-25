import { useEffect, useState } from 'react';
import { Search, SlidersHorizontal, X } from 'lucide-react';
import { getEvents } from '../services/api';
import EventsTable from '../components/EventsTable';

const PAGE_LIMIT = 50;

// datetime-local value ("2026-11-06T12:00") is in the browser's local
// timezone; the Server expects ISO 8601 and converts to UTC itself.
function toIso(value) {
  if (!value) return undefined;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? undefined : date.toISOString();
}

export default function Events({ onSelectEvent, onDemoChange }) {
  const [events, setEvents] = useState([]);
  const [search, setSearch] = useState('');
  const [level, setLevel] = useState('ALL');
  const [app, setApp] = useState('');
  const [sourceId, setSourceId] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getEvents({
      source_id: sourceId || undefined,
      app: app || undefined,
      level: level === 'ALL' ? undefined : level,
      from: toIso(from),
      to: toIso(to),
      limit: PAGE_LIMIT,
      offset,
    }).then(result => {
      if (cancelled) return;
      setEvents(result.items);
      setHasMore(result.has_more);
      setError(result.error);
      onDemoChange(result.demo);
      setLoading(false);
    });
    return () => { cancelled = true; };
  }, [sourceId, app, level, from, to, offset]);

  // Free-text search applies to the currently loaded page only; the
  // structured filters (source/app/level/period) go to the Server.
  const filtered = events.filter(event => {
    const text = `${event.message} ${event.code} ${event.app} ${event.id}`.toLowerCase();
    return text.includes(search.toLowerCase());
  });

  const hasFilters = search || level !== 'ALL' || app || sourceId || from || to;
  const clear = () => {
    setSearch(''); setLevel('ALL'); setApp(''); setSourceId(''); setFrom(''); setTo(''); setOffset(0);
  };
  const resetPage = (update) => (value) => { update(value); setOffset(0); };

  return (
    <>
      <div className="page-heading"><div><div className="eyebrow">LOG STREAM</div><h1>События</h1><p>Просматривайте и фильтруйте входящие события от агентов.</p></div><div className="heading-count"><b>{filtered.length}</b><span>записей</span></div></div>
      <section className="panel events-panel">
        <div className="filters" style={{ flexWrap: 'wrap' }}>
          <div className="search-box"><Search size={17}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Поиск по загруженной странице..."/></div>
          <div className="filter-control"><SlidersHorizontal size={15}/><select value={level} onChange={e => resetPage(setLevel)(e.target.value)}><option value="ALL">Все уровни</option><option value="ERROR">ERROR</option><option value="WARN">WARN</option><option value="INFO">INFO</option></select></div>
          <div className="filter-control"><input value={app} onChange={e => resetPage(setApp)(e.target.value)} placeholder="Приложение" style={{ border: 0, outline: 0, background: 'transparent', color: '#b8c3d8', width: 110 }}/></div>
          <div className="filter-control"><input value={sourceId} onChange={e => resetPage(setSourceId)(e.target.value)} placeholder="source_id" style={{ border: 0, outline: 0, background: 'transparent', color: '#b8c3d8', width: 100 }}/></div>
          <div className="filter-control"><label>От <input type="datetime-local" value={from} onChange={e => resetPage(setFrom)(e.target.value)} style={{ border: 0, outline: 0, background: 'transparent', color: '#b8c3d8' }}/></label></div>
          <div className="filter-control"><label>До <input type="datetime-local" value={to} onChange={e => resetPage(setTo)(e.target.value)} style={{ border: 0, outline: 0, background: 'transparent', color: '#b8c3d8' }}/></label></div>
          {hasFilters && <button className="clear-button" onClick={clear}><X size={14}/> Сбросить</button>}
        </div>
        {error && <div className="loading-state" role="alert">Не удалось загрузить события: {error}</div>}
        {loading ? <div className="loading-state">Загружаем события…</div> : <EventsTable events={filtered} onSelect={onSelectEvent}/>}
        <div className="panel-foot">
          <span><span className="green-dot"/> Страница от {offset + 1}, показано {filtered.length}</span>
          <span>
            <button className="button button-secondary" disabled={offset === 0 || loading} onClick={() => setOffset(Math.max(0, offset - PAGE_LIMIT))}>Назад</button>{' '}
            <button className="button button-secondary" disabled={!hasMore || loading} onClick={() => setOffset(offset + PAGE_LIMIT)}>Вперёд</button>
          </span>
        </div>
      </section>
    </>
  );
}
