import { useState, useEffect } from 'react';

import ViewElement from './Viewelement';
import FrameCanvas from './Canvas';
import Button from './Button';
import type { LineConfig, RoiConfig, VideoConfig } from './types/video';

interface StreamInfoBoxProps {
    name: string;
    value: string | number | boolean;
}

function StreamInfoBox({name, value} : StreamInfoBoxProps) {
    return (
        <p>
            {name}: {value}
        </p>
    )
}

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
        <ViewElement barElement={
            <>
                <li className='flex items-center gap-2 mb-5'>
                    <span className={`h-2.5 w-2.5 rounded-full ${online ? 'bg-emerald-400' : 'bg-amber-400'}`} />
                    {online ? 'Live' : 'Warte aus Stream'}
                </li>
                <li className='mb-5'>
                    <h2>Stream Information</h2>
                    <StreamInfoBox name='Auflösung' value='(640x320)'></StreamInfoBox>
                    <StreamInfoBox name='FPS' value={10}></StreamInfoBox>
                    <StreamInfoBox name='Kalibrierung' value={calibrationEnabled ? "aktiviert" : "deaktiviert"}></StreamInfoBox>
                    <StreamInfoBox name='Aufnahme' value={recordingEnabled ? "aktiviert" : "deaktiviert"}></StreamInfoBox>
                </li>
                <li className='mb-5'>
                    <Button onClick={activateShowTrigger} disabled={!online}>
                        Zeige Trigger {showTrigger ? 'ausschalten' : 'einschalten'}
                    </Button>
                </li>
                <li className='mb-5'>
                    <Button onClick={activateShowRoi} disabled={!online}>
                        Zeige Roi {showRoi ? 'ausschalten' : 'einschalten'}
                    </Button>
                </li>
                <li className='mb-5'>
                    <Button onClick={activateShowDebug} disabled={!online}>
                        Zeige Debug {showDebug ? 'ausschalten' : 'einschalten'}
                    </Button>
                </li>
            </>
        }
        viewElement={configError ? <p role="alert">{configError}</p> : videoConfig ? (
            <FrameCanvas
                config={videoConfig}
                visibility={{ trigger: showTrigger, roi: showRoi }}
                edit={false}
            />
        ) : <p>Video-Konfiguration wird geladen …</p>}></ViewElement>
    )
}