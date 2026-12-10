import { Banner } from '../components/Banner';
import { PageHeader } from '../components/PageHeader';

/** Placeholder for screens that are not implemented yet; each is replaced by its user-story PR. */
export function PlaceholderPage({ title, story }: { title: string; story: string }) {
  return (
    <>
      <PageHeader title={title} />
      <Banner title="Not implemented yet">This screen is delivered with {story}.</Banner>
    </>
  );
}
