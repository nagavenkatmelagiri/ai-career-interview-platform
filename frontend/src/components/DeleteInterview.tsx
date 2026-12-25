import { useState } from "react";
import { useNavigate } from "react-router";
import { useDeleteInterview } from "../api/interviews";
import { ConfirmDialog } from "./ConfirmDialog";
import { Button } from "./ui";

export function DeleteInterview({ id }: { id: string }) {
  const [isConfirming, setIsConfirming] = useState(false);
  const remove = useDeleteInterview();
  const navigate = useNavigate();
  return (
    <>
      <Button color="danger" onClick={() => setIsConfirming(true)}>
        Delete
      </Button>
      {isConfirming && (
        <ConfirmDialog
          title="Delete this interview?" confirmLabel="Delete interview" busy={remove.isPending} error={remove.error}
          onClose={() => setIsConfirming(false)}
          onConfirm={() => remove.mutate(id, { onSuccess: () => navigate("/interviews") })}
        >
          <p>
            Its questions, your answers and the feedback will be <strong>erased permanently</strong>. This cannot be undone.
          </p>
        </ConfirmDialog>
      )}
    </>
  );
}
