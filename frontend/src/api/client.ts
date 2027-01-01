import axios, { isAxiosError } from "axios";
import { expireSession, getAccessToken, getRefreshToken, setAccessToken } from "../auth/session";
import { ApiError, toApiError } from "./errors";

// Adds our own flag to the type Axios uses for request settings.
declare module "axios" {
  interface InternalAxiosRequestConfig {
    alreadyRetried?: boolean;
  }
}

const BASE_URL = "/api/v1";
const PUBLIC_PATHS = [
  "/auth/register", "/auth/token", "/auth/logout", "/auth/password/forgot", "/auth/password/reset", "/auth/email/confirm",
];

export const http = axios.create({ baseURL: BASE_URL, timeout: 30_000 });

http.interceptors.request.use(async (config) => {
  if (PUBLIC_PATHS.includes(config.url ?? "")) return config;
  // After a page reload only the refresh token is left.
  const token = getAccessToken() ?? (await refreshAccessToken());
  config.headers.Authorization = `Bearer ${token}`;
  return config;
});

http.interceptors.response.use(undefined, async (error: unknown) => {
  if (!isAxiosError(error) || error.response?.status !== 401) throw toApiError(error);
  const request = error.config;
  if (!request || PUBLIC_PATHS.includes(request.url ?? "")) throw toApiError(error);
  if (request.alreadyRetried) {
    expireSession();
    throw toApiError(error);
  }

  request.alreadyRetried = true;
  const current = getAccessToken();
  // Another request may have renewed the token while this one was on its way.
  const usedOldToken = current !== null && request.headers.Authorization !== `Bearer ${current}`;
  if (!usedOldToken) await refreshAccessToken();
  return http(request);
});

let refreshing: Promise<string> | null = null;

/** Get a new access token. Requests that fail together share one call. */
function refreshAccessToken(): Promise<string> {
  refreshing ??= requestAccessToken().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function requestAccessToken(): Promise<string> {
  const refresh = getRefreshToken();
  if (!refresh) throw new ApiError("Please log in again.", 401);
  try {
    const { data } = await axios.post<{ access: string }>(`${BASE_URL}/auth/token/refresh`, { refresh }, { timeout: 30_000 });
    // The person may have logged out while waiting.
    if (getRefreshToken() !== refresh) throw new ApiError("Please log in again.", 401);
    setAccessToken(data.access);
    return data.access;
  } catch (error) {
    const problem = toApiError(error);
    // Only a clear "no" ends the session. A network problem does not.
    if (problem.status === 401 && getRefreshToken() === refresh) expireSession();
    throw problem;
  }
}
