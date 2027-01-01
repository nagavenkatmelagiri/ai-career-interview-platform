import { useEffect, type ReactNode } from "react";
import { Link } from "react-router";
import { Brand } from "./Brand";
import { Alert, PageHeader } from "./ui";

const LINK = "inline-flex min-h-11 items-center text-[15px] text-ink-2 hover:text-ink hover:underline";

/** Who runs this copy of the site. Set when the website is built, see docs/deployment.md. */
export function siteOwner() {
  return {
    name: import.meta.env.VITE_SITE_OWNER?.trim() || null,
    email: import.meta.env.VITE_CONTACT_EMAIL?.trim() || null,
  };
}

/** The frame of the privacy page and the terms. Anybody can read them, logged in or not. */
export function LegalPage({ title, intro, updated, children }: { title: string; intro: string; updated: string; children: ReactNode }) {
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" }); // The link here is often at the end of a page.
  }, []);
  return (
    <div className="mx-auto max-w-180 px-5 py-6 sm:px-6">
      <Link to="/" className="inline-block rounded-lg" aria-label="CareerAI, to the start page">
        <Brand />
      </Link>
      <main className="animate-page py-10">
        <PageHeader title={title} intro={intro} />
        <p className="text-sm text-ink-2">Last updated: {updated}</p>
        {children}
      </main>
      <footer className="border-t border-line pt-3">
        <LegalLinks />
      </footer>
    </div>
  );
}

export function LegalLinks() {
  return (
    <nav aria-label="Legal" className="flex flex-wrap gap-x-7">
      <Link to="/privacy" className={LINK}>Privacy</Link>
      <Link to="/terms" className={LINK}>Terms of use</Link>
    </nav>
  );
}

export function LegalSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-9 space-y-3 text-base text-ink-2 [&_li]:pl-1 [&_strong]:text-ink [&_ul]:list-disc [&_ul]:space-y-1.5 [&_ul]:pl-5">
      <h2 className="font-display text-xl font-semibold text-ink">{title}</h2>
      {children}
    </section>
  );
}

export function Contact() {
  const { name, email } = siteOwner();
  if (!email) {
    return <Alert tone="warning">This copy of the site has no contact address yet. Please do not upload personal data to it.</Alert>;
  }
  return (
    <p>
      Write to {name && <><strong>{name}</strong>, who runs this site, at </>}
      <a href={`mailto:${email}`} className="font-semibold wrap-anywhere text-pine underline underline-offset-3 hover:text-pine-strong">{email}</a>.
    </p>
  );
}
