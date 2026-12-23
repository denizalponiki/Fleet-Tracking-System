/** Figma "Stepper": finished steps are ticked, the current one is marked with aria-current. */
export function Stepper({ steps, current }: { steps: readonly string[]; current: number }) {
  return (
    <ol aria-label="Trip progress" className="relative flex flex-wrap items-center gap-x-3 gap-y-2 rounded-2xl bg-white px-6 py-4 shadow-card">
      {steps.map((step, index) => {
        const done = index < current;
        const active = index === current;
        return (
          <li key={step} aria-current={active ? 'step' : undefined} className="flex items-center gap-3 md:flex-1 md:last:flex-none">
            <span
              className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${
                done ? 'bg-green-600 text-white' : active ? 'bg-navy text-white' : 'bg-tint-100 text-navy'
              }`}
            >
              {done ? (
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={3} aria-hidden="true">
                  <path d="M5 12l5 5 9-10" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              ) : (
                index + 1
              )}
            </span>
            <span className={`text-sm ${active ? 'font-semibold text-navy' : `sr-only md:not-sr-only ${done ? 'text-green-700' : 'text-slate-600'}`}`}>
              {step}
              {done && <span className="sr-only"> (done)</span>}
            </span>
            {index < steps.length - 1 && (
              <span aria-hidden="true" className={`hidden h-px flex-1 md:block ${done ? 'bg-green-600' : 'bg-line'}`} />
            )}
          </li>
        );
      })}
    </ol>
  );
}
