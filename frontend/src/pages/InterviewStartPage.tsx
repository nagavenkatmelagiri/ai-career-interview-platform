import { Clock, Keyboard, ListChecks, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { useStartInterview } from "../api/interviews";
import type { InterviewType } from "../api/types";
import { SelectField } from "../components/Field";
import { PairForm } from "../components/PairForm";
import { Card, PageHeader } from "../components/ui";

const TYPES: { value: InterviewType; label: string; help: string }[] = [
  { value: "MIXED", label: "Mixed", help: "About three technical questions for every two behavioural ones." },
  { value: "TECHNICAL", label: "Technical", help: "About your projects, your skills and skills the job asks for. Scored." },
  { value: "BEHAVIORAL", label: "Behavioural", help: "“Tell me about a time…” questions. You get feedback, but no score." },
];
const COUNTS = [3, 4, 5, 6, 7, 8];
const FACTS: { icon: LucideIcon; title: string; text: string }[] = [
  { icon: Keyboard, title: "One question at a time", text: "You answer by typing and read the feedback before the next question." },
  { icon: Clock, title: "No time limit", text: "Unsent answers stay in this browser tab until you log out." },
  { icon: ListChecks, title: "A report at the end", text: "It shows what you covered, what you missed and what to study." },
];

export default function InterviewStartPage() {
  const start = useStartInterview();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [type, setType] = useState<InterviewType>("MIXED");
  const [count, setCount] = useState(5);

  return (
    <>
      <PageHeader title="New interview" intro="Practise for one job. Questions that the administrator added for it come first; the others are about your resume and the job." back={{ to: "/interviews", label: "All interviews" }} />
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <PairForm
            suggested={{ resumeId: params.get("resume"), jobId: params.get("job") }}
            submitLabel="Start interview"
            busy={start.isPending}
            error={start.error}
            onSubmit={({ resumeId, jobId }) =>
              start.mutate(
                { resume_id: resumeId, job_id: jobId, interview_type: type, question_count: count },
                { onSuccess: (interview) => navigate(`/interviews/${interview.id}`) },
              )
            }
          >
            <fieldset>
              <legend className="mb-1.5 text-sm font-semibold">Type of questions</legend>
              <div className="space-y-2.5">
                {TYPES.map(({ value, label, help }) => (
                  <label key={value} className="flex cursor-pointer gap-3 rounded-xl border border-line p-3.5 transition-colors hover:bg-sunken has-checked:border-pine has-checked:bg-mist has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-pine">
                    <input
                      type="radio" name="type" value={value} checked={type === value}
                      onChange={() => setType(value)} className="mt-1 size-4 shrink-0 accent-pine outline-none"
                    />
                    <span>
                      <span className="block font-semibold">{label}</span>
                      <span className="block text-sm text-ink-2">{help}</span>
                    </span>
                  </label>
                ))}
              </div>
            </fieldset>
            <SelectField label="Number of questions" value={count} onChange={(event) => setCount(Number(event.target.value))}>
              {COUNTS.map((number) => (
                <option key={number} value={number}>
                  {number}
                </option>
              ))}
            </SelectField>
          </PairForm>
        </Card>
        <section aria-labelledby="how" className="deep rounded-[18px] p-6 text-white sm:p-7 lg:col-span-5">
          <h2 id="how" className="font-display text-[22px] leading-snug font-semibold tracking-[-0.015em]">How it works</h2>
          <ul className="mt-5 space-y-5">
            {FACTS.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex gap-3.5">
                <span aria-hidden="true" className="grid size-10 shrink-0 place-items-center rounded-control bg-deep-track text-mint">
                  <Icon className="size-5" strokeWidth={1.75} />
                </span>
                <div>
                  <p className="font-semibold">{title}</p>
                  <p className="text-sm text-deep-ink">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}
