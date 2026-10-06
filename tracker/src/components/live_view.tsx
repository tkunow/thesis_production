import { useState, useEffect } from 'react';

import FrameCanvas from './Canvas';
import Button from './Button';
import type { Settings } from './types/video';

interface StatProps{
    label: string;
    value: number;
}

interface VehicleCount {
    total: number;
    today: number;
    week: number;
}

interface VehiclePhoto {
    id: number;
    path: string;
    date: string;
}

interface VehicleEvent {
    id: number;
    detected_at: string;
    vehicle_class: string;
    confidence: number;
    photo: VehiclePhoto | null;
}
const emptyCounts = { total: 0, today: 0, week: 0 };
const pageSize = 15;

function VehicleOverview(){
    const [counts, setCounts] = useState<VehicleCount>(emptyCounts);
    const [lastEvent, setLastEvent] = useState<VehicleEvent | null>(null);

    useEffect(() => {
        const updateCounter = async () => {
            try {
                const [responseCount, responseLast] = await Promise.all([
                    fetch('/api/vehicles/count', {cache: 'no-store'}),
                    fetch('/api/vehicles?pageSize=1&startIndex=0', { cache: 'no-store' }),
                ])
                if (!responseCount.ok || !responseLast.ok) throw new Error('API nicht verfügbar')
            
                const [resultCount, resultLast] = await Promise.all([
                    responseCount.json(),
                    responseLast.json(),
                ]) 
                setCounts(resultCount);
                setLastEvent(resultLast[0] ?? null);
            } catch(error) {
                console.error("Fahrzeugevents konnten nicht geladen werden", error);
            }
        }

        updateCounter()
        const timer = window.setInterval(updateCounter, 3000);
        return () => window.clearInterval(timer);
    }, [])

    return (
        <aside className='rounded-md border-slate-600 border p-2'>
            <section>
                <header>
                    <h2 className='font-semibold text-center'>
                        Fahrzeugzählung
                    </h2>
                </header>
                <dl className='grid grid-cols-3 gap-px'>
                    <Stat label='Heute' value={counts.today} />
                    <Stat label='Woche' value={counts.week} />
                    <Stat label='Gesamt' value={counts.total} />
                </dl>
            </section>
            <hr className='my-auto border-slate-600' />
            <section>
                <header>
                    <h2 className='font-semibold text-center'>
                        Letztes Fahrzeug
                    </h2>
                </header>
                {lastEvent ? (
                    <div className=''>
                        {lastEvent.photo ? (
                            <img src={`/api/vehicles/${lastEvent.id}/image`} alt={`Fahrzeug ${lastEvent.id}: ${lastEvent.vehicle_class}`} />
                        ) : (
                            <p>Kein Foto vorhanden</p>
                        )}
                        <ul className='flex'>
                            <li className=''>
                                ID {lastEvent.id}
                            </li>
                            <li className='ml-auto'>
                                {new Date(lastEvent.detected_at).toLocaleString()}
                            </li>
                        </ul>
                        <ul>
                            <li className=''>
                                {lastEvent.vehicle_class}
                            </li>
                            <li className=''>
                                Konfidenz {Math.round(lastEvent.confidence * 100)}%
                            </li>
                        </ul>
                    </div>
                ) : (
                    <p>Noch keine Durchfahrt erkannt</p>
                )}
            </section>
        </aside>
    )
}

function Stat({ label, value } : StatProps) {
    return (
        <div className="px-2 py-4 text-center">
        <dt className="">{label}</dt>
        <dd className="mt-1 text-2xl font-bold">{value}</dd>
        </div>
    );
}

function EventList(){
    const [vehicleEvent, setVehicleEvent] = useState<VehicleEvent[] | null>(null)
    const [nextPage, setNextPage] = useState<number>(1)

    useEffect(() => {
        const updateVehiclteEvents = async () => {
            try {
                const response = await fetch(`/api/vehicles?pageSize=${pageSize}&startIndex=${pageSize * (nextPage - 1)}`, { cache: 'no-store' });
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const result = await response.json();

                setVehicleEvent(result);
            } catch(error) {
                console.error("Fahrzeugevents konnten nicht geladen werden", error);
            }
        } 

        updateVehiclteEvents();
        const timer = window.setInterval(updateVehiclteEvents, 3000);
        return () => window.clearInterval(timer);
    }, [nextPage])

    return(
        <div className='flex h-full min-h-0 flex-col'>
            {vehicleEvent !== null ? 
                <>
                    <div className='min-h-0 flex-1 overflow-auto'>
                        <table className='w-full border-slate-600'>
                            <thead className='sticky top-0 bg-white'>
                                <tr>
                                    <th>ID</th>
                                    <th>Fahrzeugklasse</th>
                                    <th>Konfidenz</th>
                                    <th>Erkennungszeitpunkt</th>
                                </tr>
                            </thead>
                            <tbody>
                                {
                                    vehicleEvent.map(event => 
                                        <tr key={event.id}>
                                            <td className='text-center'>{event.id}</td>
                                            <td className='text-center'>{event.vehicle_class}</td>
                                            <td className='text-center'>{Math.round(event.confidence * 100)} %</td>
                                            <td className='text-center'>{new Date(event.detected_at).toLocaleString()}</td>
                                        </tr>
                                    )
                                }
                            </tbody>
                        </table>
                    </div>
                    <div className='flex shrink-0 justify-center mt-auto'>
                        <button className='mx-2' onClick={() => setNextPage(nextPage - 1)} disabled={nextPage === 1}>⮂</button>
                        <p className='mx-2'>{nextPage}</p>
                        <button className='mx-2' onClick={() => setNextPage(nextPage + 1)}>⮀</button>
                    </div>
                </>
                : <p>Fahrzeugevents sind leer</p>
            }
        </div>
    )
}

export default function LiveView(){
    const [settings, setSettings] = useState<Settings | null>(null);
    const [configError, setConfigError] = useState<string | null>(null);
    const [online, setOnline] = useState(false);
    const [showTrigger, setShowTrigger] = useState(false);
    const [showRoi, setShowRoi] = useState(false);
    const [tracking_fps, setTrackingFPS] = useState<number | null>(null);
    const [showDebug, setShowDebug] = useState(false);

    useEffect(() => {
        const controller = new AbortController();
        const loadConfig = async () => {
            try {
                const response = await fetch('/api/settings', { signal: controller.signal });
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const result = await response.json();
                if (!controller.signal.aborted) {
                    setSettings(result);
                    setShowTrigger(result.trigger_active);
                    setShowRoi(result.roi_active);
                }
            } catch (error) {
                if (!controller.signal.aborted) {
                    console.error('Einstellungen konnten nicht geladen werden', error);
                    setConfigError('Einstellungen konnten nicht geladen werden');
                }
            }
        };
        loadConfig();
        return () => controller.abort();
    }, []);

    const activateShowTrigger = async () => {
        try {
            const response = await fetch('/api/settings/triggerline/show', {method: 'POST'});
            if(!response.ok) throw new Error(`HTTP ${response.status}`);
            const status = await response.json();
            setShowTrigger(status.enabled);
        } catch (error) {
            console.error('Trigger konnte nicht umgeschaltet werden', error)
        }
    };

    const activateShowRoi = async () => {
        try {
            const response = await fetch('/api/settings/roi/show', { method: 'POST' });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const status = await response.json();
            setShowRoi(status.enabled);
        } catch (error) {
            console.error('Roi konnte nicht umgeschaltet werden', error)
        }
    };

    const activateShowDebug = async () => {
        try {
            const response = await fetch('/api/settings/debug/show');
            const status = await response.json();
            setShowDebug(status.enabled);
        } catch (error) {
            console.error('Debug konnte nicht umgeschaltet werden', error)
        }
    };

    useEffect(() => {
        const updateStatus = async () => {
            try {
                const response = await fetch('/api/status', {cache: 'no-store'});
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const status = await response.json();
                setOnline(status.ready);
                setTrackingFPS(status.tracking_fps ?? null);
            } catch {
                setOnline(false);
            }
        }

        updateStatus();
    
        const timer = window.setInterval(updateStatus, 3000);
        return () => window.clearInterval(timer);
    }, []);

    return (
        <>
            <div className='flex h-full min-h-0 flex-col px-5'>
                <div className='flex w-full shrink-0 px-2 py-3 border-slate-600 border-x-2 border-b-2 rounded-b-lg'>
                    <div className='mx-1 my-auto'>
                        <p className='mx-2 text-sm'>{settings?.stream.source || '-'}</p>
                        <div className='flex'>
                            <p className='mx-2'>Stream FPS: {settings?.stream.fps || '-'} | Verarbeitungs FPS: {tracking_fps?.toFixed(1) || '-'}</p>
                            <p className='mx-2'>Auflösung: {settings?.stream.width || '-'}x{settings?.stream.height || '-'}</p>
                        </div>
                    </div>
                    <div className='flex mx-auto'>
                        <Button onClick={activateShowTrigger} disabled={!online}>
                            Zeige Trigger {showTrigger ? 'ausschalten' : 'einschalten'}
                        </Button>
                        <Button onClick={activateShowRoi} disabled={!online}>
                            Zeige Roi {showRoi ? 'ausschalten' : 'einschalten'}
                        </Button>
                        <Button onClick={activateShowDebug} disabled={!online}>
                            Zeige Debug {showDebug ? 'ausschalten' : 'einschalten'}
                        </Button>
                    </div>
                    <div className='ml-auto my-auto'>
                        <span className={`h-2.5 w-2.5 mr-2 inline-block rounded-full ${online ? 'bg-emerald-400' : 'bg-amber-400'}`} />
                        {online ? 'Live' : 'Warte aus Stream'}
                    </div>
                </div>
                <div className='flex h-[60%] min-h-0 shrink-0 py-3'>
                    <div className='min-h-0 min-w-80 flex-1 mr-2'>
                        {configError ? <p role="alert">{configError}</p> : settings ? (
                            <FrameCanvas
                                config={settings}
                                visibility={{ trigger: showTrigger, roi: showRoi }}
                                edit={false}
                            />) : <p>Video-Konfiguration wird geladen …</p>}
                    </div>
                    <div className='flex-initial py-3'>
                        <VehicleOverview />
                    </div>
                </div>
                <div className='min-h-0 flex-1 py-3'>
                    <EventList />
                </div>
            </div>
        </>
    )
}
