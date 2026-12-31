import { ChevronDown, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useNavigate, useParams } from "react-router";
import { useDeleteResume, useResume, useResumeStatus, useRetryResume } from "../api/resumes";
import type { Education, Experience, ParsedResume, Project, ResumeSkill } from "../api/types";
import { CompareForm } from "../components/CompareForm";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { Meter } from "../components/Meter";
import { ProcessingNotice } from "../components/ProcessingNotice";
import { Quote } from "../components/Quote";
import { ResumeOverview } from "../components/ResumeOverview";
import { SuggestedJobs } from "../components/SuggestedJobs";
import { useToast } from "../components/toast-context";
import { Badge, Button, Card, ErrorState, Loading, PageHeader, SafeLink, StatusBadge } from "../components/ui";
import { categoryName, formatDate, formatFileSize, formatMonths } from "../utils/format";
import { countByCategory } from "../utils/summary";

export default function ResumePage() {
  const { resumeId = "" } = useParams();
  const status = useResumeStatus(resumeId);
  const resume = useResume(resumeId, status.data);
  const remove = useDeleteResume();
  const retry = useRetryResume(resumeId);
  const navigate = useNavigate();
  const showToast = useToast();
  const [isConfirming, setIsConfirming] = useState(false);

  function handleDeleted() {
    showToast("Resume deleted");
    navigate("/resumes");
  }

  const error = status.error ?? resume.error;
  if (error) return <ErrorState error={error} onRetry={() => void Promise.all([status.refetch(), resume.refetch()])} />;
  if (!status.data || !resume.data) return <Loading />;

  const { file_name, created_at, file_size_bytes, parsed_data, skills } = resume.data;
  const { ready_to_match } = status.data;
  return (
    <>
      <PageHeader
        title={file_name}
        intro={
          <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5">
            <StatusBadge status={status.data.status} ready={ready_to_match} />
            Uploaded {formatDate(created_at)}, {formatFileSize(file_size_bytes)}
          </span>
        }
      >
        <Button color="dangerOutline" onClick={() => setIsConfirming(true)}>
          <Trash2 aria-hidden="true" />
          Delete
        </Button>
      </PageHeader>

      <div className="space-y-5">
        <ProcessingNotice item={status.data} what="resume" retry={retry} />
        <div className="grid items-start gap-5 lg:grid-cols-12">
          <div className="min-w-0 space-y-5 lg:col-span-8">
            {parsed_data && <ResumeOverview data={parsed_data} skills={ready_to_match ? skills : null} />}
            {ready_to_match && <SuggestedJobs resumeId={resumeId} />}
            {ready_to_match && <SkillsCard skills={skills} />}
            {parsed_data && <WorkCards data={parsed_data} />}
          </div>
          <div className="min-w-0 space-y-5 lg:col-span-4">
            {ready_to_match && (
              <Card title="Compare with any job">
                <CompareForm resumeId={resumeId} />
              </Card>
            )}
            {parsed_data && <PersonCards data={parsed_data} />}
          </div>
        </div>
      </div>

      {isConfirming && (
        <ConfirmDialog
          title="Delete this resume?" confirmLabel="Delete resume" busy={remove.isPending} error={remove.error}
          onClose={() => setIsConfirming(false)}
          onConfirm={() => remove.mutate(resumeId, { onSuccess: handleDeleted })}
        >
          <p>
            The uploaded file, everything read from it, its match reports and its interviews will be{" "}
            <strong>erased permanently</strong>. This cannot be undone.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}

function SkillsCard({ skills }: { skills: ResumeSkill[] }) {
  const categories = countByCategory(skills);
  return (
    <Card title={`Skills found (${skills.length})`}>
      {skills.length === 0 && <p className="text-ink-2">No skills from the platform's list were found.</p>}
      <dl className="divide-y divide-line">
        {categories.map(([category, count]) => (
          <div key={category} className="grid gap-x-6 gap-y-2.5 py-4 first:pt-1 sm:grid-cols-[11rem_minmax(0,1fr)]">
            <dt className="text-sm font-semibold">
              <span className="mb-2 flex justify-between gap-3">
                {categoryName(category)} <span className="text-ink-2 tabular-nums">{count}</span>
              </span>
              <Meter value={count} maximum={categories[0][1]} className="h-1.5" />
            </dt>
            <dd>
              <ul className="flex flex-wrap gap-2">
                {skills.filter((skill) => skill.category === category).map(({ skill }) => (
                  <li key={skill}>
                    <Badge tone="success">{skill}</Badge>
                  </li>
                ))}
              </ul>
            </dd>
          </div>
        ))}
      </dl>
      {skills.length > 0 && (
        <details className="group border-t border-line pt-2">
          <summary className="inline-flex min-h-11 list-none items-center gap-1.5 font-semibold text-pine hover:text-pine-strong [&::-webkit-details-marker]:hidden">
            Show where each skill was found
            <ChevronDown aria-hidden="true" className="size-4 transition-transform group-open:rotate-180" />
          </summary>
          <dl className="divide-y divide-line text-sm">
            {skills.map(({ skill, source }) => (
              <div key={skill} className="grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[11rem_minmax(0,1fr)]">
                <dt className="font-semibold">{skill}</dt>
                <dd className="wrap-anywhere text-ink-2">
                  {source ? <Quote text={source} terms={[skill]} /> : "No source line was saved."}
                </dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </Card>
  );
}

function WorkCards({ data }: { data: ParsedResume }) {
  return (
    <>
      <Card title="Experience" action={data.total_experience_months > 0 && <Badge>{`Total: ${formatMonths(data.total_experience_months)}`}</Badge>}>
        {data.total_experience_months === 0 && (
          <p className="text-ink-2">
            {data.warnings.includes("experience_dates_not_found")
              ? "A work experience section was found, but its dates could not be read."
              : "No work experience was found."}
          </p>
        )}
        {/* A line with a dot for each position, newest first as in the resume. */}
        <ol>
          {data.experience.map((item, index) => (
            <ExperienceItem key={index} item={item} />
          ))}
        </ol>
      </Card>
      {data.projects.length > 0 && (
        <Card title={`Projects (${data.projects.length})`}>
          <ul className="divide-y divide-line">
            {data.projects.map((project, index) => (
              <ProjectItem key={index} project={project} />
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

function PersonCards({ data }: { data: ParsedResume }) {
  const { contact } = data;
  const links = [contact.linkedin, contact.github, ...contact.other_links].filter((link) => link !== null);
  return (
    <>
      <Card title="Contact">
        <dl className="space-y-3">
          <Detail label="Name">{contact.name ?? "Not found"}</Detail>
          <Detail label="Email">{contact.email ?? "Not found"}</Detail>
          <Detail label="Phone">{contact.phone ?? "Not found"}</Detail>
          {links.length > 0 && (
            <Detail label="Links">
              <ul className="space-y-1">
                {links.map((link) => (
                  <li key={link}>
                    <SafeLink url={link} />
                  </li>
                ))}
              </ul>
            </Detail>
          )}
        </dl>
      </Card>
      {data.education.length > 0 && (
        <Card title="Education">
          <ul className="space-y-4">
            {data.education.map((item, index) => (
              <EducationItem key={index} item={item} />
            ))}
          </ul>
        </Card>
      )}
      <ListCard title="Certifications" items={data.certifications} />
      <ListCard title="Achievements" items={data.achievements} />
      <ListCard title="Languages" items={data.languages} />
      <ListCard title="Coursework" items={data.coursework ?? []} note="Coursework is not counted as a skill." />
      <ListCard title="Coding practice" items={data.coding_practice ?? []} />
    </>
  );
}

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-[13px] text-ink-3">{label}</dt>
      <dd className="wrap-anywhere">{children}</dd>
    </div>
  );
}

function ExperienceItem({ item }: { item: Experience }) {
  const dates = `${item.start ?? "Unknown"} to ${item.is_current ? "now" : (item.end ?? "unknown")}`;
  return (
    <li className="group relative pb-6 pl-7 last:pb-0">
      <span aria-hidden="true" className="absolute top-2 bottom-[-0.5rem] left-[5px] w-0.5 bg-line group-last:hidden" />
      <span aria-hidden="true" className={`absolute top-1.5 left-0 size-3 rounded-full border-2 border-pine ${item.is_current ? "bg-pine" : "bg-surface"}`} />
      <h3 className="font-semibold wrap-anywhere">{item.title ?? item.heading}</h3>
      <p className="text-sm wrap-anywhere text-ink-2">
        {[item.organization, dates, formatMonths(item.months)].filter(Boolean).join(" · ")}
      </p>
      <Bullets items={item.description} />
    </li>
  );
}

function ProjectItem({ project }: { project: Project }) {
  return (
    <li className="py-4.5 first:pt-0 last:pb-0">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-semibold wrap-anywhere">{project.name}</h3>
        {project.status && <Badge tone="info">{project.status}</Badge>}
      </div>
      {project.links?.map((link) => (
        <p key={link} className="text-sm">
          <SafeLink url={link} />
        </p>
      ))}
      <Bullets items={project.description} />
      {project.technologies && project.technologies.length > 0 && (
        <ul aria-label="Technologies" className="mt-3 flex flex-wrap gap-1.5">
          {project.technologies.map((name) => <li key={name}><Badge>{name}</Badge></li>)}
        </ul>
      )}
    </li>
  );
}

function EducationItem({ item }: { item: Education }) {
  const dates = [item.start, item.end].filter(Boolean).join(" to ");
  return (
    <li>
      <h3 className="font-semibold wrap-anywhere">{item.degree ?? item.institution ?? item.text[0]}</h3>
      <p className="text-sm wrap-anywhere text-ink-2">
        {[item.degree && item.institution, dates, item.grade && `Grade: ${item.grade}`].filter(Boolean).join(" · ")}
      </p>
    </li>
  );
}

function ListCard({ title, items, note }: { title: string; items: string[]; note?: string }) {
  if (items.length === 0) return null;
  return (
    <Card title={title}>
      <Bullets items={items} />
      {note && <p className="mt-3 text-[13px] text-ink-3">{note}</p>}
    </Card>
  );
}

function Bullets({ items }: { items: string[] }) {
  if (items.length === 0) return null;
  return (
    <ul className="mt-2 list-disc space-y-1 pl-5 wrap-anywhere text-ink-2 marker:text-ink-3">
      {items.map((item, index) => (
        <li key={index}>{item}</li>
      ))}
    </ul>
  );
}
