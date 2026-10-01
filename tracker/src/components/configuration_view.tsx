import { useEffect, useState } from "react";

import ViewNav from "./Viewnav";
import Button from "./Button";
import FrameCanvas from "./Canvas";
import type { LineConfig, RoiConfig, StreamConfig, VideoConfig } from "./types/video";

type ConfigurationOptions = "detection" | "video" | "recording" | "logging";

interface VideoConfProps {
    config: VideoConfig;
    onChange: (config: VideoConfig) => void;
    onSaveTrigger: () => void;
    onSaveRoi: () => void;
    onSaveStream: () => void;
    saving: boolean;
}

function VideoConf({ config, onChange, onSaveTrigger, onSaveRoi, onSaveStream, saving }: VideoConfProps) {
    return (
        <div className="mb-5 flex">
            <div className="flex-auto">
                <section className="flex">
                    <h2 className="flex-none font-bold text-xl">Videostream ändern</h2>
                    <hr className="flex-1 bg-slate-600 my-auto mx-3"></hr>
                </section>
                <section className="flex ml-5">
                    <label htmlFor="stream_source" className="flex-none m-2">Videoquelle einstellen</label>
                    <input
                        type="text"
                        value={config.stream.source}
                        id="stream_source"
                        disabled={saving}
                        onChange={event => {
                            const source = event.currentTarget.value;
                            onChange({
                                ...config,
                                stream: { ...config.stream, source },
                            });
                        }}
                    />
                </section>
                <section className="flex ml-5">
                    <label htmlFor="fps" className="flex-none m-2">Video FPS einstellen</label>
                    <input
                        type="number"
                        value={config.stream.fps ?? ""}
                        min="1"
                        step="1"
                        id="fps"
                        disabled={saving}
                        onChange={event => {
                            const fps = event.currentTarget.valueAsNumber;
                            if (!Number.isInteger(fps) || fps < 1) return;

                            onChange({
                                ...config,
                                stream: { ...config.stream, fps },
                            });
                        }}
                    />
                </section>
                <section className="flex ml-5">
                    <p className="flex-none m-2">Video Auflösung einstellen</p>
                    <label htmlFor="stream_width" className="flex-none m-2">Breite</label>
                    <input
                        type="number"
                        value={config.stream.width}
                        min="1"
                        step="1"
                        id="stream_width"
                        disabled={saving}
                        onChange={event => {
                            const width = event.currentTarget.valueAsNumber;
                            if (!Number.isInteger(width) || width < 1) return;

                            onChange({
                                ...config,
                                stream: { ...config.stream, width },
                            });
                        }}
                    />
                    <label htmlFor="stream_height" className="flex-none m-2">Höhe</label>
                    <input
                        type="number"
                        value={config.stream.height}
                        min="1"
                        step="1"
                        id="stream_height"
                        disabled={saving}
                        onChange={event => {
                            const height = event.currentTarget.valueAsNumber;
                            if (!Number.isInteger(height) || height < 1) return;

                            onChange({
                                ...config,
                                stream: { ...config.stream, height },
                            });
                        }}
                    />
                </section>
                <section className="flex justify-center">
                    <button onClick={onSaveStream} disabled={saving} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
                </section>
                <section className="flex">
                    <h2 className="flex-none font-bold text-xl">Trigger bearbeiten</h2>
                    <hr className="flex-1 bg-slate-600 my-auto mx-3"></hr>
                </section>
                <section className="flex ml-5">
                    <p className="flex-none m-2">Trigger wählen</p>
                    <select
                        value={config.line.mechanism}
                        disabled={saving}
                        onChange={event => {
                            const mechanism = Number(event.currentTarget.value);
                            if (mechanism !== 1 && mechanism !== 2) return;

                            onChange({
                                ...config,
                                line: { ...config.line, mechanism },
                            });
                        }}
                    >
                        <option value="1">Orientierung</option>
                        <option value="2">Bereich</option>
                    </select>
                </section>
                <section className="flex ml-5">
                    <label htmlFor="threshold" className="flex-none m-2">Trigger threshold speichern</label>
                    <input
                        type="number"
                        value={config.line.threshold}
                        min="1"
                        step="1"
                        id="threshold"
                        disabled={saving}
                        onChange={event => {
                            const threshold = event.currentTarget.valueAsNumber;
                            if (!Number.isInteger(threshold) || threshold < 1) return;

                            onChange({
                                ...config,
                                line: { ...config.line, threshold },
                            });
                        }}
                    />
                </section>
                <section className="flex justify-center">
                    <button onClick={onSaveTrigger} disabled={saving} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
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
                const result: { trigger: LineConfig; roi: RoiConfig; stream: StreamConfig } = await response.json();
                if (!controller.signal.aborted) {
                    setVideoConfig({ line: result.trigger, roiRect: result.roi, stream: result.stream });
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

    const saveConfig = async (target: "line" | "roiRect" | "stream") => {
        if (!videoConfig || saving) return;
        const { line, roiRect, stream } = videoConfig;
        if (target === "roiRect" && (
            roiRect.roi_right_down_x <= roiRect.roi_left_up_x ||
            roiRect.roi_right_down_y <= roiRect.roi_left_up_y
        )) {
            setSaveMessage('Die rechte untere ROI-Ecke muss rechts unterhalb der linken oberen Ecke liegen.');
            return;
        }
        const body = target === "line" ? {
            id: line.id,
            line_start_x: line.line_start_x,
            line_start_y: line.line_start_y,
            line_end_x: line.line_end_x,
            line_end_y: line.line_end_y,
            threshold: line.threshold,
            mechanism: line.mechanism,
        } : target === "roiRect" ? {
            id: roiRect.id,
            roi_left_up_x: roiRect.roi_left_up_x,
            roi_left_up_y: roiRect.roi_left_up_y,
            roi_right_down_x: roiRect.roi_right_down_x,
            roi_right_down_y: roiRect.roi_right_down_y,
        } : {
            id: stream.id,
            source: stream.source,
            fps: stream.fps,
            width: stream.width,
            height: stream.height,
        };
        setSaving(true);
        setSaveMessage(null);
        try {
            const response = await fetch(
                target === "line" ? '/api/settings/triggerline' : target === "roiRect" ? '/api/settings/roi' : '/api/settings/stream',
                {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(body),
                },
            );
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            setSaveMessage(target === "line" ? 'Triggerlinie gespeichert.' : target === "roiRect" ? 'ROI gespeichert.' : 'Stream gespeichert.');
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
                                onSaveTrigger={() => saveConfig("line")}
                                onSaveRoi={() => saveConfig("roiRect")}
                                onSaveStream={() => saveConfig("stream")}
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
