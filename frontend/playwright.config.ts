import path from "node:path";
import { defineConfig } from "@playwright/test";
import { API_PORT, BACKEND, backendEnv, PYTHON, SITE_PORT } from "./e2e/backend";

const manage = path.join(BACKEND, "manage.py");

// Set E2E_SITE to test a site that is already running, such as the Docker version.
const site = process.env.E2E_SITE;

// Otherwise the tests start their own server, worker and website, so the ones used for development are not touched.
export default defineConfig({
  testDir: "e2e",
  globalTeardown: site ? undefined : "./e2e/teardown.ts",
  timeout: 180_000, // The worker loads the embedding model for the first resume.
  expect: { timeout: 15_000 },
  workers: 1,
  reporter: "list",
  use: {
    baseURL: site ?? `http://localhost:${SITE_PORT}`,
    channel: "chrome", // The installed Chrome, so no browser is downloaded.
    actionTimeout: 15_000,
    screenshot: "only-on-failure",
  },
  webServer: site ? undefined : [
    {
      command: `"${PYTHON}" "${manage}" runserver ${API_PORT} --noreload`,
      cwd: BACKEND,
      env: backendEnv,
      url: `http://127.0.0.1:${API_PORT}/api/schema/`,
      reuseExistingServer: false,
    },
    {
      command: `"${PYTHON}" -m celery -A config worker --pool=solo -l info -n browser-test@%h`,
      cwd: BACKEND,
      env: backendEnv,
      wait: { stderr: /ready\./ },
      reuseExistingServer: false,
    },
    {
      command: `npm run build && npx vite preview --port ${SITE_PORT}`,
      env: { API_URL: `http://127.0.0.1:${API_PORT}` },
      url: `http://localhost:${SITE_PORT}`,
      reuseExistingServer: false,
    },
  ],
});
