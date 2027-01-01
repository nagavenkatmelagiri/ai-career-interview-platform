// The page for visitors. Every person, resume, job and score here is invented, and labelled as an example.
import {
  ArrowRight, BriefcaseBusiness, ChevronDown, CircleCheck, CircleDashed, FileText, FileUp, MessagesSquare,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { Brand } from "../components/Brand";
import { GapBlocks, GapLegend, Meter, Ring } from "../components/Meter";
import { Badge, ButtonLink, PageTitle } from "../components/ui";

const SOURCE_CODE = "https://github.com/nagavenkatmelagiri/ai-career-interview-platform";
const CONTENT = "mx-auto max-w-300 px-5 sm:px-6";

export default function LandingPage() {
  return (
    <div>
      <PageTitle>Know why you match a job</PageTitle>
      <a href="#features" className="sr-only z-50 rounded-control bg-surface px-4 py-3 font-semibold shadow-float focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        Skip to content
      </a>
      <Hero />
      <main>
        <Features />
        <Steps />
        <Points />
      </main>
      <section className={`${CONTENT} pt-24 pb-24`}>
        <div className="deep flex flex-wrap items-center justify-between gap-x-12 gap-y-7 rounded-3xl p-8 sm:p-14">
          <h2 className="max-w-[18ch] flex-1 basis-80 font-display text-[clamp(30px,3.6vw,48px)] leading-[1.08] font-bold tracking-[-0.03em] text-balance text-white">
            Bring your resume and pick a job
          </h2>
          <ButtonLink to="/register" color="mint" className="min-h-13 px-6 text-base">
            Check your resume <ArrowRight aria-hidden="true" />
          </ButtonLink>
        </div>
      </section>
      <Footer />
    </div>
  );
}

function Hero() {
  const link = "hidden min-h-11 items-center rounded-control px-3 text-[15px] font-medium text-deep-ink hover:bg-white/10 hover:text-white md:inline-flex";
  return (
    <div className="deep overflow-hidden text-white">
      <div className={CONTENT}>
        <header className="flex items-center justify-between gap-4 py-5">
          <Brand deep />
          <nav aria-label="Site" className="flex items-center gap-1">
            <a href="#features" className={link}>Features</a>
            <a href="#how" className={link}>How it works</a>
            <a href="#score" className={link}>The score</a>
            <ButtonLink to="/login" color="deep" className="border-transparent px-3 whitespace-nowrap">Log in</ButtonLink>
            <ButtonLink to="/register" color="mint" className="whitespace-nowrap max-sm:hidden">Create account</ButtonLink>
          </nav>
        </header>
        <div className="flex flex-wrap items-end justify-between gap-x-12 gap-y-7 pt-12 pb-12 sm:pt-16">
          <h1 className="max-w-175 flex-1 basis-140 font-display text-[clamp(40px,5.4vw,72px)] leading-[1.02] font-bold tracking-[-0.035em] text-balance max-sm:basis-full">
            Know why you match a job before you apply
          </h1>
          <div className="max-w-110 flex-1 basis-80">
            <p className="text-lg leading-normal text-deep-ink">
              CareerAI compares your resume with a job post, shows the line behind every point, and interviews you on what is missing.
            </p>
            <div className="mt-5.5 flex flex-wrap gap-2.5">
              <ButtonLink to="/register" color="mint" className="min-h-12.5 px-5.5 text-base">
                Check your resume <ArrowRight aria-hidden="true" />
              </ButtonLink>
              <a href="#how" className="inline-flex min-h-12.5 items-center rounded-control border border-deep-line px-5 font-semibold hover:bg-white/10">
                See how it works
              </a>
            </div>
          </div>
        </div>
        <ExampleMatch />
      </div>
    </div>
  );
}

const RESUME_LINES: [ReactNode, string][] = [
  [<>Built <mark>REST APIs in Django</mark></>, "Experience, line 1"],
  [<>Moved reports to <mark>PostgreSQL</mark></>, "Experience, line 2"],
  [<>Deployed with <mark>Docker</mark> on a small server</>, "Projects, line 4"],
  ["Led a team of 3 for the final project", "Projects, line 5"],
];
const JOB_LINES: [string, string, boolean][] = [
  ["Django and REST APIs", "Required", true],
  ["PostgreSQL or MySQL", "Required", true],
  ["Docker", "Preferred", true],
  ["Kubernetes", "Required", false],
];

/** An invented resume and job, with a line drawn from each proof to the score. */
function ExampleMatch() {
  return (
    <div className="pb-11">
      <ExampleLabel deep>Invented example: this person, resume, job and score are not real</ExampleLabel>
      <div className="mt-3 grid items-start lg:grid-cols-[minmax(0,1fr)_240px_minmax(0,1fr)]">
        <ExampleCard icon={FileText} title="A resume" detail="example-resume.pdf">
          {RESUME_LINES.map(([text, place]) => (
            <li key={place} className="flex h-16 flex-col justify-center gap-0.5">
              <span className="text-sm">{text}</span>
              <span className="text-xs text-ink-3">{place}</span>
            </li>
          ))}
        </ExampleCard>
        <div className="relative grid h-56 place-items-center lg:h-83.25">
          <Threads />
          <div className="relative rounded-full bg-deep-2 p-2">
            <Ring value={76.4} size={144} deep>
              <span className="font-display text-[42px] leading-none font-bold tracking-[-0.03em]">76.4</span>
              <span className="mt-1 text-xs text-deep-ink">out of 100</span>
            </Ring>
          </div>
        </div>
        <ExampleCard icon={BriefcaseBusiness} title="A job post" detail="Backend developer">
          {JOB_LINES.map(([skill, kind, isMatched]) => (
            <li key={skill} className="flex h-16 items-center justify-between gap-3">
              <span>
                <span className="block text-sm font-semibold">{skill}</span>
                <span className="text-xs text-ink-3">{kind}</span>
              </span>
              {isMatched
                ? <Badge tone="success" icon={CircleCheck}>Matched</Badge>
                : <Badge tone="warning" icon={CircleDashed}>Gap</Badge>}
            </li>
          ))}
        </ExampleCard>
      </div>
    </div>
  );
}

function ExampleCard({ icon: Icon, title, detail, children }: { icon: LucideIcon; title: string; detail: string; children: ReactNode }) {
  return (
    <div className="min-w-0 rounded-card bg-surface px-5.5 pt-5 pb-3 text-ink shadow-2xl">
      <div className="flex items-center gap-2.5 border-b border-line pb-3">
        <Icon aria-hidden="true" className="size-5 text-pine" strokeWidth={1.75} />
        <div>
          <p className="text-sm font-semibold">{title}</p>
          <p className="text-xs text-ink-3">{detail}</p>
        </div>
      </div>
      <ul>{children}</ul>
    </div>
  );
}

/** The lines between the two cards. Each row of the cards is 64 pixels high. */
function Threads() {
  const rows = [109, 173, 237];
  return (
    <svg aria-hidden="true" viewBox="0 0 240 333" fill="none" className="absolute inset-0 hidden size-full lg:block">
      {rows.map((y) => (
        <g key={y}>
          <path d={`M0 ${y}C60 ${y} 60 166 120 166C180 166 180 ${y} 240 ${y}`} pathLength="1" strokeDasharray="1" strokeWidth="2" className="animate-thread stroke-mint" />
          <circle cx="3" cy={y} r="3" className="fill-mint" />
          <circle cx="237" cy={y} r="3" className="fill-mint" />
        </g>
      ))}
      <path d="M240 301C214 301 204 292 190 280" strokeWidth="2" strokeDasharray="4 5" className="stroke-amber" />
      <circle cx="237" cy="301" r="3" className="fill-amber" />
    </svg>
  );
}

function ExampleLabel({ deep = false, children = "Invented example" }: { deep?: boolean; children?: string }) {
  return (
    <p className={`w-fit rounded-[7px] border px-2.25 py-0.75 text-xs font-semibold ${deep ? "border-deep-line text-deep-ink" : "border-line text-ink-2"}`}>
      {children}
    </p>
  );
}

function SectionTitle({ children }: { children: string }) {
  return (
    <h2 className="max-w-[18ch] font-display text-[clamp(30px,3.4vw,44px)] leading-[1.1] font-bold tracking-[-0.03em] text-balance">
      {children}
    </h2>
  );
}

function Features() {
  return (
    <section id="features" className={`${CONTENT} scroll-mt-4 pt-24`}>
      <SectionTitle>Feedback you can check, line by line</SectionTitle>
      <div className="mt-10 grid gap-5 lg:grid-cols-12">
        <Feature wide title="A score with its working shown" text="Three parts add up to 100. Each one says what was counted and what was not.">
          <div className="space-y-4.5">
            {EXAMPLE_PARTS.map(({ name, points, maximum, detail }) => (
              <div key={name}>
                <p className="mb-1.75 flex justify-between gap-3 text-sm">
                  <span className="font-semibold">{name}</span>
                  <span className="tabular-nums">{points} of {maximum}</span>
                </p>
                <Meter value={points} maximum={maximum} className="h-2.5" />
                <p className="mt-1.75 text-[13px] text-ink-3">{detail}</p>
              </div>
            ))}
          </div>
        </Feature>
        <Feature title="Gaps in the order to fix them" text="See which missing skills come up in most of the jobs you saved.">
          <ul className="space-y-3">
            {EXAMPLE_GAPS.map(([skill, required, preferred]) => (
              <li key={skill} className="grid grid-cols-[6.5rem_minmax(0,1fr)] items-center gap-3.5 text-sm font-medium">
                <span>{skill}<span className="sr-only">: required by {required} and preferred by {preferred} of 4 jobs</span></span>
                <GapBlocks required={required} preferred={preferred} total={4} />
              </li>
            ))}
          </ul>
          <div className="mt-4"><GapLegend /></div>
        </Feature>
        <Feature title="See what software reads in your resume" text="Upload a PDF or DOCX and see the skills, projects and dates that were found, with the source line for each skill.">
          <div className="flex flex-wrap gap-2">
            {["Python", "Django", "PostgreSQL", "Docker", "React", "Git"].map((skill) => <Badge key={skill} tone="success">{skill}</Badge>)}
          </div>
          <p className="mt-3.5 border-t border-line pt-3.5 text-sm text-ink-2">
            <strong className="font-semibold text-ink">Docker</strong> was found in “Deployed with <mark>Docker</mark> on a small server”
          </p>
        </Feature>
        <Feature
          wide title="Interviews about your own projects"
          text="Technical answers are checked against expected points. Behavioural answers get feedback on the story you told, and no score."
        >
          <div className="rounded-xl bg-paper p-5">
            <p className="font-display text-[17px] leading-snug font-semibold">How would you stop two requests from booking the same seat?</p>
            <ul className="mt-3.5 space-y-2.25 text-sm">
              {EXAMPLE_POINTS.map(([point, isCovered]) => (
                <li key={point} className="flex gap-2.5">
                  {isCovered
                    ? <CircleCheck aria-hidden="true" className="size-4.5 shrink-0 text-pine" />
                    : <CircleDashed aria-hidden="true" className="size-4.5 shrink-0 text-copper" />}
                  <span>{point}<span className="text-ink-2">, {isCovered ? "covered" : "missed"}</span></span>
                </li>
              ))}
            </ul>
          </div>
        </Feature>
      </div>
    </section>
  );
}

const EXAMPLE_PARTS = [
  { name: "Technical skills", points: 52, maximum: 65, detail: "5 of 6 required and 2 of 3 preferred skills" },
  { name: "Experience", points: 17.7, maximum: 25, detail: "1 year 5 months of the 2 years asked for" },
  { name: "Soft skills", points: 6.7, maximum: 10, detail: "2 of 3 found in the resume" },
];
const EXAMPLE_GAPS: [string, number, number][] = [["Kubernetes", 3, 0], ["AWS", 2, 1], ["Redis", 1, 1], ["GraphQL", 0, 1], ["Terraform", 0, 1]];
const EXAMPLE_POINTS: [string, boolean][] = [
  ["Uses a database transaction", true], ["Locks the row or adds a unique rule", true], ["Explains what the second person sees", false],
];

function Feature({ title, text, wide = false, children }: { title: string; text: string; wide?: boolean; children: ReactNode }) {
  return (
    <article className={`flex min-w-0 flex-col rounded-[18px] border border-line bg-surface p-6 sm:p-7 ${wide ? "lg:col-span-7" : "lg:col-span-5"}`}>
      <h3 className="font-display text-[22px] leading-tight font-semibold tracking-[-0.015em]">{title}</h3>
      <p className="mt-2 mb-5 max-w-[54ch] text-base text-ink-2">{text}</p>
      <div className="mt-auto">
        <div className="mb-3.5"><ExampleLabel /></div>
        {children}
      </div>
    </article>
  );
}

const STEPS: { icon: LucideIcon; title: string; text: string }[] = [
  { icon: FileUp, title: "Upload your resume", text: "Drop in a PDF or DOCX. It is read in the background, and the page updates when it is ready." },
  { icon: BriefcaseBusiness, title: "Choose a job", text: "Pick one of the open jobs. Its required and preferred skills are listed, so you can see what it really asks for." },
  { icon: MessagesSquare, title: "Practise the interview", text: "Answer three to eight questions by typing, then read what you covered and what you missed." },
];

function Steps() {
  return (
    <section id="how" className={`${CONTENT} scroll-mt-4 pt-26`}>
      <SectionTitle>From resume to rehearsed answer</SectionTitle>
      <ol className="mt-10 grid gap-x-6 gap-y-8 md:grid-cols-3">
        {STEPS.map(({ icon: Icon, title, text }, index) => (
          <li key={title}>
            <div aria-hidden="true" className="mb-3.5 flex items-center gap-3">
              <span className="grid size-12 shrink-0 place-items-center rounded-[14px] bg-mist text-pine-strong">
                <Icon className="size-5.5" strokeWidth={1.75} />
              </span>
              {index < STEPS.length - 1 && <span className="hidden h-0.5 flex-1 bg-line md:block" />}
            </div>
            <h3 className="font-display text-xl font-semibold">{title}</h3>
            <p className="mt-2 max-w-[36ch] text-base text-ink-2">{text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Points() {
  const block = "flex min-w-0 flex-col gap-1.5 rounded-xl p-5";
  const number = "font-display text-4xl leading-none font-bold tracking-[-0.03em]";
  return (
    <section id="score" className={`${CONTENT} scroll-mt-4 pt-26`}>
      <div className="flex flex-wrap items-end justify-between gap-x-12 gap-y-4">
        <SectionTitle>How the 100 points are shared</SectionTitle>
        <p className="max-w-115 flex-1 basis-80 text-base text-ink-2">
          The score is arithmetic, not a guess by an AI model. It compares texts, so it cannot tell you whether you will be hired.
        </p>
      </div>
      <dl className="mt-8 grid gap-1 lg:grid-cols-[65fr_25fr_minmax(9rem,10fr)]">
        <div className={`${block} bg-[#075e46] text-white`}>
          <dd className={number}>65</dd>
          <dt className="font-semibold">Technical skills</dt>
          <dd className="text-sm">A required skill counts twice as much as a preferred one.</dd>
        </div>
        <div className={`${block} bg-[#0b7a5c] text-white`}>
          <dd className={number}>25</dd>
          <dt className="font-semibold">Experience</dt>
          <dd className="text-sm">Your years against the years asked for.</dd>
        </div>
        <div className={`${block} bg-mist text-pine-strong`}>
          <dd className={number}>10</dd>
          <dt className="font-semibold">Soft skills</dt>
          <dd className="text-sm">Such as teamwork.</dd>
        </div>
      </dl>
      <details className="group mt-4 max-w-2xl text-ink-2">
        <summary className="inline-flex min-h-11 list-none items-center gap-1.5 font-semibold text-pine hover:text-pine-strong [&::-webkit-details-marker]:hidden">
          What if a job names no years or no soft skills?
          <ChevronDown aria-hidden="true" className="size-4 transition-transform group-open:rotate-180" />
        </summary>
        <p>That part is not assessed, and its points are shared between the other parts. The report says so.</p>
      </details>
    </section>
  );
}

function Footer() {
  const link = "inline-flex min-h-11 items-center text-[15px] text-ink-2 hover:text-ink hover:underline";
  return (
    <footer className="border-t border-line bg-surface">
      <div className={`${CONTENT} flex flex-wrap justify-between gap-x-12 gap-y-7 py-10`}>
        <div className="max-w-[44ch] flex-1 basis-70">
          <Brand />
          <p className="mt-3 text-sm text-ink-2">
            An AI model writes the technical questions and checks the answers. It can be wrong, so use the feedback for practice.
          </p>
        </div>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-7">
          <a href="#features" className={link}>Features</a>
          <a href="#how" className={link}>How it works</a>
          <a href="#score" className={link}>The score</a>
          <a href={SOURCE_CODE} rel="noopener" className={link}>Source code</a>
          <Link to="/privacy" className={link}>Privacy</Link>
          <Link to="/terms" className={link}>Terms of use</Link>
        </nav>
      </div>
    </footer>
  );
}
