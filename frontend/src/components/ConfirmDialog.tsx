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
      className="m-auto w-[min(28rem,calc(100%-2rem))] rounded-xl bg-white p-6 shadow-xl backdrop:bg-slate-900/50"
    >
      <h2 id="confirm-title" className="text-lg font-semibold text-slate-900">
        {title}
      </h2>
      <div className="mt-2 mb-5 text-sm text-slate-700">{children}</div>
      {error && (
        <div className="mb-4">
          <Alert tone="error">{error.message}</Alert>
        </div>
      )}
      <div className="flex justify-end gap-2">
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
