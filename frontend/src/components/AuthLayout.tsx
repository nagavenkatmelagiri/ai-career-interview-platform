import type { ReactNode } from "react";
import { Brand } from "./Layout";
import { PageHeader } from "./ui";

export function AuthLayout({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-4 py-10">
      <div className="mb-8 self-center">
        <Brand />
      </div>
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <PageHeader title={title} intro={intro} />
        {children}
      </div>
    </main>
  );
}
