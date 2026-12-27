import { label, plainText } from './labels';

describe('labels', () => {
  it('writes the codes of the API in plain words', () => {
    expect(['DUE_SOON', 'IN_USE', 'OUT_OF_SERVICE', 'OIL_CHANGE', 'FLEET_MANAGER', 'MINIBUS'].map(label)).toEqual([
      'Due soon',
      'In use',
      'Out of service',
      'Oil change',
      'Fleet manager',
      'Minibus',
    ]);
    expect(['OK', 'SUV', 'TIRE_LIFE'].map(label)).toEqual(['OK', 'SUV', 'Tyre life']);
  });

  it('replaces status values inside a sentence and nothing else', () => {
    expect(plainText('06 FS 101 is IN_MAINTENANCE.')).toBe('06 FS 101 is in maintenance.');
    expect(plainText('The reservation must be CONFIRMED; its status is ACTIVE.')).toBe('The reservation must be confirmed; its status is active.');
  });
});
