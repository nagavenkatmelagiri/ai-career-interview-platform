import { beforeEach, expect, test, vi } from "vitest";
import { clearSession, getAccessToken, getRefreshToken, setSessionEndHandler, startSession } from "../auth/session";
import { mockApi, type Reply } from "../test/api";
import { http } from "./client";
import { ApiError } from "./errors";

const REFRESH = "POST /auth/token/refresh";
const unauthorized: Reply = { status: 401, data: { detail: "Token expired.", code: "token_not_valid" } };
const onEnd = vi.fn();

beforeEach(() => {
  onEnd.mockClear();
  setSessionEndHandler(onEnd);
  startSession({ access: "old", refresh: "refresh-1" });
});

/** Answers only requests that carry the new token. */
const needsNewToken = (request: { headers: { Authorization?: unknown } }): Reply =>
  request.headers.Authorization === "Bearer new" ? { data: "ok" } : unauthorized;

const failure = async (request: Promise<unknown>): Promise<ApiError> => {
  const error = await request.then(() => null, (reason: unknown) => reason);
  if (!(error instanceof ApiError)) throw new Error("Expected an ApiError");
  return error;
};

test("requests that fail together share one refresh and are sent again", async () => {
  const calls = mockApi({ "GET /a": needsNewToken, "GET /b": needsNewToken, [REFRESH]: () => ({ data: { access: "new" } }) });
  const answers = await Promise.all([http.get("/a"), http.get("/b"), http.get("/a")]);
  expect(answers.map((answer) => answer.data)).toEqual(["ok", "ok", "ok"]);
  expect(calls.filter((call) => call === REFRESH)).toHaveLength(1);
  expect(onEnd).not.toHaveBeenCalled();
});

test("a late 401 for the old token uses the new token without another refresh", async () => {
  let release = () => {};
  const waiting = new Promise<void>((resolve) => (release = resolve));
  const calls = mockApi({
    "GET /fast": needsNewToken,
    "GET /slow": async (request) => {
      if (request.headers.Authorization === "Bearer old") await waiting;
      return needsNewToken(request);
    },
    [REFRESH]: () => ({ data: { access: "new" } }),
  });
  const slow = http.get("/slow");
  await http.get("/fast");
  release();
  expect((await slow).data).toBe("ok");
  expect(calls.filter((call) => call === REFRESH)).toHaveLength(1);
});

test("after a page reload the refresh token is enough", async () => {
  clearSession();
  sessionStorage.setItem("refresh_token", "refresh-1");
  const calls = mockApi({ "GET /a": needsNewToken, [REFRESH]: () => ({ data: { access: "new" } }) });
  await http.get("/a");
  expect(calls).toEqual([REFRESH, "GET /a"]);
});

test("the session ends when the refresh token is refused", async () => {
  mockApi({ "GET /a": () => unauthorized, [REFRESH]: () => unauthorized });
  expect((await failure(http.get("/a"))).status).toBe(401);
  expect(onEnd).toHaveBeenCalledOnce();
  expect([getAccessToken(), getRefreshToken()]).toEqual([null, null]);
});

test("the session ends when even a new token is refused, without looping", async () => {
  const calls = mockApi({ "GET /a": () => unauthorized, [REFRESH]: () => ({ data: { access: "new" } }) });
  await failure(http.get("/a"));
  expect(calls).toEqual(["GET /a", REFRESH, "GET /a"]);
  expect(onEnd).toHaveBeenCalledOnce();
});

test.each([{ status: 503 }, { status: 429, headers: { "retry-after": "20" } }])(
  "a refresh problem with status $status does not log the person out",
  async (reply) => {
    mockApi({ "GET /a": () => unauthorized, [REFRESH]: () => reply });
    await failure(http.get("/a"));
    expect(onEnd).not.toHaveBeenCalled();
    expect(getRefreshToken()).toBe("refresh-1");
  },
);

test("logging out during a refresh does not bring the session back", async () => {
  mockApi({
    "GET /a": () => unauthorized,
    [REFRESH]: () => {
      clearSession();
      return { data: { access: "new" } };
    },
  });
  await failure(http.get("/a"));
  expect(getAccessToken()).toBeNull();
});

test("a wrong password is reported without a refresh", async () => {
  const calls = mockApi({ "POST /auth/token": () => ({ status: 401, data: { detail: "Wrong.", code: "invalid_credentials" } }) });
  expect((await failure(http.post("/auth/token", {}))).message).toBe("Wrong.");
  expect(calls).toEqual(["POST /auth/token"]);
});

test("the tokens never reach localStorage", () => {
  expect(localStorage).toHaveLength(0);
  expect(Object.values({ ...sessionStorage })).toEqual(["refresh-1"]);
});

test.each<[string, Reply, Partial<ApiError>]>([
  ["a coded error", { status: 409, data: { detail: "Still busy.", code: "job_processing" } }, { message: "Still busy.", code: "job_processing" }],
  ["field errors", { status: 400, data: { email: ["Bad.", "Worse."] } }, { fieldErrors: { email: "Bad. Worse." } }],
  ["a short wait", { status: 429, headers: { "retry-after": "20" } }, { message: "Too many attempts. Please try again in 20 seconds." }],
  ["a long wait", { status: 429, headers: { "retry-after": "3000" } }, { message: "Too many attempts. Please try again in 50 minutes." }],
  ["an unknown wait", { status: 429 }, { message: "Too many attempts. Please try again later." }],
  ["an HTML error page", { status: 502, data: "<html>secret</html>" }, { message: "The server could not complete the request. Please try again later." }],
])("explains %s", async (_, reply, expected) => {
  mockApi({ "GET /a": () => reply });
  expect(await failure(http.get("/a"))).toMatchObject(expected);
});

test("explains an unreachable server", async () => {
  mockApi({});
  expect(await failure(http.get("/a"))).toMatchObject({ status: null, message: expect.stringContaining("Could not reach the server") });
});
