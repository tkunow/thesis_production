export type ViewOption = "view" | "configuration" | "safety";

export default function Sidebar({onViewChange}: {onViewChange: (view: ViewOption) => void}) {
    return (
        <aside className="absolute left-0 top-0 h-full bg-slate-800 text-white">
        <ul>
            <SideElement icon="/assets/camera.png" text="Live View" onclick={() => onViewChange("view")}></SideElement>
            <SideElement icon="/assets/settings.png" text="Konfiguration" onclick={() => onViewChange("configuration")}></SideElement>
            <SideElement icon="/assets/save.png" text="Sicherheit" onclick={() => onViewChange("safety")}></SideElement>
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
        <li onClick={onclick} className="hover:bg-slate-600">
            <img src={icon} alt={text}/>
            <p>{text}</p>
        </li>
    )
}