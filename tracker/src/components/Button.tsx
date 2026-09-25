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
            className={`rounded-lg bg-slate-300 mx-2 px-4 py-2 transition-colors hover:bg-slate-400 disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-700`}
        >
            {children}
        </button>
    )
}