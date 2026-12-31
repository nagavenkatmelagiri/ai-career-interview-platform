import { CloudUpload, FileText } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { useNavigate } from "react-router";
import { useResumes, useUploadResume } from "../api/resumes";
import { Alert, Button, Card, EmptyState, ErrorState, LinkRow, Loading, PageHeader, Pagination, StatusBadge } from "../components/ui";
import { formatDate, formatFileSize } from "../utils/format";
import { checkResumeFile } from "../utils/validation";

const PAGE_SIZE = 10;

export default function ResumesPage() {
  const [page, setPage] = useState(1);
  const resumes = useResumes(page, PAGE_SIZE);

  return (
    <>
      <PageHeader title="Resumes" intro="Upload a resume to see a summary and the jobs that fit it best." />
      <div className="space-y-5">
        <UploadCard />
        <Card title="Your resumes">
          {resumes.error && <ErrorState error={resumes.error} onRetry={() => void resumes.refetch()} />}
          {resumes.isPending && <Loading />}
          {resumes.data?.count === 0 && <EmptyState title="No resumes yet" icon={FileText}>Upload a PDF or DOCX file above.</EmptyState>}
          {resumes.data && resumes.data.count > 0 && (
            <>
              <ul>
                {resumes.data.results.map((resume) => (
                  <LinkRow
                    key={resume.id} to={`/resumes/${resume.id}`} icon={FileText} title={resume.file_name}
                    detail={`${formatDate(resume.created_at)}, ${formatFileSize(resume.file_size_bytes)}`}
                    side={<StatusBadge status={resume.status} ready={resume.ready_to_match} />}
                  />
                ))}
              </ul>
              <Pagination page={page} pageSize={PAGE_SIZE} count={resumes.data.count} onChange={setPage} />
            </>
          )}
        </Card>
      </div>
    </>
  );
}

function UploadCard() {
  const input = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [problem, setProblem] = useState("");
  const upload = useUploadResume();
  const navigate = useNavigate();

  function handleFiles(files: FileList | null) {
    if (!files || files.length === 0 || upload.isPending) return;
    upload.reset();
    const error = files.length > 1 ? "Upload one file at a time." : checkResumeFile(files[0]);
    setProblem(error ?? "");
    if (!error) upload.mutate(files[0], { onSuccess: (resume) => navigate(`/resumes/${resume.id}`) });
  }

  function handleDrop(event: DragEvent) {
    event.preventDefault(); // Otherwise the browser would open the file.
    setIsDragging(false);
    handleFiles(event.dataTransfer.files);
  }

  const message = problem || upload.error?.message;
  return (
    <section aria-label="Upload a resume" className="space-y-4">
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={(event) => {
          // Moving over the button or the text inside is not leaving.
          if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setIsDragging(false);
        }}
        onDrop={handleDrop}
        className={`flex flex-col items-center rounded-card border-2 border-dashed px-4 py-10 text-center transition-colors ${isDragging ? "border-pine bg-mist" : "border-control bg-surface"}`}
      >
        <span aria-hidden="true" className={`mb-4 grid size-15 place-items-center rounded-[18px] bg-mist text-pine-strong transition-transform duration-200 ${isDragging ? "-translate-y-1 scale-110" : ""}`}>
          <CloudUpload className="size-7" strokeWidth={1.75} />
        </span>
        <p className="mb-4 font-display text-xl font-semibold">Drop your resume here, or choose a file.</p>
        <input
          ref={input} type="file" accept=".pdf,.docx" aria-label="Resume file" tabIndex={-1} className="sr-only"
          onChange={(event) => {
            handleFiles(event.target.files);
            event.target.value = ""; // Lets the same file be chosen again.
          }}
        />
        <Button busy={upload.isPending} onClick={() => input.current?.click()}>
          {upload.isPending ? "Uploading" : "Choose a file"}
        </Button>
        <p className="mt-4 text-sm text-ink-2">PDF or DOCX, up to 5 MB. Scanned pages cannot be read.</p>
      </div>
      {message && <Alert tone="error">{message}</Alert>}
    </section>
  );
}
