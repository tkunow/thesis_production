import { useEffect, useState } from "react"

import ViewElement from "./Viewelement"
import ViewNav from "./Viewnav";
import Button from "./Button"
import Logger from "./Logger";

type SavetyViewOptions = "maintenance" | "savety";
type MainenanceOptions = "restart" | "backup" | "protocol"

function MaintenanceView(){
    const [option, setOption] = useState<MainenanceOptions>("restart")

    return (
        // Neustart
        // Sicherung, Wiederherstellung
        // Protokoll
        <>
            <ViewNav elements={[
                {id:"restart", content:(<Button onClick={() => setOption("restart")}>Neustart</Button>)},
                {id:"backup", content:(<Button onClick={() => setOption("backup")}>Sicherung und Wiederherstellen</Button>)},
                {id:"protocol", content:(<Button onClick={() => setOption("protocol")}>Protokoll</Button>)}
            ]} />
            <div className="m-3">
                {handleNavChange(option)}
            </div>
        </>
    )
}

function RestartView(){
    const restartService = async () => {
        try{
            const response = await fetch('api/restart', {cache: 'no-store'});
            const status = await response.json(); console.log('no backend for "api/restart"')
        } catch(error){
            console.error("restart no successfull", error)
        }

    }

    return (
        <>
            <section className="flex">
                <h2 className="flex-none font-bold text-xl">Neustart</h2>
                <hr className="flex-1 bg-slate-600 my-auto mx-3"></hr>
            </section>
            <section className="flex ml-5">
                <p className="flex-none m-2">Gerät Neustarten</p>
                <button onClick={restartService} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">Neustart</button>
            </section>
        </>
    )
}

interface BackupItem {
    id: number;
    date: string;
    path: string;
}
interface BackupListProp {
    items: BackupItem[];
}

function BackupView(){
    const [backupList, setBackupList] = useState<BackupListProp>({items: []});
    const [selectedBackup, setSelectedBackup] = useState<BackupItem | null>(null);



    const doBackup = async () => {
        try {
            const response = await fetch("api/settings/backup", {method: 'POST'});
            const status = await response.json();
            console.log(status);
        } catch(error) {
            console.error("Backup konnte nicht erstellt werden", error);
        }
    }

    const insertBackup = async (backup_id: number) => {
        try {
            const response = await fetch(`api/settings/backup/${backup_id}`, {method: 'POST'});
            const status = await response.json();
            console.log(status)
        } catch(error) {
            console.error("Backup konnte nicht eingespiel werden", error)
        }
    }
    const doReset = async () => {
        try {
            const response = await fetch("api/settings/reset", {method: 'POST'});
            const status = await response.json();
            console.log(status);
        } catch(error) {
            console.error("Backup konnte nicht erstellt werden", error);
        }
    }

    useEffect(() => {
        const loadBackups = async () => {
            try {
                const response = await fetch("api/settings/backup");
                if (!response.ok)
                    throw new Error(`HTTP ${response.status}`);

                const items: BackupListProp = await response.json();
                setBackupList(items)
            } catch(error) {
                console.error("Backups konnten nicht geladen werden", error);
            }
        }

        loadBackups();
    }, []);

    return (
        <>
            <div className="mb-5">
                <section className="flex">
                    <h2 className="flex-none font-bold text-xl">Backup</h2>
                    <hr className="flex-1 bg-slate-600 my-auto mx-3"></hr>
                </section>
                <section className="flex ml-5">
                    <p className="flex-none m-2">Backup erstellen</p>
                    <button onClick={doBackup} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">Backup</button>
                </section>
                <section className="flex ml-5">
                    <p className="flex-none m-2">Backup einspielen</p>
                    <button 
                        onClick={() => {console.log("nicht fertig")}} 
                        className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100"
                        disabled={selectedBackup === null}
                    >
                        {selectedBackup === null ? "Backup auswählen" : selectedBackup.date}
                    </button>
                    <select value={selectedBackup ? String(selectedBackup.id) : ""}
                            disabled={backupList.items.length === 0}
                            onChange={event => {
                                const backup = backupList.items.find(item => String(item.id) === event.target.value);
                                setSelectedBackup(backup ?? null);
                                }}>
                        <option value="">
                            {backupList.items.length === 0 ? "Keine Backups verfügbar" : "Backup auswählen"}
                        </option>
                        {backupList.items.map(backup => (
                            <option key={backup.id} value={String(backup.id)}>{backup.date}</option>
                        ))}
                    </select>
                </section>
            </div>
            <div className="mb-5">
                <section className="flex">
                    <h2 className="flex-none font-bold text-xl">Reset</h2>
                    <hr className="flex-1 bg-slate-600 my-auto mx-3"></hr>
                </section>
                <section className="flex ml-5">
                    <p className="flex-none m-2">Anwendung zurücksetzen</p>
                    <button onClick={doReset} className="flex-none m-2 rounded-md border-slate-600 border px-2 hover:bg-slate-100">Reset</button>
                </section>
            </div>
        </>
    )
}

function ProtocolView(){
    return (
        <Logger />
    )
}

function SaveView(){
    return (
        <p>Sicherheit</p>
    )
}

export default function SavetyView() {
    const [option, setOption] = useState<SavetyViewOptions>("maintenance")

    return (
        <ViewElement barElement={
            <>
                <li className="mb-5">
                    <Button onClick={() => setOption("maintenance")}>Wartung</Button>
                </li>
                <li className="mb-5">
                    <Button onClick={() => setOption("savety")}>Sicherheit</Button>
                </li>
            </>
        }
        viewElement={
            <div className="text-black">
                {handleViewChange(option)}
            </div>
            } />
    )
}

function handleViewChange(view: SavetyViewOptions){
    if (view == "maintenance")
        return <MaintenanceView />
    else if (view == "savety")
        return <SaveView />
}
function handleNavChange(nav: MainenanceOptions){
    if (nav == "restart")
        return <RestartView />
    else if (nav == "backup")
        return <BackupView />
    else if (nav == "protocol")
        return <ProtocolView />
}