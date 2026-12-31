import { CircleCheck, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { ToastContext } from "./toast-context";

const VISIBLE_MS = 6_000;

interface Toast {
  id: number;
  title: string;
  detail?: string;
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(0);

  const show = useCallback((title: string, detail?: string) => {
    const id = nextId.current++;
    setToasts((current) => [...current.slice(-2), { id, title, detail }]);
  }, []);
  const close = useCallback((id: number) => setToasts((current) => current.filter((toast) => toast.id !== id)), []);

  return (
    <ToastContext value={show}>
      {children}
      {/* The region is always on the page, or screen readers would miss the first message. */}
      <div role="status" className="pointer-events-none fixed inset-x-4 bottom-24 z-40 flex flex-col items-end gap-2.5 lg:inset-x-auto lg:right-6 lg:bottom-6">
        {toasts.map((toast) => (
          <ToastCard key={toast.id} toast={toast} onClose={close} />
        ))}
      </div>
    </ToastContext>
  );
}

function ToastCard({ toast: { id, title, detail }, onClose }: { toast: Toast; onClose: (id: number) => void }) {
  const [isHeld, setIsHeld] = useState(false);

  // It stays while the pointer or the keyboard is on it.
  useEffect(() => {
    if (isHeld) return;
    const timer = setTimeout(() => onClose(id), VISIBLE_MS);
    return () => clearTimeout(timer);
  }, [id, isHeld, onClose]);

  return (
    <div
      onPointerEnter={() => setIsHeld(true)} onPointerLeave={() => setIsHeld(false)}
      onFocus={() => setIsHeld(true)} onBlur={() => setIsHeld(false)}
      className="pointer-events-auto flex w-full max-w-88 animate-pop items-start gap-3 rounded-xl border border-line bg-surface py-3 pr-2 pl-4 shadow-float"
    >
      <CircleCheck aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-pine" />
      <div className="min-w-0 flex-1 text-sm wrap-anywhere">
        <p className="font-semibold">{title}</p>
        {detail && <p className="text-ink-2">{detail}</p>}
      </div>
      <button type="button" aria-label="Close message" onClick={() => onClose(id)} className="grid size-9 shrink-0 place-items-center rounded-lg text-ink-3 hover:bg-sunken">
        <X aria-hidden="true" className="size-4" />
      </button>
    </div>
  );
}
