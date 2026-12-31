import type { ApplicationStatus } from "../api/types";
import { Badge, type Tone } from "./ui";

const STATUS_TONES: Record<ApplicationStatus, Tone> = { APPLIED: "info", SHORTLISTED: "success", REJECTED: "neutral" };

/** `names` says how to call each status, because applicants and administrators read different words. */
export function ApplicationBadge({ status, names }: { status: ApplicationStatus; names: Record<ApplicationStatus, string> }) {
  return <Badge tone={STATUS_TONES[status]}>{names[status]}</Badge>;
}
