import { useState, type ReactNode } from "react";
import { useNavigate, useParams } from "react-router";
import { useDeleteResume, useResume, useResumeStatus } from "../api/resumes";
import type { Education, Experience, ParsedResume, Project, ResumeSkill } from "../api/types";
import { CompareForm } from "../components/CompareForm";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ProcessingNotice } from "../components/ProcessingNotice";
import { Badge, Button, Card, ErrorState, Loading, PageHeader, SafeLink, StatusBadge } from "../components/ui";
import { categoryName, formatDate, formatFileSize, formatMonths } from "../utils/format";

export default function ResumePage() {
  const { resumeId = "" } = useParams();
  const status = useResumeStatus(resumeId);
  const resume = useResume(resumeId, status.data);
  const remove = useDeleteResume();
  const navigate = useNavigate();
  const [isConfirming, setIsConfirming] = useState(false);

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
          <span className="flex flex-wrap items-center gap-2">
            <StatusBadge status={status.data.status} ready={ready_to_match} />
            Uploaded {formatDate(created_at)}, {formatFileSize(file_size_bytes)}
          </span>
        }
      >
        <Button color="secondary" onClick={() => setIsConfirming(true)}>
          Delete
        </Button>
      </PageHeader>

      <div className="space-y-6">
        <ProcessingNotice item={status.data} what="resume" />
        {ready_to_match && (
          <Card title="Compare with a job">
            <CompareForm resumeId={resumeId} />
          </Card>
        )}
        {ready_to_match && <SkillsCard skills={skills} />}
        {parsed_data && <ParsedResumeCards data={parsed_data} />}
      </div>

      {isConfirming && (
        <ConfirmDialog
          title="Delete this resume?" confirmLabel="Delete resume" busy={remove.isPending} error={remove.error}
          onClose={() => setIsConfirming(false)}
          onConfirm={() => remove.mutate(resumeId, { onSuccess: () => navigate("/resumes") })}
        >
          <p>
            The resume, its match reports and its interviews will disappear from your account. This only hides them: the file and its data
            are <strong>not erased</strong> from the server yet, and there is no undo.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}

function SkillsCard({ skills }: { skills: ResumeSkill[] }) {
  const categories = [...new Set(skills.map((skill) => skill.category))].sort();
  return (
    <Card title={`Skills found (${skills.length})`}>
      {skills.length === 0 && <p className="text-slate-600">No skills from the platform's list were found.</p>}
      <dl className="space-y-4">
        {categories.map((category) => (
          <div key={category}>
            <dt className="mb-2 text-sm font-medium text-slate-600">{categoryName(category)}</dt>
            <dd>
              <ul className="flex flex-wrap gap-2">
                {skills.filter((skill) => skill.category === category).map(({ skill }) => (
                  <li key={skill}>
                    <Badge>{skill}</Badge>
                  </li>
                ))}
              </ul>
            </dd>
          </div>
        ))}
      </dl>
      {skills.length > 0 && (
        <details className="mt-5">
          <summary className="min-h-11 py-2 font-medium text-indigo-700">Show where each skill was found</summary>
          <dl className="mt-2 space-y-3 text-sm">
            {skills.map(({ skill, source }) => (
              <div key={skill}>
                <dt className="font-medium text-slate-900">{skill}</dt>
                <dd className="wrap-anywhere text-slate-600">{source ?? "No source line was saved."}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </Card>
  );
}

function ParsedResumeCards({ data }: { data: ParsedResume }) {
  const { contact } = data;
  const links = [contact.linkedin, contact.github, ...contact.other_links].filter((link) => link !== null);
  return (
    <>
      <div className="grid items-start gap-6 lg:grid-cols-2">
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
        <Card title="Summary">
          <p className="wrap-anywhere text-slate-700">{data.summary ?? "No summary was found."}</p>
        </Card>
      </div>
      <Card title="Experience">
        <p className="mb-4 text-slate-600">
          {data.total_experience_months > 0
            ? `Total: ${formatMonths(data.total_experience_months)}`
            : data.warnings.includes("experience_dates_not_found")
              ? "A work experience section was found, but its dates could not be read."
              : "No work experience was found."}
        </p>
        <ul className="space-y-5">
          {data.experience.map((item, index) => (
            <ExperienceItem key={index} item={item} />
          ))}
        </ul>
      </Card>
      {data.projects.length > 0 && (
        <Card title={`Projects (${data.projects.length})`}>
          <ul className="space-y-6">
            {data.projects.map((project, index) => (
              <ProjectItem key={index} project={project} />
            ))}
          </ul>
        </Card>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-2">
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
      </div>
    </>
  );
}

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm text-slate-600">{label}</dt>
      <dd className="wrap-anywhere text-slate-900">{children}</dd>
    </div>
  );
}

function ExperienceItem({ item }: { item: Experience }) {
  const dates = `${item.start ?? "Unknown"} to ${item.is_current ? "now" : (item.end ?? "unknown")}`;
  return (
    <li>
      <h3 className="font-semibold text-slate-900">{item.title ?? item.heading}</h3>
      <p className="text-sm text-slate-600">
        {[item.organization, dates, formatMonths(item.months)].filter(Boolean).join(" · ")}
      </p>
      <Bullets items={item.description} />
    </li>
  );
}

function ProjectItem({ project }: { project: Project }) {
  return (
    <li>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-semibold wrap-anywhere text-slate-900">{project.name}</h3>
        {project.status && <Badge tone="info">{project.status}</Badge>}
      </div>
      {project.links?.map((link) => (
        <p key={link} className="text-sm">
          <SafeLink url={link} />
        </p>
      ))}
      {project.technologies && project.technologies.length > 0 && (
        <p className="mt-1 text-sm text-slate-600">{project.technologies.join(", ")}</p>
      )}
      <Bullets items={project.description} />
    </li>
  );
}

function EducationItem({ item }: { item: Education }) {
  const dates = [item.start, item.end].filter(Boolean).join(" to ");
  return (
    <li>
      <h3 className="font-semibold text-slate-900">{item.degree ?? item.institution ?? item.text[0]}</h3>
      <p className="text-sm text-slate-600">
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
      {note && <p className="mt-3 text-sm text-slate-600">{note}</p>}
    </Card>
  );
}

function Bullets({ items }: { items: string[] }) {
  if (items.length === 0) return null;
  return (
    <ul className="mt-2 list-disc space-y-1 pl-5 wrap-anywhere text-slate-700">
      {items.map((item, index) => (
        <li key={index}>{item}</li>
      ))}
    </ul>
  );
}
