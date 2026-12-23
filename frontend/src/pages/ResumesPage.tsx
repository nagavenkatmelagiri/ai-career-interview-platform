import { useRef, useState, type DragEvent } from "react";
import { useNavigate } from "react-router";
import { useResumes, useUploadResume } from "../api/resumes";
import { Alert, Button, Card, EmptyState, ErrorState, Loading, PageHeader, Pagination, StatusBadge, TextLink } from "../components/ui";
import { formatDate, formatFileSize } from "../utils/format";
import { checkResumeFile } from "../utils/validation";

const PAGE_SIZE = 10;

export default function ResumesPage() {
  const [page, setPage] = useState(1);
  const resumes = useResumes(page, PAGE_SIZE);

  return (
    <>
      <PageHeader title="Resumes" intro="Upload a resume to see its skills and compare it with jobs." />
      <div className="space-y-6">
        <UploadCard />
        <Card title="Your resumes">
          {resumes.error && <ErrorState error={resumes.error} onRetry={() => void resumes.refetch()} />}
          {resumes.isPending && <Loading />}
          {resumes.data?.count === 0 && <EmptyState title="No resumes yet">Upload a PDF or DOCX file above.</EmptyState>}
          {resumes.data && resumes.data.count > 0 && (
            <>
              <ul className="divide-y divide-slate-200">
                {resumes.data.results.map((resume) => (
                  <li key={resume.id} className="flex items-center justify-between gap-4 py-3">
                    <div className="min-w-0">
                      <div className="wrap-anywhere">
                        <TextLink to={`/resumes/${resume.id}`}>{resume.file_name}</TextLink>
                      </div>
                      <p className="text-sm text-slate-600">
                        {formatDate(resume.created_at)}, {formatFileSize(resume.file_size_bytes)}
                      </p>
                    </div>
                    <StatusBadge status={resume.status} ready={resume.ready_to_match} />
                  </li>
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
    <Card title="Upload a resume">
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`rounded-lg border-2 border-dashed px-4 py-8 text-center ${isDragging ? "border-indigo-600 bg-indigo-50" : "border-slate-300"}`}
      >
        <p className="mb-3 text-slate-700">Drop your resume here, or choose a file.</p>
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
        <p className="mt-3 text-sm text-slate-600">PDF or DOCX, up to 5 MB. Scanned pages cannot be read.</p>
      </div>
      {message && (
        <div className="mt-4">
          <Alert tone="error">{message}</Alert>
        </div>
      )}
    </Card>
  );
}
