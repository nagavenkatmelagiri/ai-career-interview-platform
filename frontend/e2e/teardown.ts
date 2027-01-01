import { execFileSync } from "node:child_process";
import { rmSync } from "node:fs";
import path from "node:path";
import { BACKEND, backendEnv, EMAILS, MEDIA, PYTHON } from "./backend";

/** Remove the accounts, rows, files, emails and Redis keys that the tests created. */
export default function teardown() {
  const script = path.join(import.meta.dirname, "cleanup.py");
  const output = execFileSync(PYTHON, ["-X", "utf8", script], { cwd: BACKEND, env: { ...process.env, ...backendEnv } });
  rmSync(MEDIA, { recursive: true, force: true });
  rmSync(EMAILS, { recursive: true, force: true });
  console.log(output.toString().trim());
}
