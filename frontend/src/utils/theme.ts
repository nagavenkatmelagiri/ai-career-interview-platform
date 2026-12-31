import { useSyncExternalStore } from "react";

export type Theme = "light" | "dark";

// The choice stays in this browser. public/theme.js reads it before the page is drawn.
const KEY = "theme";
const EVENT = "themechange";

export function getTheme(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

export function setTheme(theme: Theme): void {
  if (theme === "dark") document.documentElement.dataset.theme = "dark";
  else delete document.documentElement.dataset.theme;
  try {
    localStorage.setItem(KEY, theme);
  } catch {
    // The theme still changes for this visit.
  }
  window.dispatchEvent(new Event(EVENT));
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener(EVENT, onChange);
  return () => window.removeEventListener(EVENT, onChange);
}

export const useTheme = (): Theme => useSyncExternalStore(subscribe, getTheme);
