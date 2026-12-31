import { useEffect, useRef, type ReactNode } from "react";
import { Alert, Button } from "./ui";

interface ConfirmDialogProps {
  title: string;
  confirmLabel: string;
  busy: boolean;
  error: Error | null;
  onConfirm: () => void;
  onClose: () => void;
  children: ReactNode;
}

/** The browser's own <dialog> keeps the focus inside and closes on Escape. */
export function ConfirmDialog({ title, confirmLabel, busy, error, onConfirm, onClose, children }: ConfirmDialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="confirm-title"
      className="m-auto w-[min(28rem,calc(100%-2rem))] animate-pop rounded-card border border-line bg-surface p-6 text-ink shadow-float backdrop:bg-black/50"
    >
      <h2 id="confirm-title" className="font-display text-xl font-semibold">
        {title}
      </h2>
      <div className="mt-2 mb-5 text-ink-2">{children}</div>
      {error && (
        <div className="mb-4">
          <Alert tone="error">{error.message}</Alert>
        </div>
      )}
      <div className="flex flex-wrap justify-end gap-2.5">
        <Button color="secondary" onClick={() => dialog.current?.close()}>
          Cancel
        </Button>
        <Button color="danger" busy={busy} onClick={onConfirm}>
          {confirmLabel}
        </Button>
      </div>
    </dialog>
  );
}
