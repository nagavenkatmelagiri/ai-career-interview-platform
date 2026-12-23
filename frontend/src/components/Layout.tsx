import { Suspense, useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router";
import { useAuth } from "../auth/AuthContext";
import { ErrorBoundary } from "./ErrorBoundary";
import { Loading } from "./ui";

const LINKS = [
  { to: "/", label: "Dashboard" },
  { to: "/resumes", label: "Resumes" },
  { to: "/jobs", label: "Jobs" },
  { to: "/matches", label: "Match history" },
  { to: "/gaps", label: "Skill gaps" },
  { to: "/interviews", label: "Interviews" },
  { to: "/profile", label: "Profile" },
];

const LINK = "flex min-h-11 items-center rounded-lg px-3 text-sm font-medium";

export function Brand() {
  return (
    <span className="flex items-center gap-2 text-lg font-bold text-slate-900">
      <img src="/favicon.svg" alt="" className="size-8" />
      CareerMatch
    </span>
  );
}

export function Layout() {
  const { logOut } = useAuth();
  const { pathname } = useLocation();
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const main = useRef<HTMLElement>(null);
  const lastPath = useRef(pathname);

  // Tell keyboard and screen reader users that a new page has opened.
  useEffect(() => {
    if (lastPath.current === pathname) return;
    lastPath.current = pathname;
    main.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <div className="min-h-dvh">
      <a href="#main" className="sr-only z-20 rounded-lg bg-white px-4 py-3 focus:not-sr-only focus:absolute focus:top-2 focus:left-2">
        Skip to content
      </a>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 px-4 py-2">
          <Brand />
          <button
            type="button"
            aria-expanded={isMenuOpen}
            aria-controls="menu"
            onClick={() => setIsMenuOpen(!isMenuOpen)}
            className="min-h-11 rounded-lg border border-slate-300 px-4 text-sm font-medium lg:hidden"
          >
            Menu
          </button>
          <nav
            id="menu"
            aria-label="Main"
            className={`${isMenuOpen ? "flex" : "hidden"} w-full flex-col gap-1 py-2 lg:flex lg:w-auto lg:flex-row lg:py-0`}
          >
            {LINKS.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={() => setIsMenuOpen(false)}
                className={({ isActive }) =>
                  `${LINK} ${isActive ? "bg-indigo-50 text-indigo-800" : "text-slate-700 hover:bg-slate-100"}`
                }
              >
                {label}
              </NavLink>
            ))}
            <button type="button" onClick={logOut} className={`${LINK} text-slate-700 hover:bg-slate-100`}>
              Log out
            </button>
          </nav>
        </div>
      </header>
      <main id="main" ref={main} tabIndex={-1} className="mx-auto max-w-6xl px-4 py-8 outline-none">
        <ErrorBoundary key={pathname}>
          <Suspense fallback={<Loading />}>
            <Outlet />
          </Suspense>
        </ErrorBoundary>
      </main>
    </div>
  );
}
