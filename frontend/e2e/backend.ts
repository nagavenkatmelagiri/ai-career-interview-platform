// How the browser tests run the real backend, apart from the one used for development.
import os from "node:os";
import path from "node:path";

export const API_PORT = 8011;
export const SITE_PORT = 4183;
export const BACKEND = path.resolve(import.meta.dirname, "../../backend");
export const PYTHON = path.join(BACKEND, process.platform === "win32" ? "venv/Scripts/python.exe" : "venv/bin/python");
export const MEDIA = path.join(os.tmpdir(), "career-browser-test-media");
export const EMAILS = path.join(os.tmpdir(), "career-browser-test-emails");

// The database is shared, so test accounts have their own kind of address and are removed at the end.
export const backendEnv = {
  REDIS_URL: "redis://127.0.0.1:6379/9",
  CELERY_QUEUE: "browser-test",
  MEDIA_ROOT: MEDIA,
  EMAIL_HOST: "", // Never a real mail server, whatever the .env file says.
  EMAIL_FILE_PATH: EMAILS,
  SITE_URL: `http://localhost:${SITE_PORT}`,
};
