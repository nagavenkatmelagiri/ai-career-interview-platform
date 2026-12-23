import { useNavigate } from "react-router";
import { useCompare } from "../api/matches";
import { PairForm, type Pair } from "./PairForm";

/** Compare a resume with a job and open the report. */
export function CompareForm(fixed: Partial<Pair>) {
  const compare = useCompare();
  const navigate = useNavigate();
  return (
    <PairForm
      {...fixed}
      submitLabel="Compare"
      busy={compare.isPending}
      error={compare.error}
      onSubmit={(pair) =>
        compare.mutate(pair, { onSuccess: () => navigate(`/matches/${pair.jobId}/${pair.resumeId}`) })
      }
    />
  );
}
