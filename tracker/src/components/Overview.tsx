// import { useEffect, useState } from 'react';

// interface StatProps{
//     label: string;
//     value: number;
// }

// interface VehicleCount {
//     total: number;
//     today: number;
//     week: number;

// }interface CurrentVehicle {
//     id: number;
//     detected_at: string;
//     vehicle_class: string;
//     confidence: number;
//     path: string;
// }

// const emptyCounts = { total: 0, today: 0, week: 0 };

export default function Overview() {}
// export default function Overview() {
//   const [counts, setCounts] = useState<VehicleCount>(emptyCounts);
//   const [latestEvent, setLatestEvent] = useState<CurrentVehicle[] | null>(null);
//   const [available, setAvailable] = useState(true);

//   useEffect(() => {
//     let active = true;

//     const updateOverview = async () => {
//       try {
//         const [countResponse, eventResponse] = await Promise.all([
//           fetch('/api/vehicles/count', { cache: 'no-store' }),
//           fetch('/api/vehicles?pageSize=1&startIndex=0', { cache: 'no-store' }),
//         ]);
//         if (!countResponse.ok || !eventResponse.ok) throw new Error('API nicht verfügbar');

//         const [newCounts, events] = await Promise.all([
//           countResponse.json(),
//           eventResponse.json(),
//         ]);
//         if (active) {
//           setCounts(newCounts);
//           setLatestEvent(events[0] ?? null);
//           setAvailable(true);
//         }
//       } catch {
//         if (active) setAvailable(false);
//       }
//     };

//     updateOverview();
//     const timer = window.setInterval(updateOverview, 3000);
//     return () => {
//       active = false;
//       window.clearInterval(timer);
//     };
//   }, []);

//   return (
//     <aside className="space-y-4 lg:sticky lg:top-8 lg:self-start">
//       <section className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
//         <header className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
//           <h2 className="font-semibold">Fahrzeugübersicht</h2>
//           <span className={available ? 'text-xs text-emerald-400' : 'text-xs text-amber-400'}>
//             {available ? 'aktuell' : 'nicht verfügbar'}
//           </span>
//         </header>
//         <dl className="grid grid-cols-3 gap-px bg-slate-800">
//           <Stat label="Heute" value={counts.today} />
//           <Stat label="Woche" value={counts.week} />
//           <Stat label="Gesamt" value={counts.total} />
//         </dl>
//       </section>

//       <section className="rounded-xl border border-slate-800 bg-slate-900 p-4">
//         <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
//           Neuestes Fahrzeug
//         </p>
//         {latestEvent ? (
//           <div className="mt-3">
//             <div className="flex items-center justify-between gap-3">
//               <span className="text-lg font-semibold capitalize text-cyan-300">
//                 {latestEvent[0].vehicle_class}
//               </span>
//               <span className="rounded bg-slate-800 px-2 py-1 font-mono text-xs text-slate-300">
//                 ID {latestEvent[0].id}
//               </span>
//             </div>
//             <p className="mt-2 text-sm text-slate-400">
//               {new Date(latestEvent[0].detected_at).toLocaleString()}
//             </p>
//             <p className="mt-1 text-sm text-slate-400">
//               Konfidenz:{' '}
//               {latestEvent[0].confidence == null
//                 ? '–'
//                 : `${Math.round(latestEvent[0].confidence * 100)} %`}
//             </p>
//           </div>
//         ) : (
//           <p className="mt-3 text-sm text-slate-500">Noch kein Fahrzeug erkannt</p>
//         )}
//       </section>
//     </aside>
//   );
// }

// function Stat({ label, value } : StatProps) {
//   return (
//     <div className="bg-slate-900 px-2 py-4 text-center">
//       <dt className="text-xs text-slate-400">{label}</dt>
//       <dd className="mt-1 text-2xl font-bold text-slate-100">{value}</dd>
//     </div>
//   );
// }
