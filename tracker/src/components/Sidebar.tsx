import cameraIcon from '../assets/camera.png';
import settingsIcon from '../assets/settings.png';
import saveIcon from '../assets/save.png';

export type ViewOption = "view" | "configuration" | "safety";

export default function Sidebar({onViewChange}: {onViewChange: (view: ViewOption) => void}) {
    return (
        <aside className="absolute left-0 top-0 h-full bg-slate-800 text-white">
        <ul>
            <SideElement icon={cameraIcon} text="Live View" onclick={() => onViewChange("view")}></SideElement>
            <SideElement icon={settingsIcon} text="Konfiguration" onclick={() => onViewChange("configuration")}></SideElement>
            <SideElement icon={saveIcon} text="Sicherheit" onclick={() => onViewChange("safety")}></SideElement>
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
        <li onClick={onclick} className="hover:bg-slate-600 gap-2 p-4 cursor-pointer">
            <img src={icon} alt={text} className="m-auto"/>
            <p className="text-center">{text}</p>
        </li>
    )
}