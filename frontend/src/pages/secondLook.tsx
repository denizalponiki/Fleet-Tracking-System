import { useState } from 'react';
import { Banner } from '../components/Banner';
import { decimal, integer } from './reports';

/** More than any trip can be (NewReservation allows 5000 km), so probably a digit too many. */
const ODOMETER_JUMP_KM = 5000;
const UNIT_PRICE_TRY = { min: 10, max: 200 };

/** `null` when the reading is believable. The server accepts any higher number, and a wrong one cannot be taken back. */
export function odometerDoubt(value: string, lastKm: number | null | undefined): string | null {
  const jump = Number(value) - (lastKm ?? Number(value));
  if (!value || jump <= ODOMETER_JUMP_KM) return null;
  return `The odometer is ${integer(jump)} km higher than the last reading (${integer(lastKm!)} km).`;
}

export function unitPrice(litres: string, total: string): number | null {
  return Number(litres) > 0 && Number(total) > 0 ? Number(total) / Number(litres) : null;
}

export function priceDoubt(litres: string, total: string): string | null {
  const price = unitPrice(litres, total);
  if (price === null || (price >= UNIT_PRICE_TRY.min && price <= UNIT_PRICE_TRY.max)) return null;
  return `The receipt comes to ${decimal(price)} TRY per litre.`;
}

/** Holds a form back once when a number looks wrong; sending the same values again goes through. */
export function useSecondLook(doubts: (string | null)[]) {
  const doubt = doubts.filter(Boolean).join(' ');
  const [seen, setSeen] = useState('');
  return {
    /** True when the form must wait for the user. */
    holdBack(): boolean {
      if (!doubt || seen === doubt) return false;
      setSeen(doubt);
      return true;
    },
    notice:
      doubt && seen === doubt ? (
        <div className="mt-5">
          <Banner tone="warning" title="Is this number right?">
            {doubt} Correct it, or press the button again to save it as it is.
          </Banner>
        </div>
      ) : null,
  };
}
