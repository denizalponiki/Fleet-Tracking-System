import { useEffect } from 'react';

/** Figma component "PageHeader": page title, one-line description and accent bar. Also sets the browser tab title. */
export function PageHeader({ title, subtitle }: { title: string; subtitle?: string }) {
  useEffect(() => {
    document.title = `${title} · FTS`;
  }, [title]);

  return (
    <header className="flex flex-col gap-1.5 pb-2">
      <h1 className="text-[28px] font-bold leading-tight text-navy">{title}</h1>
      {subtitle && <p className="text-[15px] text-slate-600">{subtitle}</p>}
      <span aria-hidden="true" className="mt-1 h-1 w-14 rounded bg-accent" />
    </header>
  );
}
