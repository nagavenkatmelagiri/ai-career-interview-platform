import { FileQuestion } from "lucide-react";
import { useState } from "react";
import { useCreateQuestion, useQuestions } from "../api/practice";
import type { PracticeArea } from "../api/types";
import { SelectField } from "../components/Field";
import { QuestionForm } from "../components/QuestionForm";
import { useToast } from "../components/toast-context";
import { Badge, Card, EmptyState, ErrorState, LinkRow, Loading, PageHeader, Pagination } from "../components/ui";
import { PRACTICE_AREAS } from "../utils/format";

const PAGE_SIZE = 10;

/** Administrators only: every question of the practice tests. */
export default function AdminQuestionsPage() {
  const [area, setArea] = useState<PracticeArea | "">("");
  const [page, setPage] = useState(1);
  const [formKey, setFormKey] = useState(0); // A new key empties the form for the next question.
  const questions = useQuestions(area, page, PAGE_SIZE);
  const create = useCreateQuestion();
  const showToast = useToast();

  return (
    <>
      <PageHeader title="Manage questions" intro="The questions of the practice tests. Only administrators can see this page." />
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <Card title="Add a question" className="lg:col-span-5">
          <QuestionForm
            key={formKey} submitLabel="Add question" busy={create.isPending} error={create.error}
            onSubmit={(question, showErrors) =>
              create.mutate(question, {
                onSuccess: () => {
                  showToast("Question added");
                  setFormKey(formKey + 1);
                  setPage(1);
                },
                onError: showErrors,
              })
            }
          />
        </Card>
        <Card title="All questions" className="lg:col-span-7">
          <div className="mb-3 max-w-60">
            <SelectField
              label="Show" value={area}
              onChange={(event) => {
                setArea(event.target.value as PracticeArea | "");
                setPage(1);
              }}
            >
              <option value="">Every area</option>
              {Object.entries(PRACTICE_AREAS).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
            </SelectField>
          </div>
          {questions.error && <ErrorState error={questions.error} onRetry={() => void questions.refetch()} />}
          {questions.isPending && <Loading />}
          {questions.data?.count === 0 && <EmptyState title="No questions yet" icon={FileQuestion}>Add at least 10 for each area.</EmptyState>}
          {questions.data && questions.data.count > 0 && (
            <>
              <ul>
                {questions.data.results.map((question) => (
                  <LinkRow
                    key={question.id} to={`/admin/questions/${question.id}`} title={question.text}
                    detail={`${PRACTICE_AREAS[question.area]} · ${question.topic}`}
                    side={question.is_active ? undefined : <Badge>Off</Badge>}
                  />
                ))}
              </ul>
              <Pagination page={page} pageSize={PAGE_SIZE} count={questions.data.count} onChange={setPage} />
            </>
          )}
        </Card>
      </div>
    </>
  );
}
