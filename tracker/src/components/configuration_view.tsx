import { useEffect, useState } from "react";

import ViewNav from "./Viewnav";
import Button from "./Button";
import FrameCanvas from "./Canvas";
import type { Settings, GenericModel, DetectionModel } from './types/video';

type ConfigurationOptions = "detection" | "video" | "recording" | "logging";

interface DetectionConfProps {
    onSaveModel: () => void;
    onSaveTracker: () => void;
    config: Settings;
    onChange: (config: Settings) => void;
    saving: boolean;
}

interface VideoConfProps {
    config: Settings;
    onChange: (config: Settings) => void;
    onSaveTrigger: () => void;
    onSaveRoi: () => void;
    onSaveStream: () => void;
    saving: boolean;
}

interface RecordingConfProps {
    config: Settings;
    onChange: (config: Settings) => void;
    onSaveRecording: () => void;
    saving: boolean;
}

function TopicHeader({ content }: { content : string }){
    return (
            <section className="flex">
                <h2 className="flex-none font-bold text-xl">{content}</h2>
                <hr className="flex-1 bg-slate-600 my-auto mx-3" />
            </section>
    )
}

function VideoConf({ config, onChange, onSaveTrigger, onSaveRoi, onSaveStream, saving }: VideoConfProps) {
    return (
        <div className="mb-5 flex flex-wrap items-start">
            <div className="min-w-0 flex-[1_1_32rem]">
                <TopicHeader content="Videostream ändern" />
                <section className="flex ml-5">
                    <label htmlFor="stream_source" className="flex-none m-2">Videoquelle einstellen</label>
                    <input
                        className="min-w-0 flex-1"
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
                <section className="flex ml-5 flex-col md:flex-row">
                    <p className="flex-none m-2">Video Auflösung einstellen</p>
                    <label htmlFor="stream_width" className="flex-none m-2">Breite</label>
                    <input
                        className="w-24"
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
                        className="w-24"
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
                <TopicHeader content="Trigger bearbeiten"/>
                <section className="flex ml-5">
                    <p className="flex-none m-2">Trigger wählen</p>
                    <select
                        value={config.trigger.mechanism}
                        disabled={saving}
                        onChange={event => {
                            const mechanism = Number(event.currentTarget.value);
                            if (mechanism !== 1 && mechanism !== 2) return;

                            onChange({
                                ...config,
                                trigger: { ...config.trigger, mechanism },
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
                        className="w-24"
                        type="number"
                        value={config.trigger.threshold}
                        min="1"
                        step="1"
                        id="threshold"
                        disabled={saving}
                        onChange={event => {
                            const threshold = event.currentTarget.valueAsNumber;
                            if (!Number.isInteger(threshold) || threshold < 1) return;

                            onChange({
                                ...config,
                                trigger: { ...config.trigger, threshold },
                            });
                        }}
                    />
                </section>
                <section className="flex justify-center">
                    <button onClick={onSaveTrigger} disabled={saving} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
                </section>
                <TopicHeader content="Roi bearbeiten"/>
                <section className="flex ml-5">
                    <p className="flex-none m-2">Roi speichern</p>
                    <button onClick={onSaveRoi} disabled={saving} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
                </section>
            </div>
            <div className="aspect-video min-w-0 flex-[1_1_32rem]">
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

function DetectionConf({config, onChange, onSaveModel, onSaveTracker, saving}: DetectionConfProps) {
    const [models, setModels] = useState<DetectionModel[] | null>(null)
    const [trackers, setTracker] = useState<GenericModel[] | null>(null)

    useEffect(() => {
        const getModels = async () => {
            try {
                const response = await fetch('/api/settings/model');
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const result = await response.json();
                setModels(result);
            }
            catch(error) {
                console.error('Erkennungs Models konnten nicht geladen werden');
            }
        }
        const getTracker = async () => {
            try {
                const response = await fetch('/api/settings/tracker');
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const result = await response.json();
                setTracker(result);
            }
            catch(error) {
                console.error('Tracking Models konnten nicht geladen werden');
            }
        }
        getModels()
        getTracker()
    }, []);

    const currentModel = models?.find(
        model => model.id === config.current_model.id
    )
    const currentTracker = trackers?.find(
        tracker => tracker.id === config.current_tracker.id
    )

    return (
        <div className="mb-5">
            <TopicHeader content="Erkennungsmodel einstellen" />
            <section className="flex ml-5">
                <p className="flex-none m-2">Model wählen</p>
                <select
                    value={currentModel ? String(currentModel.id) : ""}
                    disabled={saving || !models?.length}
                    onChange={event => {
                        const model = models?.find(
                            item => String(item.id) === event.currentTarget.value
                        );
                        if (!model) return;

                        onChange({
                            ...config,
                            current_model: model,
                        });
                    }}
                >
                    {!currentModel && (
                        <option value="" disabled>
                            {!models?.length
                                ? "Keine Modelle verfügbar"
                                : "Aktuelles Modell nicht verfügbar"}
                        </option>
                    )}

                    {models?.map(model => (
                        <option key={model.id} value={String(model.id)}>
                            {model.name}
                        </option>
                    ))}
                </select>
            </section>
            <section className="flex ml-5">
                <p className="flex-none m-2">Erkennungsmodel speichern</p>
                <button onClick={onSaveModel} disabled={saving || !currentModel} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
            </section>
            <TopicHeader content="Trackingmodel einstellen" />
            <section className="flex ml-5">
                <p className="flex-none m-2">Tracker wählen</p>
                <select
                    value={currentTracker ? String(currentTracker.id) : ""}
                    disabled={saving || !trackers?.length}
                    onChange={event => {
                        const tracker = trackers?.find(
                            item => String(item.id) === event.currentTarget.value
                        );
                        if (!tracker) return;

                        onChange({
                            ...config,
                            current_tracker: tracker
                        })
                    }}
                >
                    {!currentTracker && (
                        <option value="" disabled>
                            {!trackers?.length
                                ? "Keine Tracker verfügbar"
                                : "Aktuelle Tracker nicht verfügbar"}
                        </option>
                    )}

                    {trackers?.map(tracker => (
                        <option key={tracker.id} value={String(tracker.id)}>
                            {tracker.name}
                        </option>
                    ))}
                </select>
            </section>
            <section className="flex ml-5">
                <p className="flex-none m-2">Trackingsmodel speichern</p>
                <button onClick={onSaveTracker} disabled={saving || !currentTracker} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
            </section>
        </div>
    )
}

function RecordingConf({ config, onChange, onSaveRecording, saving }: RecordingConfProps) {
    return (
        <div className="mb-5">
            <TopicHeader content="Aufnahme Einstellungen" />
            <section className="flex ml-5">
                <label htmlFor="recording_state"> Aufnahmestatus</label>
                <input 
                    type="checkbox"
                    id="recording_state"
                    checked={config.recording}
                    onChange={event => {
                        onChange({
                            ...config,
                            recording: Boolean(event.currentTarget.checked)
                        })
                    }}
                />
            </section>
            <section className="flex ml-5">
                <p className="flex-none m-2">Aufnahme Einstellungen speichern</p>
                <button onClick={onSaveRecording} disabled={saving} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">speichern</button>
            </section>
        </div>
    )
}

export default function ConfigurationView() {
    const [option, setOption] = useState<ConfigurationOptions>("detection");
    const [settings, setSettings] = useState<Settings | null>(null);
    const [loadError, setLoadError] = useState<string | null>(null);
    const [saveMessage, setSaveMessage] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);

    useEffect(() => {
        const controller = new AbortController();
        const getSettings = async () => {
            try {
                const response = await fetch('/api/settings', { signal: controller.signal });
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                const result = await response.json();
                if (!controller.signal.aborted) {
                    setSettings(result);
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

    const saveRecordingState = async () => {
        setSaving(true);
        setSaveMessage(null);
        try {
            const response = await fetch('/api/settings/recording', { method: 'POST' });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            setSaveMessage('Aufnahmestatus gespeichert.');
        } catch (error) {
            console.error('Aufnahmestatus konnte nicht umgeschaltet werden', error)
            setSaveMessage('Speichern fehlgeschlagen. Bitte erneut versuchen.');
        }
        finally {
            setSaving(false);
        }
    };

    const saveModel = async () => {
        if (!settings || saving) return;
        setSaving(true);
        setSaveMessage(null);
        try {
            const response = await fetch(
                `/api/settings/model/current/${settings.current_model.id}`,
                { method: 'POST' },
            );
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            setSaveMessage('Erkennungsmodell gespeichert.');
        } catch (error) {
            console.error('Erkennungsmodell konnte nicht gespeichert werden', error);
            setSaveMessage('Speichern fehlgeschlagen. Bitte erneut versuchen.');
        } finally {
            setSaving(false);
        }
    };

    const saveTracker = async () => {
        if (!settings || saving) return;
        setSaving(true)
        setSaveMessage(null);
        try{
            const response = await fetch(
                `/api/settings/tracker/current/${settings.current_tracker.id}`,
                { method: 'POST' },
            );
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            setSaveMessage('Trackingmodell gespeichert.');
        } catch (error) {
            console.error('Trackingmodell konnte nicht gespeichert werden', error);
            setSaveMessage('Speichern fehlgeschlagen. Bitte erneut versuchen.');
        } finally {
            setSaving(false);
        }
    };

    const saveConfig = async (target: "trigger" | "roi" | "stream") => {
        if (!settings || saving) return;
        const { trigger, roi, stream } = settings;
        if (target === "roi" && (
            roi.roi_right_down_x <= roi.roi_left_up_x ||
            roi.roi_right_down_y <= roi.roi_left_up_y
        )) {
            setSaveMessage('Die rechte untere ROI-Ecke muss rechts unterhalb der linken oberen Ecke liegen.');
            return;
        }
        const body = target === "trigger" ? {
            id: trigger.id,
            line_start_x: trigger.line_start_x,
            line_start_y: trigger.line_start_y,
            line_end_x: trigger.line_end_x,
            line_end_y: trigger.line_end_y,
            threshold: trigger.threshold,
            mechanism: trigger.mechanism,
        } : target === "roi" ? {
            id: roi.id,
            roi_left_up_x: roi.roi_left_up_x,
            roi_left_up_y: roi.roi_left_up_y,
            roi_right_down_x: roi.roi_right_down_x,
            roi_right_down_y: roi.roi_right_down_y,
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
                target === "trigger" ? '/api/settings/triggerline' : target === "roi" ? '/api/settings/roi' : '/api/settings/stream',
                {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(body),
                },
            );
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            setSaveMessage(target === "trigger" ? 'Triggerlinie gespeichert.' : target === "roi" ? 'ROI gespeichert.' : 'Stream gespeichert.');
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
                {option === "detection" && (
                    loadError ? <p role="alert">{loadError}</p> : settings ? (
                        <>
                            <DetectionConf 
                                onSaveModel={saveModel}
                                onSaveTracker={saveTracker}
                                config={settings}
                                onChange={setSettings}
                                saving={saving}
                            />
                            {saveMessage && <p role="status">{saveMessage}</p>}
                        </>
                    ) : <p>Einstellungen werden geladen …</p>

                )}
                {option === "recording" && (
                    loadError ? <p role="alert">{loadError}</p> : settings ? (
                        <>
                            <RecordingConf
                                config={settings}
                                onChange={setSettings}
                                onSaveRecording={saveRecordingState}
                                saving={saving}
                            />
                            {saveMessage && <p role="status">{saveMessage}</p>}
                        </>
                    ) : <p>Einstellungen werden geladen …</p>
                )}
                {option === "logging" && <p>logging</p>}
                {option === "video" && (
                    loadError ? <p role="alert">{loadError}</p> : settings ? (
                        <>
                            <VideoConf
                                config={settings}
                                onChange={setSettings}
                                onSaveTrigger={() => saveConfig("trigger")}
                                onSaveRoi={() => saveConfig("roi")}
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
