import { ArrowLeft } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { Meter } from "./Meter";

interface WorkspaceProps {
  title: string;
  detail?: string;
  back?: { to: string; label: string };
  progress?: { text: string; done: number; total: number };
  actions?: ReactNode;
  children: ReactNode;
}

const INTERVIEWS = { to: "/interviews", label: "Back to all interviews" };

/** The frame around one interview or test: a way back, how far it is, and nothing else. */
export function Workspace({ title, detail, back = INTERVIEWS, progress, actions, children }: WorkspaceProps) {
  return (
    <>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-340 flex-wrap items-center justify-between gap-x-6 gap-y-3 px-4 py-3.5 sm:px-7">
          <div className="flex min-w-0 flex-1 basis-64 items-center gap-3.5">
            <Link to={back.to} aria-label={back.label} className="grid size-11 shrink-0 place-items-center rounded-control border border-line transition-colors hover:bg-sunken">
              <ArrowLeft aria-hidden="true" className="size-5" />
            </Link>
            <div className="min-w-0 wrap-anywhere">
              <p className="font-semibold">{title}</p>
              {detail && <p className="text-[13px] text-ink-2">{detail}</p>}
            </div>
          </div>
          {progress && (
            <div className="order-last w-full lg:order-none lg:w-90">
              <p className="mb-1.75 text-[13px] font-semibold">{progress.text}</p>
              <Meter value={progress.done} maximum={progress.total} />
            </div>
          )}
          {actions && <div className="flex flex-wrap gap-2.5">{actions}</div>}
        </div>
      </header>
      <div className="mx-auto max-w-340 px-4 pt-6 pb-16 sm:px-7 lg:pt-9">{children}</div>
    </>
  );
}
