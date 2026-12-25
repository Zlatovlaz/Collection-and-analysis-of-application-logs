import { useEffect, useState } from 'react';
import { AlertCircle, Copy, Layers3 } from 'lucide-react';
import { getErrorSummary } from '../services/api';

const formatDate = value => value ? new Date(value).toLocaleString('ru-RU') : '—';

function toIso(value) {
  if (!value) return undefined;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? undefined : date.toISOString();
}

export default function Errors({ onDemoChange }) {
  const [errors, setErrors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getErrorSummary({ from: toIso(from), to: toIso(to) }).then(result => {
      if (cancelled) return;
      setErrors(result.items);
      setError(result.error);
      onDemoChange(result.demo);
      setLoading(false);
    });
    return () => { cancelled = true; };
  }, [from, to]);
  const total = errors.reduce((sum, item) => sum + Number(item.count || 0), 0);

  return (
    <>
      <div className="page-heading"><div><div className="eyebrow">ERROR ANALYTICS</div><h1>Группы ошибок</h1><p>Повторяющиеся ошибки, сгруппированные по приложению и коду.</p></div><div className="heading-count"><b>{errors.length}</b><span>групп</span></div></div>
      <div className="stats-grid error-stats">
        <div className="stat-card"><div className="stat-top"><span>Групп ошибок</span><div className="stat-icon red"><Layers3 size={18}/></div></div><div className="stat-value">{errors.length}</div><div className="stat-note">Уникальных сочетаний app + code</div></div>
        <div className="stat-card"><div className="stat-top"><span>Всего повторений</span><div className="stat-icon orange"><AlertCircle size={18}/></div></div><div className="stat-value">{total}</div><div className="stat-note">Суммарно по всем группам</div></div>
      </div>
      <div className="filters" style={{ flexWrap: 'wrap' }}>
        <div className="filter-control"><label>От <input type="datetime-local" value={from} onChange={e => setFrom(e.target.value)} style={{ border: 0, outline: 0, background: 'transparent', color: '#b8c3d8' }}/></label></div>
        <div className="filter-control"><label>До <input type="datetime-local" value={to} onChange={e => setTo(e.target.value)} style={{ border: 0, outline: 0, background: 'transparent', color: '#b8c3d8' }}/></label></div>
        {(from || to) && <button className="clear-button" onClick={() => { setFrom(''); setTo(''); }}>Сбросить период</button>}
      </div>
      {error && <div className="panel loading-state" role="alert">Не удалось загрузить сводку ошибок: {error}</div>}
      <section className="error-list">
        {loading ? <div className="panel loading-state">Загружаем группы ошибок…</div> : errors.map((item, index) => (
          <article className="panel error-card" key={`${item.app}-${item.code}`}>
            <div className="error-card-top"><div className="error-symbol"><AlertCircle size={19}/></div><div className="error-title"><div><span className="app-name">{item.app}</span><span className="error-separator">/</span><code>{item.code}</code></div><p>{item.sample_message || 'Нет примера сообщения'}</p></div><div className="error-count"><b>{item.count}</b><span>повторений</span></div></div>
            <div className="error-card-bottom"><span>Последний раз: {formatDate(item.last_seen)}</span><span className="group-index">GROUP {String(index + 1).padStart(2, '0')}</span></div>
          </article>
        ))}
        {!loading && !errors.length && <div className="panel empty-state">Групп ошибок пока нет.</div>}
      </section>
    </>
  );
}
