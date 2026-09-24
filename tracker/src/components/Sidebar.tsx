import cameraIcon from '../assets/camera.png';
import settingsIcon from '../assets/settings.png';
import saveIcon from '../assets/save.png';

export type ViewOption = "live" | "configuration" | "safety";
interface SidebarProps {
    view: ViewOption;
    onViewChange: (view: ViewOption) => void;
}


export default function Sidebar({view, onViewChange}: SidebarProps) {
    return (
        <aside className="bg-slate-800 text-white h-full">
        <ul>
            <SideElement icon={cameraIcon} text="Live View" onclick={() => onViewChange("live")} active={view === "live"}></SideElement>
            <SideElement icon={settingsIcon} text="Konfiguration" onclick={() => onViewChange("configuration")} active={view === "configuration"}></SideElement>
            <SideElement icon={saveIcon} text="Sicherheit" onclick={() => onViewChange("safety")} active={view === "safety"}></SideElement>
        </ul>
        </aside>
    )
}

interface SideElemetProps {
    icon: string;
    text: string;
    onclick: () => void;
    active?: boolean;
}

function SideElement({icon, text, onclick, active = false}: SideElemetProps){
    return (
        <li onClick={onclick} className={`gap-2 p-4 cursor-pointer ${active ? "bg-cyan-600" : "bg-slate-800 hover:bg-slate-700"}`}>
            <img src={icon} alt={text} className="m-auto"/>
            <p className="text-center">{text}</p>
        </li>
    )
}