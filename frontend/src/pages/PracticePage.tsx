import { ArrowRight, Calculator, Database, ListChecks, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { usePracticeTests, useStartPracticeTest } from "../api/practice";
import type { PracticeArea, PracticeTestListItem } from "../api/types";
import { Badge, Button, Card, EmptyState, ErrorState, IconTile, LinkRow, Loading, PageHeader, Pagination } from "../components/ui";
import { formatDateTime, PRACTICE_AREAS } from "../utils/format";

const PAGE_SIZE = 10;
const AREAS: { area: PracticeArea; icon: LucideIcon; topics: string }[] = [
  {
    area: "APTITUDE", icon: Calculator,
    topics: "Percentages, ratios, time and work, speed, averages, probability, number series and logical reasoning.",
  },
  { area: "DATABASE", icon: Database, topics: "SQL queries, joins, keys, normalization, indexes and transactions." },
];

export default function PracticePage() {
  const [page, setPage] = useState(1);
  const tests = usePracticeTests(page, PAGE_SIZE);
  const newest = usePracticeTests(1, PAGE_SIZE); // Unfinished tests come first.
  const start = useStartPracticeTest();
  const navigate = useNavigate();

  return (
    <>
      <PageHeader title="Practice tests" intro="Ten multiple-choice questions with no time limit. Each has one right answer." />
      <div className="space-y-5">
        <div className="grid gap-5 md:grid-cols-2">
          {AREAS.map(({ area, icon, topics }) => {
            const isUnfinished = newest.data?.results.some((test) => test.area === area && !test.submitted_at);
            const name = PRACTICE_AREAS[area];
            return (
              <Card key={area} className="flex flex-col">
                <div className="flex items-center gap-3.5">
                  <IconTile icon={icon} />
                  <h2 className="font-display text-lg font-semibold">{name}</h2>
                </div>
                <p className="mt-3 mb-4.5 text-ink-2">{topics}</p>
                <Button
                  className="mt-auto self-start" busy={start.isPending && start.variables === area} disabled={start.isPending}
                  onClick={() => start.mutate(area, { onSuccess: ({ id }) => navigate(`/practice/${id}`) })}
                >
                  {isUnfinished ? "Continue" : "Start"} {name.toLowerCase()} test
                  <ArrowRight aria-hidden="true" />
                </Button>
              </Card>
            );
          })}
        </div>
        {start.error && <ErrorState error={start.error} />}
        <Card title="Your tests">
          {tests.error && <ErrorState error={tests.error} onRetry={() => void tests.refetch()} />}
          {tests.isPending && <Loading />}
          {tests.data?.count === 0 && <EmptyState title="No tests yet" icon={ListChecks}>Your results appear here.</EmptyState>}
          {tests.data && tests.data.count > 0 && (
            <>
              <ul>{tests.data.results.map((test) => <TestRow key={test.id} test={test} />)}</ul>
              <Pagination page={page} pageSize={PAGE_SIZE} count={tests.data.count} onChange={setPage} />
            </>
          )}
        </Card>
      </div>
    </>
  );
}

function TestRow({ test }: { test: PracticeTestListItem }) {
  return (
    <LinkRow
      to={`/practice/${test.id}`} icon={AREAS.find(({ area }) => area === test.area)?.icon} title={`${PRACTICE_AREAS[test.area]} test`}
      detail={test.submitted_at ? `submitted ${formatDateTime(test.submitted_at)}` : `started ${formatDateTime(test.created_at)}`}
      side={
        test.score === null
          ? <Badge tone="info">Not finished</Badge>
          : <span className="font-display text-lg font-bold">{test.score} of {test.question_count}</span>
      }
    />
  );
}
