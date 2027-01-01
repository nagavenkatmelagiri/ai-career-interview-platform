import { useNavigate, useParams, useSearchParams } from "react-router";
import { useProfile } from "../api/account";
import { useAllApplications, useApply } from "../api/applications";
import { useJob, useJobStatus } from "../api/jobs";
import { ConfirmEmailNotice } from "../components/ConfirmEmailNotice";
import { PairForm } from "../components/PairForm";
import { useToast } from "../components/toast-context";
import { Alert, Card, ErrorState, Loading, PageHeader, TextLink } from "../components/ui";

const SHARED = [
  "Your name and email address",
  "The resume you choose, including the contact details in it",
  "How well that resume matches this job",
  "The score of your latest finished practice interview for this job, also if you finish one after applying",
];

/** Says what administrators will see before anything is sent. */
export default function ApplyPage() {
  const { jobId = "" } = useParams();
  const [params] = useSearchParams();
  const status = useJobStatus(jobId);
  const job = useJob(jobId, status.data);
  const applications = useAllApplications();
  const profile = useProfile();
  const apply = useApply();
  const navigate = useNavigate();
  const showToast = useToast();

  const error = status.error ?? job.error;
  if (error) return <ErrorState error={error} onRetry={() => void Promise.all([status.refetch(), job.refetch()])} />;
  if (!job.data || applications.isPending) return <Loading />;

  const { title, company, is_shared, is_open } = job.data;
  // Not while leaving the page after applying, when the list already has the new application.
  const hasApplied = !apply.isSuccess && applications.data?.some((item) => item.job_id === jobId);
  return (
    <>
      <PageHeader
        title={`Apply: ${title}`} intro={company ?? undefined} back={{ to: `/jobs/${jobId}`, label: "Back to the job" }}
      />
      {hasApplied ? (
        <Alert>You have already applied for this job. <TextLink to="/applications">See your applications</TextLink></Alert>
      ) : !is_shared || !is_open ? (
        <Alert>This job does not take applications.</Alert>
      ) : profile.data && !profile.data.email_confirmed ? (
        <ConfirmEmailNotice profile={profile.data} />
      ) : (
        <Card className="max-w-2xl">
          <PairForm
            jobId={jobId} suggested={{ resumeId: params.get("resume"), jobId: null }}
            submitLabel="Send application" busy={apply.isPending} error={apply.error}
            onSubmit={(pair) =>
              apply.mutate(pair, {
                onSuccess: () => {
                  showToast("Application sent");
                  navigate("/applications");
                },
              })
            }
          >
            <div className="rounded-xl bg-sunken px-4 py-3.5 text-sm">
              <h2 className="font-semibold">If you apply, the administrators of this website can see:</h2>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-ink-2">
                {SHARED.map((item) => <li key={item}>{item}</li>)}
              </ul>
              <p className="mt-2 text-ink-2">
                They cannot see your interview answers or your other resumes. You can withdraw at any time, and then they can no
                longer see any of this here.
              </p>
            </div>
          </PairForm>
        </Card>
      )}
    </>
  );
}
