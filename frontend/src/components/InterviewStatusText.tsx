import { CircleAlert, CircleDot, LoaderCircle } from "lucide-react";
import type { InterviewListItem } from "../api/types";
import { Score } from "./Score";
import { Badge } from "./ui";

/** The score of a finished interview, or how far it is. */
export function InterviewStatusText({ interview }: { interview: InterviewListItem }) {
  switch (interview.status) {
    case "PREPARING":
      return <Badge tone="info" icon={LoaderCircle}>Writing questions</Badge>;
    case "FAILED":
      return <Badge tone="error" icon={CircleAlert}>Could not start</Badge>;
    case "IN_PROGRESS":
      return <Badge tone="warning" icon={CircleDot}>In progress</Badge>;
    case "COMPLETED":
      return <Score value={interview.technical_score} missing="Not scored" />;
  }
}
