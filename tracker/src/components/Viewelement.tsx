import { ReactNode } from "react";

interface ViewElementProps{
    barElement: ReactNode;
    viewElement: ReactNode;
}
export default function ViewElement({barElement, viewElement} : ViewElementProps) {
    return (
        <div className='flex h-full text-white'>
            <ul className='flex-none flex flex-col items-center bg-slate-600 p-3'>
                {barElement}
            </ul>
            <div className='flex-1'>
                {viewElement}
            </div>
        </div>
    )
}