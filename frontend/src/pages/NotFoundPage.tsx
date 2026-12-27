import { Link } from 'react-router-dom';
import { Logo } from '../components/Logo';
import { PageHeader } from '../components/PageHeader';

export function NotFoundPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-[560px] flex-col items-start justify-center gap-6 p-6">
      <Logo size={48} />
      <PageHeader title="Page not found" subtitle="There is no page at this address. Check the link, or go back to your start page." />
      <Link to="/" className="inline-flex rounded-[10px] bg-primary px-[18px] py-3 text-sm font-semibold text-white hover:bg-primary-dark">
        Go to the start page
      </Link>
    </main>
  );
}
