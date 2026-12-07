import { describe, it } from 'node:test';
import assert from 'node:assert/strict';
import { computeAdjustedDate, MAX_OFFSET_SECONDS } from '../src/utils/timeOffset.js';

describe('computeAdjustedDate', () => {
  it('adds positive seconds across day, month, and year boundaries', () => {
    const base = new Date('2026-12-31T23:59:30.000Z');
    const shifted = computeAdjustedDate(base, 45);
    assert.equal(shifted.toISOString(), '2027-01-01T00:00:15.000Z');
  });

  it('subtracts negative seconds across day boundaries', () => {
    const base = new Date('2026-12-07T00:05:00.000Z');
    const shifted = computeAdjustedDate(base, -600);
    assert.equal(shifted.toISOString(), '2026-12-06T23:55:00.000Z');
  });

  it('rejects offsets exceeding MAX_OFFSET_SECONDS', () => {
    const base = new Date('2026-12-07T12:00:00.000Z');
    assert.throws(() => computeAdjustedDate(base, MAX_OFFSET_SECONDS + 1), {
      statusCode: 400,
    });
  });
});

