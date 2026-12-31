import { CalendarClock } from "lucide-react";
import type { Requirement } from "../api/types";
import { plural } from "../utils/format";
import { Badge, Card } from "./ui";

/** The skills and years that were read from a job's text. */
export function RequirementsCard({ requirements, minimumYears }: { requirements: Requirement[]; minimumYears: number | null }) {
  return (
    <Card title="What this job asks for">
      <p className="mb-5 flex items-center gap-2 text-ink-2">
        <CalendarClock aria-hidden="true" className="size-4.5 shrink-0 text-ink-3" />
        <span>Minimum experience: {minimumYears === null ? "not stated" : plural(minimumYears, "year")}</span>
      </p>
      <div className="grid items-start gap-x-8 gap-y-6 md:grid-cols-2">
        <RequirementList title="Required" items={requirements.filter((item) => item.is_required)} />
        <RequirementList title="Preferred" items={requirements.filter((item) => !item.is_required)} />
      </div>
      {requirements.some((item) => item.assumed_required) && (
        <p className="mt-5 text-[13px] text-ink-2">
          “Assumed required” means the job names the skill without saying whether it is required or only preferred.
        </p>
      )}
    </Card>
  );
}

function RequirementList({ title, items }: { title: string; items: Requirement[] }) {
  return (
    <div className="min-w-0">
      <h3 className="border-b border-line pb-2 font-semibold">
        {title} ({items.length})
      </h3>
      {items.length === 0 && <p className="py-3 text-sm text-ink-2">None found.</p>}
      <ul className="divide-y divide-line">
        {items.map((item) => (
          <li key={item.name} className="py-3">
            <span className="flex flex-wrap items-center gap-2 font-medium">
              {item.name}
              {item.assumed_required && <Badge tone="warning">Assumed required</Badge>}
            </span>
            {item.source && <p className="mt-0.5 text-sm wrap-anywhere text-ink-2">“{item.source}”</p>}
          </li>
        ))}
      </ul>
    </div>
  );
}
