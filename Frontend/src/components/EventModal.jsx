import { X, Copy } from 'lucide-react';

export default function EventModal({ event, onClose }) {
  if (!event) return null;
  const fields = ['id', 'source_id', 'app', 'level', 'code', 'message', 'event_ts', 'received_ts'];
  const copy = () => navigator.clipboard?.writeText(JSON.stringify(event, null, 2));
  return (
    <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="modal">
        <div className="modal-head"><div><div className="eyebrow">EVENT DETAILS</div><h2>Информация о событии</h2></div><button className="icon-button" onClick={onClose}><X size={19}/></button></div>
        <div className="modal-fields">{fields.map(field => <div className="modal-field" key={field}><span>{field}</span><b>{String(event[field] ?? '—')}</b></div>)}</div>
        <button className="button button-secondary copy-button" onClick={copy}><Copy size={15}/> Скопировать JSON</button>
      </div>
    </div>
  );
}
