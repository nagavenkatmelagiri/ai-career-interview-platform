import { NavLink } from "react-router";

const TABS = [
  { to: "/matches", label: "Match reports" },
  { to: "/gaps", label: "Skill gaps" },
];

/** Joins the two pages about your comparisons, which share one place in the menu. */
export function MatchTabs() {
  return (
    <nav aria-label="Matches and skill gaps" className="mb-5 flex gap-1.5 border-b border-line">
      {TABS.map(({ to, label }) => (
        <NavLink
          key={to} to={to}
          className={({ isActive }) =>
            `-mb-px flex min-h-11 items-center border-b-2 px-3 ${isActive ? "border-pine font-semibold text-pine-strong" : "border-transparent font-medium text-ink-2 hover:text-ink"}`
          }
        >
          {label}
        </NavLink>
      ))}
    </nav>
  );
}
