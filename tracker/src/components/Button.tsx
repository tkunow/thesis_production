import { ReactNode } from "react";

interface ButtonProps {
    children: ReactNode
    onClick: () => void;
    disabled?: boolean;
}

export default function Button({children, onClick, disabled = false}: ButtonProps) {
    return  (
        <button
            type="button"
            onClick={onClick}
            disabled={disabled}
            className={`rounded-lg bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 transition-colors hover:bg-cyan-500 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-400`}
        >
            {children}
        </button>
    )
}