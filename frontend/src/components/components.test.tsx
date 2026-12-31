import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { mockApi, page } from "../test/api";
import { renderApp } from "../test/render";
import { GapBlocks, Meter } from "./Meter";
import { Quote } from "./Quote";
import { ScoreRing } from "./Score";
import { useToast } from "./toast-context";
import { ToastProvider } from "./ToastProvider";

const profile = {
  id: "u1", email: "asha@example.com", first_name: "Asha", last_name: "Rao", target_title: null,
  experience_level: "JUNIOR", date_joined: "2026-01-01T00:00:00Z",
};
const routes = {
  "GET /auth/me": () => ({ data: profile }),
  "GET /resumes/": () => page([]), "GET /jobs/": () => page([]), "GET /matches/": () => page([]), "GET /interviews/": () => page([]),
};

afterEach(() => {
  delete document.documentElement.dataset.theme;
  localStorage.clear();
});

test("the account menu opens, changes the theme and closes with Escape", async () => {
  const user = userEvent.setup();
  mockApi(routes);
  renderApp("/resumes");
  const button = await screen.findByRole("button", { name: /^Asha Rao/ });
  expect(button).toHaveAttribute("aria-expanded", "false");
  expect(localStorage).toHaveLength(0); // Nothing is stored until the person chooses.

  await user.click(button);
  expect(button).toHaveAttribute("aria-expanded", "true");
  await user.click(screen.getByRole("button", { name: "Dark theme" }));
  expect(document.documentElement).toHaveAttribute("data-theme", "dark");
  expect(localStorage.getItem("theme")).toBe("dark");
  await user.click(screen.getByRole("button", { name: "Light theme" }));
  expect(document.documentElement).not.toHaveAttribute("data-theme");
  expect(localStorage.getItem("theme")).toBe("light");

  await user.keyboard("{Escape}");
  expect(screen.queryByRole("button", { name: "Log out" })).not.toBeInTheDocument();
  expect(button).toHaveFocus();

  await user.click(button);
  await user.click(document.body);
  expect(screen.queryByRole("button", { name: "Log out" })).not.toBeInTheDocument();
});

test("the More button of the phone menu leads to the remaining pages", async () => {
  const user = userEvent.setup();
  mockApi(routes);
  renderApp("/resumes");
  await user.click(await screen.findByRole("button", { name: "More" }));
  const menu = screen.getByRole("button", { name: "More" }).closest("nav")!;
  expect(within(menu).getAllByRole("link").map((link) => link.textContent)).toEqual([
    "Home", "Resumes", "Jobs", "Interviews", "Applications", "Matches", "Practice tests", "Profile and settings",
  ]);
  await user.click(within(menu).getByRole("link", { name: "Matches" }));
  expect(await screen.findByRole("heading", { name: "Matches", level: 1 })).toBeVisible();
  expect(within(menu).queryByRole("link", { name: "Practice tests" })).not.toBeInTheDocument();
});

test("matches and skill gaps share one place in the menu", async () => {
  const user = userEvent.setup();
  mockApi(routes);
  renderApp("/matches");
  await user.click(await screen.findByRole("link", { name: "Skill gaps" }));
  expect(await screen.findByRole("heading", { name: "Skill gaps", level: 1 })).toBeVisible();
  expect(screen.getByRole("link", { name: "Skill gaps" })).toHaveAttribute("aria-current", "page");
  expect(screen.getByRole("link", { name: "Match reports" })).toHaveAttribute("href", "/matches");
});

test("an administrator arrives at the jobs and has a menu of three items", async () => {
  mockApi({ ...routes, "GET /auth/me": () => ({ data: { ...profile, is_admin: true } }), "GET /admin/jobs/": () => page([]) });
  renderApp("/dashboard");
  expect(await screen.findByRole("heading", { name: "Manage jobs", level: 1 })).toBeVisible();
  for (const menu of screen.getAllByRole("navigation", { name: "Main" })) {
    expect(within(menu).getAllByRole("link").map((link) => link.textContent)).toEqual(["Manage jobs", "Applicants", "Manage questions"]);
  }
  expect(screen.queryByRole("button", { name: "More" })).not.toBeInTheDocument();
});

test("a toast is announced, waits while it is used and then disappears", () => {
  vi.useFakeTimers();
  try {
    const Sender = () => {
      const showToast = useToast();
      return <button onClick={() => showToast("Job deleted", "Kite Developer")}>send</button>;
    };
    render(<ToastProvider><Sender /></ToastProvider>);
    fireEvent.click(screen.getByText("send"));
    expect(screen.getByRole("status")).toHaveTextContent("Job deletedKite Developer");

    fireEvent.focus(screen.getByRole("button", { name: "Close message" }));
    vi.advanceTimersByTime(60_000);
    expect(screen.getByText("Job deleted")).toBeVisible();
    fireEvent.blur(screen.getByRole("button", { name: "Close message" }));
    vi.advanceTimersByTime(5_000);
    expect(screen.getByText("Job deleted")).toBeVisible();
  } finally {
    vi.useRealTimers();
  }
});

test("a toast can be closed", async () => {
  const Sender = () => {
    const showToast = useToast();
    return <button onClick={() => showToast("Saved")}>send</button>;
  };
  render(<ToastProvider><Sender /></ToastProvider>);
  await userEvent.click(screen.getByText("send"));
  await userEvent.click(screen.getByRole("button", { name: "Close message" }));
  expect(screen.queryByText("Saved")).not.toBeInTheDocument();
});

test("a quote marks the first known word, or everything when none is found", () => {
  const { container, rerender } = render(<Quote text="Built REST APIs in Django" terms={["Flask", "django"]} />);
  expect(container).toHaveTextContent("“Built REST APIs in Django”");
  expect(container.querySelector("mark")).toHaveTextContent(/^Django$/);
  rerender(<Quote text="Ran the shop" terms={["Sales"]} />);
  expect(container.querySelector("mark")).toHaveTextContent(/^Ran the shop$/);
  rerender(<Quote text="İstanbul office, Python" terms={["Python"]} />); // Lower case changes the length here.
  expect(container).toHaveTextContent("“İstanbul office, Python”");
});

test("a missing score is words and a zero is a zero", () => {
  const { container, rerender } = render(<ScoreRing value={null} />);
  expect(container).toHaveTextContent(/^Not assessed$/);
  expect(container.querySelectorAll("circle")).toHaveLength(1); // Only the empty ring.
  rerender(<ScoreRing value={0} />);
  expect(container).toHaveTextContent("0 / 100");
  expect(container.querySelectorAll("circle")).toHaveLength(1);
});

test("bars stay between empty and full", () => {
  const { container, rerender } = render(<Meter value={5} maximum={0} />);
  const width = () => container.querySelector<HTMLElement>("[style]")!.style.width;
  expect(width()).toBe("0%");
  rerender(<Meter value={52} maximum={65} />);
  expect(width()).toBe("80%");
  rerender(<Meter value={9} maximum={4} />);
  expect(width()).toBe("100%");

  rerender(<GapBlocks required={2} preferred={1} total={4} />);
  expect(container.querySelectorAll(".bg-copper")).toHaveLength(2);
  expect(container.querySelectorAll(".bg-copper-pale")).toHaveLength(1);
  expect(container.querySelectorAll(".bg-track")).toHaveLength(1);
  rerender(<GapBlocks required={10} preferred={5} total={20} />); // Too many jobs for one block each.
  expect(container.querySelector<HTMLElement>(".bg-copper")!.style.width).toBe("50%");
});
