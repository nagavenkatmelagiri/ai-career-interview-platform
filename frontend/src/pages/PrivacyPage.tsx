// This text describes what the code does. Change both together. docs/security.md lists the technical side.
import { Contact, LegalPage, LegalSection } from "../components/LegalPage";
import { TextLink } from "../components/ui";

export default function PrivacyPage() {
  return (
    <LegalPage title="Privacy" intro="What we keep about you, why, who can see it and how to delete it." updated="1 January 2027">
      <LegalSection title="In short">
        <ul>
          <li>We use your data only to run this site for you. We do not sell it, and there are no ads and no tracking.</li>
          <li>Nobody else can open your resume in this site unless you apply for a job with it.</li>
          <li>The AI model runs on our own server. Your data is not sent to an AI company.</li>
          <li>You can delete a resume, an interview or your whole account yourself at any time.</li>
        </ul>
      </LegalSection>

      <LegalSection title="What we keep, and why">
        <ul>
          <li><strong>Your account:</strong> email address, name if you give one, target job title, experience level, and when you joined, last changed your details and confirmed your address. We need this to log you in and to contact you about your account. Your password is stored only in a scrambled form that cannot be read back.</li>
          <li><strong>Your resumes:</strong> the file, its text and what we read in it, such as contact details, skills, work, projects and education. We need this to compare you with jobs.</li>
          <li><strong>Your results:</strong> match reports, applications, practice tests, and interviews with your answers and the feedback. We keep these so that you can read them again.</li>
          <li><strong>Technical records:</strong> the web server notes the IP address, time, page and browser of each request, to find faults and misuse. Newer notes replace the oldest. Limits on the number of requests use your IP address or account for up to an hour.</li>
        </ul>
        <p>Please leave things out of your resume that an employer does not need, such as ID numbers, health or religion.</p>
      </LegalSection>

      <LegalSection title="What the AI does with your data">
        <p>
          To write an interview question, the AI model gets the lines of your resume about one topic, without your name, email address,
          phone number or links. To check an answer, it gets the question and your answer. It does not learn from them. Match scores are
          calculated by fixed rules, not decided by the AI model.
        </p>
      </LegalSection>

      <LegalSection title="Who can see it">
        <ul>
          <li><strong>You</strong>, after logging in.</li>
          <li><strong>The administrators of this site, if you apply for a job:</strong> your name, email address, the resume you chose, its match score and the score of your latest finished practice interview for that job. They cannot open your answers or other resumes in the site. Withdrawing the application ends this.</li>
          <li><strong>The person who runs the server</strong> could technically reach everything stored on it, and does so only to fix a fault, to protect the site or because the law requires it.</li>
          <li><strong>Companies that help run the site:</strong> one that provides the server, and one that delivers our emails and so sees your address and the email.</li>
        </ul>
      </LegalSection>

      <LegalSection title="How long we keep it">
        <ul>
          <li>Until you delete it. Deleting a resume also deletes its file, match reports, interviews and applications. Deleting your account deletes everything in it.</li>
          <li>Deleted data stays in older backups until those are removed. We use backups only to repair the site after a failure.</li>
          <li>If you withdraw an application, an administrator may still have notes or copies they made before.</li>
        </ul>
      </LegalSection>

      <LegalSection title="What is stored in your browser">
        <p>
          We set no cookies. Your browser keeps your login and unsent interview answers until you log out or close the tab, and your choice
          of a light or dark theme until you clear it.
        </p>
      </LegalSection>

      <LegalSection title="Your choices and rights">
        <ul>
          <li><strong>See and correct</strong> your details in your profile. To correct a resume, upload a new one and delete the old one.</li>
          <li><strong>Withdraw your consent</strong> by deleting the resume or your account, under <TextLink to="/profile">Profile and settings</TextLink>.</li>
          <li><strong>Ask us</strong> for a copy of your data, a correction, or anything else about your data. We answer within 30 days.</li>
          <li><strong>Complain</strong> to the Data Protection Board of India if our answer does not help. If you live elsewhere, your own country may have such an office too.</li>
        </ul>
      </LegalSection>

      <LegalSection title="Age">
        <p>This site is for people aged 18 or older. If you are younger, please do not create an account. We delete such an account when we learn of it.</p>
      </LegalSection>

      <LegalSection title="Changes and contact">
        <p>If this page changes, we change the date at the top. We will not use your data for something new without asking you.</p>
        <Contact />
      </LegalSection>
    </LegalPage>
  );
}
