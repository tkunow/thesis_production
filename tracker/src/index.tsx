import React, { use, useEffect, useState } from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import LiveView from './components/live_view';
import SavetyView from './components/savety_view';
import ConfigurationView from './components/configuration_view';

import Sidebar from './components/Sidebar';
import type { ViewOption } from './components/Sidebar';

export default function App() {
  const [view, setView] = useState<ViewOption>("live");

  return (
    <main className="flex h-dvh overflow-hidden text-lg">
        <section className="flex-none overflow-y-auto">
          <Sidebar view={view} onViewChange={setView} ></Sidebar>
        </section>
        <section className={`min-h-0 min-w-0 flex-1 ${view === "live" ? "overflow-hidden" : "overflow-y-auto"}`}>
          {handleViewChange(view)}
        </section>
    </main>
  )
}

function handleViewChange(view: ViewOption) {
    if (view === "live")
      return <LiveView />
    else if (view === "configuration")
      return <ConfigurationView />
    else if (view === "safety")
      return <SavetyView />
}

const rootElement = document.getElementById('root');
if (!rootElement)
  throw new Error("HTML #root is missing!");

const root = ReactDOM.createRoot(rootElement);
root.render(<App />);
