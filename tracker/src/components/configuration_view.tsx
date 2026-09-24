import { useState } from "react";

import ViewElement from "./Viewelement"
import ViewNav from "./Viewnav";
import Button from "./Button"

type ConfigurationOptions = "detection" | "video" | "recording" | "logging" 

// detection: Set Model, Tracking
// video: set trigger, trigger threshold, roi
// recording: save images
// logging: loglevel

export default function ConfigurationView(){
    const [option, setOption] = useState<ConfigurationOptions>("detection")

    return (
        <>
            <ViewNav elements={[
                {id:"restart", content:(<Button onClick={() => setOption("detection")}>Erkennung und Tracking</Button>)},
                {id:"backup", content:(<Button onClick={() => setOption("video")}>Video</Button>)},
                {id:"protocol", content:(<Button onClick={() => setOption("recording")}>Aufnahme</Button>)},
                {id:"protocol", content:(<Button onClick={() => setOption("logging")}>Logging</Button>)},
            ]} />
            <div className="m-3">
                {handleNavChange(option)}
            </div>
        </>
    )
}

function handleNavChange(nav: ConfigurationOptions){
    if (nav == "detection")
        return <p>Erkennung/ Tracking</p>
    else if (nav == "video")
        return <p>trigger</p>
    else if (nav == "recording")
        return <p>recording</p>
    else if (nav == "logging")
        return <p>logging</p>
}