import { useState, type FormEvent, type ReactNode } from 'react';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { Icon, type IconName } from '../components/Icon';
import { Input } from '../components/Input';
import { periodText, presets, validatePeriod, type Period, type PeriodErrors } from './reports';
import type { LoadState } from './useLoad';

/** Period filter shared by the dashboard and the three reports. Mount it with a `key` of the period to reset the fields. */
export function PeriodPicker({ period, onChange }: { period: Period; onChange: (period: Period) => void }) {
  const [form, setForm] = useState<Period>(period);
  const [errors, setErrors] = useState<PeriodErrors>({});

  function apply(event: FormEvent) {
    event.preventDefault();
    const found = validatePeriod(form);
    setErrors(found);
    if (Object.keys(found).length === 0) onChange(form);
  }

  return (
    <section aria-label="Report period" className="rounded-2xl bg-white p-5 shadow-card">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
        <div>
          <p className="flex items-center gap-2 text-[15px] font-semibold text-navy">
            <Icon name="calendar" size={18} />
            {periodText(period)}
          </p>
          <div role="group" aria-label="Quick periods" className="mt-3 flex w-fit flex-wrap gap-1 rounded-xl bg-tint-100 p-1">
            {presets().map((preset) => {
              const selected = preset.period.from === period.from && preset.period.to === period.to;
              return (
                <button
                  key={preset.label}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => onChange(preset.period)}
                  className={`rounded-lg px-4 py-2 text-sm ${selected ? 'bg-white font-semibold text-navy shadow-sm' : 'text-slate-700 hover:bg-white/60'}`}
                >
                  {preset.label}
                </button>
              );
            })}
          </div>
        </div>
        <form noValidate onSubmit={apply} className="flex flex-wrap items-start gap-3">
          <Input label="From" type="date" className="w-44" value={form.from} error={errors.from} onChange={(e) => setForm({ ...form, from: e.target.value })} />
          <Input label="To" type="date" className="w-44" value={form.to} error={errors.to} onChange={(e) => setForm({ ...form, to: e.target.value })} />
          <Button type="submit" variant="secondary" className="mt-[27px]">
            Apply
          </Button>
        </form>
      </div>
    </section>
  );
}

const TILE_TONES = {
  info: 'bg-tint-100 text-primary',
  warning: 'bg-amber-100 text-amber-700',
  success: 'bg-green-100 text-green-700',
} as const;

export function StatTile({ icon, label, value, note, tone = 'info' }: { icon: IconName; label: string; value: string; note: string; tone?: keyof typeof TILE_TONES }) {
  return (
    <div data-testid="stat-tile" className="rounded-2xl bg-white p-5 shadow-card">
      <dt className="flex items-center gap-2.5 text-sm font-medium text-slate-700">
        <span aria-hidden="true" className={`flex h-9 w-9 items-center justify-center rounded-lg ${TILE_TONES[tone]}`}>
          <Icon name={icon} />
        </span>
        {label}
      </dt>
      <dd className="mt-3">
        <span className="block break-words text-3xl font-bold text-navy">{value}</span>
        <span className="mt-1.5 block text-xs text-slate-600">{note}</span>
      </dd>
    </div>
  );
}

/** Horizontal meter for 0–100 %. The value is always written next to it, so the bar itself is decorative. */
export function PercentBar({ value }: { value: number }) {
  return (
    <span aria-hidden="true" className="block h-2 w-full overflow-hidden rounded-full bg-tint-100">
      <span data-testid="percent-bar" className="block h-full rounded-full bg-primary" style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
    </span>
  );
}

/** Loading and error states of one GET; `children` draws the data. */
export function Loaded<T>({ load, what, className = '', children }: { load: LoadState<T>; what: string; className?: string; children: (data: T) => ReactNode }) {
  if (load.state === 'loading') {
    return (
      <p role="status" className={`text-sm text-slate-600 ${className}`}>
        Loading {what}…
      </p>
    );
  }
  if (load.state === 'error') {
    return (
      <div className={className}>
        <Banner tone="danger" title={load.title}>
          {load.detail}
        </Banner>
      </div>
    );
  }
  return <>{children(load.data)}</>;
}

export type Column<T> = { header: string; cell: (item: T) => ReactNode; total?: ReactNode; text?: boolean; strong?: boolean };

/** One row per vehicle, the plate as row header and an optional total row. Scrolls sideways on narrow screens. */
export function ReportTable<T extends { vehicleId: string; plate: string }>({ caption, items, columns, totalLabel }: { caption: string; items: T[]; columns: Column<T>[]; totalLabel?: string }) {
  if (items.length === 0) {
    return <p className="rounded-2xl bg-white p-6 text-sm text-slate-600 shadow-card">There are no vehicles to report for this period.</p>;
  }
  const align = (column: Column<T>) => (column.text ? 'text-left' : 'text-right tabular-nums');
  return (
    <div role="region" aria-label={caption} tabIndex={0} className="overflow-x-auto rounded-2xl bg-white shadow-card">
      <table className="w-full min-w-[720px] text-[15px]">
        <caption className="sr-only">{caption}</caption>
        <thead className="bg-[#EAF3FA] text-xs uppercase tracking-wide text-navy">
          <tr>
            <th scope="col" className="px-6 py-3.5 text-left font-bold">
              Vehicle
            </th>
            {columns.map((c) => (
              <th key={c.header} scope="col" className={`px-6 py-3.5 font-bold ${align(c)}`}>
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.vehicleId} className="border-t border-line/60">
              <th scope="row" className="whitespace-nowrap px-6 py-4 text-left font-semibold text-navy">
                {item.plate}
              </th>
              {columns.map((c) => (
                <td key={c.header} className={`px-6 py-4 text-slate-800 ${align(c)} ${c.strong ? 'font-bold' : ''}`}>
                  {c.cell(item)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
        {totalLabel && (
          <tfoot className="border-t border-line bg-field font-bold text-navy">
            <tr>
              <th scope="row" className="px-6 py-4 text-left">
                {totalLabel}
              </th>
              {columns.map((c) => (
                <td key={c.header} className={`px-6 py-4 ${align(c)}`}>
                  {c.total}
                </td>
              ))}
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}
