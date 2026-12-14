import { useEffect, useState } from 'react';
import { AlertCircle, Copy, Layers3 } from 'lucide-react';
import { getErrorSummary } from '../services/api';

const formatDate = value => value ? new Date(value).toLocaleString('ru-RU') : '—';

export default function Errors({ onDemoChange }) {
  const [errors, setErrors] = useState([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    getErrorSummary().then(result => { setErrors(result.items); onDemoChange(result.demo); setLoading(false); });
  }, []);
  const total = errors.reduce((sum, item) => sum + Number(item.count || 0), 0);

  return (
    <>
      <div className="page-heading"><div><div className="eyebrow">ERROR ANALYTICS</div><h1>Группы ошибок</h1><p>Повторяющиеся ошибки, сгруппированные по приложению и коду.</p></div><div className="heading-count"><b>{errors.length}</b><span>групп</span></div></div>
      <div className="stats-grid error-stats">
        <div className="stat-card"><div className="stat-top"><span>Групп ошибок</span><div className="stat-icon red"><Layers3 size={18}/></div></div><div className="stat-value">{errors.length}</div><div className="stat-note">Уникальных сочетаний app + code</div></div>
        <div className="stat-card"><div className="stat-top"><span>Всего повторений</span><div className="stat-icon orange"><AlertCircle size={18}/></div></div><div className="stat-value">{total}</div><div className="stat-note">Суммарно по всем группам</div></div>
      </div>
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
