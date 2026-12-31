import { Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { useDeleteInterview } from "../api/interviews";
import { ConfirmDialog } from "./ConfirmDialog";
import { useToast } from "./toast-context";
import { Button } from "./ui";

export function DeleteInterview({ id }: { id: string }) {
  const [isConfirming, setIsConfirming] = useState(false);
  const remove = useDeleteInterview();
  const navigate = useNavigate();
  const showToast = useToast();

  function handleDeleted() {
    showToast("Interview deleted");
    navigate("/interviews");
  }

  return (
    <>
      <Button color="dangerOutline" onClick={() => setIsConfirming(true)}>
        <Trash2 aria-hidden="true" />
        Delete
      </Button>
      {isConfirming && (
        <ConfirmDialog
          title="Delete this interview?" confirmLabel="Delete interview" busy={remove.isPending} error={remove.error}
          onClose={() => setIsConfirming(false)}
          onConfirm={() => remove.mutate(id, { onSuccess: handleDeleted })}
        >
          <p>
            Its questions, your answers and the feedback will be <strong>erased permanently</strong>. This cannot be undone.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}
