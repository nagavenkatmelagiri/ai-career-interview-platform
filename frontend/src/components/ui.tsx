// Small building blocks shared by every page. Colours come from styles/theme.css.
import { CircleAlert, CircleCheck, ChevronLeft, ChevronRight, Info, LoaderCircle, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "react-router";
import type { ProcessingStatus } from "../api/types";

const BUTTON =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-control border px-4.5 py-2 text-[15px] leading-tight font-semibold transition duration-150 active:scale-[0.98] disabled:pointer-events-none disabled:opacity-60 [&_svg]:size-4.5 [&_svg]:shrink-0";
const BUTTON_COLORS = {
  primary: "border-pine bg-pine text-on-pine hover:brightness-92",
  secondary: "border-line bg-surface text-ink hover:bg-sunken",
  quiet: "border-transparent text-ink-2 hover:bg-sunken hover:text-ink",
  danger: "border-danger bg-danger text-on-danger hover:brightness-92",
  dangerOutline: "border-line bg-surface text-danger hover:border-danger hover:bg-danger-tint",
  mint: "border-mint bg-mint text-on-mint hover:brightness-94", // On the dark green panels.
  deep: "border-deep-line text-white hover:bg-white/10",
};
type ButtonColor = keyof typeof BUTTON_COLORS;

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  color?: ButtonColor;
  busy?: boolean;
}

export function Button({ color = "primary", busy = false, type = "button", children, className = "", ...rest }: ButtonProps) {
  return (
    <button type={type} disabled={busy} aria-busy={busy} {...rest} className={`${BUTTON} ${BUTTON_COLORS[color]} ${className}`}>
      {busy && <Spinner />}
      {children}
    </button>
  );
}

export function ButtonLink({ to, color = "primary", className = "", children }: {
  to: string; color?: ButtonColor; className?: string; children: ReactNode;
}) {
  return (
    <Link to={to} className={`${BUTTON} ${BUTTON_COLORS[color]} ${className}`}>
      {children}
    </Link>
  );
}

/** `newTab` keeps a half-filled form open. */
export function TextLink({ to, newTab = false, children }: { to: string; newTab?: boolean; children: ReactNode }) {
  return (
    <Link to={to} target={newTab ? "_blank" : undefined} className="font-semibold text-pine underline underline-offset-3 hover:text-pine-strong">
      {children}
    </Link>
  );
}

/** "All matches >" in the corner of a card. */
export function MoreLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link to={to} className="inline-flex min-h-7 items-center gap-1 text-sm font-semibold whitespace-nowrap text-pine hover:text-pine-strong">
      {children}
      <ChevronRight aria-hidden="true" className="size-4" />
    </Link>
  );
}

function Spinner() {
  return <LoaderCircle aria-hidden="true" className="size-4.5 shrink-0 animate-spin" />;
}

interface PageHeaderProps {
  title: string;
  intro?: ReactNode;
  back?: { to: string; label: string };
  children?: ReactNode;
}

/** The heading of a page. React moves the <title> into the document head. */
export function PageHeader({ title, intro, back, children }: PageHeaderProps) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
      <PageTitle>{title}</PageTitle>
      <div className="min-w-0">
        {back && (
          <Link to={back.to} className="mb-1 -ml-1 inline-flex min-h-8 items-center gap-1 text-sm font-semibold text-pine hover:text-pine-strong">
            <ChevronLeft aria-hidden="true" className="size-4" />
            {back.label}
          </Link>
        )}
        <h1 className="font-display text-[26px] leading-tight font-bold tracking-[-0.025em] wrap-anywhere sm:text-3xl">{title}</h1>
        {intro && <div className="mt-1.5 text-base text-ink-2">{intro}</div>}
      </div>
      {children && <div className="flex flex-wrap gap-2.5">{children}</div>}
    </header>
  );
}

export function PageTitle({ children }: { children: string }) {
  return <title>{`${children} | CareerAI`}</title>;
}

export function Card({ title, action, className = "", children }: {
  title?: string; action?: ReactNode; className?: string; children: ReactNode;
}) {
  return (
    <section className={`min-w-0 rounded-card border border-line bg-surface p-5 sm:px-6 sm:py-5.5 ${className}`}>
      {title && (
        <div className="mb-3.5 flex min-h-7 flex-wrap items-center justify-between gap-x-3 gap-y-1">
          <CardTitle>{title}</CardTitle>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function CardTitle({ children }: { children: ReactNode }) {
  return <h2 className="font-display text-lg leading-snug font-semibold tracking-[-0.01em]">{children}</h2>;
}

const TONES = {
  info: "bg-info-tint text-info",
  success: "bg-mist text-pine-strong",
  warning: "bg-copper-tint text-copper-strong",
  error: "bg-danger-tint text-danger",
  neutral: "bg-sunken text-ink-2",
};
export type Tone = keyof typeof TONES;
const TONE_ICONS: Record<Tone, LucideIcon> = {
  info: Info, success: CircleCheck, warning: TriangleAlert, error: CircleAlert, neutral: Info,
};

/** A message box. Screen readers announce errors at once and other messages politely. */
export function Alert({ tone = "info", children }: { tone?: Tone; children: ReactNode }) {
  const Icon = TONE_ICONS[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`flex gap-3 rounded-xl px-4 py-3 text-sm ${TONES[tone]}`}>
      <Icon aria-hidden="true" className="mt-px size-4.5 shrink-0" />
      <div className="min-w-0 flex-1 wrap-anywhere text-ink">{children}</div>
    </div>
  );
}

export function Badge({ tone = "neutral", icon: Icon, children }: { tone?: Tone; icon?: LucideIcon; children: ReactNode }) {
  return (
    <span className={`inline-flex max-w-full items-center gap-1.5 rounded-[7px] px-2.25 py-0.75 text-xs leading-snug font-semibold ${TONES[tone]}`}>
      {Icon && <Icon aria-hidden="true" className="size-3.5 shrink-0" />}
      <span className="wrap-anywhere">{children}</span>
    </span>
  );
}

export function StatusBadge({ status, ready }: { status: ProcessingStatus; ready: boolean }) {
  if (status === "FAILED") return <Badge tone="error" icon={CircleAlert}>Failed</Badge>;
  if (ready) return <Badge tone="success" icon={CircleCheck}>Ready</Badge>;
  return (
    <span className="[&_svg]:animate-spin">
      <Badge tone="info" icon={LoaderCircle}>{status === "PENDING" ? "Waiting" : "Analyzing"}</Badge>
    </span>
  );
}

/** Grey shapes where a list will appear, or a spinner with words for work that takes longer. */
export function Loading({ label, rows = 3 }: { label?: string; rows?: number }) {
  if (label) {
    return (
      <div role="status" className="flex items-center gap-3 py-6 text-ink-2">
        <Spinner />
        {label}…
      </div>
    );
  }
  return (
    <div role="status" className="space-y-5 py-2">
      <span className="sr-only">Loading…</span>
      {Array.from({ length: rows }, (_, row) => (
        <div key={row} aria-hidden="true" className="flex animate-pulse items-center gap-4">
          <div className="size-10 shrink-0 rounded-control bg-track" />
          <div className="flex-1 space-y-2">
            <div className="h-3 w-3/5 rounded bg-track" />
            <div className="h-2.5 w-2/5 rounded bg-track" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <Alert tone="error">
      <p>{error.message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="min-h-11 font-semibold underline underline-offset-3">
          Try again
        </button>
      )}
    </Alert>
  );
}

export function EmptyState({ title, icon: Icon, children }: { title: string; icon?: LucideIcon; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-4 py-7 text-center">
      {Icon && (
        <span aria-hidden="true" className="mb-3.5 grid size-13 place-items-center rounded-card bg-mist text-pine-strong">
          <Icon className="size-6" strokeWidth={1.75} />
        </span>
      )}
      <p className="font-display text-[17px] font-semibold">{title}</p>
      {children && <div className="mt-1 max-w-[42ch] text-sm text-ink-2">{children}</div>}
    </div>
  );
}

interface PaginationProps {
  page: number;
  pageSize: number;
  count: number;
  onChange: (page: number) => void;
}

export function Pagination({ page, pageSize, count, onChange }: PaginationProps) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages === 1 && page === 1) return null;
  return (
    <nav aria-label="Pages" className="mt-4 flex items-center justify-between gap-2 border-t border-line pt-4">
      <Button color="secondary" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        Previous
      </Button>
      <span className="text-sm text-ink-2">
        Page {page} of {pages}
      </span>
      <Button color="secondary" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        Next
      </Button>
    </nav>
  );
}

/** Only http and https addresses become links. Everything else from a resume is shown as text. */
export function SafeLink({ url }: { url: string }) {
  if (!/^https?:\/\//i.test(url)) return <span className="wrap-anywhere">{url}</span>;
  return (
    <a href={url} target="_blank" rel="noopener noreferrer" className="wrap-anywhere text-pine underline underline-offset-3 hover:text-pine-strong">
      {url}
      <span className="sr-only"> (opens in a new tab)</span>
    </a>
  );
}

/** A list row that can be clicked anywhere, while only its title is the link. */
export function LinkRow({ to, title, detail, icon: Icon, side }: {
  to: string; title: string; detail: ReactNode; icon?: LucideIcon; side?: ReactNode;
}) {
  return (
    <li className="relative -mx-2.5 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-control px-2.5 py-3 transition-colors hover:bg-sunken">
      {Icon && <IconTile icon={Icon} />}
      <div className="min-w-0 flex-1 basis-44">
        <Link to={to} className="font-semibold wrap-anywhere after:absolute after:inset-0 after:rounded-control focus-visible:outline-none focus-visible:after:outline-3 focus-visible:after:outline-pine">
          {title}
        </Link>
        <div className="text-[13px] wrap-anywhere text-ink-3">{detail}</div>
      </div>
      {side}
    </li>
  );
}

export function IconTile({ icon: Icon }: { icon: LucideIcon }) {
  return (
    <span aria-hidden="true" className="grid size-10.5 shrink-0 place-items-center rounded-[11px] bg-mist text-pine-strong">
      <Icon className="size-5" strokeWidth={1.75} />
    </span>
  );
}
