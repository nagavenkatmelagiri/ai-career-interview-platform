import {
  BriefcaseBusiness, ChevronsUpDown, ClipboardList, Ellipsis, FileQuestion, FileText, GitCompareArrows,
  LayoutDashboard, ListChecks, LogOut, MessagesSquare, Moon, Send, Sun, UserRound, UsersRound, type LucideIcon,
} from "lucide-react";
import { useEffect, useRef } from "react";
import { NavLink, Outlet, useLocation, useNavigationType } from "react-router";
import { useProfile } from "../api/account";
import type { Profile } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { setTheme, useTheme } from "../utils/theme";
import { Brand } from "./Brand";
import { ErrorBoundary } from "./ErrorBoundary";
import { Popover } from "./Popover";

interface NavItem {
  to: string;
  also?: string; // Another address that belongs to this item.
  label: string;
  icon: LucideIcon;
}

const DASHBOARD: NavItem = { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard };
const RESUMES: NavItem = { to: "/resumes", label: "Resumes", icon: FileText };
const JOBS: NavItem = { to: "/jobs", label: "Jobs", icon: BriefcaseBusiness };
const APPLICATIONS: NavItem = { to: "/applications", label: "Applications", icon: Send };
const MATCHES: NavItem = { to: "/matches", also: "/gaps", label: "Matches", icon: GitCompareArrows };
const INTERVIEWS: NavItem = { to: "/interviews", label: "Interviews", icon: MessagesSquare };
const PRACTICE: NavItem = { to: "/practice", label: "Practice tests", icon: ListChecks };
const USER: NavItem[] = [DASHBOARD, RESUMES, JOBS, APPLICATIONS, MATCHES, INTERVIEWS, PRACTICE];
const ADMIN: NavItem[] = [
  { to: "/admin/jobs", label: "Manage jobs", icon: ClipboardList },
  { to: "/admin/applications", label: "Applicants", icon: UsersRound },
  { to: "/admin/questions", label: "Manage questions", icon: FileQuestion },
];
const PROFILE: NavItem = { to: "/profile", label: "Profile and settings", icon: UserRound };

const MENU_ITEM = "flex min-h-11 w-full items-center gap-3 rounded-control px-3 text-left text-[15px] font-medium hover:bg-sunken";

const isCurrent = ({ to, also }: NavItem, pathname: string) =>
  [to, also].some((path) => path && (pathname === path || pathname.startsWith(`${path}/`)));

/** The frame of every logged-in page except the interview itself. */
export function Layout() {
  const { pathname } = useLocation();
  const main = usePageFocus();
  const { data: profile, isPending } = useProfile();
  // Each kind of account has its own menu, so none is shown until the kind is known.
  const items = isPending ? [] : profile?.is_admin ? ADMIN : USER;

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[248px_minmax(0,1fr)]">
      <a href="#main" className="sr-only z-50 rounded-control bg-surface px-4 py-3 font-semibold shadow-float focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        Skip to content
      </a>
      <SideBar profile={profile} items={items} />
      <div className="min-w-0">
        <header className="flex items-center justify-between border-b border-line bg-surface px-4 py-2.5 lg:hidden">
          <Brand />
          <Popover label="Account menu" button={<Avatar profile={profile} />} buttonClass="rounded-full p-1" panelClass="top-full right-0 mt-1.5 w-64">
            {(close) => <AccountItems onChoose={close} />}
          </Popover>
        </header>
        <main id="main" ref={main} tabIndex={-1} className="mx-auto max-w-310 px-4 pt-5 pb-28 outline-none sm:px-6 lg:px-9 lg:pt-7 lg:pb-14">
          <PageFrame key={pathname} />
        </main>
        {items === ADMIN ? <BottomBar items={ADMIN} /> : <BottomBar items={items.length > 0 ? PHONE : []} more={PHONE_MORE} />}
      </div>
    </div>
  );
}

/** The interview has the whole screen, so that nothing distracts from the question. */
export function FocusLayout() {
  const { pathname } = useLocation();
  const main = usePageFocus();
  return (
    <main ref={main} tabIndex={-1} className="min-h-dvh outline-none">
      <PageFrame key={pathname} />
    </main>
  );
}

function PageFrame() {
  return (
    <ErrorBoundary>
      <div className="animate-page">
        <Outlet />
      </div>
    </ErrorBoundary>
  );
}

/** Tells keyboard and screen reader users that a new page has opened. A reload leaves the focus alone. */
function usePageFocus() {
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  const lastPath = useRef(useNavigationType() === "POP" ? pathname : null);
  useEffect(() => {
    if (lastPath.current === pathname) return;
    lastPath.current = pathname;
    main.current?.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [pathname]);
  return main;
}

function SideBar({ profile, items }: { profile?: Profile; items: NavItem[] }) {
  const { pathname } = useLocation();
  return (
    <aside className="sticky top-0 hidden h-dvh flex-col gap-6.5 overflow-y-auto border-r border-line bg-surface px-3.5 pt-5.5 pb-3.5 lg:flex">
      <div className="px-2.5">
        <Brand />
      </div>
      <nav aria-label="Main" className="flex flex-col gap-1">
        {items.map((item) => (
          <NavLink
            key={item.to} to={item.to}
            className={`flex min-h-11 items-center gap-3 rounded-control px-3 transition-colors ${isCurrent(item, pathname) ? "bg-mist font-semibold text-pine-strong" : "font-medium text-ink-2 hover:bg-sunken hover:text-ink"}`}
          >
            <item.icon aria-hidden="true" className="size-5 shrink-0" strokeWidth={1.75} />
            {item.label}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto">
        <Popover
          button={
            <>
              <Avatar profile={profile} />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold">{nameOf(profile)}</span>
                <span className="block text-xs text-ink-3">Account and settings</span>
              </span>
              <ChevronsUpDown aria-hidden="true" className="size-4 shrink-0 text-ink-3" />
            </>
          }
          buttonClass="flex w-full items-center gap-2.75 rounded-xl border border-line bg-surface p-2.5 text-left transition-colors hover:bg-sunken"
          panelClass="inset-x-0 bottom-full mb-2"
        >
          {(close) => <AccountItems onChoose={close} />}
        </Popover>
      </div>
    </aside>
  );
}

const PHONE = [{ ...DASHBOARD, label: "Home" }, RESUMES, JOBS, INTERVIEWS];
const PHONE_MORE = [APPLICATIONS, MATCHES, PRACTICE, PROFILE];

/** The menu on a phone. What does not fit is behind "More". */
function BottomBar({ items, more }: { items: NavItem[]; more?: NavItem[] }) {
  const { pathname } = useLocation();
  const item = "flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs";
  const color = (isActive: boolean) => (isActive ? "font-semibold text-pine-strong" : "font-medium text-ink-2");
  return (
    <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-20 grid auto-cols-fr grid-flow-col border-t border-line bg-surface px-1 pb-[env(safe-area-inset-bottom)] lg:hidden">
      {items.map(({ to, label, icon: Icon }) => (
        <NavLink key={to} to={to} className={({ isActive }) => `${item} ${color(isActive)}`}>
          <Icon aria-hidden="true" className="size-5.5" strokeWidth={1.75} />
          {label}
        </NavLink>
      ))}
      {more && items.length > 0 && <Popover
        button={<><Ellipsis aria-hidden="true" className="size-5.5" strokeWidth={1.75} />More</>}
        buttonClass={`${item} w-full ${color(more.some((entry) => isCurrent(entry, pathname)))}`}
        panelClass="right-1 bottom-full mb-2 w-60"
      >
        {(close) =>
          more.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} onClick={close} className={MENU_ITEM}>
              <Icon aria-hidden="true" className="size-5" strokeWidth={1.75} />
              {label}
            </NavLink>
          ))
        }
      </Popover>}
    </nav>
  );
}

function AccountItems({ onChoose }: { onChoose: () => void }) {
  const { logOut } = useAuth();
  const theme = useTheme();
  const ThemeIcon = theme === "dark" ? Sun : Moon;
  return (
    <>
      <NavLink to={PROFILE.to} onClick={onChoose} className={MENU_ITEM}>
        <UserRound aria-hidden="true" className="size-5" strokeWidth={1.75} />
        {PROFILE.label}
      </NavLink>
      <button type="button" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} className={MENU_ITEM}>
        <ThemeIcon aria-hidden="true" className="size-5" strokeWidth={1.75} />
        {theme === "dark" ? "Light theme" : "Dark theme"}
      </button>
      <div className="my-1.5 border-t border-line" />
      <button type="button" onClick={logOut} className={MENU_ITEM}>
        <LogOut aria-hidden="true" className="size-5" strokeWidth={1.75} />
        Log out
      </button>
    </>
  );
}

function nameOf(profile?: Profile): string {
  if (!profile) return "Your account";
  return [profile.first_name, profile.last_name].filter(Boolean).join(" ") || profile.email;
}

function Avatar({ profile }: { profile?: Profile }) {
  const letters = profile && ([profile.first_name, profile.last_name].map((name) => (name ? [...name][0] : "")).join("") || profile.email?.[0]);
  return (
    <span aria-hidden="true" className="grid size-9 shrink-0 place-items-center rounded-full bg-mist text-sm font-semibold text-pine-strong uppercase">
      {letters || <UserRound className="size-4.5" />}
    </span>
  );
}
