import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { getRefreshToken } from "../auth/session";
import { mockApi, page, type Reply } from "../test/api";
import { job, jobDetail, resume } from "../test/data";
import { renderApp } from "../test/render";

const person = {
  id: "u1", email: "asha@example.com", first_name: "Asha", last_name: "", target_title: null,
  experience_level: "JUNIOR", date_joined: "2026-01-01T00:00:00Z", email_confirmed: false, is_admin: false,
};
const routes = {
  "GET /auth/me": () => ({ data: person }), "GET /resumes/": () => page([resume]), "GET /jobs/": () => page([job]),
  "GET /matches/": () => page([]), "GET /interviews/": () => page([]), "GET /applications/": () => page([]),
  "GET /jobs/j1/": () => ({ data: jobDetail }), "GET /jobs/j1/status/": () => ({ data: job }),
};
const useless: Reply = { status: 400, data: { detail: "This link has expired.", code: "invalid_link" } };
const done: Reply = { status: 204 };

test("from the login page a person asks for a link, without learning whether the account exists", async () => {
  const user = userEvent.setup();
  let sent: unknown;
  let reply: Reply = { status: 503, data: { detail: "Emails cannot be sent at the moment.", code: "email_unavailable" } };
  const calls = mockApi({
    "POST /auth/password/forgot": (request) => {
      sent = JSON.parse(request.data);
      return reply;
    },
  });
  renderApp("/login", { loggedIn: false });
  await user.click(screen.getByRole("link", { name: "Forgot your password?" }));
  const send = await screen.findByRole("button", { name: "Send the link" });
  await user.click(send);
  expect(screen.getByText("Enter your email address.")).toBeVisible();
  expect(calls).toEqual([]);

  await user.type(screen.getByLabelText("Email"), " asha@example.com");
  await user.click(send);
  expect(await screen.findByText("Emails cannot be sent at the moment.")).toBeVisible();
  reply = done;
  await user.click(send);
  expect(await screen.findByText(/has an account, an email with a link is on its way/)).toHaveTextContent(/^If asha@example.com/);
  expect(sent).toEqual({ email: "asha@example.com" });
});

test("the link from the email sets a new password and ends the login in this browser", async () => {
  const user = userEvent.setup();
  let reply: Reply = { status: 400, data: { new_password: ["This password is too common."] } };
  const sent: unknown[] = [];
  mockApi({
    ...routes, "POST /auth/logout": () => done,
    "POST /auth/password/reset": (request) => {
      sent.push(JSON.parse(request.data));
      return reply;
    },
  });
  renderApp("/reset-password#abc.def"); // Also works for somebody who is logged in here.
  const save = await screen.findByRole("button", { name: "Save the new password" });
  await user.type(screen.getByLabelText("New password"), "kites-are-fun");
  await user.type(screen.getByLabelText("Repeat the new password"), "kites");
  await user.click(save);
  expect(screen.getByText("The two passwords are different.")).toBeVisible();
  expect(sent).toEqual([]);

  await user.type(screen.getByLabelText("Repeat the new password"), "-are-fun");
  await user.click(save);
  expect(await screen.findByText("This password is too common.")).toBeVisible();
  expect(getRefreshToken()).not.toBeNull();
  reply = done;
  await user.click(save);
  expect(await screen.findByText(/Your new password is saved/)).toBeVisible();
  expect(sent[1]).toEqual({ token: "abc.def", new_password: "kites-are-fun" });
  expect(getRefreshToken()).toBeNull();
  await user.click(screen.getByRole("link", { name: "Log in" }));
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
  expect(screen.queryByText(/session has ended/)).not.toBeInTheDocument();
});

test("a used or incomplete reset link leads to a new one", async () => {
  const user = userEvent.setup();
  const calls = mockApi({ "POST /auth/password/reset": () => useless });
  const { unmount } = renderApp("/reset-password", { loggedIn: false });
  expect(screen.getByRole("link", { name: "Ask for a new link" })).toHaveAttribute("href", "/forgot-password");
  expect(calls).toEqual([]);
  unmount();

  renderApp("/reset-password#old", { loggedIn: false });
  await user.type(screen.getByLabelText("New password"), "kites-are-fun");
  await user.type(screen.getByLabelText("Repeat the new password"), "kites-are-fun");
  await user.click(screen.getByRole("button", { name: "Save the new password" }));
  expect(await screen.findByRole("link", { name: "Ask for a new link" })).toBeVisible();
});

test("an address is confirmed by a click, not by opening the page", async () => {
  const user = userEvent.setup();
  let reply: Reply = { status: 500 };
  let sent: unknown;
  const calls = mockApi({
    ...routes,
    "POST /auth/email/confirm": (request) => {
      sent = JSON.parse(request.data);
      return reply;
    },
  });
  renderApp("/confirm-email#a:b:c", { loggedIn: false });
  const confirm = screen.getByRole("button", { name: "Confirm my address" });
  expect(calls).toEqual([]);
  await user.click(confirm);
  expect(await screen.findByRole("alert")).toHaveTextContent("The server could not complete the request");
  reply = done;
  await user.click(confirm);
  expect(await screen.findByText(/Your email address is confirmed/)).toBeVisible();
  expect(sent).toEqual({ token: "a:b:c" });
  expect(screen.getByRole("link", { name: "Log in" })).toBeVisible();
});

test("a useless confirmation link says where to get a new one", async () => {
  const user = userEvent.setup();
  mockApi({ ...routes, "POST /auth/email/confirm": () => useless });
  renderApp("/confirm-email#old");
  await user.click(screen.getByRole("button", { name: "Confirm my address" }));
  expect(await screen.findByRole("link", { name: "Ask for a new link in your profile" })).toHaveAttribute("href", "/profile");
});

test("the dashboard and profile remind of the email, and can send it again", async () => {
  const user = userEvent.setup();
  let reply: Reply = { status: 429, headers: { "retry-after": "60" } };
  const calls = mockApi({ ...routes, "POST /auth/email/resend": () => reply });
  const { unmount } = renderApp("/dashboard");
  expect(await screen.findByText(/Confirm your email address before you apply/)).toHaveTextContent("asha@example.com");
  unmount();

  renderApp("/profile");
  await user.click(await screen.findByRole("button", { name: "Send the link again" }));
  expect(await screen.findByText("Too many attempts. Please try again in 60 seconds.")).toBeVisible();
  reply = done;
  await user.click(screen.getByRole("button", { name: "Send the link again" }));
  expect(await screen.findByText(/We have sent the link again/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Send the link again" })).not.toBeInTheDocument();
  expect(calls.filter((call) => call === "POST /auth/email/resend")).toHaveLength(2);
});

test("applying waits for a confirmed address, which may happen in another tab", async () => {
  let confirmed = false;
  mockApi({ ...routes, "GET /auth/me": () => ({ data: { ...person, email_confirmed: confirmed } }) });
  const { queryClient } = renderApp("/jobs/j1/apply");
  expect(await screen.findByText(/Confirm your email address before you apply/)).toBeVisible();
  expect(screen.queryByRole("button", { name: "Send application" })).not.toBeInTheDocument();
  confirmed = true;
  await queryClient.invalidateQueries({ queryKey: ["profile"], refetchType: "none" });
  fireEvent(window, new Event("visibilitychange")); // The person comes back to this tab.
  await waitFor(() => expect(screen.getByRole("button", { name: "Send application" })).toBeVisible());
});
