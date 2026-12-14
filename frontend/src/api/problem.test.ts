import { problemFieldErrors, problemMessage } from './problem';

describe('problemMessage', () => {
  it('uses the title, detail and code of an RFC 9457 problem', () => {
    const msg = problemMessage({
      type: 'https://fleetsync.local/problems/odometer-decreased',
      title: 'Invalid mileage',
      status: 422,
      code: 'ODOMETER_DECREASED',
      detail: 'The return mileage (59,300 km) cannot be lower than the pickup mileage (59,450 km).',
    });
    expect(msg).toEqual({
      title: 'Invalid mileage',
      detail: 'The return mileage (59,300 km) cannot be lower than the pickup mileage (59,450 km).',
      code: 'ODOMETER_DECREASED',
    });
  });

  it('falls back to a safe message for anything else', () => {
    expect(problemMessage('stack trace…', 'Try again.')).toEqual({ title: 'Request failed', detail: 'Try again.' });
    expect(problemMessage(undefined).detail).toMatch(/try again/i);
  });
});

describe('problemFieldErrors', () => {
  it('keys the first message of each field', () => {
    expect(
      problemFieldErrors({
        errors: [
          { field: 'seats', message: 'Must be at least 1.' },
          { field: 'seats', message: 'Second message.' },
          { field: 'endAt', message: 'Must be after startAt.' },
        ],
      }),
    ).toEqual({ seats: 'Must be at least 1.', endAt: 'Must be after startAt.' });
  });

  it('returns nothing for problems without field errors', () => {
    expect(problemFieldErrors({ title: 'Conflict' })).toEqual({});
    expect(problemFieldErrors(null)).toEqual({});
  });
});
