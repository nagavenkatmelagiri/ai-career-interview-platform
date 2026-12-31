import { useParams } from "react-router";
import { useQuestion, useUpdateQuestion } from "../api/practice";
import { QuestionForm } from "../components/QuestionForm";
import { useToast } from "../components/toast-context";
import { Badge, Button, Card, ErrorState, Loading, PageHeader } from "../components/ui";

/** Administrators only: change a question, or switch it on or off. */
export default function AdminQuestionPage() {
  const { questionId = "" } = useParams();
  const question = useQuestion(questionId);
  const save = useUpdateQuestion(questionId);
  const toggle = useUpdateQuestion(questionId);
  const showToast = useToast();

  if (question.error) return <ErrorState error={question.error} onRetry={() => void question.refetch()} />;
  if (!question.data) return <Loading />;

  const { area, topic, text, options, correct, explanation, is_active } = question.data;
  return (
    <>
      <PageHeader
        title="Edit question" back={{ to: "/admin/questions", label: "Manage questions" }}
        intro={is_active ? <Badge tone="success">On</Badge> : <Badge>Off</Badge>}
      >
        <Button
          color="secondary" busy={toggle.isPending}
          onClick={() =>
            toggle.mutate({ is_active: !is_active }, { onSuccess: () => showToast(is_active ? "Question switched off" : "Question switched on") })
          }
        >
          {is_active ? "Switch off" : "Switch on"}
        </Button>
      </PageHeader>
      <div className="max-w-3xl space-y-5">
        {toggle.error && <ErrorState error={toggle.error} />}
        <Card>
          <p className="mb-4 text-sm text-ink-2">
            {is_active ? "New tests can ask this question." : "New tests do not ask this question."} Tests that were already
            started stay as they are.
          </p>
          <QuestionForm
            key={questionId} initial={{ area, topic, text, options, correct, explanation }}
            submitLabel="Save changes" busy={save.isPending} error={save.error}
            onSubmit={(changes, showErrors) =>
              save.mutate(changes, { onSuccess: () => showToast("Question saved"), onError: showErrors })
            }
          />
        </Card>
      </div>
    </>
  );
}
