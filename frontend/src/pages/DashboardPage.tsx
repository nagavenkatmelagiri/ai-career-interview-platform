import {
  ArrowRight, BriefcaseBusiness, ChartNoAxesColumn, CircleCheck, FileText, FileUp, GitCompareArrows, Lightbulb, MessagesSquare, Play, Plus,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { useProfile } from "../api/account";
import { useInterviews } from "../api/interviews";
import { useJobs } from "../api/jobs";
import { useAllMatches } from "../api/matches";
import { useResume, useResumes } from "../api/resumes";
import type { InterviewListItem, Job, MatchListItem, Page, Profile, Resume, ResumeDetail } from "../api/types";
import { ConfirmEmailNotice } from "../components/ConfirmEmailNotice";
import { GapBars } from "../components/GapBars";
import { InterviewStatusText } from "../components/InterviewStatusText";
import { Meter, Ring } from "../components/Meter";
import { Score } from "../components/Score";
import {
  Badge, ButtonLink, Card, EmptyState, ErrorState, LinkRow, Loading, MoreLink, PageTitle, StatusBadge,
} from "../components/ui";
import { categoryName, EXPERIENCE_LEVELS, formatDate, formatMonths, INTERVIEW_TYPES, plural } from "../utils/format";
import { latestPerJob, summarizeGaps, type GapSummary } from "../utils/gaps";
import { average, bestMatch, countByCategory } from "../utils/summary";

const RECENT = 4;
const MOST_INTERVIEWS = 100; // The most the API sends at once.

/** The part of a query that a card needs to show loading, an error or its content. */
interface CardQuery<T> {
  data?: T;
  error: Error | null;
  refetch: () => unknown;
}

export default function DashboardPage() {
  const profile = useProfile();
  const resumes = useResumes(1, RECENT);
  const jobs = useJobs(1, RECENT);
  const matches = useAllMatches();
  const interviews = useInterviews(1, MOST_INTERVIEWS);
  const newest = resumes.data?.results[0];
  const ready = resumes.data?.results.find((resume) => resume.ready_to_match);
  const readyDetail = useResume(ready?.id ?? "", ready);

  const latest = matches.data && latestPerJob(matches.data);
  const gaps = latest && summarizeGaps(latest);

  return (
    <>
      <Welcome profile={profile.data} />
      {profile.data && !profile.data.email_confirmed && <div className="mb-5"><ConfirmEmailNotice profile={profile.data} /></div>}
      <div className="grid gap-5 lg:grid-cols-12">
        <WithData query={matches} className="lg:col-span-12">
          {(all) =>
            latest && gaps && all.length > 0 ? (
              <>
                <Standing matches={latest} interviews={interviews.data?.results} skillCount={readyDetail.data?.skills.length} />
                <NextStep gap={gaps[0]} jobCount={latest.length} hasInterviews={interviews.data?.count !== 0} />
              </>
            ) : (
              resumes.isPending || jobs.isPending
                ? <Card className="lg:col-span-12"><Loading /></Card>
                : <GettingStarted resumes={resumes.data} jobs={jobs.data} />
            )
          }
        </WithData>
        <QuickActions />
        <Card title="Recent matches" className="lg:col-span-7" action={matches.data && matches.data.length > 0 && <MoreLink to="/matches">All matches</MoreLink>}>
          <WithData query={matches}>{(all) => <RecentMatches matches={all.slice(0, RECENT)} />}</WithData>
        </Card>
        <Card title="Skills to learn" className="lg:col-span-5" action={gaps && gaps.length > 0 && <MoreLink to="/gaps">All gaps</MoreLink>}>
          <WithData query={matches}>{() => <SkillsToLearn gaps={gaps ?? []} jobCount={latest?.length ?? 0} />}</WithData>
        </Card>
        <Card title="Your resume" className="lg:col-span-5" action={newest && <MoreLink to="/resumes">All resumes</MoreLink>}>
          <WithData query={resumes}>
            {() => newest ? <NewestResume resume={newest} detail={newest.id === ready?.id ? readyDetail.data : undefined} /> : (
              <EmptyState title="No resumes yet" icon={FileText}>Upload one to see which skills software reads in it.</EmptyState>
            )}
          </WithData>
        </Card>
        <Card title="Recent interviews" className="lg:col-span-7" action={interviews.data && interviews.data.count > 0 && <MoreLink to="/interviews">All interviews</MoreLink>}>
          <WithData query={interviews}>{({ results }) => <RecentInterviews interviews={results} />}</WithData>
        </Card>
      </div>
    </>
  );
}

/** One failed request must not hide the other cards. */
function WithData<T>({ query, className, children }: { query: CardQuery<T>; className?: string; children: (data: T) => ReactNode }) {
  if (query.data !== undefined) return children(query.data);
  const state = query.error ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : <Loading />;
  return className ? <Card className={className}>{state}</Card> : state;
}

function Welcome({ profile }: { profile?: Profile }) {
  const target = profile?.target_title;
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
      <PageTitle>Dashboard</PageTitle>
      <div className="min-w-0">
        <h1 className="font-display text-[26px] leading-tight font-bold tracking-[-0.025em] wrap-anywhere sm:text-3xl">
          {profile?.first_name ? `Welcome back, ${profile.first_name}` : "Welcome back"}
        </h1>
        <p className="mt-1.5 text-base wrap-anywhere text-ink-2">
          {profile && target
            ? `Your target: ${target}, ${EXPERIENCE_LEVELS[profile.experience_level].toLowerCase()} level.`
            : "Your resumes, matches and interviews in one place."}
        </p>
      </div>
      <ButtonLink to="/matches"><Plus aria-hidden="true" />New comparison</ButtonLink>
    </header>
  );
}

/** Separate real figures, on purpose: one invented "readiness" number would hide what it is made of. */
function Standing({ matches, interviews = [], skillCount }: { matches: MatchListItem[]; interviews?: InterviewListItem[]; skillCount?: number }) {
  const scores = matches.map((match) => match.overall_score);
  const scored = scores.filter((score) => score !== null).length;
  const mean = average(scores);
  const best = bestMatch(matches);
  const results = interviews.filter(({ status, technical_score }) => status === "COMPLETED" && technical_score !== null);

  let title = "Your compared jobs have no score yet";
  if (best && scored === 1) title = `You match ${best.job_title} at ${mean} out of 100`;
  else if (scored > 1) title = `You match ${scored} jobs at ${mean} out of 100 on average`;

  return (
    <section aria-label="Where you stand" className="deep flex flex-wrap items-center gap-x-8 gap-y-6 rounded-[18px] p-6 text-white sm:p-7 lg:col-span-8">
      <Ring value={mean ?? 0} size={152} deep>
        {mean === null ? <span className="max-w-24 text-sm text-deep-ink">Not assessed</span> : (
          <>
            <span className="font-display text-4xl leading-none font-bold tracking-[-0.03em]">{mean}</span>
            <span className="mt-1 text-xs text-deep-ink">{scored === 1 ? "match score" : "average match"}</span>
          </>
        )}
      </Ring>
      <div className="min-w-0 flex-1 basis-72">
        <h2 className="font-display text-[22px] leading-snug font-semibold tracking-[-0.015em] text-balance wrap-anywhere">{title}</h2>
        {scored < matches.length && (
          <p className="mt-1.5 text-sm text-deep-ink">Without a score and left out: {plural(matches.length - scored, "job")}.</p>
        )}
        <dl className="mt-5.5 grid grid-cols-[repeat(auto-fit,minmax(6.75rem,1fr))] gap-x-6 gap-y-4.5">
          {best && <Figure value={best.overall_score} label={`Best match, ${best.job_title}`} />}
          {results.length > 0 && (
            <Figure value={average(results.map((interview) => interview.technical_score))} label={`Average technical score, ${plural(results.length, "interview")}`} />
          )}
          {skillCount !== undefined && <Figure value={skillCount} label="Skills found in your resume" />}
        </dl>
      </div>
    </section>
  );
}

function Figure({ value, label }: { value: number | null; label: string }) {
  return (
    <div className="flex flex-col-reverse justify-end gap-1">
      <dt className="text-sm leading-snug wrap-anywhere text-deep-ink">{label}</dt>
      <dd className="font-display text-[28px] leading-tight font-bold tracking-[-0.02em]">{value}</dd>
    </div>
  );
}

/** What a new person sees instead of empty numbers. */
function GettingStarted({ resumes, jobs }: { resumes?: Page<Resume>; jobs?: Page<Job> }) {
  const hasResume = resumes?.results.some((resume) => resume.ready_to_match) ?? false;
  const hasJob = jobs?.results.some((job) => job.ready_to_match) ?? false;
  const steps = [
    { title: "Upload your resume", text: "A PDF or DOCX. It is read in the background.", isDone: hasResume, to: "/resumes", action: "Upload a resume" },
    { title: "Choose a job", text: "See what each open job asks for.", isDone: hasJob, to: "/jobs", action: "See the jobs" },
    { title: "Compare the two", text: "See your score, your matches and your gaps.", isDone: false, to: "/matches", action: "Compare now" },
  ];
  const current = steps.findIndex((step) => !step.isDone);
  return (
    <section aria-labelledby="start" className="deep rounded-[18px] p-6 text-white sm:p-8 lg:col-span-12">
      <h2 id="start" className="font-display text-2xl leading-snug font-semibold tracking-[-0.015em]">Three steps to your first score</h2>
      <ol className="mt-6 grid gap-6 md:grid-cols-3">
        {steps.map(({ title, text, isDone, to, action }, index) => (
          <li key={title} aria-current={index === current ? "step" : undefined} className="flex gap-3.5">
            <span aria-hidden="true" className={`grid size-9 shrink-0 place-items-center rounded-control font-display font-bold ${index <= current ? "bg-mint text-on-mint" : "bg-deep-track text-deep-ink"}`}>
              {isDone ? <CircleCheck className="size-5" /> : index + 1}
            </span>
            <div>
              <h3 className="font-semibold">{title}{isDone && <span className="font-normal text-deep-ink">, done</span>}</h3>
              <p className="text-sm text-deep-ink">{text}</p>
              {index === current && <ButtonLink to={to} color="mint" className="mt-3.5">{action}<ArrowRight aria-hidden="true" /></ButtonLink>}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function NextStep({ gap, jobCount, hasInterviews }: { gap?: GapSummary; jobCount: number; hasInterviews: boolean }) {
  let step = { title: "Compare one more job", text: "Your compared jobs ask for nothing that is missing in your resume.", to: "/jobs", action: "See the jobs" };
  if (gap) {
    const isRequired = gap.requiredBy.length > 0;
    const count = isRequired ? gap.requiredBy.length : gap.preferredBy.length;
    const jobs = jobCount === 1 ? "The job you compared" : `${count} of your ${jobCount} compared jobs`;
    const verb = `${isRequired ? "require" : "prefer"}${count === 1 ? "s" : ""}`;
    step = {
      title: `Learn ${gap.skill}`, text: `${jobs} ${verb} it, and it was not found in the resume you compared.`,
      to: "/gaps", action: "See all skill gaps",
    };
  } else if (!hasInterviews) {
    step = { title: "Practise an interview", text: "No gaps were found, so prepare to talk about what you know.", to: "/interviews/new", action: "Start an interview" };
  }
  return (
    <Card className="flex flex-col lg:col-span-4">
      <div className="flex items-center gap-2.5 text-copper-strong">
        <span aria-hidden="true" className="grid size-9 place-items-center rounded-control bg-copper-tint">
          <Lightbulb className="size-4.5" strokeWidth={1.75} />
        </span>
        <h2 className="text-sm font-semibold">Most useful next step</h2>
      </div>
      <p className="mt-3 font-display text-[22px] leading-snug font-semibold tracking-[-0.015em] wrap-anywhere">{step.title}</p>
      <p className="mt-2 mb-4.5 text-ink-2">{step.text}</p>
      <ButtonLink to={step.to} color="secondary" className="mt-auto self-start">{step.action}<ArrowRight aria-hidden="true" /></ButtonLink>
    </Card>
  );
}

const ACTIONS: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/resumes", label: "Upload a resume", icon: FileUp },
  { to: "/jobs", label: "See the jobs", icon: BriefcaseBusiness },
  { to: "/matches", label: "Compare a pair", icon: GitCompareArrows },
  { to: "/interviews/new", label: "Practise an interview", icon: MessagesSquare },
];

function QuickActions() {
  return (
    <nav aria-label="Quick actions" className="grid grid-cols-2 gap-3 lg:col-span-12 lg:grid-cols-4">
      {ACTIONS.map(({ to, label, icon: Icon }) => (
        <Link key={to} to={to} className="flex min-h-15 items-center gap-3 rounded-[14px] border border-line bg-surface px-4 py-2 font-semibold transition-colors hover:border-pine hover:bg-sunken">
          <Icon aria-hidden="true" className="size-5 shrink-0 text-pine" strokeWidth={1.75} />
          {label}
        </Link>
      ))}
    </nav>
  );
}

function RecentMatches({ matches }: { matches: MatchListItem[] }) {
  if (matches.length === 0) {
    return <EmptyState title="No matches yet" icon={GitCompareArrows}>Compare a resume with a job to see your score.</EmptyState>;
  }
  return (
    <ul>
      {matches.map((match) => (
        <LinkRow
          key={match.analysis_id} to={`/matches/${match.job_id}/${match.resume_id}`} title={match.job_title}
          detail={[match.company, formatDate(match.compared_at)].filter(Boolean).join(", ")}
          side={
            <span className="flex w-full flex-col gap-2 sm:w-36 sm:items-end">
              <Score value={match.overall_score} />
              {match.overall_score !== null && <span className="w-full"><Meter value={match.overall_score} /></span>}
            </span>
          }
        />
      ))}
    </ul>
  );
}

function SkillsToLearn({ gaps, jobCount }: { gaps: GapSummary[]; jobCount: number }) {
  if (jobCount === 0) return <EmptyState title="No gaps to show yet" icon={ChartNoAxesColumn}>They appear after your first comparison.</EmptyState>;
  if (gaps.length === 0) return <EmptyState title="No gaps found" icon={CircleCheck}>Every recognised skill was found in the compared resume.</EmptyState>;
  return <GapBars gaps={gaps.slice(0, 5)} jobCount={jobCount} />;
}

function NewestResume({ resume, detail }: { resume: Resume; detail?: ResumeDetail }) {
  const SHOWN = 6;
  const parsed = detail?.parsed_data;
  const facts = parsed && [
    parsed.total_experience_months > 0 && `${formatMonths(parsed.total_experience_months)} of work`,
    parsed.projects.length > 0 && plural(parsed.projects.length, "project"),
  ].filter(Boolean).join(", ");
  const categories = countByCategory(detail?.skills ?? []).slice(0, 5);
  return (
    <>
      <ul>
        <LinkRow
          to={`/resumes/${resume.id}`} icon={FileText} title={resume.file_name} detail={facts || `Added ${formatDate(resume.created_at)}`}
          side={<StatusBadge status={resume.status} ready={resume.ready_to_match} />}
        />
      </ul>
      {detail && categories.length > 0 && (
        <>
          <ul className="mt-2.5">
            {categories.map(([category, count]) => (
              <li key={category} className="grid min-h-7 grid-cols-[minmax(0,9rem)_minmax(0,1fr)_1.5rem] items-center gap-3 text-sm">
                <span className="text-ink-2">{categoryName(category)}</span>
                <Meter value={count} maximum={categories[0][1]} />
                <span className="text-right font-semibold tabular-nums">{count}</span>
              </li>
            ))}
          </ul>
          <p className="mt-4 flex flex-wrap gap-1.75 border-t border-line pt-4">
            {detail.skills.slice(0, SHOWN).map(({ skill }) => <Badge key={skill}>{skill}</Badge>)}
            {detail.skills.length > SHOWN && <Badge tone="success">{detail.skills.length - SHOWN} more</Badge>}
          </p>
        </>
      )}
    </>
  );
}

function RecentInterviews({ interviews }: { interviews: InterviewListItem[] }) {
  if (interviews.length === 0) {
    return (
      <EmptyState title="No interviews yet" icon={MessagesSquare}>
        Answer questions about your own projects and see what you missed.
      </EmptyState>
    );
  }
  const open = interviews.find((interview) => interview.status === "IN_PROGRESS");
  return (
    <>
      {open && (
        <div className="mb-2 flex flex-wrap items-center justify-between gap-x-4 gap-y-3 rounded-xl bg-mist px-4 py-3.5">
          <div className="min-w-0 wrap-anywhere">
            <p className="font-semibold">{open.job_title}, {INTERVIEW_TYPES[open.interview_type].toLowerCase()}</p>
            <p className="text-sm text-ink-2">{open.answered_count} of {open.question_count} questions answered</p>
          </div>
          <ButtonLink to={`/interviews/${open.id}`}><Play aria-hidden="true" />Continue</ButtonLink>
        </div>
      )}
      <ul>
        {interviews.filter((interview) => interview !== open).slice(0, RECENT).map((interview) => (
          <LinkRow
            key={interview.id} to={`/interviews/${interview.id}`} title={interview.job_title}
            detail={[INTERVIEW_TYPES[interview.interview_type], interview.company, formatDate(interview.created_at)].filter(Boolean).join(", ")}
            side={<InterviewStatusText interview={interview} />}
          />
        ))}
      </ul>
    </>
  );
}
