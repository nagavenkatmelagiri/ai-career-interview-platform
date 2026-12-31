import { useEffect, useRef, useState, type ReactNode } from "react";

interface PopoverProps {
  label?: string; // Needed when the button shows no words.
  button: ReactNode;
  buttonClass: string;
  panelClass: string;
  children: (close: () => void) => ReactNode;
}

/** A button that opens a small panel. Escape, a click elsewhere or leaving it with Tab closes the panel. */
export function Popover({ label, button, buttonClass, panelClass, children }: PopoverProps) {
  const [isOpen, setIsOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!isOpen) return;
    const handlePointer = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setIsOpen(false);
    };
    const handleKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setIsOpen(false);
      trigger.current?.focus();
    };
    document.addEventListener("pointerdown", handlePointer);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("pointerdown", handlePointer);
      document.removeEventListener("keydown", handleKey);
    };
  }, [isOpen]);

  return (
    <div
      ref={root} className="relative"
      onBlur={(event) => {
        if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setIsOpen(false);
      }}
    >
      <button ref={trigger} type="button" aria-label={label} aria-expanded={isOpen} onClick={() => setIsOpen(!isOpen)} className={buttonClass}>
        {button}
      </button>
      {isOpen && (
        <div className={`absolute z-30 animate-pop rounded-[14px] border border-line bg-surface p-2 shadow-float ${panelClass}`}>
          {children(() => setIsOpen(false))}
        </div>
      )}
    </div>
  );
}
