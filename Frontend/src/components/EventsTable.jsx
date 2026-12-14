import { ChevronRight } from 'lucide-react';

const formatDate = (value) => value ? new Date(value).toLocaleString('ru-RU', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '—';

export default function EventsTable({ events, onSelect, compact = false }) {
  const rows = compact ? events.slice(0, 6) : events;
  return (
    <div className="table-wrap">
      <table>
        <thead><tr><th>СОБЫТИЕ</th><th>ПРИЛОЖЕНИЕ</th><th>УРОВЕНЬ</th><th>КОД</th><th>ВРЕМЯ</th><th></th></tr></thead>
        <tbody>
          {rows.map((event, index) => (
            <tr key={event.id || `${event.app}-${index}`} onClick={() => onSelect?.(event)} className="clickable-row">
              <td><div className="event-message"><b>{event.message || 'Без сообщения'}</b><span>{event.id || '—'} · {event.source_id || 'unknown source'}</span></div></td>
              <td><span className="app-name">{event.app || '—'}</span></td>
              <td><span className={`level level-${String(event.level || 'info').toLowerCase()}`}>{event.level || 'INFO'}</span></td>
              <td><code>{event.code || '—'}</code></td>
              <td className="time-cell">{formatDate(event.event_ts)}</td>
              <td><ChevronRight size={16} className="row-chevron"/></td>
            </tr>
          ))}
          {!rows.length && <tr><td colSpan="6" className="empty-state">Событий по заданным условиям не найдено</td></tr>}
        </tbody>
      </table>
    </div>
  );
}
