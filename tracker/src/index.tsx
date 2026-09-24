import React, { use, useEffect, useState } from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
// import Button from './components/Button.js';
// import Logger from './components/Logger.js';
// import Overview from './components/Overview.js';
import LiveView from './components/live_view';
import SavetyView from './components/savety_view';
import ConfigurationView from './components/configuration_view';

import Sidebar from './components/Sidebar';
import type { ViewOption } from './components/Sidebar';

// export default function App() {
//   const [online, setOnline] = useState(false);
//   const [calibrationEnabled, setCalibrationEnabled] = useState(false);
//   const [trackingEnabled, setTrackingEnabled] = useState(false);
//   const [counterEnabled, setCounterEnabled] = useState(false);
//   const [recordingEnabled, setRecordingEnabled] = useState(false);
//   const [drawTriggerEnabled, setDrawTriggerEnabled] = useState(false);
//   const [line, setLine] = useState(null);

//   const activateCalibration = async () => {
//     try {
//       const response = await fetch('/api/calibration', { method: 'POST' });
//       if (!response.ok) throw new Error(`HTTP ${response.status}`);
//       const result = await response.json();
//       setCalibrationEnabled(result.enabled);
//     } catch (error) {
//       console.error('Kalibrierung konnte nicht umgeschaltet werden:', error);
//     }
//   };

//   const activateTracking = async () => {
//     try {
//       const response = await fetch('/api/tracking', { method: 'POST' });
//       if (!response.ok) throw new Error(`HTTP ${response.status}`);
//       const result = await response.json();
//       setTrackingEnabled(result.enabled);
//     } catch (error) {
//       console.error('Tracking konnte nicht umgeschaltet werden:', error);
//     }
//   };
//   const activateCounter = async () => {
//     try {
//       const response = await fetch('/api/counter', { method: 'POST' });
//       if (!response.ok) throw new Error(`HTTP ${response.status}`);
//       const result = await response.json();
//       setCounterEnabled(result.enabled);
//     } catch (error) {
//       console.error('Counter konnte nicht umgeschaltet werden:', error);
//     }
//   };
//   const activateRecording = async () => {
//     try {
//       const response = await fetch('/api/recording', { method: 'POST' });
//       if (!response.ok) throw new Error(`HTTP ${response.status}`);
//       const result = await response.json();
//       setRecordingEnabled(result.enabled);
//     } catch (error) {
//       console.error('Recording konnte nicht umgeschaltet werden:', error);
//     }
//   };
//   const setTriggerLine = async () => {
//     if (drawTriggerEnabled) {
//       if (!line) return;

//       try {
//         const { line_start_x, line_start_y, line_end_x, line_end_y } = line;
//         const response = await fetch('/api/settings/triggerline', {
//           method: 'PUT',
//           body: JSON.stringify({ line_start_x, line_start_y, line_end_x, line_end_y }),
//           headers: {
//             'Content-Type': 'application/json',
//           },
//         });
//         if (!response.ok) throw new Error(`HTTP ${response.status}`);
//         setLine(await response.json());
//         setDrawTriggerEnabled(false);
//       } catch (error) {
//         console.error('Trigger Linie konnte nicht gespeichert werden:', error);
//       }

//       return;
//     }

//     setDrawTriggerEnabled(true);
//   }

//   useEffect(() => {
//     const updateStatus = async () => {
//       try {
//         const response = await fetch('/api/status', { cache: 'no-store' });
//         if (!response.ok) throw new Error(`HTTP ${response.status}`);
//         const status = await response.json();
//         setOnline(status.ready);
//         setCalibrationEnabled(status.calibration_enabled);
//         setTrackingEnabled(status.tracking_enabled);
//         setCounterEnabled(status.counter_enabled);
//         setRecordingEnabled(status.recording_enabled);
//       } catch {
//         setOnline(false);
//       }
//     };
//     updateStatus();

//     const getLineConfig = async () => {
//       try {
//         const response = await fetch('/api/settings/triggerline', { method: 'GET' });
//         if (!response.ok) throw new Error(`HTTP ${response.status}`);
//         const result = await response.json();
//         setLine(result);
//       } catch (error) {
//         console.error('Trigger Linie konnte nicht geladen werden:', error);
//       }
//     };
//     getLineConfig();

//     const timer = window.setInterval(updateStatus, 3000);
//     return () => window.clearInterval(timer);
//   }, []);

//   return (
//     <main className="min-h-screen bg-slate-950 px-4 py-8 text-slate-100 sm:px-8">
//       <section className="mx-auto max-w-screen-2xl">
//         <header className="mb-6 flex items-center justify-between gap-4">
//           <div>
//             <p className="text-sm font-semibold uppercase tracking-[0.25em] text-cyan-400">Tracker</p>
//             <h1 className="mt-1 text-3xl font-bold">Camera Stream</h1>
//           </div>
//           <div className="flex items-center gap-2 rounded-full bg-slate-900 px-4 py-2 text-sm">
//             <span className={`h-2.5 w-2.5 rounded-full ${online ? 'bg-emerald-400' : 'bg-amber-400'}`} />
//             {online ? 'Live' : 'Warte auf Stream'}
//           </div>
//         </header>
//         <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
//           <div className="min-w-0">
//             <div className="overflow-hidden rounded-2xl border border-slate-800 bg-black shadow-2xl shadow-cyan-950/30">
//               <FrameCanvas
//                 lineEnable={drawTriggerEnabled}
//                 lineConfig={line}
//                 onLineChange={setLine}
//               />
//             </div>
//             <div className="my-6 flex flex-wrap gap-4">
//               <Button onClick={activateCalibration} disabled={!online}>
//                 Kalibrierung {calibrationEnabled ? 'ausschalten' : 'einschalten'}
//               </Button>
//               <Button onClick={activateTracking} disabled={!online}>
//                 Tracking {trackingEnabled ? 'ausschalten' : 'einschalten'}
//               </Button>
//               <Button onClick={activateCounter} disabled={!online || !trackingEnabled}>
//                 Counter {counterEnabled ? 'ausschalten' : 'einschalten'}
//               </Button>
//               <Button onClick={activateRecording} disabled={!online || !counterEnabled}>
//                 Recording {recordingEnabled ? 'ausschalten' : 'einschalten'}
//               </Button>
//               <Button onClick={setTriggerLine} disabled={!online}>
//                 Trigger Linie {drawTriggerEnabled ? 'speichern' : 'bearbeiten'}
//               </Button>
//             </div>
//             <Logger />
//           </div>
//           <Overview />
//         </div>
//       </section>
//     </main>
//   );
// }


export default function App() {
  const [view, setView] = useState<ViewOption>("live");

  return (
    <main className="flex min-h-screen">
        <section className="flex-none">
          <Sidebar view={view} onViewChange={setView} ></Sidebar>
        </section>
        <section className="flex-1">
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
