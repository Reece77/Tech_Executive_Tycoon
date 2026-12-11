import { describe, expect, it } from 'vitest';
import {
  formatFineCents,
  formatNumber,
  formatBpPercent,
  formatMoney,
  formatMoneyShort,
  formatMoneyWhole,
  formatMonths,
  formatRatio,
  formatRunway,
  humanize,
  parseDollars,
  formatPercentValue,
  formatSigned,
  formatSignedPercent,
} from './format';

describe('display helpers', () => {
  it('formats whole dollars', () => {
    expect(formatMoneyWhole(25_140_000)).toBe('$251,400');
    expect(formatMoneyWhole(983_350)).toBe('$9,834');
    expect(formatMoneyWhole(-150)).toBe('-$2');
  });

  it('formats basis points, ratios and months', () => {
    expect(formatBpPercent(50)).toBe('0.50%');
    expect(formatBpPercent(1000)).toBe('10.00%');
    expect(formatRatio(1.0438)).toBe('1.04×');
    expect(formatMonths(1)).toBe('1 month');
    expect(formatMonths(4)).toBe('4 months');
    expect(humanize('job_post')).toBe('Job post');
  });
});

describe('formatMoney', () => {
  it.each([
    [0, '$0.00'],
    [5, '$0.05'],
    [99, '$0.99'],
    [100, '$1.00'],
    [123_456, '$1,234.56'],
    [4_800_000, '$48,000.00'],
    [150_000_000, '$1,500,000.00'],
    [-150, '-$1.50'],
    [-200_000, '-$2,000.00'],
  ])('%i cents -> %s', (cents, text) => {
    expect(formatMoney(cents)).toBe(text);
  });

  it('rejects non-integer input', () => {
    expect(() => formatMoney(1.5)).toThrow(RangeError);
  });
});

describe('formatMoneyShort', () => {
  it.each([
    [4_800_000, '$48k'],
    [150_000_000, '$1.5M'],
    [5_000, '$50'],
    [-4_850_000, '-$48.5k'],
    [191_000_000_000, '$1.9B'],
  ])('%i cents -> %s', (cents, text) => {
    expect(formatMoneyShort(cents)).toBe(text);
  });
});

describe('formatRunway', () => {
  it('formats months', () => {
    expect(formatRunway(24)).toBe('24 months');
    expect(formatRunway(1)).toBe('1 month');
    expect(formatRunway(null)).toBe('Profitable'); // M4b: formulas.md 14.1
  });
});

describe('parseDollars', () => {
  it.each([
    ['40', 4000],
    ['$1,000.5', 100050],
    ['0.35', 35],
    [' 12 ', 1200],
    ['abc', 0],
    ['1.234', 0],
    ['', 0],
  ])('%s -> %i cents', (text, cents) => {
    expect(parseDollars(text)).toBe(cents);
  });
});

describe('M66 helpers', () => {
  it('signs changes and keeps zero plain', () => {
    expect(formatSigned(3)).toBe('+3');
    expect(formatSigned(-1.25, 1)).toBe('-1.3');
    expect(formatSigned(0.04, 1)).toBe('0.0');
    expect(formatSigned(12345)).toBe('+12,345');
  });
  it('formats percent values and signed shares', () => {
    expect(formatPercentValue(15.3)).toBe('15.3%');
    expect(formatPercentValue(1234.5, 0)).toBe('1,235%');
    expect(formatSignedPercent(0.012)).toBe('+1.2%');
    expect(formatSignedPercent(-0.05)).toBe('-5.0%');
  });
});

describe('formatNumber', () => {
  it('keeps the decimals a number has, up to three, with separators', () => {
    expect(formatNumber(1500)).toBe('1,500');
    expect(formatNumber(0.05)).toBe('0.05');
    expect(formatNumber(2.123456)).toBe('2.123');
  });
});

describe('formatFineCents', () => {
  it('shows fractions of a cent, and dollars from a dollar up', () => {
    expect(formatFineCents(3.5)).toBe('3.50¢');
    expect(formatFineCents(250)).toBe('$2.50');
    expect(formatFineCents(123456)).toBe('$1,234.56');
  });
});
