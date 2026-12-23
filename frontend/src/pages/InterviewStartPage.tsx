import { useState } from "react";
import { useNavigate } from "react-router";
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

export default function InterviewStartPage() {
  const start = useStartInterview();
  const navigate = useNavigate();
  const [type, setType] = useState<InterviewType>("MIXED");
  const [count, setCount] = useState(5);

  return (
    <>
      <PageHeader title="New interview" intro="You answer one question at a time by typing. There is no time limit." />
      <div className="max-w-2xl">
        <Card>
          <PairForm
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
              <legend className="mb-1.5 text-sm font-medium text-slate-800">Type of questions</legend>
              <div className="space-y-2">
                {TYPES.map(({ value, label, help }) => (
                  <label key={value} className="flex cursor-pointer gap-3 rounded-lg border border-slate-300 p-3 has-checked:border-indigo-700 has-checked:bg-indigo-50">
                    <input
                      type="radio" name="type" value={value} checked={type === value}
                      onChange={() => setType(value)} className="mt-1 size-4 accent-indigo-700"
                    />
                    <span>
                      <span className="block font-medium text-slate-900">{label}</span>
                      <span className="block text-sm text-slate-600">{help}</span>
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
      </div>
    </>
  );
}
