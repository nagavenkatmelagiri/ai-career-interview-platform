import { Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import { useDeleteResume, useResume, useResumeStatus, useRetryResume } from "../api/resumes";
import { CompareForm } from "../components/CompareForm";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ProcessingNotice } from "../components/ProcessingNotice";
import { PersonCards, SkillsCard, WorkCards } from "../components/ResumeCards";
import { ResumeOverview } from "../components/ResumeOverview";
import { SuggestedJobs } from "../components/SuggestedJobs";
import { useToast } from "../components/toast-context";
import { Button, Card, ErrorState, Loading, PageHeader, StatusBadge } from "../components/ui";
import { formatDate, formatFileSize } from "../utils/format";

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
            The uploaded file, everything read from it, its match reports, interviews and job applications will be{" "}
            <strong>erased permanently</strong>. This cannot be undone.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}
