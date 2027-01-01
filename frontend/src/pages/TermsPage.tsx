import { Contact, LegalPage, LegalSection } from "../components/LegalPage";
import { TextLink } from "../components/ui";

export default function TermsPage() {
  return (
    <LegalPage title="Terms of use" intro="The rules for using CareerAI. Creating an account means that you agree to them." updated="1 January 2027">
      <LegalSection title="What this site is">
        <p>
          CareerAI compares your resume with job descriptions, shows skill gaps and lets you practise interviews and tests. It is free, and it
          began as a portfolio project. It is not a recruitment agency and does not promise you a job or an interview.
        </p>
        <p>
          Jobs from <strong>CareerAI Practice</strong> are made up for practice and are not real vacancies. If a job names another company, check
          with that company before you rely on it.
        </p>
      </LegalSection>

      <LegalSection title="Your account">
        <ul>
          <li>You must be 18 or older.</li>
          <li>Use your own email address, keep your password to yourself and have one account for yourself only.</li>
          <li>You can delete your account at any time.</li>
        </ul>
      </LegalSection>

      <LegalSection title="What you upload">
        <ul>
          <li>It stays yours. You allow us to store and process it only to run this site for you, as the <TextLink to="/privacy">privacy page</TextLink> describes.</li>
          <li>Upload only your own resume, and only what is true.</li>
        </ul>
      </LegalSection>

      <LegalSection title="Scores and feedback can be wrong">
        <p>
          Software reads your resume and may miss or misread something. An AI model writes questions and checks answers, and it makes mistakes.
          Use scores and feedback for practice. They are not career, legal or financial advice, and they do not say whether you will be hired.
        </p>
      </LegalSection>

      <LegalSection title="Applications">
        <p>
          An application goes to the administrators of this site, who decide about it themselves. They see your match and practice scores, but the
          site never rejects anybody automatically. You can withdraw at any time.
        </p>
      </LegalSection>

      <LegalSection title="What is not allowed">
        <ul>
          <li>Breaking in, looking for other people's data, or getting around the limits on requests.</li>
          <li>Uploading harmful files, or anything illegal or insulting.</li>
          <li>Using programs to create accounts or to copy the site's content in bulk.</li>
        </ul>
        <p>We may close an account that breaks these rules. If you find a security problem, please tell us before you tell others.</p>
      </LegalSection>

      <LegalSection title="No guarantee">
        <p>
          The site is offered as it is. It may be slow, unavailable, changed or closed, so keep your own copy of your resume. As far as the law
          allows, we are not liable for losses that come from using the site. Nothing here limits rights that the law gives you.
        </p>
      </LegalSection>

      <LegalSection title="Law, changes and contact">
        <p>
          The law of India applies. If these terms change, we change the date at the top. If you do not agree with a change, you can delete your
          account.
        </p>
        <Contact />
      </LegalSection>
    </LegalPage>
  );
}
