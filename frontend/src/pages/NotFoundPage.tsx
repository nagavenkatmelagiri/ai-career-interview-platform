import { ButtonLink, PageHeader } from "../components/ui";

export default function NotFoundPage() {
  return (
    <>
      <PageHeader title="Page not found" intro="This address does not exist." />
      <ButtonLink to="/dashboard">Go to the dashboard</ButtonLink>
    </>
  );
}
