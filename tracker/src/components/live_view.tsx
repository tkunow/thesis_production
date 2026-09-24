import { useState, useEffect } from 'react';

import FrameCanvas from './Canvas';
import Button from './Button';
import type { LineConfig, RoiConfig, VideoConfig } from './types/video';
import Overview from './Overview';

export default function LiveView(){
    const [videoConfig, setVideoConfig] = useState<VideoConfig | null>(null);
    const [configError, setConfigError] = useState<string | null>(null);

    useEffect(() => {
        const controller = new AbortController();
        const loadConfig = async () => {
            try {
                const [lineResponse, roiResponse] = await Promise.all([
                    fetch('/api/settings/triggerline', { signal: controller.signal }),
                    fetch('/api/settings/roi', { signal: controller.signal }),
                ]);
                if (!lineResponse.ok) throw new Error(`HTTP ${lineResponse.status}`);
                if (!roiResponse.ok) throw new Error(`HTTP ${roiResponse.status}`);
                const [line, roiRect]: [LineConfig, RoiConfig] = await Promise.all([
                    lineResponse.json(),
                    roiResponse.json(),
                ]);
                if (!controller.signal.aborted) setVideoConfig({ line, roiRect });
            } catch (error) {
                if (!controller.signal.aborted) {
                    console.error('Video-Konfiguration konnte nicht geladen werden', error);
                    setConfigError('Linie und ROI konnten nicht geladen werden.');
                }
            }
        };
        loadConfig();
        return () => controller.abort();
    }, []);

    const [online, setOnline] = useState(false);
    const [showTrigger, setShowTrigger] = useState(false);
    const [showRoi, setShowRoi] = useState(false);
    const [showDebug, setShowDebug] = useState(false);
    const [calibrationEnabled, setCalibrationEnabled] = useState(false);
    const [recordingEnabled, setRecordingEnabled] = useState(false);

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
                const status = await response.json();
                setOnline(status.ready);
                setCalibrationEnabled(status.calibration_enabled);
                setRecordingEnabled(status.recording_enabled);
                setShowTrigger(status.show_trigger);
                setShowRoi(status.show_roi);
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
            <div className='bg-slate-700 flex w-full text-white px-2 py-3'>
                <div className='flex mx-1 my-auto'>
                    <p className='mx-2'>FPS: 10</p>
                    <p className='mx-2'>Auflösung (640x320)</p>
                </div>
                <div className='flex mx-auto'>
                    <Button onClick={activateShowTrigger} disabled={!online}>
                        Zeige Trigger {showTrigger ? 'ausschalten' : 'einschalten'}
                    </Button>
                    <Button onClick={activateShowRoi} disabled={!online}>
                        Zeige Roi {showTrigger ? 'ausschalten' : 'einschalten'}
                    </Button>
                    <Button onClick={activateShowDebug} disabled={!online}>
                        Zeige Debug {showTrigger ? 'ausschalten' : 'einschalten'}
                    </Button>
                </div>
                <div className='ml-auto my-auto'>
                    <span className={`h-2.5 w-2.5 mr-2 inline-block rounded-full ${online ? 'bg-emerald-400' : 'bg-amber-400'}`} />
                    {online ? 'Live' : 'Warte aus Stream'}
                </div>
            </div>
            <div>
                {configError ? <p role="alert">{configError}</p> : videoConfig ? (
                    <FrameCanvas
                        config={videoConfig}
                        visibility={{ trigger: showTrigger, roi: showRoi }}
                        edit={false}
                    />) : <p>Video-Konfiguration wird geladen …</p>}
            </div>
            <div>
                <Overview />
            </div>
        </>
    )
}