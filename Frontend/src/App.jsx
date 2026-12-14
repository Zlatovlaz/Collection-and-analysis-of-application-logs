import { useState } from 'react';
import { Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import Events from './pages/Events';
import Errors from './pages/Errors';
import EventModal from './components/EventModal';

export default function App() {
  const [selectedEvent, setSelectedEvent] = useState(null);
  const [demo, setDemo] = useState(false);
  const [online, setOnline] = useState(false);

  return (
    <>
      <Routes>
        <Route element={<Layout online={online} demo={demo}/>}>
          <Route path="/" element={<Dashboard onSelectEvent={setSelectedEvent} onDemoChange={setDemo} onOnlineChange={setOnline}/>}/>
          <Route path="/events" element={<Events onSelectEvent={setSelectedEvent} onDemoChange={setDemo}/>}/>
          <Route path="/errors" element={<Errors onDemoChange={setDemo}/>}/>
          <Route path="*" element={<div className="panel not-found"><h1>404</h1><p>Страница не найдена</p><a href="/">Вернуться на главную</a></div>}/>
        </Route>
      </Routes>
      <EventModal event={selectedEvent} onClose={() => setSelectedEvent(null)}/>
    </>
  );
}
