import type { Query } from "@tanstack/react-query";
import { ApiError } from "./errors";
import type { Page, Processing } from "./types";

const FAST_MS = 1_500;
const SLOW_MS = 5_000;
const BUSY_MS = 30_000; // After "too many requests", the limit has room again within a minute.
const SLOW_AFTER_CHECKS = 20;

export function isFinished(item: Processing): boolean {
  return item.ready_to_match || item.status === "FAILED";
}

/** False when asking again cannot help, a long wait after too many requests, and null when the error does not matter. */
export function pauseAfter(error: unknown): number | false | null {
  if (!(error instanceof ApiError) || error.status === null || error.status >= 500) return null;
  return error.status === 429 ? BUSY_MS : false;
}

/**
 * How long to wait before asking again, or false to stop.
 * TanStack Query also stops by itself when the page is left or the tab is hidden.
 */
export function pollInterval(items: Processing[] | undefined, checks: number, error: unknown): number | false {
  const pause = pauseAfter(error);
  if (pause !== null) return pause;
  if (items && items.every(isFinished)) return false;
  return checks < SLOW_AFTER_CHECKS ? FAST_MS : SLOW_MS;
}

/** How long a list counts as up to date. One with unfinished items is loaded again as soon as it is shown. */
export function listStaleTime({ state }: { state: { data?: Page<Processing> } }): number {
  return state.data?.results.every(isFinished) ? 10_000 : 0;
}

export function pollOne(query: Query<Processing>): number | false {
  const { data, dataUpdateCount, error } = query.state;
  return pollInterval(data && [data], dataUpdateCount, error);
}
