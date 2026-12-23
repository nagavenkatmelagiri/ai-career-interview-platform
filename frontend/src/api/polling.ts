import type { Query } from "@tanstack/react-query";
import { ApiError } from "./errors";
import type { Page, Processing } from "./types";

const FAST_MS = 1_500;
const SLOW_MS = 5_000;
const SLOW_AFTER_CHECKS = 20;

export function isFinished(item: Processing): boolean {
  return item.ready_to_match || item.status === "FAILED";
}

/**
 * How long to wait before asking again, or false to stop.
 * TanStack Query also stops by itself when the page is left or the tab is hidden.
 */
export function pollInterval(items: Processing[] | undefined, checks: number, error: unknown): number | false {
  if (error instanceof ApiError && error.status !== null && error.status < 500) return false;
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
