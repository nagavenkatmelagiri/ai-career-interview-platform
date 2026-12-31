import type { ReactNode } from "react";
import type { ParsedResume, ResumeSkill } from "../api/types";
import { categoryName, formatMonths, plural } from "../utils/format";
import { countByCategory } from "../utils/summary";
import { Card } from "./ui";

const TOP_AREAS = 3;

/** The main facts at a glance. Everything here was read from the resume; nothing is written by a model. */
export function ResumeOverview({ data, skills }: { data: ParsedResume; skills: ResumeSkill[] | null }) {
  const role = data.experience.find((item) => item.is_current) ?? data.experience[0];
  const education = data.education[0];
  const areas = countByCategory((skills ?? []).filter(({ category }) => category !== "SOFT_SKILL")).slice(0, TOP_AREAS);
  return (
    <Card title="Summary">
      <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-2">
        <Fact label="Work experience">{experience(data)}</Fact>
        {role && (
          <Fact label={role.is_current ? "Current role" : "Latest role"}>
            {[role.title ?? role.heading, role.organization].filter(Boolean).join(", ")}
          </Fact>
        )}
        {areas.length > 0 && (
          <Fact label="Main skill areas">
            {areas.map(([category, count]) => `${categoryName(category)} (${count})`).join(", ")}
          </Fact>
        )}
        {education && (
          <Fact label="Education">
            {[education.degree, education.institution].filter(Boolean).join(", ") || education.text[0]}
          </Fact>
        )}
        {data.projects.length > 0 && <Fact label="Projects">{plural(data.projects.length, "project")}</Fact>}
      </dl>
      {data.summary && (
        <div className="mt-4 border-t border-line pt-4">
          <h3 className="text-[13px] text-ink-3">In your own words</h3>
          <p className="wrap-anywhere text-ink-2">{data.summary}</p>
        </div>
      )}
    </Card>
  );
}

function experience(data: ParsedResume): string {
  if (data.total_experience_months > 0) return formatMonths(data.total_experience_months);
  return data.warnings.includes("experience_dates_not_found") ? "The dates could not be read" : "None found";
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[13px] text-ink-3">{label}</dt>
      <dd className="font-semibold wrap-anywhere">{children}</dd>
    </div>
  );
}
