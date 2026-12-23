import type { Tokens } from "../api/types";

// The access token lives only in memory, so it is gone after a page reload.
// The refresh token is in sessionStorage: it survives a reload, but not closing the tab.
const REFRESH_KEY = "refresh_token";
let accessToken: string | null = null;
let onEnd: () => void = () => {};

export function getAccessToken(): string | null {
  return accessToken;
}

export function setAccessToken(token: string): void {
  accessToken = token;
}

export function getRefreshToken(): string | null {
  return sessionStorage.getItem(REFRESH_KEY);
}

export function startSession(tokens: Tokens): void {
  accessToken = tokens.access;
  sessionStorage.setItem(REFRESH_KEY, tokens.refresh);
}

export function clearSession(): void {
  accessToken = null;
  sessionStorage.removeItem(REFRESH_KEY);
}

/** Called by the API client when the server no longer accepts this login. */
export function expireSession(): void {
  clearSession();
  onEnd();
}

export function setSessionEndHandler(handler: () => void): void {
  onEnd = handler;
}
