import { useEffect, useState } from "react";

import ViewNav from "./Viewnav";
import Button from "./Button";
import FrameCanvas from "./Canvas";
import type { LineConfig, RoiConfig, VideoConfig } from "./types/video";

type ConfigurationOptions = "detection" | "video" | "recording" | "logging";

interface VideoConfProps {
    config: VideoConfig;
    onChange: (config: VideoConfig) => void;
    onSaveLine: () => void;
    onSaveRoi: () => void;
    onSaveThreshold: (threshold: number) => Promise<void>;
    saving: boolean;
}

function VideoConf({ config, onChange, onSaveLine, onSaveRoi, onSaveThreshold, saving }: VideoConfProps) {
    const [threshold, setThreshold] = useState(String(config.line.threshold));
    const thresholdValue = Number(threshold);
    const thresholdValid = Number.isSafeInteger(thresholdValue) && thresholdValue >= 1;

    useEffect(() => {
        setThreshold(String(config.line.threshold));
    }, [config.line.threshold]);

    return (
        <div className="mb-5 flex">
            <div className="flex-auto">
                <section className="flex">
                    <h2 className="flex-none font-bold text-xl">Trigger bearbeiten</h2>
                    <hr className="flex-1 bg-slate-600 my-auto mx-3"></hr>
                </section>
                <section className="flex ml-5">
                    <p className="flex-none m-2">Trigger speichern</p>
                    <button onClick={onSaveLine} disabled={saving} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
                </section>
                <section className="flex ml-5">
                    <label htmlFor="threshold" className="flex-none m-2">Trigger threshold speichern</label>
                    <input type="number" onChange={(event) => setThreshold(event.currentTarget.value)} value={threshold} min="1" step="1" id="threshold" disabled={saving} aria-invalid={!thresholdValid}></input>
                    <button onClick={() => onSaveThreshold(thresholdValue)} disabled={saving || !thresholdValid} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
                </section>
                <section className="flex">
                    <h2 className="flex-none font-bold text-xl">Roi bearbeiten</h2>
                    <hr className="flex-1 bg-slate-600 my-auto mx-3"></hr>
                </section>
                <section className="flex ml-5">
                    <p className="flex-none m-2">Roi speichern</p>
                    <button onClick={onSaveRoi} disabled={saving} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
                </section>
            </div>
            <div className="flex-1">
                <FrameCanvas
                    config={config}
                    visibility={{ trigger: true, roi: true }}
                    edit={true}
                    onChange={onChange}
                />
            </div>
        </div>
    );
}

export default function ConfigurationView() {
    const [option, setOption] = useState<ConfigurationOptions>("detection");
    const [videoConfig, setVideoConfig] = useState<VideoConfig | null>(null);
    const [loadError, setLoadError] = useState<string | null>(null);
    const [saveMessage, setSaveMessage] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);

    useEffect(() => {
        const controller = new AbortController();
        const getSettings = async () => {
            try {
                const response = await fetch('/api/settings', { signal: controller.signal });
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const result: { trigger: LineConfig; roi: RoiConfig } = await response.json();
                if (!controller.signal.aborted) {
                    setVideoConfig({ line: result.trigger, roiRect: result.roi });
                }
            } catch (error) {
                if (!controller.signal.aborted) {
                    console.error('Einstellungen konnten nicht geladen werden', error);
                    setLoadError('Einstellungen konnten nicht geladen werden.');
                }
            }
        };
        getSettings();
        return () => controller.abort();
    }, []);

    const saveThreshold = async (threshold: number) => {
        if (saving || !Number.isSafeInteger(threshold) || threshold < 1) return;
        setSaving(true);
        setSaveMessage(null);
        try {
            const response = await fetch('/api/settings/triggerline/threshold', {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ threshold }),
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const result: { threshold: number } = await response.json();
            setVideoConfig((current) => current ? {
                ...current,
                line: { ...current.line, threshold: result.threshold },
            } : current);
            setSaveMessage('Trigger-Threshold gespeichert.');
        } catch (error) {
            console.error('Threshold konnte nicht gespeichert werden', error);
            setSaveMessage('Speichern fehlgeschlagen. Bitte erneut versuchen.');
        } finally {
            setSaving(false);
        }
    };

    const saveConfig = async (target: "line" | "roiRect") => {
        if (!videoConfig || saving) return;
        const { line, roiRect } = videoConfig;
        if (target === "roiRect" && (
            roiRect.roi_right_down_x <= roiRect.roi_left_up_x ||
            roiRect.roi_right_down_y <= roiRect.roi_left_up_y
        )) {
            setSaveMessage('Die rechte untere ROI-Ecke muss rechts unterhalb der linken oberen Ecke liegen.');
            return;
        }
        const body = target === "line" ? {
            line_start_x: line.line_start_x,
            line_start_y: line.line_start_y,
            line_end_x: line.line_end_x,
            line_end_y: line.line_end_y,
        } : {
            roi_left_up_x: roiRect.roi_left_up_x,
            roi_left_up_y: roiRect.roi_left_up_y,
            roi_right_down_x: roiRect.roi_right_down_x,
            roi_right_down_y: roiRect.roi_right_down_y,
        };
        setSaving(true);
        setSaveMessage(null);
        try {
            const response = await fetch(
                target === "line" ? '/api/settings/triggerline' : '/api/settings/roi',
                {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(body),
                },
            );
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            setSaveMessage(target === "line" ? 'Triggerlinie gespeichert.' : 'ROI gespeichert.');
        } catch (error) {
            console.error('Einstellungen konnten nicht gespeichert werden', error);
            setSaveMessage('Speichern fehlgeschlagen. Bitte erneut versuchen.');
        } finally {
            setSaving(false);
        }
    };

    return (
        <>
            <ViewNav elements={[
                { id: "detection", content: <Button onClick={() => setOption("detection")}>Erkennung und Tracking</Button> },
                { id: "video", content: <Button onClick={() => setOption("video")}>Video</Button> },
                { id: "recording", content: <Button onClick={() => setOption("recording")}>Aufnahme</Button> },
                { id: "logging", content: <Button onClick={() => setOption("logging")}>Logging</Button> },
            ]} />
            <div className="m-3">
                {option === "detection" && <p>Erkennung/ Tracking</p>}
                {option === "recording" && <p>recording</p>}
                {option === "logging" && <p>logging</p>}
                {option === "video" && (
                    loadError ? <p role="alert">{loadError}</p> : videoConfig ? (
                        <>
                            <VideoConf
                                config={videoConfig}
                                onChange={setVideoConfig}
                                onSaveLine={() => saveConfig("line")}
                                onSaveRoi={() => saveConfig("roiRect")}
                                onSaveThreshold={saveThreshold}
                                saving={saving}
                            />
                            {saveMessage && <p role="status">{saveMessage}</p>}
                        </>
                    ) : <p>Einstellungen werden geladen …</p>
                )}
            </div>
        </>
    );
}
