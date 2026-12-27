import { useState } from 'react';
import { api } from '../api/client';
import { problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { Input } from '../components/Input';
import type { Reservation } from './handover';

type Message = { title: string; detail: string };

const LINK_BUTTON = 'text-sm font-semibold text-red-700 underline-offset-2 hover:underline';

/** Asks once more before something that cannot be undone, and shows the answer of the server when it refuses. */
function Confirm({ open, question, confirm, onConfirm, children }: {
  open: { label: string; about: string };
  question: string;
  confirm: string;
  onConfirm: () => Promise<Message | null>;
  children?: React.ReactNode;
}) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Message | null>(null);

  async function run() {
    setBusy(true);
    setError(null);
    // On success the card changes or disappears, so there is nothing left to reset here.
    const problem = await onConfirm().catch(() => ({ title: 'Server not reachable', detail: 'Check your connection and try again.' }));
    if (problem) {
      setError(problem);
      setBusy(false);
    }
  }

  if (!asking) {
    return (
      <button type="button" onClick={() => setAsking(true)} className={LINK_BUTTON}>
        {open.label}
        <span className="sr-only"> {open.about}</span>
      </button>
    );
  }
  return (
    <div role="group" aria-label={open.label} className="flex w-full flex-col gap-4 rounded-xl border border-line bg-field p-4">
      <p className="text-sm font-medium text-slate-800">{question}</p>
      {children}
      {error && (
        <Banner tone="danger" title={error.title}>
          {error.detail}
        </Banner>
      )}
      <div className="flex flex-wrap gap-3">
        <Button variant="danger" loading={busy} onClick={run}>
          {confirm}
        </Button>
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() => {
            setAsking(false);
            setError(null);
          }}
        >
          Go back
        </Button>
      </div>
    </div>
  );
}

/** US-22: the owner or the fleet manager cancels a reservation that has not started. */
export function CancelReservation({ reservation, onCancelled }: { reservation: Reservation; onCancelled: (reservation: Reservation) => void }) {
  const [reason, setReason] = useState('');

  async function cancel() {
    const { data, error } = await api.POST('/reservations/{reservationId}/cancel', {
      params: { path: { reservationId: reservation.id } },
      body: reason.trim() ? { reason: reason.trim() } : {},
    });
    if (!data) return problemMessage(error, 'The reservation could not be cancelled.');
    onCancelled(data);
    return null;
  }

  return (
    <Confirm
      open={{ label: 'Cancel reservation', about: `of ${reservation.vehicle.plate}` }}
      question={
        reservation.passengers.length > 0
          ? 'Cancel this reservation? The vehicle becomes free for this time and the passengers lose their seats.'
          : 'Cancel this reservation? The vehicle becomes free for this time.'
      }
      confirm="Yes, cancel it"
      onConfirm={cancel}
    >
      <Input label="Reason (optional)" maxLength={300} value={reason} onChange={(e) => setReason(e.target.value)} />
    </Confirm>
  );
}

/** US-25: a passenger gives the seat back before the trip starts. */
export function LeaveRide({ reservation, userId, onLeft }: { reservation: Reservation; userId: string; onLeft: () => void }) {
  async function leave() {
    const { error, response } = await api.DELETE('/reservations/{reservationId}/passengers/{userId}', {
      params: { path: { reservationId: reservation.id, userId } },
    });
    if (!response.ok) return problemMessage(error, 'You could not leave this ride.');
    onLeft();
    return null;
  }

  return (
    <Confirm
      open={{ label: 'Leave ride', about: `to ${reservation.destination.name}` }}
      question={`Leave this ride with ${reservation.requester.fullName}? Your seat becomes free for a colleague.`}
      confirm="Yes, leave the ride"
      onConfirm={leave}
    />
  );
}
