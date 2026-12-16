import { describe, expect, it } from 'vitest';
import { fmtTonnes, fmtTonnesParts } from './artifacts.ts';

describe('tonnage formatting for composed controls', () => {
  it('returns the numeric value and physical unit separately', () => {
    expect(fmtTonnesParts(0)).toEqual({ value: '0', unit: 't' });
    expect(fmtTonnesParts(1_234)).toEqual({ value: '1.2', unit: 'kt' });
    expect(fmtTonnesParts(1_250_000)).toEqual({ value: '1.25', unit: 'Mt' });
    expect(fmtTonnesParts(-1_250_000)).toEqual({ value: '-1.25', unit: 'Mt' });
    expect(fmtTonnes(1_234)).toBe('1.2 kt');
  });
});
