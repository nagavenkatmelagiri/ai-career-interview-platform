import { FileText, ListChecks, MessagesSquare, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { Brand } from "./Brand";
import { LegalLinks } from "./LegalPage";
import { PageHeader } from "./ui";

const STORY: { icon: LucideIcon; title: string; text: string }[] = [
  { icon: FileText, title: "See what was read", text: "Every skill comes with the line of your resume it was found in." },
  { icon: ListChecks, title: "Know what to learn", text: "The gaps of all your saved jobs, with the most often required first." },
  { icon: MessagesSquare, title: "Practise out of sight", text: "Answer questions about your own projects and read what you missed." },
];

/** The form on one side and what the product does on the other. A phone shows only the form. */
export function AuthLayout({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-2">
      <main className="flex flex-col px-5 py-6 sm:px-10">
        <Link to="/" className="self-start rounded-lg" aria-label="CareerAI, to the start page">
          <Brand />
        </Link>
        <div className="m-auto w-full max-w-100 animate-page py-10">
          <PageHeader title={title} intro={intro} />
          {children}
        </div>
        <LegalLinks />
      </main>
      <aside aria-label="What CareerAI does" className="deep m-3 hidden flex-col justify-center rounded-3xl p-14 text-white lg:flex">
        <p className="max-w-[16ch] font-display text-[clamp(32px,3.2vw,46px)] leading-[1.08] font-bold tracking-[-0.03em] text-balance">
          Know why you match a job before you apply
        </p>
        <ul className="mt-11 max-w-110 space-y-7">
          {STORY.map(({ icon: Icon, title: heading, text }) => (
            <li key={heading} className="flex gap-4">
              <span aria-hidden="true" className="grid size-11 shrink-0 place-items-center rounded-xl bg-deep-track text-mint">
                <Icon className="size-5" strokeWidth={1.75} />
              </span>
              <div>
                <p className="font-semibold">{heading}</p>
                <p className="text-deep-ink">{text}</p>
              </div>
            </li>
          ))}
        </ul>
      </aside>
    </div>
  );
}
