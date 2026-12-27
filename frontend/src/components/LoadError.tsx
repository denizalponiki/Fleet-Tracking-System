import { useContext } from 'react';
import { Banner } from './Banner';
import { ReloadContext } from './reload';

/** Something that could not be loaded. A card passes `onRetry`, so a form next to it keeps its values; otherwise the page is loaded again. */
export function LoadError({ title, detail, onRetry }: { title: string; detail: string; onRetry?: () => void }) {
  const reloadPage = useContext(ReloadContext);
  const retry = onRetry ?? reloadPage;
  return (
    <Banner tone="danger" title={title}>
      {detail}
      {retry && (
        <button type="button" onClick={retry} className="ml-2 font-semibold underline underline-offset-2">
          Try again
        </button>
      )}
    </Banner>
  );
}
