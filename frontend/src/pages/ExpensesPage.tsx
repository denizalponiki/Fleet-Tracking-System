import { useCallback, useRef, useState, type FormEvent } from 'react';
import { api } from '../api/client';
import { problemFieldErrors, problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { Input } from '../components/Input';
import { label } from '../components/labels';
import { LoadError } from '../components/LoadError';
import { NumberInput } from '../components/NumberInput';
import { PageHeader } from '../components/PageHeader';
import { Plate } from '../components/Plate';
import { Select } from '../components/Select';
import { amountDoubt, EXPENSE_CATEGORIES, newestFirst, validateExpense, type ExpenseErrors, type ExpenseForm } from './expenses';
import { formatTry, nowLocal } from './fuel';
import { formatDateTime } from './maintenance';
import { Loaded } from './ReportParts';
import { sum } from './reports';
import { useSecondLook } from './secondLook';
import { toOffsetIso } from './trip';
import { useLoad } from './useLoad';

type Message = { title: string; detail: string };

const empty = (vehicleId = ''): ExpenseForm => ({ vehicleId, category: '', amount: '', spentAt: nowLocal(), description: '' });

/** The expenses of one vehicle. Without a period the server returns the last 92 days. */
function ExpenseList({ vehicleId, plate }: { vehicleId: string; plate: string }) {
  const request = useCallback(() => api.GET('/expenses', { params: { query: { vehicleId } } }), [vehicleId]);
  const load = useLoad(request, 'The expenses could not be loaded.');

  return (
    <section aria-labelledby="expenses-title" className="overflow-hidden rounded-2xl bg-white shadow-card">
      <div className="px-6 pb-4 pt-5">
        <h2 id="expenses-title" className="flex flex-wrap items-center gap-2.5 text-lg font-semibold text-navy">
          Recorded expenses <Plate>{plate}</Plate>
        </h2>
        <p className="text-xs text-slate-500">Last 92 days</p>
      </div>
      <Loaded load={load} what="the expenses" className="px-6 pb-5">
        {(expenses) =>
          expenses.length === 0 ? (
            <p className="px-6 pb-6 text-sm text-slate-600">No expenses in this period.</p>
          ) : (
            <div role="region" aria-label={`Expenses of ${plate}`} tabIndex={0} className="relative overflow-x-auto">
              <table className="w-full text-sm">
                <caption className="sr-only">Expenses of {plate}, newest first</caption>
                <thead className="bg-[#EAF3FA] text-xs uppercase tracking-wide text-navy">
                  <tr>
                    <th scope="col" className="py-3 pl-6 pr-2 text-left font-bold">Paid at</th>
                    <th scope="col" className="px-2 py-3 text-left font-bold">Expense</th>
                    <th scope="col" className="py-3 pl-2 pr-6 text-right font-bold">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {newestFirst(expenses).map((e) => (
                    <tr key={e.id} data-testid="expense" className="border-t border-line/60 align-top">
                      <td className="min-w-[120px] py-3.5 pl-6 pr-2 text-slate-900 sm:whitespace-nowrap">
                        <span className="font-medium">{formatDateTime(e.spentAt)}</span>
                        <span className="block text-xs text-slate-600">{e.recordedBy.fullName}</span>
                      </td>
                      <td className="px-2 py-3.5 text-slate-800">
                        {label(e.category)}
                        {e.description && <span className="block text-xs text-slate-600 [overflow-wrap:anywhere]">{e.description}</span>}
                      </td>
                      <td className="whitespace-nowrap py-3.5 pl-2 pr-6 text-right tabular-nums text-slate-800">{formatTry(e.amount)}</td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr className="border-t border-line bg-field font-semibold text-navy">
                    <th scope="row" colSpan={2} className="py-3.5 pl-6 pr-2 text-left">Total</th>
                    <td className="whitespace-nowrap py-3.5 pl-2 pr-6 text-right tabular-nums">{formatTry(sum(expenses, (e) => e.amount))}</td>
                  </tr>
                </tfoot>
              </table>
            </div>
          )
        }
      </Loaded>
    </section>
  );
}

/** US-32: tolls, parking and other costs of a trip that are not fuel. They count in the vehicle's cost report. */
export function ExpensesPage() {
  const vehiclesRequest = useCallback(() => api.GET('/vehicles', { params: { query: { size: 100 } } }), []);
  const vehicleLoad = useLoad(vehiclesRequest, 'The vehicles could not be loaded.');
  const vehicles = vehicleLoad.state === 'done' ? vehicleLoad.data.content : [];
  const [form, setForm] = useState<ExpenseForm>(empty);
  const [errors, setErrors] = useState<ExpenseErrors>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const [saved, setSaved] = useState<{ text: string; count: number } | null>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const secondLook = useSecondLook([amountDoubt(form.amount)]);
  const vehicle = vehicles.find((v) => v.id === form.vehicleId);

  function update<K extends keyof ExpenseForm>(key: K, value: ExpenseForm[K]) {
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  }

  function focusFirstInvalid() {
    requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateExpense(form, nowLocal());
    setErrors(found);
    if (Object.keys(found).length > 0 || !form.category) {
      focusFirstInvalid();
      return;
    }
    if (secondLook.holdBack()) return;
    setSaving(true);
    setError(null);
    try {
      const { data, error: problem } = await api.POST('/expenses', {
        body: {
          vehicleId: form.vehicleId,
          category: form.category,
          amount: Number(form.amount),
          spentAt: toOffsetIso(form.spentAt),
          ...(form.description.trim() ? { description: form.description.trim() } : {}),
        },
      });
      if (data) {
        setSaved((s) => ({ text: `${vehicle?.plate}: ${label(data.category).toLowerCase()}, ${formatTry(data.amount)}.`, count: (s?.count ?? 0) + 1 }));
        // The next expense is usually for the same vehicle.
        setForm(empty(form.vehicleId));
      } else {
        const fields = problemFieldErrors(problem);
        setErrors(fields);
        setError(problemMessage(problem, 'The expense could not be saved.'));
        if (Object.keys(fields).length > 0) focusFirstInvalid();
      }
    } catch {
      setError({ title: 'Server not reachable', detail: 'Check your connection and try again.' });
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeader title="Expenses" subtitle="Record tolls, parking and other costs of your trip. Fuel has its own page." />

      {vehicleLoad.state === 'error' && <LoadError title={vehicleLoad.title} detail={vehicleLoad.detail} onRetry={vehicleLoad.retry} />}
      {saved && (
        <Banner tone="success" title="Expense saved">
          {saved.text}
        </Banner>
      )}

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[420px_minmax(0,1fr)]">
        <form ref={formRef} noValidate onSubmit={submit} className="rounded-2xl bg-white p-6 shadow-card">
          <h2 className="text-lg font-semibold text-navy">New expense</h2>
          <div className="mt-4 grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2">
            <Select className="md:col-span-2" label="Vehicle" error={errors.vehicleId} value={form.vehicleId} onChange={(e) => update('vehicleId', e.target.value)}>
              <option value="">Select a vehicle…</option>
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.plate} · {label(v.type)}
                </option>
              ))}
            </Select>
            <Select label="Category" error={errors.category} value={form.category} onChange={(e) => update('category', e.target.value as ExpenseForm['category'])}>
              <option value="">Select…</option>
              {EXPENSE_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {label(c)}
                </option>
              ))}
            </Select>
            <NumberInput decimals={2} label="Amount (TRY)" error={errors.amount} value={form.amount} onChange={(e) => update('amount', e.target.value)} />
            <Input
              className="md:col-span-2"
              type="datetime-local"
              step={60}
              label="Paid at"
              max={nowLocal()}
              error={errors.spentAt}
              value={form.spentAt}
              onChange={(e) => update('spentAt', e.target.value)}
            />
            <Input
              className="md:col-span-2"
              label="Description (optional)"
              maxLength={300}
              error={errors.description}
              value={form.description}
              onChange={(e) => update('description', e.target.value)}
            />
          </div>

          {secondLook.notice}

          {error && (
            <div className="mt-5">
              <Banner tone="danger" title={error.title}>
                {error.detail}
              </Banner>
            </div>
          )}

          <div className="mt-6">
            <Button type="submit" loading={saving} disabled={vehicleLoad.state !== 'done'}>
              Save expense
            </Button>
          </div>
        </form>

        {vehicle ? (
          <ExpenseList key={`${vehicle.id}-${saved?.count ?? 0}`} vehicleId={vehicle.id} plate={vehicle.plate} />
        ) : (
          <section aria-labelledby="expenses-title" className="rounded-2xl bg-white p-6 shadow-card">
            <h2 id="expenses-title" className="text-lg font-semibold text-navy">
              Recorded expenses
            </h2>
            <p className="mt-2 text-sm text-slate-600">Choose a vehicle to see its expenses.</p>
          </section>
        )}
      </div>
    </>
  );
}
