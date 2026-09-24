import { ReactNode } from "react";

interface NavViewItem{
    id: string;
    content: ReactNode;
}
interface NavViewList{
    elements: NavViewItem[];
}

export default function ViewNav({elements}: NavViewList){
    return(
        <nav className="w-full">
            <ol className="m-2">
                { elements.map(element =>(
                    <li key={element.id} className="inline-block mx-5">
                        {element.content}
                    </li>
                ))}
            </ol>
            <hr className="mt-2"></hr>
        </nav>
    )
}