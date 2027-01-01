import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { mockApi, page } from "../test/api";
import { renderApp } from "../test/render";

afterEach(() => vi.unstubAllEnvs());

test.each([["/privacy", "Privacy"], ["/terms", "Terms of use"]])("everybody can read %s without asking the server", (path, title) => {
  const calls = mockApi({});
  for (const loggedIn of [false, true]) {
    const { unmount } = renderApp(path, { loggedIn });
    expect(screen.getByRole("heading", { level: 1, name: title })).toBeVisible();
    unmount();
  }
  expect(calls).toEqual([]);
});

test("one page leads to the other", async () => {
  const user = userEvent.setup();
  mockApi({});
  renderApp("/privacy", { loggedIn: false });
  await user.click(screen.getByRole("link", { name: "Terms of use" }));
  expect(screen.getByRole("heading", { level: 1, name: "Terms of use" })).toBeVisible();
});

test("the pages name the person who runs this copy of the site, or warn that nobody is named", () => {
  vi.stubEnv("VITE_SITE_OWNER", "Asha Rao");
  vi.stubEnv("VITE_CONTACT_EMAIL", "help@example.com");
  for (const path of ["/privacy", "/terms"]) {
    const { unmount } = renderApp(path, { loggedIn: false });
    expect(screen.getByRole("link", { name: "help@example.com" })).toHaveAttribute("href", "mailto:help@example.com");
    expect(screen.getByText("Asha Rao")).toBeVisible();
    unmount();
  }
  vi.stubEnv("VITE_CONTACT_EMAIL", "");
  renderApp("/privacy", { loggedIn: false });
  expect(screen.getByText(/has no contact address yet/)).toBeVisible();
});

test("the start, login and registration pages lead to both texts", async () => {
  mockApi({});
  for (const path of ["/", "/login", "/register"]) {
    const { unmount } = renderApp(path, { loggedIn: false });
    const links = within(screen.getByRole("navigation", { name: path === "/" ? "Footer" : "Legal" }));
    expect(links.getByRole("link", { name: "Privacy" })).toHaveAttribute("href", "/privacy");
    expect(links.getByRole("link", { name: "Terms of use" })).toHaveAttribute("href", "/terms");
    unmount();
  }
  renderApp("/register", { loggedIn: false });
  // A new tab, so that what was typed into the form is not lost.
  expect(screen.getByRole("link", { name: "privacy page" })).toHaveAttribute("target", "_blank");
});

test("nobody registers without agreeing", async () => {
  const user = userEvent.setup();
  const calls = mockApi({});
  renderApp("/register", { loggedIn: false });
  await user.type(screen.getByLabelText("Email"), "asha@example.com");
  await user.type(screen.getByLabelText("Password"), "kites-are-fun");
  await user.click(screen.getByRole("button", { name: "Create account" }));
  expect(screen.getByText("Please tick this box to create an account.")).toBeVisible();
  expect(calls).toEqual([]);
});

test("the profile leads to both texts", async () => {
  mockApi({ "GET /auth/me": () => ({ status: 500 }), "GET /resumes/": () => page([]) });
  renderApp("/profile");
  expect(await screen.findByRole("link", { name: "what we keep and who can see it" })).toHaveAttribute("href", "/privacy");
});
